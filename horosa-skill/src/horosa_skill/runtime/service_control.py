"""本地服务：启动、停止、端口归属、就绪判断与失败诊断。"""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from horosa_skill.engine.client import HorosaApiClient, loopback_httpx_client
from horosa_skill.errors import RuntimeInstallError, RuntimeValidationError, bilingual
from horosa_skill.runtime import hostinfo, payload_files, registry as runtime_registry
from horosa_skill.runtime.identity import (
    EndpointIdentity,
    classify_endpoint,
    holders_outside_runtime_root,
    trust_unknown_ports,
)
from horosa_skill.runtime.pidlock import LAUNCHER_OWNER, describe_lock, release as release_lock, release_launcher
from horosa_skill.runtime.ports import port_holders, port_taken
from horosa_skill.runtime.procs import process_start_token
from horosa_skill.winproc import NO_WINDOW


def _describe_takers(takers: list[dict[str, Any]]) -> str:
    """`java_backend :9999 ← pid 123 (nc -l 9999)`；点不出进程时如实说不知道是谁。"""
    parts = []
    for taker in takers:
        holders = ", ".join(f"pid {h.get('pid')} ({str(h.get('command') or '?')[:60]})" for h in taker.get("holders") or [])
        parts.append(f"{taker.get('label')} :{taker.get('port')} ← {holders or 'unknown process / 查不出进程'}")
    return "; ".join(parts)


