"""本机是什么：CPU 与系统版本、平台有没有载荷、Windows 路径与 Smart App Control、数据放在哪。只读，不改任何东西。"""

from __future__ import annotations

import functools
import os
import platform
import re
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

from horosa_skill.errors import RuntimeInstallError, bilingual
from horosa_skill.winproc import NO_WINDOW


_MACHINE_ALIASES = {
    "amd64": "x64", "x86_64": "x64", "x64": "x64",
    "arm64": "arm64", "aarch64": "arm64", "armv8l": "arm64",
    "x86": "x86", "i386": "x86", "i686": "x86",
}


def _canonical_machine(name: Any) -> str:
    text = str(name or "").strip().lower()
    return _MACHINE_ALIASES.get(text, text)


@functools.lru_cache(maxsize=1)
def _darwin_translated() -> bool:
    """True when this process runs under Rosetta 2 (`sysctl.proc_translated == 1`). Cached: the host does not change."""
    if sys.platform != "darwin":
        return False
    try:
        completed = subprocess.run(
            ["/usr/sbin/sysctl", "-n", "sysctl.proc_translated"],
            capture_output=True, text=True, timeout=5, check=False, encoding="utf-8", errors="replace", creationflags=NO_WINDOW,
        )
    except Exception:  # noqa: BLE001 - detection must never break platform lookup
        return False
    return completed.returncode == 0 and completed.stdout.strip() == "1"


def process_machine() -> str:
    """Architecture of THIS interpreter (x64 / arm64 / x86) — what a WOW64 or Rosetta process believes it is."""
    if os.name == "nt":
        # PROCESSOR_ARCHITECTURE is the process view (AMD64 for an x64 Python under WOW64 on ARM64);
        # platform.machine() on 3.12 asks WMI and already answers with the *native* CPU.
        env_arch = os.environ.get("PROCESSOR_ARCHITECTURE")
        if env_arch:
            return _canonical_machine(env_arch)
    return _canonical_machine(platform.machine())


def native_machine() -> str:
    """Architecture of the host CPU even when this interpreter runs under emulation (WOW64 / Rosetta).

    v0.38.0 A4/B6: Windows on ARM installs the x64 payload; doctor must say which chip it is really on.
    Windows: `IsWow64Process2` (Windows 10 1709+), falling back to PROCESSOR_ARCHITEW6432 (set only for
    WOW64 processes). macOS: `sysctl.proc_translated`. Elsewhere: `platform.machine()`.
    """
    if os.name == "nt":
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            process_arch = ctypes.c_ushort(0)
            native_arch = ctypes.c_ushort(0)
            if kernel32.IsWow64Process2(kernel32.GetCurrentProcess(), ctypes.byref(process_arch), ctypes.byref(native_arch)):
                known = {0x8664: "x64", 0xAA64: "arm64", 0x014C: "x86"}.get(native_arch.value)
                if known:
                    return known
        except Exception:  # noqa: BLE001 - older Windows / missing symbol → env fallback
            pass
        wow = os.environ.get("PROCESSOR_ARCHITEW6432")
        if wow:
            return _canonical_machine(wow)
        return process_machine()
    if sys.platform == "darwin" and _darwin_translated():
        return "arm64"
    return _canonical_machine(platform.machine())


def arch_report() -> dict[str, Any]:
    """`doctor.arch`: {process, native, emulated} — emulated means this *interpreter* is translated."""
    process = process_machine()
    native = native_machine()
    return {"process": process, "native": native, "emulated": bool(process and native and process != native)}


def host_platform_key() -> str:
    """本机的载荷平台键，给 runtime 包以外的模块用。"""
    return _platform_key()


def _platform_key() -> str:
    # 架构精确匹配：只有确知的 64 位架构映射到发布键；其余（i386/i686/armv7l 等）保留原始
    # machine 名 —— 让 install 的 `runtime.install_missing_platform` 错误如实报出真实架构，
    # 而不是把 32 位机器误标成 x64 后下载一个跑不起来的运行时。
    machine = platform.machine().lower()
    arm64 = {"arm64", "aarch64", "armv8l"}
    x64 = {"x86_64", "amd64"}
    if sys_platform := platform.system().lower():
        if sys_platform == "darwin":
            # An x86_64 Python under Rosetta reports x86_64, but the payload is self-contained (own JDK /
            # Python / Node) — the arm64 payload is the right one on an Apple Silicon host.
            if machine in x64 and _darwin_translated():
                return "darwin-arm64"
            if machine in arm64:
                return "darwin-arm64"
            if machine in x64:
                return "darwin-x64"
            return f"darwin-{machine}"
        if sys_platform == "windows":
            # x64 Python on an ARM64 host runs under emulation and platform.machine() may say AMD64;
            # Windows exposes the native arch as PROCESSOR_ARCHITEW6432 (A0 runner-probe: "ARM64").
            if os.environ.get("PROCESSOR_ARCHITEW6432", "").lower() in arm64:
                return "win32-arm64"
            if machine in arm64:
                return "win32-arm64"
            if machine in x64:
                return "win32-x64"
            return f"win32-{machine}"
        if sys_platform == "linux":
            if machine in arm64:
                return "linux-arm64"
            if machine in x64:
                return "linux-x64"
            return f"linux-{machine}"
    return f"{sys_platform}-{machine}"


