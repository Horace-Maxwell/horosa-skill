"""载荷文件：下载（镜像、断点续传、校验）、解包与越界检查、磁盘余量。"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import tarfile
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from urllib.request import url2pathname

import httpx

from horosa_skill import fsretry
from horosa_skill.errors import RuntimeInstallError, RuntimeValidationError, bilingual
from horosa_skill.runtime import archives, hostinfo
from horosa_skill.runtime.pidlock import describe_lock, release as release_lock, try_pid_lock


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _parse_manifest_text(text: str) -> tuple[dict[str, Any] | None, str | None]:
    """清单文本 → (清单, None)；不是 JSON / 不是清单时 (None, 原因)，原因说成「它其实是什么」（HTML 登录页 / 接口报错 / 别的 JSON）。"""
    stripped = text.lstrip("\ufeff \t\r\n")
    try:
        payload = json.loads(stripped)
    except ValueError:
        lowered = stripped[:512].lower()
        if lowered.startswith(("<!doctype", "<html", "<?xml")) or "<html" in lowered:
            return None, "the content is an HTML page (a login / error page?)"
        return None, "the file is empty" if not stripped else "the content is not JSON"
    if not isinstance(payload, dict) or not isinstance(payload.get("platforms"), dict):
        return None, "the JSON has no `platforms` object (an API error body, or some other file?)"
    return payload, None


def _contextualize(text: str) -> str:
    """提示里的 `horosa-skill …` 按本机安装方式改写（hints.contextualize；E-06）。"""
    from horosa_skill.runtime.hints import contextualize

    return contextualize(text)


def _is_local_location(value: str) -> bool:
    """file:// 或本地路径（含 Windows 盘符）。http(s) 与任何别的 scheme 都不算本地。"""
    parsed = urlparse(value)
    return parsed.scheme == "file" or parsed.scheme == "" or (len(parsed.scheme) == 1 and value[1:3] in {":\\", ":/"})


def _is_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https", "file"}


def _rmtree_force(path: Path) -> None:
    """rmtree，顺手清 Windows 只读位（嵌入式 JDK 的部分文件带 R 属性，裸 rmtree 会 PermissionError）。仍失败就抛。"""

    def _onexc(func, failed_path, _exc):  # noqa: ANN001
        os.chmod(failed_path, stat.S_IWRITE)
        func(failed_path)

    shutil.rmtree(path, onexc=_onexc)


def _content_range_total(value: str | None) -> int | None:
    """`Content-Range: bytes */5000` 里的总长；没有或是 `*` 时 None。"""
    match = re.search(r"/\s*(\d+)\s*$", value or "")
    return int(match.group(1)) if match else None


