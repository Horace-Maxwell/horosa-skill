from __future__ import annotations

import json
import logging
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from horosa_skill import fsretry
from horosa_skill.config import Settings
from horosa_skill.errors import HorosaSkillError, RuntimeInstallError, RuntimeValidationError, bilingual
from horosa_skill.runtime import engine_asset, hostinfo, payload_files, registry as runtime_registry
from horosa_skill.runtime.engine_asset import EngineAssetMixin
from horosa_skill.runtime.mac_launcher_patch import MacLauncherPatchMixin
from horosa_skill.runtime.payload_files import PayloadFilesMixin
from horosa_skill.runtime.pidlock import (
    INSTALL_OWNER,
    LockDirNotWritableError,
    describe_lock,
    release as release_lock,
    try_pid_lock,
)
from horosa_skill.runtime.ports import port_holders
from horosa_skill.runtime.procs import pid_alive
from horosa_skill.runtime.service_control import ServiceControlMixin
from horosa_skill.runtime.windows_jar_patch import WindowsBootJarPatchMixin
from horosa_skill.tracing import TraceRecorder
from horosa_skill.winproc import NO_WINDOW

logger = logging.getLogger(__name__)


# doctor 能报出的 issue 码（`missing:*` 是前缀族）；cli._DOCTOR_ADVICE 必须逐个给出人话（锁步测试）。
DOCTOR_ISSUE_CODES = (
    "runtime.manifest_invalid",
    "runtime.state_invalid",
    "runtime:not_installed",
    "runtime:root_not_writable",
    "external:unreachable",
    "missing:*",
    "services:java_backend_not_running",
    "services:chart_not_running",
    "services:not_running",
    "quarantine:runtime_binaries",
    "windows:runtime_root_not_ascii",
)


# 每次成功抓到发布清单（install / upgrade / setup 探针 / doctor --probe-network）都把版本号顺手记在
# runtime 根下；默认 doctor **只读这份缓存**（保住「零外网请求」不变量），没有缓存就老实报 latest_version: null。
LATEST_MANIFEST_CACHE_NAME = ".latest-manifest-cache.json"