# Which payloads a release ships and what other hosts do. Locked to contracts/release_platforms.json by
# tests/test_runtime_platform_fallback.py (the wheel does not ship contracts/, hence the duplication).
SUPPORTED_PAYLOAD_PLATFORMS = ("darwin-arm64", "win32-x64", "linux-x64")
# host platform -> (payload to install, mode). Windows on ARM runs the x64 payload under Windows 11's
# x64 emulation (A0 runner-probe on windows-11-arm: x64 Temurin 17 / Node 22 / embedded CPython 3.12 run).
# NEVER darwin-x64 -> darwin-arm64: Rosetta runs x86_64 on arm64, not the reverse.
PLATFORM_FALLBACKS: dict[str, tuple[str, str]] = {"win32-arm64": ("win32-x64", "x64-emulation")}


def host_os_version() -> str:
    """Host OS version for `min_os` checks: Windows `major.minor.build`, macOS `platform.mac_ver()`, else ''."""
    try:
        if os.name == "nt":
            win = sys.getwindowsversion()  # type: ignore[attr-defined]
            return f"{win.major}.{win.minor}.{win.build}"
        if sys.platform == "darwin":
            return platform.mac_ver()[0] or ""
    except Exception:  # noqa: BLE001 - both calls practically never raise; if one does, an unknown version
        return ""  # must not block an install (an empty version makes the min_os check skip, not fail)
    return ""