class PayloadFilesMixin:
    def _materialize_archive(
        self, source: str, temp_dir: Path, *, progress: Any | None = None, expected_sha256: str | None = None
    ) -> Path:
        if _is_url(source):
            parsed = urlparse(source)
            if parsed.scheme == "file":
                return self._file_url_to_path(source)
            return self._download_with_resume(source, temp_dir, progress=progress, expected_sha256=expected_sha256)
        local_path = Path(source).expanduser().resolve()
        if not local_path.is_file():
            # 结构化错误（CLI 的 except RuntimeInstallError/RuntimeValidationError 能干净接住并出
            # {ok:false,code,...}），而非内置 RuntimeError 冒泡成 traceback。
            raise RuntimeInstallError(
                f"Runtime archive not found: {local_path}",
                code="runtime.install_archive_missing",
                details={"archive": str(local_path)},
            )
        return local_path

    def check_runtime_pin(self, manifest_data: dict[str, Any] | None, *, meta: dict[str, Any] | None, platform: str | None,
                          core_js: bool, sha256_given: bool, allow_unpinned: bool, location: str | None) -> bool:
        """包内钉值（runtime/pins.py）核清单：一致 → True；没钉 → False；不一致 / 版本没钉又没给 --sha256 → 拒。"""
        from horosa_skill.runtime import pins as _pins

        loaded = _pins.load()
        if loaded is None or not isinstance(manifest_data, dict):
            return False
        version = manifest_data.get("version")
        entry = _pins.expected(loaded, version, platform=platform, core_js=core_js)
        if entry is None:
            if str(loaded.get("version")) != str(version or "") and not sha256_given and not allow_unpinned:
                raise RuntimeValidationError(
                    bilingual(f"清单是 {version or '版本不明'}，本包只钉了 {loaded.get('version')} 的 runtime 摘要：不装没钉过的版本。"
                              "手里有该版本归档的摘要就加 --sha256；确知来源时加 --allow-unpinned。",
                              f"The manifest is {version or 'unversioned'}, but this package only pins runtime digests for {loaded.get('version')}: "
                              "not installing an unpinned version. Pass --sha256 with that release's digest, or --allow-unpinned if you trust the source."),
                    code="runtime.install_unpinned_version",
                    details={"manifest_version": version, "pinned_version": loaded.get("version"), "manifest_url": location},
                )
            return False
        listed = str((meta or {}).get("sha256") or "").lower()
        size = (meta or {}).get("size")
        size_differs = entry.get("size") is not None and size is not None and int(size) != int(entry["size"])
        if listed != str(entry.get("sha256") or "").lower() or size_differs:
            raise RuntimeValidationError(
                bilingual("发布清单里的摘要与本包钉住的不一致：清单（或给它的镜像）不可信，一个字节都没装。",
                          "The release manifest's digest differs from the one pinned inside this package: the manifest (or the mirror "
                          "that served it) is not trustworthy; nothing was installed."),
                code="runtime.install_pin_mismatch",
                details={"asset": "core_js" if core_js else platform, "manifest_sha256": listed or None, "manifest_size": size,
                         "pinned_sha256": entry.get("sha256"), "pinned_size": entry.get("size"), "manifest_url": location,
                         "manifest_mirror": getattr(self, "_manifest_via_mirror", None)},
            )
        return True

    def _mirror_trust_warnings(self) -> list[dict[str, Any]]:
        """审计 PF-01：清单来自镜像（原站不通）/ 配了明文 http 镜像被拒 → 结果 warnings 里说清楚。"""
        from horosa_skill.runtime.mirrors import mirror_prefixes

        warnings: list[dict[str, Any]] = []
        host = getattr(self, "_manifest_via_mirror", None)
        if host:
            warnings.append({"code": "runtime.install_mirror_trusted", "mirror": host, "message": bilingual(
                f"原站取不到发布清单，用的是镜像 {host} 给的清单：归档摘要只是这个镜像自己的说法（integrity: mirror_asserted）。"
                "只在信任这个镜像时继续；能连 github.com 时重装一次即可换成原站摘要。",
                f"The release manifest came from mirror {host} (github.com unreachable): the archive digest is only that mirror's claim "
                "(integrity: mirror_asserted). Proceed only if you trust it; reinstall once github.com is reachable.")})
        _usable, rejected = mirror_prefixes()
        if rejected:
            warnings.append({"code": "runtime.mirror_insecure_ignored", "mirrors": rejected, "message": bilingual(
                f"明文 http 镜像已忽略（中间人能换掉清单与归档）：{', '.join(rejected)}；改用 https，或确知风险时设 HOROSA_RUNTIME_MIRROR_ALLOW_HTTP=1。",
                f"Plain-http mirrors were ignored (a man-in-the-middle could swap the manifest and archive): {', '.join(rejected)}; "
                "use https, or set HOROSA_RUNTIME_MIRROR_ALLOW_HTTP=1 if you accept the risk.")})
        return warnings

    def _mirror_candidates(self, url: str) -> list[str]:
        """HOROSA_RUNTIME_MIRROR（逗号分隔前缀）对 github.com URL 做前缀替换：镜像在前、原始 URL 兜底。

        v0.38.0 B3 起真身在 `runtime/mirrors.py`（客户端配置生成器也要给 wheel URL 做同一套改写）。
        """
        from horosa_skill.runtime.mirrors import mirror_candidates

        return mirror_candidates(url)

    # 一次下载里「有进展」的尝试不计入重试次数，但总轮数封顶：一个每次只给几字节就断的源不能把 install 拖成无限循环。
    _MAX_PROGRESSING_ROUNDS = 50
    DOWNLOAD_OWNER = "runtime-download"

    def _partial_paths(self, source: str, expected_sha256: str | None) -> tuple[Path, Path, Path]:
        """断点文件、旁注（url / etag / 长度 / sha）、下载锁 —— 按**内容**定名，不按文件名。

        🔴 v0.50.0-dev（E-09）：旧实现用 `downloads/<文件名>.part`。同名的另一个资产（发布 repack、换了版本却同名、
        另一个镜像给的坏字节）留下的半截会被当成前半截续上，最后 sha 对不上；两个 install 同时跑还会争同一个文件。
        有期望 sha 时按 sha 定名（同一份内容从哪个镜像续都对），没有时按 URL 定名。
        """
        filename = Path(urlparse(source).path).name or "runtime-archive"
        key = (expected_sha256 or "").strip().lower() or hashlib.sha256(source.encode("utf-8")).hexdigest()
        downloads_dir = self.runtime_root / "downloads"
        stem = f"{filename}.{key[:16]}"
        return downloads_dir / f"{stem}.part", downloads_dir / f"{stem}.part.json", downloads_dir / f"{stem}.lock"

    def _download_with_resume(
        self,
        source: str,
        temp_dir: Path,
        *,
        attempts: int | None = None,
        progress: Any | None = None,
        expected_sha256: str | None = None,
    ) -> Path:
        """流式下载 + HTTP Range 断点续传 + 有限退避重试 + 多镜像回退。

        断点存 runtime_root/downloads（跨 install 调用可续传），按内容定名并带旁注（`_partial_paths`）；续传带 `If-Range`
        （资源变了服务器回 200 整份，不会把新尾巴接到旧前半截上）。206 续写、200 重下；416 看 Content-Range：分块已到头就直接用，
        否则丢掉从头下。给了 `expected_sha256` 就逐候选校验：续出来的文件对不上时先丢掉断点**从头再下一次**，仍不对才算这个候选坏了。
        有进展的尝试不消耗重试次数（慢网上断三次不该等于失败）。同一份内容同时只有一个进程在下（下载锁）。
        progress(done, total|None) 供 CLI 回调。
        """
        filename = Path(urlparse(source).path).name or "runtime-archive"
        part_path, sidecar_path, lock_path = self._partial_paths(source, expected_sha256)
        part_path.parent.mkdir(parents=True, exist_ok=True)
        if not try_pid_lock(lock_path, stale_after_seconds=6 * 3600.0, owner=self.DOWNLOAD_OWNER):
            holder = describe_lock(lock_path) or {}
            raise RuntimeInstallError(
                bilingual(
                    f"另一个 install（pid {holder.get('pid')}）正在下载同一个 runtime 归档。等它结束再看结果，不用重复下载。",
                    f"Another install (pid {holder.get('pid')}) is downloading the same runtime archive. Wait for it to finish; "
                    "there is no need to download it twice.",
                ),
                code="runtime.install_download_in_progress",
                details={"lock": str(lock_path), "holder": holder},
            )
        try:
            return self._download_locked(source, temp_dir, filename=filename, part_path=part_path, sidecar_path=sidecar_path,
                                         attempts=attempts, progress=progress, expected_sha256=expected_sha256)
        finally:
            release_lock(lock_path)

    def _download_locked(
        self,
        source: str,
        temp_dir: Path,
        *,
        filename: str,
        part_path: Path,
        sidecar_path: Path,
        attempts: int | None,
        progress: Any | None,
        expected_sha256: str | None,
    ) -> Path:
        candidates = self._mirror_candidates(source)
        # 慢网 / 企业代理下可调（HOROSA_RUNTIME_DOWNLOAD_TIMEOUT_SECONDS / _ATTEMPTS）。
        if attempts is None:
            attempts = max(1, int(getattr(self.settings, "runtime_download_attempts", 3) or 3))
        read_timeout = float(getattr(self.settings, "runtime_download_timeout_seconds", 120.0) or 120.0)
        connect_timeout = min(60.0, read_timeout)
        failures: list[str] = []
        download_started = time.monotonic()
        checksum_failed = False
        rounds = 0
        self._drop_partial_if_foreign(part_path, sidecar_path, source=source, expected_sha256=expected_sha256)
        self._sweep_legacy_partials(part_path.parent)
        for candidate in candidates:
            checksum_failed = False
            fruitless = 0           # 没有任何进展的失败次数：这个才和 attempts 比
            clean_retry_used = False
            while fruitless < attempts and rounds < self._MAX_PROGRESSING_ROUNDS:
                rounds += 1
                offset = part_path.stat().st_size if part_path.exists() else 0
                done = offset
                try:
                    headers: dict[str, str] = {}
                    if offset:
                        headers["Range"] = f"bytes={offset}-"
                        validator = self._sidecar_validator(sidecar_path)
                        if validator:
                            headers["If-Range"] = validator  # 资源变了 → 服务器回 200 整份，不续到旧前半截上
                    stale_part = False
                    with httpx.Client(timeout=httpx.Timeout(connect_timeout, read=read_timeout), follow_redirects=True) as client:
                        with client.stream("GET", candidate, headers=headers) as response:
                            if response.status_code == 416 and offset:
                                # 分块已到头（崩在挪走之前），或比对方的文件还长（同名资产重新打包变小）。
                                stale_part = _content_range_total(response.headers.get("Content-Range")) != offset
                            else:
                                response.raise_for_status()
                                if response.status_code == 206:
                                    mode = "ab"
                                    total = offset + int(response.headers.get("Content-Length") or 0) or None
                                else:
                                    # 服务器不支持 Range / If-Range 判定资源变了 / 没有断点 → 从头重下。
                                    mode = "wb"
                                    total = int(response.headers.get("Content-Length") or 0) or None
                                    done = 0
                                self._write_sidecar(sidecar_path, source=source, url=candidate, response=response,
                                                    total=total, expected_sha256=expected_sha256)
                                with open(part_path, mode) as handle:
                                    for chunk in response.iter_bytes(chunk_size=1024 * 1024):
                                        handle.write(chunk)
                                        done += len(chunk)
                                        if progress is not None:
                                            progress(done, total)
                    if stale_part:
                        self._drop_partial(part_path, sidecar_path)
                        failures.append(f"{candidate}: HTTP 416, dropped a stale partial of {offset} bytes")
                        continue
                    if expected_sha256 and _sha256_file(part_path).lower() != expected_sha256.lower():
                        self._drop_partial(part_path, sidecar_path)  # 坏字节不能留给下一个候选当断点续传的前半截
                        if offset and not clean_retry_used:
                            # 续出来的不对：可能是前半截有问题，不一定是这个源坏了。从头干净地再下一次。
                            clean_retry_used = True
                            failures.append(f"{candidate}: sha256 mismatch after resuming at {offset} bytes, retrying from scratch")
                            continue
                        failures.append(f"{candidate}: sha256 mismatch")
                        checksum_failed = True
                        break
                    target = temp_dir / filename
                    shutil.move(str(part_path), str(target))
                    sidecar_path.unlink(missing_ok=True)
                    # 真机矩阵要证明「真的下载过」——把这次传输的事实带回 install 结果。
                    self._last_download = {
                        "url": candidate, "mirror_used": candidate != source, "bytes": done, "resumed_from": offset,
                        "seconds": round(time.monotonic() - download_started, 1), "attempts": len(failures) + 1,
                        "sha256_verified": bool(expected_sha256),
                    }
                    return target
                except httpx.HTTPStatusError as exc:
                    failures.append(f"{candidate}: HTTP {exc.response.status_code}")
                    if exc.response.status_code < 500:
                        break  # 4xx 换 URL 无益重试同 URL
                except httpx.HTTPError as exc:
                    failures.append(f"{candidate}: {exc}")
                except OSError as exc:
                    raise RuntimeInstallError(
                        f"Failed to write runtime archive to disk: {exc}",
                        code="runtime.install_write_failed",
                        details={"target": str(part_path)},
                    ) from exc
                if done > offset:
                    continue  # 有进展（断在半路）：马上续，不计数也不等
                fruitless += 1
                if fruitless < attempts:
                    time.sleep(3 ** (fruitless - 1))  # 1s/3s 退避（最后一次不等）
        if checksum_failed:
            raise RuntimeValidationError(
                bilingual("所有下载地址给的归档都与清单的 sha256 不符。", "Every source served an archive that fails the manifest sha256."),
                code="runtime.install_sha256_mismatch",
                details={"archive": source, "expected_sha256": expected_sha256, "failures": failures[-6:]},
            )
        raise RuntimeInstallError(
            "Failed to download runtime archive from all sources.",
            code="runtime.install_download_failed",
            details={
                "source": source,
                "attempts_per_source": attempts,
                "failures": failures[-6:],
                "resume_note": f"已下载分块保留在 {part_path}（若存在），重试 install 会从断点续传。",
            },
        )

    @staticmethod
    def _sweep_legacy_partials(downloads_dir: Path) -> None:
        """v0.50.0 前按文件名存的断点（`<文件名>.part`，没有旁注）：新代码不会再续它们，留着只是占几百 MB。
        新格式的断点在写第一个字节前就有旁注，所以「没有旁注的 .part」只可能是旧的。"""
        try:
            leftovers = [p for p in downloads_dir.glob("*.part") if not p.with_name(p.name + ".json").exists()]
        except OSError:
            return
        for path in leftovers:
            try:
                path.unlink()
            except OSError:
                pass  # 删不掉（Windows 上被占用）不影响这次下载

    @staticmethod
    def _drop_partial(part_path: Path, sidecar_path: Path) -> None:
        part_path.unlink(missing_ok=True)
        sidecar_path.unlink(missing_ok=True)

    def _drop_partial_if_foreign(self, part_path: Path, sidecar_path: Path, *, source: str, expected_sha256: str | None) -> None:
        """断点的来历对不上就不续：没有旁注（来历不明）、旁注记的是别的资产 / 别的 sha、或比旁注记的总长还长。"""
        if not part_path.exists():
            sidecar_path.unlink(missing_ok=True)
            return
        meta = self._read_sidecar(sidecar_path)
        if meta is None:
            self._drop_partial(part_path, sidecar_path)
            return
        same_content = (expected_sha256 or "").lower() == str(meta.get("sha256") or "").lower()
        if not same_content or (not expected_sha256 and meta.get("source") != source):
            self._drop_partial(part_path, sidecar_path)
            return
        length = meta.get("length")
        if isinstance(length, int) and part_path.stat().st_size > length:
            self._drop_partial(part_path, sidecar_path)

    @staticmethod
    def _read_sidecar(sidecar_path: Path) -> dict[str, Any] | None:
        try:
            meta = json.loads(sidecar_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return meta if isinstance(meta, dict) else None

    def _sidecar_validator(self, sidecar_path: Path) -> str | None:
        meta = self._read_sidecar(sidecar_path) or {}
        etag = meta.get("etag")
        if isinstance(etag, str) and etag and not etag.startswith("W/"):  # If-Range 只认强校验值
            return etag
        modified = meta.get("last_modified")
        return modified if isinstance(modified, str) and modified else None

    @staticmethod
    def _write_sidecar(sidecar_path: Path, *, source: str, url: str, response: Any, total: int | None,
                       expected_sha256: str | None) -> None:
        payload = {
            "source": source, "url": url, "etag": response.headers.get("ETag"),
            "last_modified": response.headers.get("Last-Modified"), "length": total,
            "sha256": (expected_sha256 or "").lower() or None,
        }
        tmp = sidecar_path.with_name(sidecar_path.name + ".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        fsretry.replace(tmp, sidecar_path)

    def _read_json_location(self, location: str) -> dict[str, Any]:
        """读发布清单。读不到 / 不是 JSON / 不是清单 → 结构化错误，带上「它实际是什么」（E-15：旧实现本地清单是 JSONDecodeError traceback）。"""
        if _is_url(location) and urlparse(location).scheme != "file":
            last_error: Exception | None = None
            failures: list[str] = []
            self._manifest_via_mirror = None
            candidates = self._mirror_candidates(location)
            # 审计 PF-01 第 1 层：清单只有几 KB、摘要只来自它——先试原站（5 秒），成了镜像只送归档字节；原站不通才退到镜像，
            # 那时完整性只是镜像自己的说法（integrity: mirror_asserted + 告警），不写 sha256_verified: true。
            if len(candidates) > 1:
                candidates = [location, *(c for c in candidates if c != location)]
            for index, candidate in enumerate(candidates):
                timeout = 5.0 if index == 0 and len(candidates) > 1 else 60.0
                try:
                    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
                        response = client.get(candidate)
                        response.raise_for_status()
                        payload, problem = _parse_manifest_text(response.text)
                except httpx.HTTPError as exc:
                    last_error = exc
                    failures.append(f"{candidate}: {type(exc).__name__}: {exc}"[:240])
                    continue
                if payload is not None:
                    if candidate != location:
                        self._manifest_via_mirror = urlparse(candidate).hostname or candidate
                    return payload
                # 镜像常回 200 + 错误页（HTML，或 {"message": …}）：内容不对同样换下一个候选，原始 URL 永远是最后一个。
                failures.append(f"{candidate}: {problem}"[:240])
            raise RuntimeInstallError(
                bilingual(
                    f"取不到 runtime 发布清单（{location}）：{failures[-1] if failures else last_error}",
                    f"Could not fetch the runtime release manifest ({location}): {failures[-1] if failures else last_error}",
                ),
                code="runtime.install_manifest_fetch_failed",
                details={"location": location, "failures": failures[-6:]},
            ) from last_error
        path = self._file_url_to_path(location) if _is_url(location) else Path(location).expanduser()
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise RuntimeInstallError(
                bilingual(f"读不了 runtime 清单文件 {path}：{exc.strerror or exc}", f"Cannot read the runtime manifest file {path}: {exc.strerror or exc}"),
                code="runtime.install_manifest_fetch_failed",
                details={"location": location, "path": str(path)},
            ) from exc
        payload, problem = _parse_manifest_text(text)
        if payload is None:
            raise RuntimeInstallError(
                bilingual(f"{path} 不是 runtime 发布清单：{problem}", f"{path} is not a runtime release manifest: {problem}"),
                code="runtime.install_manifest_invalid",
                details={"location": location, "path": str(path), "reason": problem},
            )
        return payload

    def _file_url_to_path(self, location: str) -> Path:
        parsed = urlparse(location)
        path_text = url2pathname(parsed.path or "")
        if parsed.netloc and parsed.netloc not in {"", "localhost"}:
            if os.name == "nt":
                path_text = f"\\\\{parsed.netloc}{path_text}"
            else:
                path_text = f"//{parsed.netloc}{path_text}"
        elif os.name == "nt" and path_text.startswith("\\") and len(path_text) >= 3 and path_text[2] == ":":
            path_text = path_text[1:]
        return Path(path_text)

    @staticmethod
    def _refuse_or_note_unverified(manifest_location: str, asset_url: str, platform_name: str,
                                   install_warnings: list[dict[str, Any]]) -> None:
        """清单里本平台条目没有 sha256（C-15 / E-15）。

        🔴 旧实现：没有摘要 = 不校验，一声不吭。下载走网络（还可能经镜像）时这等于关掉了唯一的完整性检查 —— 拒绝，
        除非用户自己用 `--sha256` 给出摘要。清单和归档**都在本机**（file:// 或本地路径，自建 / 离线拷贝的场景）时没有
        网络这一跳，用户对两样东西都负责：放行，但在结果的 warnings 里明说没校验。
        """
        if _is_local_location(manifest_location) and _is_local_location(asset_url):
            install_warnings.append({
                "code": "runtime.install_unverified",
                "message": bilingual(
                    "本机清单里这个平台的条目没有 sha256，归档没有经过校验就装了（清单与归档都在本机，按你自己提供的处理）。",
                    "The local manifest has no sha256 for this platform, so the archive was installed unverified "
                    "(both the manifest and the archive are on this machine and treated as yours).",
                ),
                "platform": platform_name,
            })
            return
        raise RuntimeValidationError(
            bilingual(
                f"发布清单里 {platform_name} 的条目没有 sha256，下载来的归档无法校验，所以不装。要装就从可信来源拿到这个归档的 "
                "sha256，用 `install --sha256 <摘要>` 再跑一次。",
                f"The release manifest has no sha256 for {platform_name}, so a downloaded archive cannot be verified and was "
                "not installed. Get the archive's sha256 from a source you trust and rerun with `install --sha256 <digest>`.",
            ),
            code="runtime.install_sha256_missing",
            details={"manifest_url": manifest_location, "asset_url": asset_url, "platform": platform_name},
        )

    @staticmethod
    def _normalize_sha256_pin(value: str | None) -> str | None:
        """`--sha256` 的值：64 位十六进制，容许 `sha256:` 前缀（GitHub 资产 API 的 `digest` 就这么印）。空 = 没给。"""
        text = str(value or "").strip().lower()
        if not text:
            return None
        if text.startswith("sha256:"):
            text = text[len("sha256:"):]
        if not re.fullmatch(r"[0-9a-f]{64}", text):
            raise RuntimeInstallError(
                bilingual("`--sha256` 要的是 64 位十六进制的 SHA-256 摘要。", "`--sha256` takes a 64-hex-digit SHA-256 digest."),
                code="runtime.install_sha256_invalid",
                details={"given_length": len(text)},
            )
        return text

    def _guard_windows_long_paths(self, archive_path: Path, extract_dir: Path) -> None:
        r"""解包前先算最长目标路径，>259 且没开长路径支持就明说，别让 winerror 3/206 裸奔。

        🔴 Horosa 载荷里最深的条目（嵌入式 JDK 的 module 目录 + Horosa-Web 的多层 vendor 树）
        接近 200 字符。用户把 runtime 装在 `C:\Users\<长名字>\OneDrive\文档\...` 下时就会越过
        260 上限，解包报 `[WinError 3] 系统找不到指定的路径` —— 那句话对「路径太长」毫无提示。
        """
        if os.name != "nt":
            return
        names = archives.list_names(archive_path)  # 读不了 = 空列表：预检失败不该挡住真正的解包（它会报得更准）
        if not names:
            return
        longest = max(names, key=len)
        projected = len(str(extract_dir)) + 1 + len(longest)
        if projected <= hostinfo.WINDOWS_PATH_LIMIT or hostinfo._windows_long_paths_enabled():
            return
        raise RuntimeInstallError(
            "Windows 路径长度会超过 260 字符上限，解包必定失败。",
            code="runtime.install_long_path",
            details={
                "projected_length": projected,
                "extract_dir": str(extract_dir),
                "longest_entry": longest,
                "next_action": (
                    "二选一：① 开启 Windows 长路径支持（注册表 "
                    "HKLM\\SYSTEM\\CurrentControlSet\\Control\\FileSystem\\LongPathsEnabled = 1，需重启）；"
                    "② 把 runtime 装到更短的路径：设 HOROSA_RUNTIME_ROOT=C:\\horosa 后重试。"
                ),
            },
        )

    def _extract_archive(self, archive_path: Path, extract_dir: Path) -> str:
        """解包，返回识别出的格式。格式看内容（`archives.sniff_format`），不看文件名：文档教用户 `curl -o runtime.zip`
        存下来的 macOS 资产是 tar.gz；预签名 URL 下回来的文件干脆没有后缀。"""
        self._guard_windows_long_paths(archive_path, extract_dir)
        try:
            # tar 分支带 filter="data"（拒绝绝对路径 / .. 穿越 / 设备 / symlink 逃逸）→ 无需再对整棵 2GB 树逐文件
            # resolve 断言（冗余且慢）；纵深断言只留给下方没有 filter 保护的 zip 分支。
            detected = archives.extract(archive_path, extract_dir)
        except archives.ArchiveUnreadable as exc:
            raise self._archive_invalid_error(archive_path, exc.detected, exc.reason) from exc
        except tarfile.FilterError as exc:
            raise RuntimeValidationError(
                bilingual(
                    "runtime 归档里有会写到解压目录之外的条目（或设备文件 / 逃逸的链接），已拒绝解压。",
                    "The runtime archive contains an entry that would land outside the extraction directory (or a device / escaping link); refused.",
                ),
                code="runtime.install_path_traversal",
                details={"archive": str(archive_path), "error": str(exc)},
            ) from exc
        if detected == "zip":
            # CPython zipfile 已消毒 ../ 与盘符前缀，但显式纵深断言：与 tar 分支对称、且对未来
            # 换用会保留 symlink 的库（zip-slip 复发）多一道防线。
            self._assert_extracted_within(extract_dir)
        return detected

    def _archive_invalid_error(self, archive_path: Path, detected: str, reason: str) -> RuntimeInstallError:
        try:
            size = archive_path.stat().st_size
        except OSError:
            size = None
        last = getattr(self, "_last_download", None)
        source = last.get("url") if isinstance(last, dict) else None
        if detected in {"html", "json"}:
            zh = "下到的是一个网页 / 接口报错，不是 runtime 归档——多半是代理的登录页、过期的直链或 404。"
            en = "The download is a web page / API error body, not the runtime archive (a proxy login page, an expired link or a 404)."
        elif detected == "empty":
            zh, en = "文件是空的（0 字节）——下载没有开始就结束了。", "The file is empty (0 bytes): the download ended before it began."
        elif detected == "unknown":
            zh, en = "文件开头不是 zip 也不是 tar：下错了文件，或者内容被改过。", "The file does not start like a zip or tar archive: wrong file, or altered content."
        else:
            zh = f"文件开头像 {detected}，但读到一半断了——多半是下载没下完。"
            en = f"The file starts like {detected} but ends early: most likely an incomplete download."
        return RuntimeInstallError(
            bilingual(f"runtime 归档读不了：{zh}", f"The runtime archive cannot be read. {en}"),
            code="runtime.install_archive_invalid",
            details={
                "archive": str(archive_path),
                "detected_format": detected,
                "size_bytes": size,
                "reason": reason,
                **({"url": source} if source else {}),
                "next_action": bilingual(
                    "重新下载本平台的归档（macOS arm64 与 Linux x64 是 .tar.gz，Windows x64 是 .zip，约 0.6–0.95 GB），"
                    "用 `--sha256 <发布清单里的 sha256>` 核对后再装；已装的 runtime 没有被动过。",
                    "Download the archive for this platform again (macOS arm64 / Linux x64: .tar.gz, Windows x64: .zip, ~0.6-0.95 GB) "
                    "and pass `--sha256 <digest from the release manifest>` to check it; the installed runtime was not touched.",
                ),
            },
        )

    @staticmethod
    def _assert_extracted_within(extract_dir: Path) -> None:
        # 纵深防护：解压后每个真实路径（解引用 symlink）必须仍在 extract_dir 内，杜绝穿越逃逸。
        root = extract_dir.resolve()
        for path in extract_dir.rglob("*"):
            try:
                resolved = path.resolve()
            except OSError:
                resolved = path
            if not (resolved == root or root in resolved.parents):
                raise RuntimeValidationError(
                    "Runtime archive contains a path that escapes the extraction directory.",
                    code="runtime.install_path_traversal",
                    details={"offending_path": str(path)},
                )

    def _locate_payload_root(self, extract_dir: Path) -> Path:
        candidates = [
            extract_dir / "runtime-payload",
            extract_dir,
        ]
        for candidate in candidates:
            if (candidate / "runtime-manifest.json").is_file():
                return candidate
        for child in extract_dir.iterdir():
            if child.is_dir() and (child / "runtime-manifest.json").is_file():
                return child
        raise RuntimeValidationError(
            "Extracted runtime archive does not contain runtime-manifest.json.",
            code="runtime.install_manifest_missing",
            details={"extract_dir": str(extract_dir)},
        )

    def _require_install_disk_space(self, asset_meta: dict[str, Any] | None) -> None:
        """下载前先看磁盘够不够——不够就当场说清还差多少，而不是下完 700MB 再在解压时炸。

        峰值占用 ≈ 归档 + 解压后的树 + 保留的 previous，故按归档大小的 4 倍估（未知大小按 700MB 估）。
        失败只在「确知不足」时抛；取不到用量（异常文件系统）一律放行，不因体检本身挡住安装。
        """
        try:
            probe = self.runtime_root if self.runtime_root.exists() else self.runtime_root.parent
            while not probe.exists() and probe != probe.parent:
                probe = probe.parent
            free_bytes = shutil.disk_usage(probe).free
        except OSError:
            return
        archive_bytes = 0
        try:
            archive_bytes = int((asset_meta or {}).get("size") or 0)
        except (TypeError, ValueError):
            archive_bytes = 0
        needed = (archive_bytes * 4) if archive_bytes else 3_000_000_000
        if free_bytes >= needed:
            return
        gib = 1024 ** 3
        raise RuntimeInstallError(
            f"磁盘空间不足：安装离线 runtime 约需 {needed / gib:.1f} GiB（下载 + 解压 + 保留上一版），"
            f"当前可用 {free_bytes / gib:.1f} GiB。请清理后重试，或用 HOROSA_RUNTIME_ROOT 指向空间更充裕的卷。",
            code="runtime.install_insufficient_disk",
            details={
                "required_bytes": needed,
                "free_bytes": free_bytes,
                "runtime_root": str(self.runtime_root),
                "next_action": "腾出空间后重跑 install（已下载的分片会断点续传）。",
            },
        )