def _hand_lock_to(lock_path: Path, pid: Any) -> None:
    """把启动锁的持有者改写成启动器自己的 pid（锁的寿命 = 一次启动的寿命）。

    改写失败就直接释放：宁可放两个启动器进来（启动脚本本身对「端口已占用」是拒绝而非覆盖），
    也不要留下一把没人能回收的锁把后续所有启动挡死。
    """
    if not isinstance(pid, int) or pid <= 0:
        release_lock(lock_path)
        return
    try:
        payload = json.loads(lock_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        release_lock(lock_path)
        return
    payload["pid"] = pid
    payload["owner"] = LAUNCHER_OWNER
    # 口令跟着 pid 一起换成启动器的；取不到就删掉旧的（留着本进程的口令会让启动器的锁被立刻判成「换人了」）。
    token = process_start_token(pid)
    if token:
        payload["start_token"] = token
    else:
        payload.pop("start_token", None)
    try:
        lock_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    except OSError:
        release_lock(lock_path)


_PARTIAL_REPROBE_ATTEMPTS = 3
_PARTIAL_REPROBE_INTERVAL_SECONDS = 0.5


def _reprobe_sleep(seconds: float) -> None:
    """复探间隔的接缝。测试替换它而不是全局 time.sleep——后者会把别的线程（如 subprocess 轮询）的 sleep 也记进去。"""
    time.sleep(seconds)


class ServiceControlMixin:
    def java_backend_cooldown_remaining(self) -> float:
        """Seconds left in the degraded-chart-only retry cooldown (0 when healthy / expired / disabled).

        In-process timestamp first; falls back to the runtime state file so a fresh CLI process after an
        MCP server's degraded start does not immediately tear the healthy chart service down again.
        """
        cooldown = float(self.settings.runtime_java_retry_cooldown_seconds)
        if cooldown <= 0:
            return 0.0
        if self._last_degraded_start_at is not None:
            return max(0.0, cooldown - (time.monotonic() - self._last_degraded_start_at))
        state = self.load_runtime_state()
        if not isinstance(state, dict) or state.get("status") != "degraded_chart_only":
            return 0.0
        try:
            updated = datetime.fromisoformat(str(state.get("updated_at") or ""))
        except ValueError:
            return 0.0
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=UTC)
        return max(0.0, cooldown - (datetime.now(UTC) - updated).total_seconds())

    def _stop_own_services_before_swap(
        self, *, warnings: list[dict[str, Any]] | None = None
    ) -> bool:
        """返回 True = 之前在跑且已由我们停下（换完目录要重新拉起）。

        可达但**不是我们起的**（foreign / unknown / 只有 app 标记）→ 抛 runtime.install_refused_running_foreign；
        `--force` 不覆盖这条。**例外**：占着已装清单端口的服务若能证明全部跑在**别的根**（用户的星阙桌面端、
        另一个 runtime root），它的文件不在本根，换 current/ 动不到它 —— 那只是端口被占，不是「正在替换别人在用的
        runtime」，放行并记 runtime.install_ports_held_elsewhere 警告。v0.38.1 复审在 Windows 维护机上撞到：
        rt-verify 根的旧清单钉着 8899/9999，被 %LOCALAPPDATA% 根的实例占着 → 拒装；而提示里的 HOROSA_PORTS=auto
        对「旧清单钉着被占端口」无效（探的是旧清单的端口），桌面端 + 默认端口这一最常见组合会原地卡死。
        证明不了在别处 → 仍拒。
        """
        endpoints = self.endpoint_identities()
        reachable = [item for item in endpoints if item.get("reachable")]
        if not reachable:
            return False
        ours = [item for item in reachable if (item.get("identity") or {}).get("started_by_us")]
        foreign = [item for item in reachable if not ((item.get("identity") or {}).get("started_by_us"))]
        if foreign:
            elsewhere: list[dict[str, Any]] = []
            for item in foreign:
                port = (item.get("identity") or {}).get("port")
                holders = holders_outside_runtime_root(port, self.runtime_root)
                if not holders:
                    break
                elsewhere.append({"label": item.get("label"), "url": item.get("url"), "port": port, "holders": holders})
            else:
                if warnings is not None:
                    warnings.append({
                        "code": "runtime.install_ports_held_elsewhere",
                        "message": bilingual(
                            "已装清单里的端口正被另一份星阙实例占用（它的文件不在本 root 下，本次升级动不到它）；"
                            "新 runtime 启动时会在这些端口上撞车。",
                            "The ports in the installed manifest are held by another Horosa instance (its files are not "
                            "under this runtime root, so this upgrade cannot affect it); the new runtime will collide on "
                            "those ports at start.",
                        ),
                        "held_by": elsewhere,
                        "next_action": bilingual(
                            "关掉那份实例（可能是你自己开着的星阙桌面端），或用 HOROSA_PORTS=auto / "
                            "HOROSA_LOCAL_BACKEND_PORT + HOROSA_LOCAL_CHART_PORT 给本 runtime 换端口后再 start。",
                            "Close that instance (possibly your own Horosa desktop app), or move this runtime's ports with "
                            "HOROSA_PORTS=auto / HOROSA_LOCAL_BACKEND_PORT + HOROSA_LOCAL_CHART_PORT before start.",
                        ),
                    })
                foreign = []
        if foreign:
            raise RuntimeInstallError(
                bilingual(
                    "端口上正在运行的服务不是本工具启动的，升级/重装拒绝替换一份正在被别人使用的 runtime。",
                    "The services on the runtime ports were not started by this tool; install/upgrade refuses to "
                    "replace a runtime someone else is running.",
                ),
                code="runtime.install_refused_running_foreign",
                details={
                    "conflicts": foreign,
                    "force_ignored": True,
                    "next_action": bilingual(
                        "先关掉那些服务（可能是你自己开着的星阙桌面端），或用 HOROSA_PORTS=auto 换端口后再装；"
                        "--force 不会覆盖这条。",
                        "Close those services first (possibly your own Horosa desktop app), or move ports with "
                        "HOROSA_PORTS=auto and retry; --force does not override this.",
                    ),
                },
            )
        if not ours:
            return False  # 端口被别处占着、本根没有在跑的服务 → 不停任何东西，换完目录也不必重启
        # 挂着的客户端不拦升级：服务换完目录马上回来，它们下一次调用只见一次 runtime.starting。
        stopped = self.stop_local_services(ignore_clients=True)
        if not (stopped.get("ok") or stopped.get("already_stopped")):
            raise RuntimeInstallError(
                bilingual("升级前停止本工具自己的服务失败，未动 current/。", "Stopping our own services before the swap failed; current/ was left untouched."),
                code="runtime.install_stop_failed",
                details={
                    "stop": {key: stopped.get(key) for key in ("code", "message", "returncode", "stderr", "survivors", "endpoints")},
                    "next_action": "看 details.stop；`horosa-skill runtime stop` 成功后重试 install/upgrade。",
                },
            )
        return True
    _ROLLBACK_CODES = frozenset({"runtime.start_failed", "runtime.start_timeout"})

    def start_local_services(self, *, wait_seconds: float | None = None) -> dict[str, Any]:
        """启动本机 runtime；升级后第一次起成功时删旧副本，起不来（start_failed / start_timeout 且端口没被别人占）时自动换回旧版。"""
        try:
            result = self._start_local_services_impl(wait_seconds=wait_seconds)
        except RuntimeInstallError as exc:
            details = exc.details if isinstance(exc.details, dict) else {}
            if exc.code in self._ROLLBACK_CODES and not details.get("port_takers"):
                rolled = self._rollback_pending_upgrade()
                if rolled:
                    raise RuntimeInstallError(
                        bilingual(f"新装的 runtime {rolled.get('failed_version')} 起不来（{exc.code}），已自动换回旧版 {rolled.get('rolled_back_to')}；"
                                  "再起一次即可用旧版。",
                                  f"The newly installed runtime {rolled.get('failed_version')} failed to start ({exc.code}); rolled back to "
                                  f"{rolled.get('rolled_back_to')} automatically — start again to use it."),
                        code="runtime.install_rolled_back",
                        details={**rolled, "start_error": {"code": exc.code, "message": str(exc), "details": details}},
                    ) from exc
            raise
        if result.get("ok") and not result.get("starting") and not result.get("degraded") and result.get("mode") != "external":
            deferred = self._confirm_pending_upgrade()
            if deferred:
                result = {**result, "previous_cleanup": deferred}
        return result

    def _start_local_services_impl(self, *, wait_seconds: float | None = None) -> dict[str, Any]:
        """启动本机 runtime。

        `wait_seconds=None` = 用满 runtime_start_timeout_seconds（`runtime start`/install/selfcheck）；
        工具调用路径传一个小预算，超出即返回 `{"starting": True, "retry_after_seconds": …}`。
        """
        mode = self.runtime_mode()
        if mode == "external":
            # 外部模式：地址是用户给的，只探不起不停。
            manifest = self.load_installed_manifest() if self.current_dir.exists() else None
            endpoints = self.endpoint_identities()
            reachable = self._all_services_reachable(endpoints)
            if not reachable:
                raise RuntimeInstallError(
                    "外部模式（已显式设置 HOROSA_SERVER_ROOT / HOROSA_CHART_SERVER_ROOT）下服务不可达。",
                    code="runtime.external_unreachable",
                    details={
                        "endpoints": endpoints,
                        "next_action": (
                            "确认那台机器上的 Horosa 服务在跑且地址可达；"
                            "要改用本机 runtime，请取消 HOROSA_SERVER_ROOT / HOROSA_CHART_SERVER_ROOT。"
                        ),
                        "will_not_start": "外部模式下本工具不会在本机启动 runtime。",
                    },
                )
            self._write_runtime_state({
                "managed": False,
                "mode": "external",
                "status": "external",
                "updated_at": self._utc_now(),
                "endpoints": endpoints,
            })
            return {
                "ok": True, "already_running": True, "mode": "external", "command": None,
                "stdout": "", "stderr": "", "endpoints": endpoints,
                "trace_id": None, "group_id": None,
            }
        with self._service_lock:
            with self.tracer.span(workflow_name="runtime.start", metadata={"entrypoint": "runtime.start"}) as trace:
                self._restore_previous_after_crash()
                self._require_runtime()
                # 启动要在 runtime 根下写锁、状态文件与 launcher.log。写不了就现在说，别让锁那一步把它答成「别人在启动」。
                self._require_writable_runtime_root()
                manifest = self.load_installed_manifest(strict=True)
                # 🔴 macOS：带 com.apple.quarantine 的 python/java 一被启动器 exec 就被 Gatekeeper SIGKILL，
                # 没有任何输出。此前只有 doctor 会查它；start 路径上用户要等满整个就绪预算，
                # 然后拿到一个只有 command / timeout_seconds / endpoints 的 runtime.start_timeout ——
                # 指不到任何地方。这里先查，flagged 就直接给带 xattr 命令的结构化错误。
                if self._host_is_darwin():
                    quarantine = self._quarantine_report(manifest)
                    if quarantine.get("flagged"):
                        raise RuntimeInstallError(
                            "runtime 的可执行文件带 macOS 隔离属性（com.apple.quarantine），Gatekeeper 会在启动时直接终止它们。",
                            code="runtime.start_blocked_quarantine",
                            details={
                                "quarantine": quarantine,
                                "next_action": f"先执行 {quarantine.get('fix')} 再重试；这只影响手动下载归档后 `install --archive` 的安装方式。",
                            },
                        )
                patched_files: list[str] = []
                initial_status = self.endpoint_identities()
                # 可达但不是我们的 → 报冲突并退出；绝不采用、绝不代为终止。
                self._require_no_foreign_holders(initial_status)
                lock_path = self.runtime_root / ".runtime-start.lock"
                if self._all_services_reachable(initial_status):
                    release_launcher(lock_path)  # 上一次启动的 hand-off 没人释放；服务都在，它的活儿已经干完了
                    if self.load_runtime_state() is None:
                        self._write_runtime_state(
                            {
                                "managed": False,
                                "status": "already_running",
                                "updated_at": self._utc_now(),
                                "manifest_version": manifest.get("version") if manifest else None,
                                "platform": manifest.get("platform") if manifest else (self.settings.runtime_platform or hostinfo._platform_key()),
                            }
                        )
                    return {
                        "ok": True,
                        "already_running": True,
                        "command": None,
                        "stdout": "",
                        "stderr": "",
                        "endpoints": initial_status,
                        "trace_id": trace["trace_id"],
                        "group_id": trace["group_id"],
                    }

                recovered_partial_state = False
                recovery_details: dict[str, Any] | None = None
                if self._chart_only_degraded(initial_status):
                    remaining = self.java_backend_cooldown_remaining()
                    if remaining > 0:
                        # Java 挂、chart 健康、冷却期内：不许为了再试 Java 先杀掉健康的 chart 服务再全量重启
                        # （v0.36.0 前每个碰 Java 的调用都这么干一次——含 qimen 等前置 /nongli/time 的技法）。
                        return {
                            "ok": True,
                            "already_running": True,
                            "degraded": True,
                            "skipped_restart": True,
                            "cooldown_remaining_seconds": round(remaining, 1),
                            "command": None,
                            "stdout": "",
                            "stderr": "",
                            "endpoints": initial_status,
                            "trace_id": trace["trace_id"],
                            "group_id": trace["group_id"],
                        }
                # 🔴 旧实现在「部分可达」时先 stop 一遍再全量重启（L715-717）。那一步会把**健康的**
                # 那半边也停掉：Java 起不来时，每一次碰 Java 的调用都要顺手弄死正常的 chart 服务，
                # 再赌一次全量启动。既然此刻已确认可达的那些都是我们自己的（上面的冲突检查放行了），
                # 就让启动脚本自己去补齐缺的那半边 —— 它本来就是幂等的。
                # 跨进程启动锁：`self._service_lock` 只挡得住**本进程**。两个 MCP 客户端
                # （Claude Desktop 与 Cursor，或一个 serve 与一次 doctor）同时冷启动时，两边各起
                # 一个启动器：抢同一个端口、互相覆盖 pid 文件，后到的看见「pid files already
                # exist」就先 stop 再 start —— 把先到的那个刚起好的服务停掉。
                # 锁的持有者写成**启动器自己的 pid**，于是锁的寿命恰好等于一次启动；启动器崩了
                # 锁自动可回收（pidlock 的死持有者判定），不需要看门狗线程。
                budget = (
                    float(self.settings.runtime_start_timeout_seconds)
                    if wait_seconds is None
                    else max(0.0, float(wait_seconds))
                )
                if not self._try_start_lock(lock_path, owner="runtime-start"):
                    holder = describe_lock(lock_path)
                    waited = self._wait_for_service_state(
                        expected_reachable=True, timeout_seconds=budget
                    )
                    if waited["ready"]:
                        release_launcher(lock_path)
                        return {
                            "ok": True, "already_running": True, "started_by_other_process": True,
                            "command": None, "stdout": "", "stderr": "", "endpoints": waited["endpoints"],
                            "trace_id": trace["trace_id"], "group_id": trace["group_id"],
                        }
                    return {
                        "ok": True, "starting": True, "started_by_other_process": True,
                        "retry_after_seconds": 5,
                        "elapsed_seconds": round(budget, 1),
                        "budget_seconds": round(budget, 1),
                        "cap_seconds": float(self.settings.runtime_start_timeout_seconds),
                        "launcher": holder,
                        "command": None, "stdout": "", "stderr": "",
                        "endpoints": waited["endpoints"],
                        "trace_id": trace["trace_id"], "group_id": trace["group_id"],
                    }
                lock_released = False
                # 加锁之后的**每一条**出口都必须释放：抛 runtime.start_failed / start_timeout /
                # launcher_patch_anchor_missing 时若把锁留着，而本进程（一个长命的 serve）还活着，
                # pidlock 的「活持有者永不回收」就会把后续所有启动永久挡死。
                try:
                    patched_files = self._apply_runtime_overrides(manifest)
                    script = self.current_dir / self._relative_manifest_path(manifest, "services", "start_script")
                    if not script.exists():
                        raise RuntimeValidationError(
                            f"Runtime start script missing: {script}",
                            code="runtime.start_script_missing",
                            details={"path": str(script)},
                        )

                    # 一次性身份口令：写进注册表并透给启动器，`/horosaIdentity` 会原样回报。
                    # 这是「这个端口上的服务是不是**这次**启动的那一份」唯一可靠的答案 —— 仅靠 app
                    # 标记分不出用户自己开着的星阙桌面端。
                    launch_nonce = secrets.token_urlsafe(16)

                    def _remember_nonce(state: dict[str, Any]) -> dict[str, Any]:
                        state["launch_nonce"] = launch_nonce
                        state["mode"] = "managed"
                        state["ports"] = {
                            "backend": self.settings.local_backend_port,
                            "chart": self.settings.local_chart_port,
                        }
                        return state

                    self._update_runtime_state(_remember_nonce)

                    # 🔴 E-07：HTTP 探针看不见的监听者（不说 HTTP / 只 accept 不应答）也占着端口：现在就点名，
                    # 别起了启动器再让用户等满预算拿一个 conflicts 为空的 runtime.start_timeout。
                    self._require_ports_free_of_others(initial_status)

                    env = self._launcher_env()
                    env["HOROSA_LAUNCH_NONCE"] = launch_nonce

                    command = self._platform_command(script)
                    completed, readiness = self._run_start_command(
                        command=command,
                        script=script,
                        env=env,
                        wait_seconds=budget,
                    )
                    if readiness.get("starting"):
                        # 启动器还在跑。锁交给它的 pid 持有（谁都别再起第二个），本次调用先回
                        # 「正在启动」，让调用方过几秒重试同一个调用，而不是干等几分钟被客户端掐断。
                        _hand_lock_to(lock_path, readiness.get("launcher_pid"))
                        lock_released = True
                        self._write_runtime_state({
                            "managed": True, "mode": "managed", "status": "starting",
                            "updated_at": self._utc_now(),
                            "manifest_version": manifest.get("version") if manifest else None,
                            "platform": manifest.get("platform") if manifest else (self.settings.runtime_platform or hostinfo._platform_key()),
                            "command": command,
                        })
                        return {
                            "ok": True, "starting": True,
                            "retry_after_seconds": 5,
                            "elapsed_seconds": readiness.get("elapsed_seconds"),
                            "budget_seconds": readiness.get("budget_seconds"),
                            "cap_seconds": readiness.get("cap_seconds"),
                            "first_start": not (self.runtime_root / ".started-once").exists(),
                            "launcher_log": readiness.get("launcher_log"),
                            "launcher_pid": readiness.get("launcher_pid"),
                            "command": command, "stdout": completed.stdout[-4000:], "stderr": "",
                            "endpoints": readiness["endpoints"],
                            "patched_files": patched_files,
                            "trace_id": trace["trace_id"], "group_id": trace["group_id"],
                        }
                    retried_after_cleanup = False
                    combined_output = f"{completed.stdout}\n{completed.stderr}".lower()
                    if (
                        completed.returncode != 0
                        and not readiness["ready"]
                        and (
                            self._any_services_reachable(readiness["endpoints"])
                            or "pid files already exist" in combined_output
                        )
                    ):
                        recovery_details = self.stop_local_services()
                        recovered_partial_state = True
                        retried_after_cleanup = True
                        completed, readiness = self._run_start_command(
                            command=command,
                            script=script,
                            env=env,
                            wait_seconds=budget,
                        )
                    degraded = bool(readiness.get("degraded"))
                    self._last_degraded_start_at = time.monotonic() if degraded else None
                    startup_warning: dict[str, Any] | None = None
                    if degraded:
                        startup_warning = {
                            "code": "runtime.start_degraded_chart_only",
                            "message": (
                                "Java backend (:9999) did not become ready; running degraded on the chart service only. "
                                "Chart-side techniques (三式 ken/神数/地占/塔罗/西占 chart 族) stay available; "
                                "Java-side ones (nongli/bazi/ziwei/liureng and 占时 casts) will error until it recovers. "
                                + payload_files._contextualize("Run `horosa-skill doctor` for the captured Java boot error.")
                            ),
                            "details": {
                                "command": command,
                                "returncode": completed.returncode,
                                "stdout": completed.stdout[-4000:],
                                "stderr": completed.stderr[-4000:],
                                "retried_after_cleanup": retried_after_cleanup,
                                "java_diagnostics": self._java_boot_diagnostics(manifest),
                            },
                        }
                    elif completed.returncode != 0 and readiness["ready"]:
                        startup_warning = {
                            "code": "runtime.start_nonzero_but_ready",
                            "message": "Runtime start script exited non-zero, but all required services became reachable.",
                            "details": {
                                "command": command,
                                "returncode": completed.returncode,
                                "stdout": completed.stdout[-4000:],
                                "stderr": completed.stderr[-4000:],
                                "retried_after_cleanup": retried_after_cleanup,
                            },
                        }
                    elif completed.returncode != 0:
                        raise RuntimeInstallError(
                            "Failed to start local Horosa runtime.",
                            code="runtime.start_failed",
                            details={
                                "command": command,
                                "stdout": completed.stdout[-4000:],
                                "stderr": completed.stderr[-4000:],
                                "endpoints": readiness["endpoints"],
                                **self._start_failure_context(manifest),
                            },
                        )
                    if not readiness["ready"]:
                        taken = self._ports_taken_by_others(readiness["endpoints"])
                        raise RuntimeInstallError(
                            bilingual(
                                "本机 Horosa runtime 没有在时限内就绪。"
                                + (f"端口被别的进程占着：{_describe_takers(taken)}。" if taken else ""),
                                "The local Horosa runtime did not become ready in time."
                                + (f" A port is held by another process: {_describe_takers(taken)}." if taken else ""),
                            ),
                            code="runtime.start_timeout",
                            details={
                                "command": command,
                                "timeout_seconds": self.settings.runtime_start_timeout_seconds,
                                "endpoints": readiness["endpoints"],
                                "port_takers": taken,
                                **self._start_failure_context(manifest),
                            },
                        )
                    if degraded:
                        runtime_status = "degraded_chart_only"
                    elif startup_warning:
                        runtime_status = "running_with_warnings"
                    else:
                        runtime_status = "running"
                    self._write_runtime_state(
                        {
                            "managed": True,
                            "status": runtime_status,
                            "updated_at": self._utc_now(),
                            "manifest_version": manifest.get("version") if manifest else None,
                            "platform": manifest.get("platform") if manifest else (self.settings.runtime_platform or hostinfo._platform_key()),
                            "command": command,
                            "startup_warning": startup_warning,
                            "recovered_partial_state": recovered_partial_state,
                        }
                    )
                    if not lock_released:
                        release_lock(lock_path)
                        lock_released = True
                    try:
                        (self.runtime_root / ".started-once").touch()
                    except OSError:
                        pass
                    trace["command"] = command
                    trace["patched_files"] = patched_files
                    return {
                        "ok": True,
                        "already_running": False,
                        "degraded": degraded,
                        "command": command,
                        "stdout": completed.stdout[-4000:],
                        "stderr": completed.stderr[-4000:],
                        "endpoints": readiness["endpoints"],
                        "warning": startup_warning,
                        "patched_files": patched_files,
                        "recovered_partial_state": recovered_partial_state,
                        "recovery": recovery_details,
                        "trace_id": trace["trace_id"],
                        "group_id": trace["group_id"],
                    }
                finally:
                    if not lock_released:
                        release_lock(lock_path)

    def stop_local_services(self, *, force: bool = False, ignore_clients: bool = False) -> dict[str, Any]:
        """停止本机 runtime。**只停我们自己起的那一份**，且默认不在别的 MCP 客户端还挂着时停（v0.38.1 R14）。

        `ignore_clients=True`：install/upgrade 的换目录前置停止与 `runtime restart` 用——服务马上会回来，
        挂着的客户端下一次调用只会看到一次 runtime.starting 然后自动重试。`force=True` 两条都绕过。

        🔴 停脚本按端口/pid 文件动手。如果那个端口上跑的其实是用户自己开着的星阙桌面端（同一个
        app 标记、同一个默认端口），一次 `runtime stop`（或旧代码里那些「先 stop 再重启」的反射）
        就会把用户正在用的程序关掉。所以这里要求**强证据**（nonce 相等 / 命令行含我方 runtime 根 /
        我方注册表里的 pid 仍活着）才动手；只有 app 标记不算数。
        """
        if self.runtime_mode() == "external":
            return {
                "ok": True, "already_stopped": True, "mode": "external", "refused": True,
                "reason": "external_mode",
                "message": "外部模式（HOROSA_SERVER_ROOT/HOROSA_CHART_SERVER_ROOT 已显式设置）下不会停止任何服务。",
                "command": None, "stdout": "", "stderr": "", "returncode": 0,
                "endpoints": self.endpoint_identities(), "trace_id": None, "group_id": None,
            }
        with self.tracer.span(workflow_name="runtime.stop", metadata={"entrypoint": "runtime.stop"}) as trace:
            self._require_runtime()
            manifest = self.load_installed_manifest(strict=True)
            script = self.current_dir / self._relative_manifest_path(manifest, "services", "stop_script")
            initial_status = self.endpoint_identities()
            reachable_now = [item for item in initial_status if item.get("reachable")]
            not_ours = [
                item for item in reachable_now
                if not ((item.get("identity") or {}).get("started_by_us"))
            ]
            if reachable_now and not_ours and not force:
                return {
                    "ok": False, "already_stopped": False, "refused": True,
                    "reason": "not_started_by_us",
                    "code": "runtime.stop_refused_foreign",
                    "message": (
                        "这些端口上的服务不是本工具启动的（可能是你自己开着的星阙桌面端或另一个实例），"
                        "已拒绝停止。"
                    ),
                    "next_action": (
                        "确认要停的就是它们时用 `runtime stop --force`；"
                        "只是想腾出端口给本工具，请改端口"
                        "（HOROSA_LOCAL_BACKEND_PORT / HOROSA_LOCAL_CHART_PORT，或 HOROSA_PORTS=auto）。"
                    ),
                    "conflicts": not_ours,
                    "command": None, "stdout": "", "stderr": "", "returncode": 0,
                    "endpoints": initial_status,
                    "trace_id": trace["trace_id"], "group_id": trace["group_id"],
                }
            if not any(item["reachable"] for item in initial_status):
                self._clear_runtime_state()
                return {
                    "ok": True,
                    "already_stopped": True,
                    "command": None,
                    "stdout": "",
                    "stderr": "",
                    "returncode": 0,
                    "endpoints": initial_status,
                    "trace_id": trace["trace_id"],
                    "group_id": trace["group_id"],
                }
            if not force and not ignore_clients:
                # 🔴 别的 MCP 客户端（另一个 Claude Code / Cursor 会话的 stdio server）还挂在这份 runtime 上：
                # 在它脚下抽走服务 = 那边下一次排盘失败。登记表里只算**仍存活**的进程（崩溃的客户端不拦 stop）。
                from horosa_skill.runtime.registry import live_clients

                attached = live_clients(self.load_runtime_state(), exclude_pid=os.getpid())
                if attached:
                    return {
                        "ok": False, "already_stopped": False, "refused": True,
                        "reason": "clients_attached",
                        "code": "runtime.stop_refused_clients_attached",
                        "message": bilingual(
                            f"还有 {len(attached)} 个 MCP 客户端挂在这份 runtime 上，已拒绝停止。",
                            f"{len(attached)} MCP client(s) are still attached to this runtime; stop refused.",
                        ),
                        "next_action": bilingual(
                            "关掉那些客户端会话（或等它们退出）后再停；确认要在它们脚下停就 `runtime stop --force`；"
                            "只是想重启请用 `runtime restart`（服务马上回来，客户端自动重连）。",
                            "Close those client sessions first (or let them exit); `runtime stop --force` stops anyway; "
                            "use `runtime restart` if you only need a restart (clients reconnect automatically).",
                        ),
                        "clients": attached,
                        "command": None, "stdout": "", "stderr": "", "returncode": 0,
                        "endpoints": initial_status,
                        "trace_id": trace["trace_id"], "group_id": trace["group_id"],
                    }
            if not script.exists():
                raise RuntimeValidationError(
                    f"Runtime stop script missing: {script}",
                    code="runtime.stop_script_missing",
                    details={"path": str(script)},
                )
            command = self._platform_command(script)
            # 🔴 停脚本按 pid 文件名里的**端口**找进程（`.horosa_py.<CHART_PORT>.pid`）。它必须拿到与启动器相同的
            # HOROSA_SERVER_PORT / HOROSA_CHART_PORT —— 此前这里传的是裸 os.environ：端口一改（HOROSA_PORTS=auto、
            # HOROSA_LOCAL_BACKEND_PORT / HOROSA_LOCAL_CHART_PORT、矩阵 lane），停脚本找默认端口的 pid 文件 → "not running" → 服务永远停不掉，
            # 状态卡在 stop_requested（v0.38.0 A5 真机 lane 首跑抓到）。
            stop_budget = max(30.0, min(float(self.settings.runtime_start_timeout_seconds), 180.0))
            try:
                completed = subprocess.run(
                    command,
                    cwd=str(script.parent),
                    env=self._launcher_env(),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=stop_budget,
                    creationflags=NO_WINDOW,
                )
            except subprocess.TimeoutExpired as exc:
                # 🔴 此前没有 timeout：mac 的停脚本来自只读的上游树，它要是哪天多等一轮，`uninstall --yes`
                # 与 `runtime stop` 就会无限期挂住。超时按「没停干净」处理，把还活着的持有者点出来。
                # TimeoutExpired.stdout 即便 text=True 也是 bytes（POSIX 上原样带出已读到的输出）→ 自己解码。
                partial = exc.stdout or ""
                partial_text = partial.decode("utf-8", errors="replace") if isinstance(partial, bytes) else str(partial)
                self._write_runtime_state({
                    "managed": True, "status": "stop_requested", "updated_at": self._utc_now(),
                    "manifest_version": manifest.get("version") if manifest else None,
                })
                return {
                    "ok": False, "already_stopped": False, "code": "runtime.stop_timeout",
                    "message": f"停止脚本 {stop_budget:.0f} 秒内未返回。",
                    "command": command,
                    "stdout": partial_text[-4000:],
                    "stderr": "", "returncode": None,
                    "survivors": [
                        {"port": port, "holders": port_holders(port)}
                        for port in (self.settings.local_backend_port, self.settings.local_chart_port)
                    ],
                    "endpoints": initial_status,
                    "trace_id": trace["trace_id"], "group_id": trace["group_id"],
                }
            shutdown = self._wait_for_service_state(
                expected_reachable=False,
                timeout_seconds=max(3.0, min(self.settings.runtime_start_timeout_seconds, 10.0)),
            )
            if completed.returncode == 0 and shutdown["ready"]:
                self._clear_runtime_state()
                release_launcher(self.runtime_root / ".runtime-start.lock")
            else:
                self._write_runtime_state(
                    {
                        "managed": True,
                        "status": "stop_requested",
                        "updated_at": self._utc_now(),
                        "manifest_version": manifest.get("version") if manifest else None,
                        "platform": manifest.get("platform") if manifest else (self.settings.runtime_platform or hostinfo._platform_key()),
                    }
                )
            trace["command"] = command
            return {
                "ok": completed.returncode == 0 and shutdown["ready"],
                "already_stopped": False,
                "command": command,
                "stdout": completed.stdout[-4000:],
                "stderr": completed.stderr[-4000:],
                "returncode": completed.returncode,
                "endpoints": shutdown["endpoints"],
                "trace_id": trace["trace_id"],
                "group_id": trace["group_id"],
            }

    def _launcher_env(self) -> dict[str, str]:
        """启动器与停脚本共用的环境：端口（pid 文件按端口命名）+ HOME 族。两边必须同源，否则停不掉自己起的服务。"""
        env = os.environ.copy()
        # 🔴 无条件赋值，不是 setdefault：这两个是 internal 变量，用户环境里若残留一份（名字与
        # HOROSA_LOCAL_BACKEND_PORT 只差一个词），启动器就听旧端口而 manager 探新端口 → runtime.start_timeout
        # 且没有任何提示。端口的权威是 settings（含 HOROSA_PORTS=auto 的结果），启动器只负责照办。
        env["HOROSA_SERVER_PORT"] = str(self.settings.local_backend_port)
        env["HOROSA_CHART_PORT"] = str(self.settings.local_chart_port)
        home_value = self._default_home_value()
        env.setdefault("HOME", home_value)
        if os.name == "nt":
            env.setdefault("USERPROFILE", home_value)
            drive, tail = os.path.splitdrive(home_value)
            if drive:
                env.setdefault("HOMEDRIVE", drive)
                env.setdefault("HOMEPATH", tail or "\\")
        return env

    @staticmethod
    def _host_is_darwin() -> bool:
        return sys.platform == "darwin"

    def _start_failure_context(self, manifest: dict[str, Any] | None) -> dict[str, Any]:
        """启动失败/超时时随错误附上的现场：macOS 隔离属性 + 启动器日志路径 —— 让错误指得到地方。"""
        context: dict[str, Any] = {"launcher_log": str(self._launcher_log_path())}
        if self._host_is_darwin():
            try:
                context["quarantine"] = self._quarantine_report(manifest)
            except Exception:  # noqa: BLE001 - 附加现场绝不能把原错误换成别的错误
                pass
        return context

    def _platform_command(self, script: Path) -> list[str]:
        if os.name == "nt":
            if script.suffix.lower() == ".ps1":
                return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)]
            return [str(script)]
        return ["/bin/bash", str(script)]

    def _http_reachable(self, url: str) -> bool:
        # 回环目标绕开用户代理（Clash/VPN 会把 127.0.0.1 也塞进代理 → 后端健康却报 not_running，
        # 见 engine.client.loopback_httpx_client 的说明）。下载/manifest 那两处仍走代理。
        try:
            with loopback_httpx_client(url, timeout=1.5, follow_redirects=True) as client:
                response = client.get(url)
                return response.status_code < 500
        except Exception:  # noqa: BLE001 - 可达性探针：连不上本身就是答案
            return False

    def _backend_reachable(self, backend_url: str) -> bool:
        parsed = urlparse(backend_url)
        if not parsed.scheme or not parsed.netloc:
            return False
        server_root = f"{parsed.scheme}://{parsed.netloc}"
        endpoint = parsed.path if parsed.path not in {"", "/"} else "/common/time"
        client = HorosaApiClient(server_root, timeout=3.0)
        return client.probe(endpoint=endpoint)

    def _service_status(self) -> list[dict[str, Any]]:
        # 探的必须是**现在**会起的那组地址：settings 的 URL 跟着 HOROSA_LOCAL_BACKEND_PORT / HOROSA_LOCAL_CHART_PORT /
        # HOROSA_PORTS=auto 走，启动器与技法客户端用的也是它。安装时写进清单的 services.*_url 只是当时的快照 —— 旧实现
        # 优先读它，装完再换端口，启停 / doctor 就一直探旧端口（stop 判「已停」、清掉 state，新端口上的服务却还在跑）。
        backend_url = self.settings.server_root.rstrip("/")
        chart_url = self.settings.chart_server_root.rstrip("/")
        explicit_backend_url = os.environ.get("HOROSA_SERVER_ROOT", "").strip()
        explicit_chart_url = os.environ.get("HOROSA_CHART_SERVER_ROOT", "").strip()
        if explicit_backend_url:
            backend_url = explicit_backend_url.rstrip("/")
        if explicit_chart_url:
            chart_url = explicit_chart_url.rstrip("/")
        backend_probe = backend_url
        parsed_backend = urlparse(backend_url)
        if parsed_backend.scheme and parsed_backend.netloc and parsed_backend.path in {"", "/"}:
            backend_probe = backend_url.rstrip("/") + "/common/time"
        return [
            {"label": "java_backend", "url": backend_probe, "reachable": self._backend_reachable(backend_probe)},
            {"label": "python_chart", "url": chart_url, "reachable": self._http_reachable(chart_url)},
        ]

    def runtime_mode(self) -> str:
        """`external` = 用户把地址指到了**我们管不着的地方**，只探不起不停；否则 `managed`。

        🔴 旧实现对显式地址一视同仁：探到不可达就去跑**本机**的启动脚本，探到部分可达又会先
        stop 一遍 —— 指着同事机器 / 容器网关（docker-compose 里就是 host.docker.internal:9999）
        的用户，一次工具调用就可能让本机起一整套 runtime，或者去停一个根本不归自己管的服务。

        但「显式设了地址」≠「外部」：把 HOROSA_SERVER_ROOT 指到本机 runtime 自己的
        127.0.0.1:9999 是完全正常的用法，那种情况仍是 managed，`runtime start` 照常启动。
        判据因此是**地址是否就是我们会去启动的那一个**（回环主机名等价，端口须相同）。
        """
        ours = {
            (True, int(self.settings.local_backend_port)),
            (True, int(self.settings.local_chart_port)),
        }
        for name in ("HOROSA_SERVER_ROOT", "HOROSA_CHART_SERVER_ROOT"):
            raw = os.environ.get(name, "").strip()
            if not raw:
                continue
            parsed = urlparse(raw if "//" in raw else f"//{raw}")
            host = (parsed.hostname or "").lower()
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
            if (host in {"127.0.0.1", "localhost", "::1"}, int(port)) not in ours:
                return "external"
        return "managed"

    def _launch_nonce(self) -> str | None:
        state = self.load_runtime_state() or {}
        nonce = state.get("launch_nonce")
        return str(nonce) if nonce else None

    def endpoint_identities(
        self, *, endpoints: list[dict[str, Any]] | None = None
    ) -> list[dict[str, Any]]:
        """给每个端点补上归属判定。

        **只在决策点调用**（start 入口、stop 入口、doctor、runtime status），不要放进
        `_wait_for_service_state` 的 0.25 秒轮询里 —— 判定要跑 netstat/ps 子进程，放进轮询会把
        一次启动的开销翻好几倍。
        """
        items = endpoints if endpoints is not None else self._service_status()
        state = self.load_runtime_state() or {}
        nonce = self._launch_nonce()
        service_pids = state.get("service_pids") or []
        enriched: list[dict[str, Any]] = []
        for item in items:
            entry = dict(item)
            if not entry.get("reachable"):
                entry["identity"] = None
                enriched.append(entry)
                continue
            verdict: EndpointIdentity = classify_endpoint(
                str(entry.get("url") or ""),
                runtime_root=self.runtime_root,
                launch_nonce=nonce,
                service_pids=service_pids,
            )
            entry["identity"] = verdict.as_dict()
            enriched.append(entry)
        return enriched

    @staticmethod
    def _verdict_of(entry: dict[str, Any]) -> str | None:
        identity = entry.get("identity")
        return (identity or {}).get("verdict") if isinstance(identity, dict) else None

    def _require_no_foreign_holders(self, endpoints: list[dict[str, Any]]) -> None:
        """可达但**不是我们的**服务：报冲突，绝不采用、绝不代为终止。

        🔴 旧实现只看「HTTP 响应码 < 500」，于是 8899/9999 上任何应答者都被静默采用为后端：
        用户自己开着的星阙桌面端、另一个项目的开发服务器、一个 `python -m http.server`。
        症状不是「连不上」，而是排盘失败却 statusCode 200，或请求被发去一个无关服务。
        """
        conflicts = [
            {
                "port": (entry.get("identity") or {}).get("port"),
                "url": entry.get("url"),
                "label": entry.get("label"),
                "evidence": (entry.get("identity") or {}).get("evidence"),
                "app": (entry.get("identity") or {}).get("app"),
                "holders": (entry.get("identity") or {}).get("holders") or [],
            }
            for entry in endpoints
            if self._verdict_of(entry) == "foreign"
        ]
        if conflicts:
            raise RuntimeInstallError(
                "本机的 Horosa 服务端口被**其它进程**占用，已停止启动以免误用或误杀。",
                code="runtime.port_conflict_foreign",
                details={
                    "conflicts": conflicts,
                    "next_action": (
                        "换端口：设 HOROSA_LOCAL_BACKEND_PORT 或 HOROSA_LOCAL_CHART_PORT，"
                        "或设 HOROSA_PORTS=auto 让本工具自动挑空闲端口；"
                        "若那正是你想用的服务，设 HOROSA_SERVER_ROOT / HOROSA_CHART_SERVER_ROOT 指向它（外部模式）。"
                    ),
                    "will_not_kill": "本工具不会终止不属于自己的进程；要腾出端口请你自己关掉上面点名的进程。",
                },
            )
        unknown = [
            {
                "port": (entry.get("identity") or {}).get("port"),
                "url": entry.get("url"),
                "label": entry.get("label"),
                "holders": (entry.get("identity") or {}).get("holders") or [],
            }
            for entry in endpoints
            if self._verdict_of(entry) == "unknown"
        ]
        if unknown and not trust_unknown_ports():
            raise RuntimeInstallError(
                "端口上有服务在应答，但查不出它是不是 Horosa 的 —— 未予采用。",
                code="runtime.port_conflict_unknown_holder",
                details={
                    "conflicts": unknown,
                    "next_action": (
                        "确认那确实是 Horosa 后端后，设 HOROSA_RUNTIME_TRUST_PORTS=1 采用它；"
                        "否则换端口（HOROSA_LOCAL_BACKEND_PORT / HOROSA_LOCAL_CHART_PORT，或 HOROSA_PORTS=auto）。"
                    ),
                    "will_not_kill": "本工具不会终止不属于自己的进程。",
                },
            )

    def _ports_taken_by_others(self, endpoints: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """HTTP 上没应答、socket 上却有监听者、且证明不了是我们自己的那些端点（E-07）。

        「我们自己的」= 监听进程是注册表里记的 service_pids，或映像 / 命令行住在本 runtime 根下（启动到一半的自家服务，
        交给启动器自己的「pid files already exist → 先停再起」处理）。点不出监听进程时不算我们的。
        """
        from horosa_skill.runtime.identity import _holder_evidence, _port_of

        state = self.load_runtime_state() or {}
        own_pids = {int(p) for p in state.get("service_pids") or [] if isinstance(p, int) or str(p).isdigit()}
        takers: list[dict[str, Any]] = []
        for entry in endpoints:
            if entry.get("reachable"):
                continue  # 答得上来的已经由身份握手判过了
            port = _port_of(str(entry.get("url") or ""))
            if port is None:
                continue
            taken = port_taken(port)
            if not taken:
                continue
            holders = taken.get("holders") or []
            if any(h.get("pid") in own_pids for h in holders):
                continue
            if any(_holder_evidence(int(h["pid"]), self.runtime_root, need_name=False)[0] for h in holders if h.get("pid")):
                continue
            takers.append({"label": entry.get("label"), "url": entry.get("url"), **taken})
        return takers

    def _require_ports_free_of_others(self, endpoints: list[dict[str, Any]]) -> None:
        takers = self._ports_taken_by_others(endpoints)
        if not takers:
            return
        raise RuntimeInstallError(
            bilingual(
                f"本机服务要用的端口被别的进程占着：{_describe_takers(takers)}。没有启动（也不会去终止它）。",
                f"A port the local services need is held by another process: {_describe_takers(takers)}. Nothing was "
                "started (and that process will not be stopped by this tool).",
            ),
            code="runtime.port_taken",
            details={
                "port_takers": takers,
                "next_action": bilingual(
                    "关掉占端口的进程，或换端口：HOROSA_PORTS=auto 自动挑空闲端口，或设 HOROSA_LOCAL_BACKEND_PORT / "
                    "HOROSA_LOCAL_CHART_PORT。",
                    "Stop the process holding the port, or move ports: HOROSA_PORTS=auto picks free ones, or set "
                    "HOROSA_LOCAL_BACKEND_PORT / HOROSA_LOCAL_CHART_PORT.",
                ),
                "will_not_kill": "本工具不会终止不属于自己的进程。",
            },
        )

    def _service_status_settled(self) -> list[dict[str, Any]]:
        """doctor 用：一边通、一边不通时短暂复探，别把一次抖动报成「某服务没起」（tests/test_doctor_partial_reprobe.py）。
        全通或全不通一次定论，所以没起的 runtime 上 doctor 不会变慢。"""
        endpoints = self._service_status()
        for _ in range(_PARTIAL_REPROBE_ATTEMPTS):
            if self._all_services_reachable(endpoints) or not self._any_services_reachable(endpoints):
                break
            _reprobe_sleep(_PARTIAL_REPROBE_INTERVAL_SECONDS)
            endpoints = self._service_status()
        return endpoints

    def _all_services_reachable(self, endpoints: list[dict[str, Any]]) -> bool:
        return bool(endpoints) and all(bool(item.get("reachable")) for item in endpoints)

    def _any_services_reachable(self, endpoints: list[dict[str, Any]]) -> bool:
        return any(bool(item.get("reachable")) for item in endpoints)

    def _chart_only_degraded(self, endpoints: list[dict[str, Any]]) -> bool:
        chart = next((item for item in endpoints if item.get("label") == "python_chart"), None)
        java = next((item for item in endpoints if item.get("label") == "java_backend"), None)
        return bool(chart and chart.get("reachable")) and bool(java and not java.get("reachable"))

    def _java_boot_diagnostics(self, manifest: dict[str, Any] | None) -> dict[str, Any] | None:
        """Best-effort excerpt of the Java backend's boot failure; never raises.

        The launcher redirects the jar's stdout/stderr under <Horosa-Web>/.horosa-local-logs/<run>/.
        A backend that dies during Spring bean construction takes its log4j file appenders with it,
        so without this excerpt doctor can only say "not running" (issue #14).
        """
        try:
            script = self._relative_manifest_path(manifest, "services", "start_script")
            log_root = self.current_dir / script.parent / ".horosa-local-logs"
            if not log_root.is_dir():
                return None
            run_dirs = sorted((path for path in log_root.iterdir() if path.is_dir()), key=lambda path: path.name)
            if not run_dirs:
                return None
            latest = run_dirs[-1]
            markers = (
                "Application run failed",
                "APPLICATION FAILED TO START",
                "BeanInstantiationException",
                "Caused by:",
            )
            excerpt: list[str] = []
            for name in ("astrostudyboot.stderr.log", "astrostudyboot.stdout.log"):
                log_path = latest / name
                if not log_path.is_file():
                    continue
                lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
                marked = [line.strip() for line in lines if any(marker in line for marker in markers)]
                if marked:
                    excerpt.extend(marked[:8])
                else:
                    excerpt.extend(line.strip() for line in lines[-5:] if line.strip())
            if not excerpt:
                return None
            return {"log_dir": str(latest), "excerpt": excerpt[:12]}
        except Exception:  # noqa: BLE001 - 附加诊断：读不到日志不该把原始启动错误换掉
            return None

    # 启动器日志：Popen 的 stdout/stderr 都往这里追加（O_APPEND，多进程写不会互相截断）。
    LAUNCHER_LOG_NAME = "launcher.log"

    def _launcher_log_path(self) -> Path:
        return self.runtime_root / self.LAUNCHER_LOG_NAME

    def _spawn_start_command(
        self, *, command: list[str], script: Path, env: dict[str, str]
    ) -> tuple[subprocess.Popen[bytes], Path]:
        """把启动器**分离**着跑起来，立即返回。

        🔴 旧实现是 `subprocess.run(...)` —— 而启动器自己会一直阻塞到服务就绪或 STARTUP_TIMEOUT
        （首次运行要解压 + CDS 训练，实测可达 300–900 秒）。于是「第一次调用某个技法」会在**一次
        MCP 请求内**卡上几分钟：Codex 的 tool_timeout_sec 默认 60 秒、其它客户端各有默认，
        用户看到的是工具超时，而 runtime 其实正在正常启动。分离 + 有界等待把这件事变成
        「先回一个 runtime.starting，让调用方过几秒重试同一个调用」。
        """
        log_path = self._launcher_log_path()
        log_path.parent.mkdir(parents=True, exist_ok=True)
        handle = open(log_path, "ab", buffering=0)  # noqa: SIM115 - 交给子进程持有，见 finally
        try:
            kwargs: dict[str, Any] = {
                "cwd": str(script.parent),
                "env": env,
                "stdout": handle,
                "stderr": subprocess.STDOUT,
                "stdin": subprocess.DEVNULL,
            }
            if os.name == "nt":
                # getattr 兜底：这些常量只在真 Windows 的 subprocess 上存在，而把 os.name
                # 打成 "nt" 的跨平台模拟测试会走到这一支。
                # 🔴 **绝不要 DETACHED_PROCESS**：它让子进程完全没有控制台，而启动器是
                # `powershell -File …` —— 无控制台的 PowerShell 主机**立刻 exit 0 且一个字节都不写**。
                # 实测（Windows 构建机，真 runtime）：DETACHED 下 12 秒内 poll()==0、launcher.log
                # 0 字节、连启动器自己的 .horosa-local-logs 目录都没建、服务一个没起；manager 只能
                # 看到「已退出且未就绪」→ 报 runtime.start_timeout 并建议「跑 doctor / install」，
                # 而实际上启动器从未运行。于是 install/selfcheck/serve 在 Windows 上都起不了 runtime。
                # CREATE_NO_WINDOW 才是要的东西：有控制台、只是不弹窗；实测父进程退出后启动器照旧
                # 存活并把 chart 服务拉起来（Windows 的子进程本就不随父进程终止，无需 DETACHED）。
                kwargs["creationflags"] = getattr(
                    subprocess, "CREATE_NEW_PROCESS_GROUP", 0
                ) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
            else:
                kwargs["start_new_session"] = True
            proc = subprocess.Popen(command, **kwargs)
        finally:
            # 父进程这边立刻关掉：句柄已经复制给子进程了。留着它会在 Windows 上让日志文件
            # 无法被删除/轮转，在 POSIX 上则让 `tail -f` 看不到 EOF。
            handle.close()
        return proc, log_path

    def _read_launcher_log(self, log_path: Path, *, limit: int = 8000) -> str:
        try:
            data = log_path.read_bytes()
        except OSError:
            return ""
        return data[-limit:].decode("utf-8", errors="replace")

    def _run_start_command(
        self,
        *,
        command: list[str],
        script: Path,
        env: dict[str, str],
        wait_seconds: float | None = None,
    ) -> tuple[subprocess.CompletedProcess[str], dict[str, Any]]:
        """启动并在预算内等待就绪。预算用尽仍未就绪时 readiness["starting"]=True。

        `wait_seconds=None` = 用满 runtime_start_timeout_seconds（`runtime start` / install /
        selfcheck 走这条，行为与从前一致）；工具调用路径传一个小预算（默认 5 秒）。
        """
        budget = (
            float(self.settings.runtime_start_timeout_seconds)
            if wait_seconds is None
            else max(0.0, float(wait_seconds))
        )
        started_at = time.monotonic()
        log_before = self._launcher_log_path()
        log_offset = log_before.stat().st_size if log_before.is_file() else 0
        proc, log_path = self._spawn_start_command(command=command, script=script, env=env)
        self._record_launcher(proc.pid, log_path)

        deadline = started_at + budget
        endpoints = self._service_status()
        java_dead_deadline: float | None = None
        while True:
            if all(item["reachable"] for item in endpoints):
                break
            exited = proc.poll() is not None
            tail = self._read_launcher_log(log_path)[max(0, 0):]
            if java_dead_deadline is None and "java backend process exited" in tail.lower():
                # Issue #14：启动器已明说 java 死了，别再耗满整个就绪窗口等一个永远不会来的端点。
                java_dead_deadline = min(deadline, time.monotonic() + 20.0)
            effective_deadline = min(deadline, java_dead_deadline) if java_dead_deadline else deadline
            if exited:
                # 启动器退出后再看最后一眼：它可能刚把服务拉起来。
                endpoints = self._service_status()
                break
            if time.monotonic() >= effective_deadline:
                break
            time.sleep(0.25)
            endpoints = self._service_status()

        returncode = proc.poll()
        output = self._read_launcher_log(log_path)
        if log_offset and len(output) > 0:
            # 只保留本次启动写进去的那一段（日志是追加的，上一次的内容不该被当成这次的诊断）。
            try:
                with open(log_path, "rb") as handle:
                    handle.seek(log_offset)
                    output = handle.read().decode("utf-8", errors="replace")
            except OSError:
                pass
        completed = subprocess.CompletedProcess(
            args=command,
            returncode=0 if returncode is None else returncode,
            stdout=output[-8000:],
            stderr="",
        )
        ready = all(item["reachable"] for item in endpoints)
        readiness: dict[str, Any] = {"ready": ready, "endpoints": endpoints, "degraded": False}
        if not ready and returncode is None:
            # 启动器还在跑 —— 这不是失败，是「还没好」。
            readiness["starting"] = True
            readiness["launcher_pid"] = proc.pid
            readiness["launcher_log"] = str(log_path)
            readiness["elapsed_seconds"] = round(time.monotonic() - started_at, 1)
            readiness["budget_seconds"] = round(budget, 1)
            readiness["cap_seconds"] = float(self.settings.runtime_start_timeout_seconds)
            return completed, readiness
        if not ready and self._chart_only_degraded(endpoints):
            # A dead/blocked Java backend (e.g. WFP/proxy software vetoing JDK-17 AF_UNIX
            # loopback pipes) must not lock out chart-only techniques: accept chart-up/java-down
            # as a degraded start instead of failing the whole runtime.
            readiness = {"ready": True, "degraded": True, "endpoints": endpoints}
        return completed, readiness

    def _record_launcher(self, pid: int, log_path: Path) -> None:
        def _mutate(state: dict[str, Any]) -> dict[str, Any]:
            state["launcher"] = {"pid": pid, "log": str(log_path), "started_at": runtime_registry.utc_now()}
            return state

        try:
            self._update_runtime_state(_mutate)
        except OSError:
            pass

    def _wait_for_service_state(
        self,
        *,
        expected_reachable: bool,
        timeout_seconds: float,
    ) -> dict[str, Any]:
        deadline = time.monotonic() + max(timeout_seconds, 0.1)
        endpoints = self._service_status()
        while time.monotonic() < deadline:
            if all(item["reachable"] == expected_reachable for item in endpoints):
                return {"ready": True, "endpoints": endpoints}
            time.sleep(0.25)
            endpoints = self._service_status()
        return {"ready": all(item["reachable"] == expected_reachable for item in endpoints), "endpoints": endpoints}

    def _write_runtime_state(self, payload: dict[str, Any]) -> None:
        """整份覆盖写，原子（tmp + os.replace）。

        🔴 旧实现是一次 `write_text`：两个进程同时冷启动时读者会读到半个 JSON（解析失败 →
        `load_runtime_state` 返回 None → 调用方以为「没在跑」→ 再起一次），写者互相覆盖，
        最后文件里记的是输的那一方。见 runtime/registry.py。
        """
        self.runtime_root.mkdir(parents=True, exist_ok=True)
        merged = dict(payload)
        # 保留 v2 的长寿字段（launch_nonce / clients / launcher …）：这些是别的进程写进来的，
        # 一次 start/stop 的整份覆盖不该把它们抹掉。
        existing = runtime_registry.read_state(self.settings.runtime_state_path) or {}
        for key in ("launch_nonce", "clients", "launcher", "service_pids", "ports"):
            if key not in merged and existing.get(key):
                merged[key] = existing[key]
        runtime_registry.write_state(self.settings.runtime_state_path, merged)

    def _update_runtime_state(self, mutate: Any) -> dict[str, Any]:
        self.runtime_root.mkdir(parents=True, exist_ok=True)
        return runtime_registry.update_state(self.settings.runtime_state_path, mutate)

    def _clear_runtime_state(self) -> None:
        runtime_registry.clear_state(self.settings.runtime_state_path)

    def _default_home_value(self) -> str:
        home = os.environ.get("HOME", "").strip()
        if home:
            return home
        userprofile = os.environ.get("USERPROFILE", "").strip()
        if userprofile:
            return userprofile
        data_dir = self.settings.data_dir
        if data_dir.name == ".horosa-skill":
            return str(data_dir.parent)
        runtime_root = self.settings.runtime_root
        runtime_parts = [part.lower() for part in runtime_root.parts]
        if len(runtime_parts) >= 2 and runtime_parts[-1] == "runtime" and runtime_parts[-2] == ".horosa":
            return str(runtime_root.parent.parent)
        return str(Path.home())