def _version_tuple(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", text or "")[:3])


def _assert_min_os(min_os: Any, platform_name: str, *, host_version: str | None = None) -> None:
    """A payload that declares `min_os` (derived payloads do, v0.38.0 A2) refuses hosts older than it."""
    if not isinstance(min_os, str) or not min_os.strip():
        return
    host = host_os_version() if host_version is None else host_version
    if not host or not _version_tuple(host):
        return
    if _version_tuple(host) < _version_tuple(min_os):
        raise RuntimeInstallError(
            bilingual(
                f"本机系统版本 {host} 低于离线 runtime 载荷要求的 {min_os}。",
                f"This runtime payload needs OS version {min_os}+ but this host reports {host}.",
            ),
            code="runtime.install_os_too_old",
            details={
                "platform": platform_name,
                "min_os": min_os,
                "host_os": host,
                "next_action": "升级操作系统，或走网关模式（HOROSA_SERVER_ROOT / HOROSA_CHART_SERVER_ROOT 指向一台受支持的机器）。",
                "agent_recovery": {
                    "must_ask_user": False,
                    "prompt_to_user": f"本机系统版本 {host} 低于离线 runtime 要求的 {min_os}，无法安装；可升级系统或走网关模式。",
                },
            },
        )

def _windows_long_paths_enabled() -> bool:
    """注册表里的 LongPathsEnabled。读不到就当没开（保守，宁可多给一次提示）。读法在 winpaths（报告路径也用它）。"""
    from horosa_skill import winpaths

    return winpaths.long_paths_enabled()


_SMART_APP_CONTROL_STATES = {0: "off", 1: "on", 2: "evaluation"}


def smart_app_control_state() -> str | None:
    """`--entry auto` 与 doctor 读的入口（测试会话把它钉成 None，见 tests/conftest.py）；真读注册表见下。"""
    return read_smart_app_control_state()


def read_smart_app_control_state() -> str | None:
    """Windows 11 Smart App Control：`on` / `evaluation` / `off`；非 Windows 或读不到（Windows 10、无此键）返回 None。

    注册表 `HKLM\\SYSTEM\\CurrentControlSet\\Control\\CI\\Policy` 的 `VerifiedAndReputablePolicyState`（0 关 / 1 开 / 2 评估）。
    `on` 时没有签名也没有云端信誉的程序会被拒绝执行——uv 现生成的 `Scripts\\*.exe` 就属于这类（os error 4551），
    所以 `client config` / `setup` 的 `--entry auto` 据此改写成 `python -m horosa_skill`。
    """
    if os.name != "nt":
        return None
    try:
        import winreg  # type: ignore[import-not-found]

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\CI\Policy") as key:
            value, _ = winreg.QueryValueEx(key, "VerifiedAndReputablePolicyState")
    except Exception:  # noqa: BLE001 - 读不到 = 不知道，按缺省入口走（探针，None 即答案；已进 silent_degrade 基线）
        return None
    return smart_app_control_label(value)


def smart_app_control_label(value: Any) -> str | None:
    """注册表原值 → `on` / `evaluation` / `off`；认不出的值返回 None（不猜）。"""
    try:
        return _SMART_APP_CONTROL_STATES.get(int(value))
    except (TypeError, ValueError):
        return None


# 安装临时目录与 doctor 的长路径余量估算共用这几个常量（tests/test_doctor_machine_conditions.py 锁步）。
_INSTALL_TEMP_PREFIX = ".hi-"
_INSTALL_EXTRACT_DIRNAME = "x"
INSTALL_TEMP_OWNER = ".owner"  # `.hi-*` 里记属主 pid：被杀的 install 留下的目录要能和正在跑的分开
_INSTALL_TEMP_MAX_AGE_SECONDS = 6 * 3600.0  # 属主「活着」但目录这么老：pid 被回收了（解压只要分钟级，下载不在这个目录里）
_INSTALL_TEMP_UNMARKED_AGE_SECONDS = 3600.0  # 没有属主标记：老版本留下的，或刚建还没写
# `<root>/.hi-XXXXXXXX/x/` — tempfile 随机后缀 8 个字符
_INSTALL_TEMP_OVERHEAD = len(_INSTALL_TEMP_PREFIX) + 8 + 1 + len(_INSTALL_EXTRACT_DIRNAME) + 1
# 载荷里最深的条目（含 `runtime-payload/` 前缀）。v0.38.0 darwin 载荷**实测** 179
# （…/site-packages/streamlit/.agents/skills/developing-with-streamlit/assets/templates/apps/dashboard-seattle-weather/streamlit_app.py），
# Windows 树还短约 7。此前写 200：默认根 `C:\Users\<user>\AppData\Local\Horosa\runtime`（38 + 用户名长度）
# 在用户名 ≥ 6 字符时被 doctor 报成 headroom -1 / ok:false，让人去搬一个其实装得下的 runtime。
# scripts/verify_runtime_release.py 双向锁它：真实最长条目 ≤ 本值，且本值 − 实测 ≤ 8（不许再高估）。
PAYLOAD_LONGEST_ENTRY_CHARS = 180
WINDOWS_PATH_LIMIT = 259


def _release_version_tuple(text: str | None) -> tuple[int, ...] | None:
    """发布版本号 → 数字段元组（不截断到三段，`+local` 后缀忽略）；解析不出返回 None。`_version_tuple` 是 OS 版本用的三段版。"""
    if not text:
        return None
    parts = re.findall(r"\d+", str(text).split("+", 1)[0])
    return tuple(int(p) for p in parts) if parts else None


def version_is_newer(latest: str | None, installed: str | None) -> bool | None:
    """`latest` 是否比 `installed` 新；任一边解析不出数字段返回 None（不知道 ≠ 最新）。"""
    a, b = _release_version_tuple(latest), _release_version_tuple(installed)
    if a is None or b is None:
        return None
    return a > b


def _host_is_windows() -> bool:
    return os.name == "nt"


def windows_ansi_code_page() -> int | None:
    """Windows 的系统 ANSI 代码页（GetACP）；非 Windows 或查不到返回 None。"""
    if not _host_is_windows():
        return None
    try:
        import ctypes

        return int(ctypes.windll.kernel32.GetACP())  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001 - 只用于报告，查不到不影响判定
        return None


def windows_runtime_path_ok(path: Path | str) -> bool:
    """Windows：runtime 根必须是**纯 ASCII**（v0.38.1，draft 真机矩阵三轮实证）。

    随包的两个原生组件都用窄字符 API 碰文件系统：
      · JDK 17 的 java.exe 用 GetModuleFileNameA 找自己的 java.dll、用 GetCommandLineA 读参数——系统 ANSI 代码页表示不了的字符变 `?`
        （en-US runner 上的「horosa 测试 lane」：`Unable to access jarfile …??…` → `could not find java.dll`）；
      · Swiss Ephemeris（pyswisseph → C `fopen`）拿到的是 **UTF-8 编码**的星历目录，而 Windows 的 fopen 按 ANSI 代码页解字节——
        **任何**非 ASCII 字符都对不上，哪怕代码页能表示（「horosa lane é」下 Java 起来了，Chiron 星历打不开 → `KeyError: 'Chiron'` →
        29 个 chart 族测试报误导性的 `tool.backend_param_error`）。所以中文系统（cp936）上的中文用户名同样中招。
    Python / Node / PowerShell / JVM 内部文件 IO 走 Unicode API，不受影响；只有这两处决定了规则只能是「纯 ASCII」。
    """
    return str(path).isascii()


def data_privacy_report(settings: Any) -> dict[str, Any]:
    """数据目录与记忆库对本机其他用户是否可读（审计 O-05）。存档里是姓名、出生时刻地点、问题与 AI 解读；目录 0755 / 库 0644 时
    同机别的账户都读得到（报告则是 0600，两边不一致）。只报不改：已有目录的权限是用户的（容器卷上别的进程可能要读），修复命令交给用户。
    不进 issues（不让 doctor 因此 ok:false）；Windows 用户 profile 的 ACL 继承，不查。"""
    if os.name == "nt":
        return {"checked": False, "reason": "windows_acl", "flagged": [], "fix": None}
    flagged: list[dict[str, Any]] = []
    for label, path in (("data_dir", Path(settings.data_dir)), ("memory_db", Path(settings.db_path))):
        try:
            mode = stat.S_IMODE(path.stat().st_mode)
        except OSError:
            continue
        if mode & 0o077:
            flagged.append({"what": label, "path": str(path), "mode": oct(mode)})
    data_dir = Path(settings.data_dir)
    return {
        "checked": True,
        "readable_by_others": bool(flagged),
        "flagged": flagged,
        "fix": f"chmod 700 '{data_dir}'" if flagged else None,
        "note": ("数据目录 / 记忆库对本机其他用户可读：存档里有姓名、出生时刻地点与解读。单人机器建议 chmod 700；"
                 "容器卷上要给别的进程读的部署请保留。" if flagged else None),
    }


def windows_path_report(runtime_root: Path) -> dict[str, Any] | None:
    """doctor.windows：长路径开关 + 按最深载荷条目估的余量（负数 = install 会以 runtime.install_long_path 拒绝）
    + runtime 根是否纯 ASCII（否 = install 以 runtime.path_not_ascii 拒绝，doctor 报 windows:runtime_root_not_ascii）。"""
    if os.name != "nt":
        return None
    enabled = _windows_long_paths_enabled()
    root_length = len(str(runtime_root))
    projected = root_length + 1 + _INSTALL_TEMP_OVERHEAD + PAYLOAD_LONGEST_ENTRY_CHARS
    headroom = WINDOWS_PATH_LIMIT - projected
    ascii_ok = windows_runtime_path_ok(runtime_root)
    app_control = smart_app_control_state()
    return {
        "long_paths_enabled": enabled,
        "runtime_root_length": root_length,
        "projected_deepest_path": projected,
        "limit": WINDOWS_PATH_LIMIT,
        "headroom_chars": None if enabled else headroom,
        "ok": enabled or headroom >= 0,
        "fix": None if (enabled or headroom >= 0) else (
            "设 HOROSA_RUNTIME_ROOT=C:\\horosa（更短的路径），或开启注册表 LongPathsEnabled=1 后重启。"
        ),
        "ansi_code_page": windows_ansi_code_page(),
        "runtime_root_ascii": ascii_ok,
        "path_fix": None if ascii_ok else (
            "`setx HOROSA_RUNTIME_ROOT C:\\horosa`（纯英文路径），新开终端并重启 AI 客户端后重跑 install / setup。"
        ),
        "smart_app_control": app_control,
        "app_control_note": None if app_control != "on" else (
            "Smart App Control 已开启：uv 现生成的 horosa-skill.exe 可能被拦（os error 4551）。`setup` / `client config` "
            "缺省（--entry auto）已改写成 `python -m horosa_skill`；手写的配置照此改即可，不必关闭 Smart App Control。"
        ),
    }


def _platform_dead_end_advice(platform_name: str) -> dict[str, Any]:
    """没有原生载荷时给出真正的出路，而不是把人卡在「不支持」四个字上。

    🔴 之前这条错误只说「manifest 里没有这个平台」。Intel Mac 与 Linux 用户由此以为是发布疏漏，
    于是反复重试、或去下载 arm64 包（在 Rosetta 下起不来：嵌入式 JDK/Python 是原生二进制）。
    离线载荷只发 darwin-arm64 / win32-x64 / linux-x64（自 v0.56.0）—— 但**网关模式**在任何平台上都可用：Python 包
    本身跨平台，把 HOROSA_SERVER_ROOT / HOROSA_CHART_SERVER_ROOT 指向一台装了 runtime 的机器即可。
    """
    gateway = bilingual(
        "网关模式：在一台受支持的机器（darwin-arm64 / win32-x64 / linux-x64）上跑 runtime，本机只装 Python 包，"
        "设 HOROSA_SERVER_ROOT 与 HOROSA_CHART_SERVER_ROOT 指过去即可（外部模式，本机不启动任何服务）。",
        "Gateway mode: run the runtime on a supported machine (darwin-arm64 / win32-x64 / linux-x64), install only the "
        "Python package here, and point HOROSA_SERVER_ROOT / HOROSA_CHART_SERVER_ROOT at it "
        "(external mode: nothing is started locally).",
    )
    if platform_name.startswith("darwin-x64"):
        reason = bilingual(
            "Intel Mac 没有原生离线载荷（本轮明确不做 x86_64 载荷）；arm64 那份**不能**在 Rosetta 下跑"
            "（内含的 JDK 与 Python 是原生 arm64 二进制）。",
            "Intel Macs have no native offline payload (x86_64 is deliberately not built); the arm64 payload "
            "cannot run under Rosetta (its embedded JDK and Python are native arm64 binaries).",
        )
    elif platform_name.startswith("linux"):
        # linux-x64 itself ships a payload since v0.56.0 (platform_has_payload), so only other Linux CPUs land here.
        reason = bilingual(
            "Linux 只发布 x64 载荷（glibc 2.28+，自 v0.56.0）；本机的 CPU 架构没有离线载荷，请走网关模式。",
            "Linux ships an x64 payload only (glibc 2.28+, since v0.56.0); this CPU architecture has no offline payload — use gateway mode.",
        )
    elif platform_name.startswith("win32-arm64"):
        reason = bilingual(
            "Windows on ARM 会自动安装 x64 载荷走 Windows 11 的 x64 仿真——走到这里说明清单里连 win32-x64 "
            "都没有（发布不完整），请稍后重试或换一个清单 URL。",
            "Windows on ARM normally installs the x64 payload under Windows 11 x64 emulation; reaching this "
            "error means the manifest lacks even win32-x64 (incomplete release) — retry later or use another manifest URL.",
        )
    else:
        reason = bilingual(
            f"平台 `{platform_name}` 没有发布载荷。",
            f"No payload is published for platform `{platform_name}`.",
        )
    confirm = bilingual(
        "`horosa-skill doctor --explain` 会给出本机的平台判定（platform_supported）与同样的出路。",
        "`horosa-skill doctor --explain` prints this platform verdict (platform_supported) and the same way out.",
    )
    return {
        "reason": reason,
        "next_action": f"{gateway} {confirm}",
        "agent_recovery": {
            "must_ask_user": False,
            "prompt_to_user": f"{reason} {gateway} {confirm}",
            "commands": ["horosa-skill doctor --explain"],
        },
    }


# E-12（surface 批）：setup 在「本平台没有载荷」时跳过安装并给同一条出路——公开名供 surfaces 层用（tests/test_layering.py）。
def platform_dead_end_advice(platform_name: str) -> dict[str, Any]:
    return _platform_dead_end_advice(platform_name)


def platform_has_payload(platform_name: str | None = None) -> bool:
    """这个宿主平台能不能装到离线载荷（原生或经 PLATFORM_FALLBACKS 仿真）。"""
    key = platform_name or _platform_key()
    return key in SUPPORTED_PAYLOAD_PLATFORMS or key in PLATFORM_FALLBACKS


def _version_key(text: str) -> tuple:
    """「0.50.1」→ (0, 50, 1)；带后缀的段按数字前缀比（0.50.1rc1 → 0.50.1），读不出的段当 0。"""
    import re as _re

    parts = []
    for piece in str(text).lstrip("v").split("."):
        match = _re.match(r"\d+", piece)
        parts.append(int(match.group(0)) if match else 0)
    return tuple(parts)