class HorosaRuntimeManager(PayloadFilesMixin, ServiceControlMixin, EngineAssetMixin, MacLauncherPatchMixin, WindowsBootJarPatchMixin):
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.runtime_root = settings.runtime_root
        self.current_dir = settings.runtime_current_dir
        self.tracer = TraceRecorder(settings)
        self._service_lock = threading.Lock()
        # 上一次「Java 起不来、只剩 chart」的启动时刻（monotonic）；冷却期内 start_local_services 不重启。
        self._last_degraded_start_at: float | None = None

    def load_installed_manifest(self, *, strict: bool = False) -> dict[str, Any] | None:
        manifest_path = self.current_dir / "runtime-manifest.json"
        if not manifest_path.is_file():
            return None
        try:
            manifest = self._normalize_manifest_data(
                json.loads(manifest_path.read_text(encoding="utf-8")),
                manifest_path=manifest_path,
            )
        except (OSError, json.JSONDecodeError, RuntimeValidationError) as exc:
            if strict:
                if isinstance(exc, RuntimeValidationError):
                    raise
                raise RuntimeValidationError(
                    "Installed runtime manifest is invalid.",
                    code="runtime.manifest_invalid",
                    details={"manifest_path": str(manifest_path), "error": str(exc)},
                ) from exc
            return None
        return manifest

    def load_runtime_state(self, *, strict: bool = False) -> dict[str, Any] | None:
        path = self.settings.runtime_state_path
        if not path.is_file():
            return None
        payload = runtime_registry.read_state(path)
        if payload is None and strict:
            raise RuntimeValidationError(
                "Runtime state file is invalid.",
                code="runtime.state_invalid",
                details={"path": str(path)},
            )
        return payload

    def install(
        self,
        *,
        archive: str | None = None,
        manifest_url: str | None = None,
        platform_key: str | None = None,
        force: bool = False,
        progress: Any | None = None,
        sha256: str | None = None,
        engine_only: bool = False,
        allow_downgrade: bool = False,
        allow_unpinned: bool = False,
    ) -> dict[str, Any]:
        with self.tracer.span(
            workflow_name="runtime.install",
            metadata={"entrypoint": "runtime.install", "archive": archive, "manifest_url": manifest_url, "force": force,
                      "engine_only": engine_only},
        ) as trace:
            platform_name = platform_key or self.settings.runtime_platform or hostinfo._platform_key()
            self._allow_unpinned = allow_unpinned   # 引擎资产路径（install_engine_only）也读它
            self._runtime_pinned = False
            self._last_download = None
            if engine_only:
                # v0.50.0-dev E-02：只装平台无关的 JS 引擎资产（任何平台；`current/` 不动）。
                result = self.install_engine_only(archive=archive, manifest_url=manifest_url, force=force, progress=progress,
                                                  sha256=sha256, reason="requested", platform_name=platform_name)
                return {**result, "trace_id": trace["trace_id"], "group_id": trace["group_id"]}
            # 下载 730 MB 之前就拒：装进去 Java 也起不来（只剩 chart），而修法只是换个路径。
            self._require_ascii_runtime_root()
            self._require_writable_runtime_root()
            pinned_sha256 = self._normalize_sha256_pin(sha256)
            self._sweep_install_temps()
            source = archive
            # `--sha256` 给的摘要：手工下载的归档（`--archive`）没有清单可对，这是唯一的核对手段。
            expected_sha256: str | None = pinned_sha256 if source is not None else None
            asset_meta: dict[str, Any] | None = None
            manifest_data: dict[str, Any] | None = None
            fallback_note: dict[str, Any] | None = None
            install_warnings: list[dict[str, Any]] = []

            if source is None:
                manifest_location = manifest_url or self.settings.runtime_manifest_url
                pinned_default = not manifest_location
                if not manifest_location:
                    manifest_location = self.settings.default_runtime_manifest_url
                try:
                    manifest_data = self._read_json_location(manifest_location)
                except RuntimeInstallError:
                    if not pinned_default:
                        raise
                    # 本包版本的清单不存在（未发布的开发版 / 发布不完整）：退到 latest，说清楚。
                    manifest_location = self.settings.latest_runtime_manifest_url
                    manifest_data = self._read_json_location(manifest_location)
                    install_warnings.append({"code": "runtime.manifest_pin_missing", "message": bilingual(
                        "本包版本的 runtime 清单取不到，改用 latest 清单（runtime 版本可能与包不一致）。",
                        "This package version's runtime manifest is unavailable; using the latest manifest (the runtime may not match the package).")})
                self._remember_latest_manifest(manifest_data, manifest_location)
                install_warnings.extend(self._mirror_trust_warnings())
                platforms = manifest_data.get("platforms", {})
                asset_meta = platforms.get(platform_name)
                if not isinstance(asset_meta, dict):
                    # Windows on ARM installs the x64 payload under emulation — announced, never silent.
                    fallback = hostinfo.PLATFORM_FALLBACKS.get(platform_name)
                    if fallback and isinstance(platforms.get(fallback[0]), dict):
                        fallback_note = {"requested": platform_name, "installed": fallback[0], "mode": fallback[1]}
                        install_warnings.append(
                            {
                                "code": "runtime.platform_emulated",
                                "message": (
                                    f"本机是 {platform_name}，没有原生载荷；改装 {fallback[0]} 载荷走 {fallback[1]}"
                                    "（Java / Python / Node 在 Windows 11 x64 仿真下可用，冷启动更慢）。"
                                ),
                                "requested": platform_name,
                                "installed": fallback[0],
                                "mode": fallback[1],
                            }
                        )
                        # the caller sees this in the result's `warnings[]`; the log line is for launcher.log readers
                        logger.log(logging.WARNING, "no %s payload; installing %s under %s", platform_name, fallback[0], fallback[1])
                        platform_name = fallback[0]
                        asset_meta = platforms[platform_name]
                if not isinstance(asset_meta, dict) and engine_asset.manifest_has_engine_asset(manifest_data):
                    # v0.50.0-dev E-02：本平台没有 runtime 归档（Linux / Intel Mac / 发布缺这一半），但清单带着平台无关的 JS 引擎资产：
                    # 装它，而不是报「不支持」——此前这里一失败，这些机器上所有本地 JS 技法都是 js_engine.cli_missing。
                    result = self.install_engine_only(
                        manifest_url=manifest_location, force=force, progress=progress, sha256=pinned_sha256,
                        manifest_data=manifest_data, manifest_location=manifest_location,
                        # 支持的平台却不在清单里 = 这次发布不完整（不是「本平台没有载荷」），告警要说对原因。
                        reason="manifest_lacks_platform" if hostinfo.platform_has_payload(platform_name) else "no_payload_for_platform",
                        platform_name=platform_name, warnings=install_warnings,
                    )
                    advice = hostinfo._platform_dead_end_advice(platform_name)
                    return {**result, "platform_fallback": fallback_note, "supported_platforms": sorted(k for k in platforms if isinstance(k, str)),
                            "gateway_advice": advice.get("next_action"),
                            "trace_id": trace["trace_id"], "group_id": trace["group_id"]}
                if not isinstance(asset_meta, dict):
                    raise RuntimeInstallError(
                        f"Runtime manifest does not include platform `{platform_name}`.",
                        code="runtime.install_missing_platform",
                        details={
                            "platform": platform_name,
                            "manifest_url": manifest_location,
                            "supported_platforms": sorted(k for k in platforms if isinstance(k, str)),
                            **hostinfo._platform_dead_end_advice(platform_name),
                        },
                    )
                hostinfo._assert_min_os(asset_meta.get("min_os"), platform_name)
                source = str(asset_meta.get("url") or "").strip()
                expected_sha256 = str(asset_meta.get("sha256") or "").strip() or None
                # 审计 PF-01 第 3 层：发布页 wheel 带钉值——清单里的摘要必须与包内钉值一致（清单来自镜像也一样）
                self._runtime_pinned = self.check_runtime_pin(
                    manifest_data, meta=asset_meta, platform=platform_name, core_js=False,
                    sha256_given=bool(pinned_sha256), allow_unpinned=allow_unpinned, location=manifest_location)
                if pinned_sha256 and expected_sha256 and expected_sha256.lower() != pinned_sha256:
                    # 下载 730 MB 之前就拒：用户钉的摘要与清单说的不是同一个文件。
                    raise RuntimeValidationError(
                        bilingual(
                            "`--sha256` 给的摘要与发布清单里本平台归档的 sha256 不一致。",
                            "The `--sha256` digest differs from the one the release manifest lists for this platform.",
                        ),
                        code="runtime.install_sha256_mismatch",
                        details={"expected_sha256": pinned_sha256, "manifest_sha256": expected_sha256.lower(),
                                 "manifest_url": manifest_location, "platform": platform_name},
                    )
                expected_sha256 = expected_sha256 or pinned_sha256
                if not source:
                    raise RuntimeInstallError(
                        f"Runtime asset URL missing for platform `{platform_name}`.",
                        code="runtime.install_missing_url",
                        details={"platform": platform_name, "manifest_url": manifest_location},
                    )
                # 版本短路：manifest 版本与已装 current 版本一致且非 --force → 直接跳过大包下载。
                # （损坏 manifest 读为 None 不短路 → 自然走重装；--archive 路径仍由解包后深比较兜底。）
                if self.current_dir.exists():
                    previous_version = str((self.load_installed_manifest() or {}).get("version") or "").strip() or None
                    target = str(manifest_data.get("version") or "").strip()
                    # 清单比已装的旧 → 拒（apt 降级要 --allow-downgrades）；以前不分升降、当场删旧副本。
                    if previous_version and target and hostinfo._version_key(target) < hostinfo._version_key(previous_version) and not allow_downgrade:
                        raise RuntimeInstallError(
                            bilingual(f"清单里的 runtime {target} 比已装的 {previous_version} 旧：不降级。确要降级请加 --allow-downgrade。",
                                      f"The manifest's runtime {target} is older than the installed {previous_version}: not downgrading. Pass --allow-downgrade to do it."),
                            code="runtime.install_downgrade_refused",
                            details={"previous_version": previous_version, "version": target, "manifest_url": manifest_location},
                        )
                    self._previous_version = previous_version
                if not force and self.current_dir.exists():
                    installed_manifest = self.load_installed_manifest()
                    installed_version = str((installed_manifest or {}).get("version") or "").strip()
                    target_version = str(manifest_data.get("version") or "").strip()
                    if installed_version and target_version and installed_version == target_version:
                        return {
                            "ok": True,
                            "installed": True,
                            "changed": False,
                            "skipped_download": True,
                            "version": installed_version,
                            "platform": platform_name,
                            "platform_fallback": fallback_note,
                            "warnings": install_warnings,
                            "runtime_root": str(self.runtime_root),
                            "current_dir": str(self.current_dir),
                            "manifest": installed_manifest,
                            "next_action": "已是最新版本，无需重新下载；如需强制重装请加 --force。",
                            "trace_id": trace["trace_id"],
                            "group_id": trace["group_id"],
                        }
                # 版本短路之后才判摘要：什么都不下载时没有东西要校验（重跑 setup 不该因此被拒）。
                if not expected_sha256:
                    self._refuse_or_note_unverified(manifest_location, source, platform_name, install_warnings)

            self._require_install_disk_space(asset_meta)
            self.runtime_root.mkdir(parents=True, exist_ok=True)
            # 临时目录置于 runtime_root 同卷（非系统 /tmp）：最终 shutil.move(payload_root→current)
            # 落到同一文件系统即为原子 rename，避免跨卷退化成「复制+删除」（慢，且中途失败留半装）。
            # 短前缀：`.horosa-install-XXXXXXXX/extract/` 白吃 20 个字符——Windows 260 上限下这 20 个
            # 字符就是「装得上 / 装不上」的差别（最深载荷条目本身已近 200）。doctor.windows.headroom_chars 按同一常量估。
            with tempfile.TemporaryDirectory(prefix=hostinfo._INSTALL_TEMP_PREFIX, dir=self.runtime_root) as temp_dir_raw:
                temp_dir = Path(temp_dir_raw)
                (temp_dir / hostinfo.INSTALL_TEMP_OWNER).write_text(str(os.getpid()), encoding="utf-8")
                archive_path = self._materialize_archive(source, temp_dir, progress=progress, expected_sha256=expected_sha256)
                already_verified = bool((self._last_download or {}).get("sha256_verified"))
                actual_sha256: str | None = expected_sha256.lower() if expected_sha256 and already_verified else None
                if actual_sha256 is None and (expected_sha256 or archive is not None):
                    # 手工给的归档即使没钉摘要也算一遍放进结果：用户可以拿它和发布页对。
                    actual_sha256 = payload_files._sha256_file(archive_path).lower()
                if expected_sha256 and actual_sha256 != expected_sha256.lower():
                    raise RuntimeValidationError(
                        "Runtime archive checksum mismatch.",
                        code="runtime.install_sha256_mismatch",
                        details={"archive": str(archive_path), "expected_sha256": expected_sha256.lower(), "actual_sha256": actual_sha256},
                    )
                via_mirror = getattr(self, "_manifest_via_mirror", None)
                pinned_ok = bool(getattr(self, "_runtime_pinned", False)) and source is not None and archive is None
                # 钉值核过的摘要不依赖清单来源：镜像的清单也算 verified（字节与包内钉值一致）
                integrity = {"archive_sha256": actual_sha256, "sha256_verified": bool(expected_sha256) and (not via_mirror or pinned_ok),
                             "pinned": pinned_ok,
                             **({"integrity": "mirror_asserted", "manifest_mirror": via_mirror} if via_mirror and expected_sha256 and not pinned_ok else {})}
                # manifest 声明的归档类型必须与资产扩展名一致（防声明 zip 实传 tar.gz 之类的静默错配）。
                declared_type = str((asset_meta or {}).get("archive_type") or "").strip().lower()
                if declared_type:
                    lower_name = archive_path.name.lower()
                    is_tar = lower_name.endswith(".tar.gz") or lower_name.endswith(".tgz")
                    is_zip = lower_name.endswith(".zip")
                    # 仅当文件名带可识别扩展名却与声明相矛盾时才拒装（真错配）；无扩展名的
                    # 下载 URL（预签名/?asset= 式）无从判断 → 放行，交由后续解压按魔数处理，
                    # 避免把合法资产误判为类型不符。
                    contradicts = (
                        (declared_type in {"tar.gz", "tgz"} and is_zip)
                        or (declared_type == "zip" and is_tar)
                    )
                    if contradicts:
                        raise RuntimeValidationError(
                            "Runtime archive type mismatch between manifest and asset.",
                            code="runtime.install_archive_type_mismatch",
                            details={"archive": str(archive_path), "declared_archive_type": declared_type},
                        )

                extract_dir = temp_dir / hostinfo._INSTALL_EXTRACT_DIRNAME
                extract_dir.mkdir(parents=True, exist_ok=True)
                self._extract_archive(archive_path, extract_dir)
                payload_root = self._locate_payload_root(extract_dir)
                manifest = self._validate_payload_root(payload_root)
                # a derived payload states its own floor (platform_requirements.min_os); re-check after extraction
                hostinfo._assert_min_os((manifest.get("platform_requirements") or {}).get("min_os"), platform_name)
                manifest = self._bind_service_urls(manifest)
                (payload_root / "runtime-manifest.json").write_text(
                    json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )

                previous_dir = self.runtime_root / "previous"
                if self.current_dir.exists() and not force:
                    current_manifest = self.load_installed_manifest()
                    if current_manifest == manifest:
                        return {
                            "ok": True,
                            "installed": True,
                            "changed": False,
                            "platform": platform_name,
                            "platform_fallback": fallback_note,
                            "warnings": install_warnings,
                            "runtime_root": str(self.runtime_root),
                            "current_dir": str(self.current_dir),
                            "manifest": manifest,
                            **integrity,
                            "trace_id": trace["trace_id"],
                            "group_id": trace["group_id"],
                        }
                was_running = self._swap_in_payload(payload_root, manifest, previous_dir, warnings=install_warnings)
                # 旧副本留到新 runtime 第一次起成功（start_local_services 确认后才删）；起不来就自动换回。
                # 磁盘峰值不变：安装途中本来就是「旧 current + 解包中的新载荷」两份并存。
                self._mark_upgrade_pending(previous_dir, previous_version=getattr(self, "_previous_version", None),
                                           version=manifest.get("version"))

            # 安装成功后清理断点续传缓存（失败路径保留 .part 供下次续传）。
            downloads_dir = self.runtime_root / "downloads"
            if downloads_dir.exists():
                shutil.rmtree(downloads_dir, ignore_errors=True)

            # 升级前在跑 → 换完目录用全预算重新拉起；拉不起来不算安装失败（载荷已就位），记 warning 让人看得见。
            restarted: dict[str, Any] | None = None
            if was_running:
                try:
                    started = self.start_local_services()
                    restarted = {
                        "ok": bool(started.get("ok")),
                        "starting": bool(started.get("starting")),
                        "already_running": bool(started.get("already_running")),
                    }
                except (HorosaSkillError, RuntimeError) as exc:
                    restarted = {"ok": False, "code": getattr(exc, "code", None), "message": str(exc)}
                    if getattr(exc, "code", None) == "runtime.install_rolled_back":
                        install_warnings.append({"code": "runtime.install_rolled_back", "message": str(exc),
                                                 "details": getattr(exc, "details", None)})
                    else:
                        install_warnings.append({
                            "code": "runtime.restart_after_upgrade_failed",
                            "message": f"新 runtime 已装好，但重新启动失败：{getattr(exc, 'code', '')} {exc}",
                            "next_action": "跑 `horosa-skill runtime start`；仍失败看 `horosa-skill doctor`。",
                        })

            trace["platform"] = platform_name
            trace["manifest_version"] = manifest.get("version")
            return {
                "ok": True,
                "installed": True,
                "changed": True,
                "platform": platform_name,
                "platform_fallback": fallback_note,
                "warnings": install_warnings,
                "runtime_root": str(self.runtime_root),
                "current_dir": str(self.current_dir),
                "manifest": manifest,
                "stopped_before_swap": was_running,
                "restarted": restarted,
                "previous_version": getattr(self, "_previous_version", None),
                "version": manifest.get("version"),
                # 旧副本留到新版第一次起成功；起不来自动换回（runtime.install_rolled_back）
                "previous_kept_until_first_start": self.upgrade_pending() is not None,
                "download": getattr(self, "_last_download", None),
                **integrity,
                "asset": asset_meta or {},
                "release_manifest": manifest_data or {},
                "next_action": payload_files._contextualize(bilingual(
                    "接下来：`horosa-skill doctor` 确认体检，`horosa-skill setup --client <你的客户端>` 把本服务接进 AI 客户端。",
                    "Next: `horosa-skill doctor` to check, then `horosa-skill setup --client <your-client>` to connect your AI client.",
                )),
                "trace_id": trace["trace_id"],
                "group_id": trace["group_id"],
            }

    # ---- 升级就地（先停自己的服务，再换目录，再拉起） --------------------------------

    def _swap_in_payload(
        self, payload_root: Path, manifest: dict[str, Any], previous_dir: Path, *, warnings: list[dict[str, Any]]
    ) -> bool:
        """停自己的服务 → 换目录，全程持启动锁。返回换之前服务是否在跑（换完要重新拉起，所以这里放锁）。

        没有这把锁时，别的会话的调用在 stop 之后发现连不上，会从旧树起启动器；旧树随后被删，新载荷永远不启动，
        install 还报成功。持锁期间它们只看到一次 `runtime.starting`。
        """
        lock_path = self.runtime_root / ".runtime-start.lock"
        self._acquire_swap_lock(lock_path)
        try:
            # 上次崩在两次改名之间：先把好副本挪回来，下面的回滚才有东西可回滚（否则 _remove_previous_dir 会先删掉它）。
            self._restore_previous_locked()
            was_running = False
            if self.current_dir.exists():
                # 🔴 换目录之前先停**自己起的**服务。此前直接 replace + rmtree：Windows 上正在跑的
                # java.exe / python.exe 锁着文件 → WinError 32/5；macOS 上旧进程继续从已删路径服务、新载荷永远
                # 不启动（本机就是活例：已装 0.3.0、doctor 说 ready、从不提示过期）。不是我们起的服务一律拒绝，
                # `--force` 也不例外 ——「不杀陌生人」是不变量。
                was_running = self._stop_own_services_before_swap(warnings=warnings)
            self._remove_previous_dir(previous_dir)
            if self.current_dir.exists():
                self.current_dir.replace(previous_dir)

            target_parent = self.current_dir.parent
            target_parent.mkdir(parents=True, exist_ok=True)
            # 原子换入 + 失败回滚：move/overrides 任一失败即把旧运行时从 previous 还原回 current，
            # 绝不留下缺失/半装的 current（否则下次 install 会先 rmtree previous 毁掉唯一好副本）。
            # 注意 overrides 失败时 move 已成功 → current 存在但半装，必须先清掉再从 previous 还原
            # （不能只在 current 缺失时才回滚）。
            try:
                shutil.move(str(payload_root), str(self.current_dir))
                self._apply_runtime_overrides(manifest)
            except Exception:
                if previous_dir.exists():
                    try:
                        if self.current_dir.exists():
                            shutil.rmtree(self.current_dir, ignore_errors=True)
                        previous_dir.replace(self.current_dir)
                    except Exception:  # noqa: BLE001 - best-effort restore; surface original error
                        logger.exception("runtime install rollback failed")
                raise
            return was_running
        finally:
            release_lock(lock_path)

    def _acquire_swap_lock(self, lock_path: Path) -> None:
        """等正在进行的启动结束，等不到就拒绝：启动器正从 current/ 起服务时换目录，等于把文件从它脚下搬走。"""
        deadline = time.monotonic() + float(self.settings.runtime_start_timeout_seconds)
        while not self._try_start_lock(lock_path, owner=INSTALL_OWNER):
            if time.monotonic() >= deadline:
                raise RuntimeInstallError(
                    bilingual("runtime 正在启动，安装未动 current/。", "The runtime is starting; current/ was left untouched."),
                    code="runtime.install_start_in_progress",
                    details={
                        "holder": describe_lock(lock_path),
                        "next_action": "等启动结束（`horosa-skill runtime status` 看进度）后重试 install / upgrade。",
                    },
                )
            time.sleep(0.25)

    def _payload_is_complete(self, root: Path) -> bool:
        try:
            manifest = self._validate_payload_root(root)
        except (OSError, ValueError, RuntimeValidationError):
            return False
        return all(
            (root / relative).is_dir() if kind == "dir" else (root / relative).is_file()
            for _, relative, kind in self._required_paths(manifest)
        )

    def _restore_previous_locked(self) -> bool:
        """调用方须持启动锁。current/ 缺失且 previous/ 完整时把它挪回去（崩在两次改名之间的现场）。"""
        previous_dir = self.runtime_root / "previous"
        if self.current_dir.exists() or not self._payload_is_complete(previous_dir):
            return False
        previous_dir.replace(self.current_dir)
        # 启动 / 安装路径上的恢复通知：结果照常，不是降级点（verify_silent_degrades 只盯 logger.warning）。
        logger.log(logging.WARNING, "current/ was missing; restored the complete previous/ runtime left by an interrupted install")
        return True

    def _restore_previous_after_crash(self) -> None:
        """启动路径的自愈。只在这里做，不放进 `_require_runtime`：卸载的停服务路径也调它，会把要删的东西挪回 current/。

        要拿启动锁：install 两次改名之间同样只有 previous/，这时挪回去，新载荷会被 `shutil.move` 搬进 current/ 里面。"""
        if self.current_dir.exists() or not (self.runtime_root / "previous").is_dir():
            return
        lock_path = self.runtime_root / ".runtime-start.lock"
        if not self._try_start_lock(lock_path, owner=INSTALL_OWNER):
            return
        try:
            self._restore_previous_locked()
        finally:
            release_lock(lock_path)

    def _install_temp_in_use(self, path: Path) -> bool:
        marker = path / hostinfo.INSTALL_TEMP_OWNER
        now = time.time()
        try:
            pid = int(marker.read_text(encoding="utf-8").strip())
            age = now - marker.stat().st_mtime
        except (OSError, ValueError):
            try:
                return now - path.stat().st_mtime < hostinfo._INSTALL_TEMP_UNMARKED_AGE_SECONDS
            except OSError:
                return False
        return pid_alive(pid) != "dead" and age < hostinfo._INSTALL_TEMP_MAX_AGE_SECONDS

    def _sweep_install_temps(self) -> None:
        """清掉被杀的 install 留下的 `.hi-*`（归档 + 解开的树，真载荷约 2 GB）。SIGTERM / 断电时 TemporaryDirectory 来不及清。

        在 install 一进来就做：磁盘预检要 4 倍归档大小，留着它重试可能直接被拦。清不掉（Windows 文件占用）留给下一次。"""
        for path in self.runtime_root.glob(f"{hostinfo._INSTALL_TEMP_PREFIX}*"):
            if path.is_dir() and not self._install_temp_in_use(path):
                try:
                    payload_files._rmtree_force(path)
                except OSError as exc:
                    logger.debug("could not sweep %s: %s", path, exc)

    def _remove_previous_dir(self, previous_dir: Path) -> None:
        if not previous_dir.exists():
            return
        try:
            payload_files._rmtree_force(previous_dir)
        except OSError as exc:
            raise RuntimeInstallError(
                bilingual(
                    "上一版 runtime 目录（previous/）里还有文件被进程占用，无法清理，安装中止（current/ 未动）。",
                    "The previous runtime directory (previous/) is still held by a process and cannot be removed; "
                    "install aborted (current/ untouched).",
                ),
                code="runtime.install_previous_locked",
                details={
                    "path": str(previous_dir), "error": f"{type(exc).__name__}: {exc}",
                    "holders": [
                        {"port": port, "holders": port_holders(port)}
                        for port in (self.settings.local_backend_port, self.settings.local_chart_port)
                    ],
                    "next_action": "关掉 details.holders 里的进程（或重启后）再试；也可手动删除 previous/。",
                },
            ) from exc

    def _remove_previous_dir_best_effort(self, previous_dir: Path) -> dict[str, Any] | None:
        if not previous_dir.exists():
            return None
        try:
            payload_files._rmtree_force(previous_dir)
        except OSError as exc:
            return {
                "code": "runtime.previous_cleanup_deferred",
                "message": f"新 runtime 已就位；旧目录 {previous_dir} 暂时删不掉（{type(exc).__name__}: {exc}）。",
                "path": str(previous_dir),
                "next_action": "文件句柄释放后（通常重启后）手动删除 previous/，或下次 install 时自动清理。",
            }
        return None

    # ---- 最新清单缓存 + 载荷新鲜度 --------------------------------------------------------

    @property
    def latest_manifest_cache_path(self) -> Path:
        return self.runtime_root / LATEST_MANIFEST_CACHE_NAME

    def _remember_latest_manifest(self, manifest_data: dict[str, Any] | None, location: str) -> None:
        """把刚抓到的发布清单版本记下来（尽力而为，绝不让写缓存失败影响安装）。"""
        if not isinstance(manifest_data, dict) or not manifest_data.get("version"):
            return
        platforms = manifest_data.get("platforms") or {}
        payload = {
            "schema": 1,
            "fetched_at": self._utc_now(),
            "location": str(location),
            "version": str(manifest_data.get("version")),
            "platforms": sorted(k for k in platforms if isinstance(k, str)),
        }
        try:
            self.runtime_root.mkdir(parents=True, exist_ok=True)
            tmp = self.latest_manifest_cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            tmp.replace(self.latest_manifest_cache_path)
        except OSError:
            logger.debug("could not write %s", self.latest_manifest_cache_path, exc_info=True)

    def latest_manifest_cache(self) -> dict[str, Any] | None:
        path = self.latest_manifest_cache_path
        if not path.is_file():
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return data if isinstance(data, dict) and data.get("version") else None

    def payload_freshness(self, manifest: dict[str, Any] | None) -> dict[str, Any]:
        """已装载荷相对「最后一次看到的发布清单」与「本包期望的导出契约」新不新。

        `outdated` 三态：True / False / None（没有缓存 = 不知道，doctor 提示 `--probe-network`）。
        导出契约（export_registry_version）低于本包 exports.registry 的常量时无论版本号都算过期 ——
        本机就是这样：已装 0.3.0 / 契约 6，而包期望 14，此前 doctor 一直说 ready。
        """
        from horosa_skill.exports.registry import AI_EXPORT_SETTINGS_VERSION

        cache = self.latest_manifest_cache()
        installed_version = str(manifest.get("version")) if manifest and manifest.get("version") else None
        latest_version = str(cache.get("version")) if cache else None
        outdated = hostinfo.version_is_newer(latest_version, installed_version) if (installed_version and latest_version) else None
        erv_installed = manifest.get("export_registry_version") if manifest else None
        try:
            erv_installed_int = int(erv_installed) if erv_installed is not None else None
        except (TypeError, ValueError):
            erv_installed_int = None
        erv_outdated = erv_installed_int is not None and erv_installed_int < int(AI_EXPORT_SETTINGS_VERSION)
        return {
            "installed_version": installed_version,
            "latest_version": latest_version,
            "latest_checked_at": cache.get("fetched_at") if cache else None,
            "latest_source": cache.get("location") if cache else None,
            "outdated": outdated,
            "export_registry_version": {
                "installed": erv_installed_int,
                "expected": int(AI_EXPORT_SETTINGS_VERSION),
                "outdated": erv_outdated,
            },
            "payload_outdated": bool(outdated) or erv_outdated,
        }

    def uninstall(
        self, *, purge_data: bool = False, purge_knowledge: bool = False, purge_profiles: bool = False, yes: bool = False,
        engine_only: bool = False,
    ) -> dict[str, Any]:
        """卸载离线 runtime：默认 dry-run 返回将删清单；yes=True 才执行（先停服务再删）。

        purge_data=True 时额外删除用户数据目录里的 memory.db / runs / traces / reports 等——不可恢复，需显式选择。
        **自备知识库（用户亲手写的笔记）与其回收站默认保留**：此前 --purge-data 整个删掉数据目录，连同
        `<data_dir>/knowledge/`，而提示语只说删 memory/runs/traces（v0.43 知识库审查 H1）。要连它一起删须再给
        purge_knowledge=True。**命主档案（`<data_dir>/profiles/`，用户给的出生信息）同一口径**：缺省保留，purge_profiles=True 才删。
        """
        from horosa_skill.runtime import purge

        if engine_only:
            if purge_data or purge_knowledge or purge_profiles:
                raise RuntimeInstallError(
                    bilingual("--engine-only 只删 JS 引擎资产，不能和 --purge-* 一起用。",
                              "--engine-only removes the JS engine asset only and cannot be combined with --purge-*."),
                    code="runtime.uninstall_engine_only_conflict",
                    details={"purge_data": purge_data, "purge_knowledge": purge_knowledge, "purge_profiles": purge_profiles},
                )
            return self.uninstall_engine_only(yes=yes)
        runtime_paths: list[Path] = []
        # v0.50.0-dev E-02：engine-only 的 JS 引擎资产（core-js/、core-js.previous/）也是 runtime 根下本工具装的东西。
        for path in (self.current_dir, self.runtime_root / "previous", self.runtime_root / "downloads",
                     *engine_asset.engine_paths(self.runtime_root)):
            if path.exists():
                runtime_paths.append(path)
        runtime_paths.extend(path for path in sorted(self.runtime_root.glob(f"{hostinfo._INSTALL_TEMP_PREFIX}*")) if path.is_dir())
        state_path = self.settings.runtime_state_path
        if state_path.exists():
            runtime_paths.append(state_path)
        data_dir = self.settings.data_dir
        data_plan = purge.DataPurgePlan()
        if purge_data:
            # 🔴 先判「这个目录可能整个不是我们的」，再谈删什么：拒绝发生在任何删除之前，dry-run 与真删同一口径。
            self._refuse_purge_if_not_ours(data_dir, what="data_dir")
            data_plan = purge.plan_data_purge(self.settings, purge_knowledge=purge_knowledge, purge_profiles=purge_profiles)
            for path in data_plan.remove:
                if not path.resolve().is_relative_to(data_dir.resolve()):
                    self._refuse_purge_if_not_ours(path, what="knowledge_dir")  # 配在数据目录外的知识库同一把尺
        removal_plan = [str(path) for path in (*runtime_paths, *data_plan.remove)]
        if data_plan.rmdir_data_dir and data_dir.exists():
            removal_plan.append(str(data_dir))
        kept = [str(path) for path in data_plan.kept]
        left_in_place = [str(path) for path in data_plan.left_in_place]
        report: dict[str, Any] = {
            "kept": kept,
            "left_in_place": left_in_place,
            "purge_data": purge_data,
            "purge_knowledge": purge_knowledge,
            "purge_profiles": purge_profiles,
        }
        if data_plan.outside_data_dir:
            report["outside_data_dir"] = [str(path) for path in data_plan.outside_data_dir]
        if left_in_place:
            report["left_in_place_note"] = bilingual(
                "数据目录里这些不是本工具写的，原地保留；数据目录因此也留着。",
                "These entries in the data directory were not written by this tool and are left in place, so the data directory itself stays.",
            )

        if not yes:
            return {
                "ok": True,
                "dry_run": True,
                "would_remove": removal_plan,
                **report,
                "next_action": (
                    "确认无误后追加 --yes 执行删除；用户数据默认保留（--purge-data 删 memory/runs/traces/reports，"
                    "自备知识库与其回收站、命主档案仍保留，除非再加 --purge-knowledge / --purge-profiles）。"
                ),
            }

        stop_error: str | None = None
        try:
            self.stop_local_services(ignore_clients=True)
        except Exception as exc:  # noqa: BLE001 - 卸载前停服务尽力而为，失败不阻断删除
            # 记下来——随后删除若在 Windows 上撞文件锁，用户要知道是「服务没停掉」。
            # 本来就没装 runtime 时「停不了」不是问题，不报。
            if getattr(exc, "code", None) != "runtime.not_installed":
                stop_error = f"{type(exc).__name__}: {exc}"
        removed: list[str] = []
        for text in removal_plan:
            path = Path(text)
            try:
                if path == data_dir:
                    # 数据目录本身只 rmdir：计划之后才冒出来的文件（别的进程刚写的）不是清单上的东西，留着并如实报。
                    try:
                        path.rmdir()
                    except OSError:
                        left_in_place.extend(str(child) for child in sorted(path.iterdir()) if str(child) not in left_in_place)
                        continue
                else:
                    purge.remove_owned(path)
                removed.append(text)
            except OSError as exc:
                raise RuntimeInstallError(
                    f"Failed to remove {path}: {exc}",
                    code="runtime.uninstall_failed",
                    details={"path": text, "removed_so_far": removed, **({"stop_error": stop_error} if stop_error else {})},
                ) from exc
        return {"ok": True, "dry_run": False, "removed": removed, **report,
                **({"stop_error": stop_error} if stop_error else {})}

    def _refuse_purge_if_not_ours(self, path: Path, *, what: str) -> None:
        from horosa_skill.runtime import purge

        reason = purge.refusal_reason(path, runtime_root=self.runtime_root)
        if reason is None:
            return
        why_zh, why_en = {
            "filesystem_root": ("是文件系统的根", "is a filesystem root"),
            "home": ("就是你的家目录", "is your home directory"),
            "above_home": ("是家目录的上级", "is a parent of your home directory"),
            "contains_runtime_root": ("把 runtime 根包在里面", "contains the runtime root"),
        }[reason]
        label_zh, label_en, env_name = {
            "data_dir": ("数据目录", "The data directory", "HOROSA_SKILL_DATA_DIR"),
            "knowledge_dir": ("自备知识库目录", "The knowledge folder", "HOROSA_USER_KNOWLEDGE_DIR"),
        }[what]
        candidates = [str(child) for child in purge.owned_children_present(path)] if what == "data_dir" else []
        raise RuntimeValidationError(
            bilingual(
                f"{label_zh} {path} {why_zh}：里面的东西不可能都是本工具写的，--purge-data 在这里一样都不删"
                f"（runtime 也没有动）。把 {env_name} 指回一个专用目录，或手工删除 details.skill_named_children 里你确认要删的。",
                f"{label_en} {path} {why_en}: not everything in it can belong to this tool, so --purge-data removes "
                f"nothing here (the runtime was not touched either). Point {env_name} at a dedicated directory, or "
                f"delete by hand the entries in details.skill_named_children that you are sure about.",
            ),
            code="runtime.purge_refused",
            details={
                "reason": reason,
                "data_dir": str(self.settings.data_dir),
                "path": str(path),
                "runtime_root": str(self.runtime_root),
                "skill_named_children": candidates,
                "next_action": bilingual(
                    "不带 --purge-data 的 `uninstall --yes` 照常可用（只删 runtime）。",
                    "`uninstall --yes` without --purge-data still works (it removes the runtime only).",
                ),
            },
        )

    def doctor(self) -> dict[str, Any]:
        with self.tracer.span(workflow_name="runtime.doctor", metadata={"entrypoint": "runtime.doctor"}) as trace:
            manifest_issue: dict[str, Any] | None = None
            runtime_state_issue: dict[str, Any] | None = None
            installed = self.current_dir.exists()
            try:
                manifest = self.load_installed_manifest(strict=True)
            except RuntimeValidationError as exc:
                manifest = None
                manifest_issue = {"code": exc.code, "message": str(exc), "details": exc.details}
            try:
                runtime_state = self.load_runtime_state(strict=True)
            except RuntimeValidationError as exc:
                runtime_state = None
                runtime_state_issue = {"code": exc.code, "message": str(exc), "details": exc.details}
            required = [(label, path, kind, True) for label, path, kind in self._required_paths(manifest)]
            optional = self._optional_paths(manifest)
            files = []
            for label, relative_path, kind, required_flag in [*required, *optional]:
                absolute = self.current_dir / relative_path
                exists = absolute.is_dir() if kind == "dir" else absolute.is_file()
                files.append(
                    {
                        "label": label,
                        "path": str(absolute),
                        "exists": exists,
                        "required": required_flag,
                    }
                )

            python_path = self._relative_manifest_path(manifest, "runtimes", "python")
            java_path = self._relative_manifest_path(manifest, "runtimes", "java")
            start_script = self._relative_manifest_path(manifest, "services", "start_script")
            stop_script = self._relative_manifest_path(manifest, "services", "stop_script")
            endpoints = self._service_status_settled()

            # 🔴 E-05 / E-06：先定模式，再让每条 issue 从模式里推出来。旧实现不分模式地逐个比对 12 个载荷文件：
            # 网关（external）用户永远 12 条 missing:* + 「重新解包」，一台什么都没装的新机器也是 12 条 missing:*。
            mode = self.runtime_mode()
            deployment = "external" if mode == "external" else ("managed" if installed else "not_installed")
            issues = []
            if manifest_issue and deployment == "managed":
                issues.append(manifest_issue["code"])
            if runtime_state_issue:
                issues.append(runtime_state_issue["code"])
            if deployment == "managed":
                for entry in files:
                    if not entry["exists"]:
                        issues.append(f"missing:{entry['label']}")
            elif deployment == "not_installed":
                issues.append("runtime:not_installed")
            elif not self._all_services_reachable(endpoints):
                issues.append("external:unreachable")
            # E-08：runtime 根写不了时 install / start 会被拒（runtime.root_not_writable）。doctor 只读：不建目录、不落文件。
            write_problem = self.runtime_root_write_problem(probe=False) if deployment != "external" else None
            if write_problem:
                issues.append("runtime:root_not_writable")
            # macOS Gatekeeper：浏览器下载的归档解出来的二进制带 com.apple.quarantine，
            # 首次执行被系统拦下时症状是「起不来 + 无日志」。只报不动：修复命令交给用户。
            quarantine = self._quarantine_report(manifest) if installed else {"checked": [], "flagged": [], "fix": None}
            if quarantine["flagged"]:
                issues.append("quarantine:runtime_binaries")
            # Windows 上随包的 java.exe 与 Swiss Ephemeris 都用窄字符 API，runtime 根必须纯 ASCII（见 windows_runtime_path_ok）。
            if hostinfo._host_is_windows() and not hostinfo.windows_runtime_path_ok(self.runtime_root):
                issues.append("windows:runtime_root_not_ascii")
            degraded: str | None = None
            java_diagnostics: dict[str, Any] | None = None
            if deployment == "managed" and not self._all_services_reachable(endpoints):
                if self._chart_only_degraded(endpoints):
                    # Issue #14: name the half that is down and surface WHY — a silently dead
                    # Java backend was previously indistinguishable from "nothing running".
                    issues.append("services:java_backend_not_running")
                    degraded = "chart_only"
                    java_diagnostics = self._java_boot_diagnostics(manifest)
                elif self._any_services_reachable(endpoints):
                    issues.append("services:chart_not_running")
                else:
                    issues.append("services:not_running")

            trace["issues"] = issues
            freshness = self.payload_freshness(manifest)
            previous_dir = self.runtime_root / "previous"
            manifest_version = manifest.get("version") if manifest else None
            runtime_payload_version = manifest.get("runtime_payload_version") if manifest else None
            host_platform = self.settings.runtime_platform or hostinfo._platform_key()
            payload_platform = str(manifest.get("platform") or "") if manifest else None
            return {
                "ok": not issues,
                "installed": installed,
                # managed（本机 runtime 由本工具启停）/ external（网关：HOROSA_SERVER_ROOT 指到别处，只探不起）/ not_installed
                "deployment": deployment,
                "runtime_root_writable": {"ok": write_problem is None, "problem": write_problem},
                "platform": host_platform,
                # host vs payload — Windows on ARM runs the win32-x64 payload under emulation.
                "host_platform": host_platform,
                "payload_platform": payload_platform,
                "emulated": bool(
                    payload_platform
                    and payload_platform != host_platform
                    and hostinfo.PLATFORM_FALLBACKS.get(host_platform, ("",))[0] == payload_platform
                ),
                "platform_requirements": (manifest.get("platform_requirements") if manifest else None),
                "arch": hostinfo.arch_report(),
                "windows": hostinfo.windows_path_report(self.runtime_root),
                "privacy": hostinfo.data_privacy_report(self.settings),
                "quarantine": quarantine,
                "runtime_root": str(self.runtime_root),
                "current_dir": str(self.current_dir),
                "manifest_version": manifest_version,
                "runtime_payload_version": runtime_payload_version,
                # 只读缓存，不碰网络；`doctor --probe-network` 会刷新它。
                "latest_version": freshness["latest_version"],
                "freshness": freshness,
                "previous_dir": str(previous_dir) if previous_dir.exists() else None,
                # 升级后还没起成功过（旧副本留着，起不来会自动换回）
                "upgrade_pending": self.upgrade_pending(),
                "manifest": manifest,
                "manifest_issue": manifest_issue,
                "runtime_state": runtime_state,
                "runtime_state_issue": runtime_state_issue,
                "paths": {
                    "python": str(self.current_dir / python_path),
                    "java": str(self.current_dir / java_path),
                    "node": str(self.current_dir / self._relative_manifest_path(manifest, "runtimes", "node")),
                    "start_script": str(self.current_dir / start_script),
                    "stop_script": str(self.current_dir / stop_script),
                },
                "files": files,
                "endpoints": endpoints,
                "issues": issues,
                "degraded": degraded,
                "java_diagnostics": java_diagnostics,
                "trace_id": trace["trace_id"],
                "group_id": trace["group_id"],
            }

    # ---- 升级后旧副本留到新版第一次起成功，起不来自动换回 ------------------------------------------

    _UPGRADE_PENDING = ".upgrade-pending.json"

    def _mark_upgrade_pending(self, previous_dir: Path, *, previous_version: Any, version: Any) -> None:
        marker = self.runtime_root / self._UPGRADE_PENDING
        if not self._payload_is_complete(previous_dir):
            marker.unlink(missing_ok=True)
            return
        tmp = marker.with_suffix(".tmp")
        tmp.write_text(json.dumps({"previous_version": previous_version, "version": version, "since": self._utc_now()},
                                  ensure_ascii=False), encoding="utf-8", newline="\n")
        fsretry.replace(tmp, marker)

    def upgrade_pending(self) -> dict[str, Any] | None:
        marker = self.runtime_root / self._UPGRADE_PENDING
        try:
            data = json.loads(marker.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return data if isinstance(data, dict) else None

    def _confirm_pending_upgrade(self) -> dict[str, Any] | None:
        """新 runtime 起成功了：旧副本可以删了。删不掉（Windows 文件锁）只留着、回一条 runtime.previous_cleanup_deferred，下次 install 再删。"""
        if self.upgrade_pending() is None:
            return None
        (self.runtime_root / self._UPGRADE_PENDING).unlink(missing_ok=True)
        return self._remove_previous_dir_best_effort(self.runtime_root / "previous")

    def _rollback_pending_upgrade(self) -> dict[str, Any] | None:
        """新 runtime 起不来、旧副本还完整 → 换回旧版。返回 {rolled_back_to, failed_version}；不能回滚 → None。"""
        pending = self.upgrade_pending()
        previous_dir = self.runtime_root / "previous"
        if pending is None or not self._payload_is_complete(previous_dir):
            return None
        try:
            self.stop_local_services(ignore_clients=True)
        except (HorosaSkillError, RuntimeError, OSError) as exc:
            # 起失败的新 runtime 可能一个进程都没有：停不了不拦回滚，记一笔
            logger.log(logging.WARNING, "rollback: stopping the failed runtime: %s", exc)
        lock_path = self.runtime_root / ".runtime-start.lock"
        self._acquire_swap_lock(lock_path)
        failed = self.runtime_root / "failed-upgrade"
        try:
            if failed.exists():
                payload_files._rmtree_force(failed)
            self.current_dir.replace(failed)
            previous_dir.replace(self.current_dir)
        finally:
            release_lock(lock_path)
        (self.runtime_root / self._UPGRADE_PENDING).unlink(missing_ok=True)
        try:
            payload_files._rmtree_force(failed)
        except OSError as exc:
            logger.log(logging.WARNING, "rollback: removing the failed runtime copy %s: %s", failed, exc)
        return {"rolled_back_to": pending.get("previous_version"), "failed_version": pending.get("version")}

    def _require_runtime(self) -> None:
        if self.current_dir.exists():
            return
        # 🔴 Intel Mac / Linux 上此前第一次工具调用报的是 runtime.not_installed，把人打发去
        # `install`，再由 install 报 install_missing_platform —— 两跳才知道「这台机器根本装不了」。
        # 没有载荷的平台在第一跳就给出路（网关模式），且 code 与 RECOVERY_TABLE 的 kind 对得上。
        platform_name = self.settings.runtime_platform or hostinfo._platform_key()
        if not hostinfo.platform_has_payload(platform_name):
            advice = hostinfo._platform_dead_end_advice(platform_name)
            raise RuntimeValidationError(
                bilingual(
                    f"本机平台 {platform_name} 没有离线 runtime 载荷。",
                    f"No offline runtime payload exists for this platform ({platform_name}).",
                ),
                code="runtime.platform_unsupported",
                details={"platform": platform_name, "supported": list(hostinfo.SUPPORTED_PAYLOAD_PLATFORMS),
                         "fallbacks": {k: v[0] for k, v in hostinfo.PLATFORM_FALLBACKS.items()}, **advice},
            )
        from horosa_skill.runtime.hints import install_commands_for_error

        raise RuntimeValidationError(
            "Horosa 离线 runtime 尚未安装（runtime is not installed）。",
            code="runtime.not_installed",
            details={"current_dir": str(self.current_dir), **install_commands_for_error()},
        )

    def _quarantine_report(self, manifest: dict[str, Any] | None) -> dict[str, Any]:
        """python / java / node 三个可执行文件是否带 com.apple.quarantine（仅 macOS；只查不改）。"""
        report: dict[str, Any] = {"checked": [], "flagged": [], "fix": None}
        # 平台判断与调用方的 _host_is_darwin() 看似重复，但 doctor 路径不经那层直接调本函数，所以留在这里。
        if sys.platform != "darwin" or not self.current_dir.exists():
            return report
        for key in ("python", "java", "node"):
            path = self.current_dir / self._relative_manifest_path(manifest, "runtimes", key)
            if not path.is_file():
                continue
            report["checked"].append(str(path))
            try:
                completed = subprocess.run(
                    ["/usr/bin/xattr", "-p", "com.apple.quarantine", str(path)],
                    capture_output=True, text=True, timeout=5, check=False, encoding="utf-8", errors="replace",
                    creationflags=NO_WINDOW,
                )
            except (OSError, subprocess.TimeoutExpired):
                continue
            if completed.returncode == 0 and completed.stdout.strip():
                report["flagged"].append(str(path))
        if report["flagged"]:
            report["fix"] = f'xattr -dr com.apple.quarantine "{self.current_dir}"'
        return report

    def runtime_root_write_problem(self, *, probe: bool = True) -> str | None:
        """runtime 根写不了的原因；可写返回 None。

        `probe=True`（install / start）：根不存在就建，再真建一个临时文件删掉 —— `os.access` 在 Windows ACL 与网络盘上
        不可信。`probe=False`（doctor，只读）：不建目录、不落文件，只对最近的已存在祖先问 `os.access`，答不出问题不等于没问题。
        """
        root = self.runtime_root
        if not probe:
            target = root
            while not target.exists() and target.parent != target:
                target = target.parent
            if not target.is_dir():
                return f"{target} is not a directory"
            if not os.access(target, os.W_OK | os.X_OK):
                return f"no write permission on {target}"
            return None
        try:
            root.mkdir(parents=True, exist_ok=True)
            fd, name = tempfile.mkstemp(prefix=".write-probe-", dir=str(root))
        except OSError as exc:
            return str(exc)
        os.close(fd)
        try:
            fsretry.unlink(Path(name))
        except OSError:
            pass
        return None

    def _root_not_writable_error(self, cause: object) -> RuntimeInstallError:
        return RuntimeInstallError(
            bilingual(
                f"runtime 目录写不进去：{self.runtime_root}。安装和启动都要在这里写文件。",
                f"The runtime directory is not writable: {self.runtime_root}. Installing and starting both write files there.",
            ),
            code="runtime.root_not_writable",
            details={
                "runtime_root": str(self.runtime_root),
                "error": str(cause),
                "next_action": bilingual(
                    "修好这个目录的写权限（或腾出磁盘空间），或者把 HOROSA_RUNTIME_ROOT 指到一个可写的目录后重试。",
                    "Fix write permission on that directory (or free disk space), or point HOROSA_RUNTIME_ROOT at a writable "
                    "directory, then retry.",
                ),
            },
        )

    def _require_writable_runtime_root(self) -> None:
        problem = self.runtime_root_write_problem()
        if problem is not None:
            raise self._root_not_writable_error(problem)

    def _try_start_lock(self, lock_path: Path, *, owner: str) -> bool:
        """`.runtime-start.lock` 的唯一入口：False 只表示「有人持锁」，目录写不了是 `runtime.root_not_writable`。"""
        try:
            return try_pid_lock(lock_path, stale_after_seconds=960.0, owner=owner)
        except LockDirNotWritableError as exc:
            raise self._root_not_writable_error(exc.cause) from exc

    def _require_ascii_runtime_root(self) -> None:
        """Windows：runtime 根必须纯 ASCII，否则随包的 java.exe 找不到 java.dll、Swiss Ephemeris 打不开星历（v0.38.1）。"""
        if not hostinfo._host_is_windows() or hostinfo.windows_runtime_path_ok(self.runtime_root):
            return
        acp = hostinfo.windows_ansi_code_page()
        raise RuntimeInstallError(
            bilingual(
                f"Windows 上 runtime 目录必须是纯英文路径（随包的 Java 17 与 Swiss Ephemeris 用窄字符 API 访问文件）：{self.runtime_root}。",
                f"On Windows the runtime directory must be an ASCII-only path (the bundled Java 17 and Swiss Ephemeris "
                f"access files through narrow-character APIs): {self.runtime_root}.",
            ),
            code="runtime.path_not_ascii",
            details={
                "runtime_root": str(self.runtime_root),
                "ansi_code_page": acp,
                "why": "java.exe: GetModuleFileNameA / GetCommandLineA (ANSI); pyswisseph: UTF-8 path into C fopen (ANSI)",
                "next_action": bilingual(
                    "换一个纯英文路径再装：`setx HOROSA_RUNTIME_ROOT C:\\horosa`，新开终端（并重启 AI 客户端）后重跑 install / setup。",
                    "Install to an ASCII-only path: `setx HOROSA_RUNTIME_ROOT C:\\horosa`, open a new terminal (and restart "
                    "your AI client), then rerun install / setup.",
                ),
                "agent_recovery": {
                    "must_ask_user": True,
                    "prompt_to_user": bilingual(
                        "Windows 上 Horosa 离线 runtime 必须装在纯英文路径下（当前路径含中文等非英文字符，常见于中文用户名），"
                        "否则 Java 与星历引擎起不来。请设 HOROSA_RUNTIME_ROOT 为纯英文路径（例如 C:\\horosa）后重装。",
                        "On Windows the Horosa offline runtime must live under an ASCII-only path (the current one contains "
                        "non-ASCII characters, e.g. from the user name), otherwise Java and the ephemeris engine cannot start. "
                        "Set HOROSA_RUNTIME_ROOT to an ASCII-only path (e.g. C:\\horosa) and reinstall.",
                    ),
                    "commands": ["setx HOROSA_RUNTIME_ROOT C:\\horosa"],
                },
            },
        )

    def _manifest_defaults(self) -> dict[str, dict[str, str]]:
        return {
            "services": {
                "backend_url": self.settings.server_root.rstrip("/"),
                "chart_url": self.settings.chart_server_root.rstrip("/"),
                "start_script": str(self._platform_path("Horosa-Web/start_horosa_local.sh", "Horosa-Web/start_horosa_local.ps1")),
                "stop_script": str(self._platform_path("Horosa-Web/stop_horosa_local.sh", "Horosa-Web/stop_horosa_local.ps1")),
            },
            "runtimes": {
                "python": str(self._platform_path("runtime/mac/python/bin/python3", "runtime/windows/python/python.exe", "runtime/linux/python/bin/python3")),
                "java": str(self._platform_path("runtime/mac/java/bin/java", "runtime/windows/java/bin/java.exe", "runtime/linux/java/bin/java")),
                "node": str(self._platform_path("runtime/mac/node/bin/node", "runtime/windows/node/node.exe", "runtime/linux/node/bin/node")),
            },
            "artifacts": {
                "horosa_web_root": "Horosa-Web",
                "astropy_root": "Horosa-Web/astropy",
                "flatlib_root": "Horosa-Web/flatlib-ctrad2/flatlib",
                "swefiles_root": "Horosa-Web/flatlib-ctrad2/flatlib/resources/swefiles",
                "boot_jar": str(self._platform_path("runtime/mac/bundle/astrostudyboot.jar", "runtime/windows/bundle/astrostudyboot.jar", "runtime/linux/bundle/astrostudyboot.jar")),
                "horosa_core_js_root": "horosa-core-js",
            },
        }

    def _bind_service_urls(self, manifest: dict[str, Any]) -> dict[str, Any]:
        bound_manifest = dict(manifest)
        services = dict(bound_manifest.get("services") or {})
        services["backend_url"] = self.settings.server_root.rstrip("/")
        services["chart_url"] = self.settings.chart_server_root.rstrip("/")
        bound_manifest["services"] = services
        return bound_manifest

    def _validate_payload_root(self, payload_root: Path) -> dict[str, Any]:
        manifest_path = payload_root / "runtime-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        return self._normalize_manifest_data(manifest, manifest_path=manifest_path)

    @staticmethod
    def _manifest_int(manifest: dict[str, Any], key: str, default: int, *, manifest_path: Path) -> int:
        # 非数字的版本字段与非对象的段同理：报 runtime.manifest_invalid，别让 int() 的 ValueError 把 doctor 整个崩掉。
        try:
            return int(manifest.get(key, default))
        except (TypeError, ValueError):
            raise RuntimeValidationError(
                bilingual(f"运行时清单字段 `{key}` 必须是整数。", f"Runtime manifest field `{key}` must be an integer."),
                code="runtime.manifest_invalid",
                details={"manifest_path": str(manifest_path), "field": key},
            ) from None

    def _normalize_manifest_data(self, manifest: Any, *, manifest_path: Path) -> dict[str, Any]:
        if not isinstance(manifest, dict) or "version" not in manifest:
            raise RuntimeValidationError(
                "Runtime manifest missing version.",
                code="runtime.manifest_invalid",
                details={"manifest_path": str(manifest_path)},
            )

        # 🔴 类型检查必须落在**合并之前**的原始段上：合并后的 `{**defaults, **raw}` 恒为 dict，而非 dict 的原始段
        # 在合并时就抛 TypeError —— load_installed_manifest 接不住，doctor 整个崩掉，而不是报 runtime.manifest_invalid。
        sections: dict[str, dict[str, Any]] = {}
        for section_name in ("services", "runtimes", "artifacts"):
            raw_section = manifest.get(section_name) or {}
            if not isinstance(raw_section, dict):
                raise RuntimeValidationError(
                    f"Runtime manifest section `{section_name}` must be an object.",
                    code="runtime.manifest_invalid",
                    details={"manifest_path": str(manifest_path), "section": section_name},
                )
            sections[section_name] = raw_section

        defaults = self._manifest_defaults()
        normalized = {
            "schema_version": self._manifest_int(manifest, "schema_version", 1, manifest_path=manifest_path),
            "version": str(manifest["version"]),
            "platform": str(manifest.get("platform") or self.settings.runtime_platform or hostinfo._platform_key()),
            "runtime_layout_version": self._manifest_int(manifest, "runtime_layout_version", 1, manifest_path=manifest_path),
            "runtime_payload_version": str(manifest.get("runtime_payload_version") or manifest["version"]),
            "export_registry_version": self._manifest_int(manifest, "export_registry_version", 6, manifest_path=manifest_path),
            "services": {**defaults["services"], **sections["services"]},
            "runtimes": {**defaults["runtimes"], **sections["runtimes"]},
            "artifacts": {**defaults["artifacts"], **sections["artifacts"]},
        }
        # Optional blocks carried through unchanged (derived payloads, v0.38.0 A2): what the payload was
        # built from and what host it needs — doctor shows them, install checks `min_os`.
        for optional in ("platform_requirements", "derived_from"):
            if isinstance(manifest.get(optional), dict):
                normalized[optional] = dict(manifest[optional])
        for section_name in ("services", "runtimes", "artifacts"):
            for key, value in normalized[section_name].items():
                if not isinstance(value, str) or not value.strip():
                    raise RuntimeValidationError(
                        f"Runtime manifest field `{section_name}.{key}` must be a non-empty string.",
                        code="runtime.manifest_invalid",
                        details={"manifest_path": str(manifest_path), "field": f"{section_name}.{key}"},
                    )
        return normalized

    def _platform_path(self, mac_relative: str, windows_relative: str, linux_relative: str | None = None) -> Path:
        if os.name == "nt":
            return Path(windows_relative)
        if os.name == "posix" and platform.system().lower() == "linux":
            return Path(linux_relative if linux_relative is not None else mac_relative)
        return Path(mac_relative)

    def _apply_runtime_overrides(self, manifest: dict[str, Any] | None) -> list[str]:
        patched: list[str] = []
        if sys.platform == "darwin" and os.environ.get("HOROSA_RUNTIME_LAUNCHER_PATCH", "1") != "0":
            start_script = self.current_dir / self._relative_manifest_path(manifest, "services", "start_script")
            if start_script.is_file() and self._patch_mac_launcher(start_script):
                patched.append(str(start_script))
        if os.name == "nt":
            template_root = self._runtime_template_root() / "windows"
            if template_root.exists():
                overrides = {
                    "services.start_script": template_root / "start_horosa_local.ps1",
                    "services.stop_script": template_root / "stop_horosa_local.ps1",
                }
                for field, source in overrides.items():
                    if not source.exists():
                        continue
                    section, key = field.split(".", 1)
                    destination = self.current_dir / self._relative_manifest_path(manifest, section, key)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, destination)
                    patched.append(str(destination))
                patched.extend(self._install_app_control_shims(manifest, template_root))

        boot_jar = self.current_dir / self._relative_manifest_path(manifest, "artifacts", "boot_jar")
        if boot_jar.is_file() and self._boot_jar_supports_patch(boot_jar):
            self._patch_windows_boot_jar(manifest, boot_jar)
            patched.append(str(boot_jar))
        return patched

    def _install_app_control_shims(self, manifest: dict[str, Any] | None, template_root: Path) -> list[str]:
        """Windows：把应用控制替身拷进随包 Python 的 site-packages（每次 start 重拷，与启动器模板同一条路；v0.43.1-dev）。

        Smart App Control 会拒绝加载载荷里流行度不够的原生扩展（实测 astropy 的 `_parse_times.pyd`，一拦太乙 / 三式合一全挂）。
        替身只在真扩展被拦时生效，结果不变，见 `templates/windows/python/_horosa_app_control.py`。
        """
        runtimes = manifest.get("runtimes") if isinstance(manifest, dict) else None
        python_rel = runtimes.get("python") if isinstance(runtimes, dict) else None
        shim_root = template_root / "python"
        if not python_rel or not shim_root.is_dir():
            return []
        site_packages = self.current_dir / Path(python_rel).parent / "Lib" / "site-packages"
        if not site_packages.is_dir():
            return []
        copied: list[str] = []
        for source in sorted(shim_root.iterdir()):
            if source.suffix in {".py", ".pth"}:
                shutil.copy2(source, site_packages / source.name)
                copied.append(str(site_packages / source.name))
        return copied

    def _runtime_template_root(self) -> Path:
        # 包内副本（wheel / uvx 安装）优先；源码树回退（scripts/runtime_templates 是 builder 共用的原件）。
        packaged = Path(__file__).resolve().parent / "templates"
        if packaged.is_dir():
            return packaged
        return Path(__file__).resolve().parents[3] / "scripts" / "runtime_templates"

    def _required_paths(self, manifest: dict[str, Any] | None = None) -> list[tuple[str, Path, str]]:
        return [
            ("manifest", Path("runtime-manifest.json"), "file"),
            ("horosa_web", self._relative_manifest_path(manifest, "artifacts", "horosa_web_root"), "dir"),
            ("astropy", self._relative_manifest_path(manifest, "artifacts", "astropy_root"), "dir"),
            ("flatlib", self._relative_manifest_path(manifest, "artifacts", "flatlib_root"), "dir"),
            ("swefiles", self._relative_manifest_path(manifest, "artifacts", "swefiles_root"), "dir"),
            ("start_script", self._relative_manifest_path(manifest, "services", "start_script"), "file"),
            ("stop_script", self._relative_manifest_path(manifest, "services", "stop_script"), "file"),
            ("java_runtime", self._relative_manifest_path(manifest, "runtimes", "java"), "file"),
            ("python_runtime", self._relative_manifest_path(manifest, "runtimes", "python"), "file"),
            ("node_runtime", self._relative_manifest_path(manifest, "runtimes", "node"), "file"),
            ("boot_jar", self._relative_manifest_path(manifest, "artifacts", "boot_jar"), "file"),
            ("horosa_core_js_root", self._relative_manifest_path(manifest, "artifacts", "horosa_core_js_root"), "dir"),
        ]

    def _optional_paths(self, manifest: dict[str, Any] | None = None) -> list[tuple[str, Path, str, bool]]:
        return []

    def _relative_manifest_path(self, manifest: dict[str, Any] | None, section: str, key: str) -> Path:
        if manifest and isinstance(manifest.get(section), dict):
            value = manifest[section].get(key)
            if isinstance(value, str) and value.strip():
                return Path(value)
        defaults = self._manifest_defaults()
        return Path(defaults[section][key])

    def _utc_now(self) -> str:
        return datetime.now(UTC).isoformat()
