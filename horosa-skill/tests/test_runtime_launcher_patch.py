"""mac 启动器补丁器的孪生测试。

要防的 bug：上游 `reclaim_stale_port` 按**命令行子串**（`webchartsrv` / `astrostudyboot`）
`kill -9` 端口持有者——星阙桌面端跑的正是这两个镜像。上游注释写着「绝不误杀第三方」，
但那句话只有在「只有我们用这两个名字」时才成立，而事实不是。

注意时序：v0.36.0 随包出货的那版启动器（606 行）用 lsof 探测后**拒绝**，没有 kill 路径；
误杀代码在更新的上游版本里，**下次重建 runtime 载荷时才会随包出货**。补丁器因此必须
「有危险构造才打、没有就一字不改」——否则会把当前安全的老版本改坏。

上游 359773e4 起 reclaim_stale_port 自己先比本安装根（ROOT）再杀；补丁器两种写法都认，旧 runtime 仍靠它。
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from horosa_skill.config import Settings
from horosa_skill.errors import RuntimeInstallError
from horosa_skill.runtime.manager import HorosaRuntimeManager

PKG_ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = PKG_ROOT.parent / "vendor/runtime-source/Horosa-Web/start_horosa_local.sh"

# Resolve bash to an ABSOLUTE path once, at import time (before the suite loads the box up). The three
# tests below spawn bash to validate the patched launcher; spawning it as the bare name "bash" forces a
# per-call PATH search, and on a saturated Windows box (this suite + a runtime lane + AV all churning
# processes) that search transiently loses the race and CreateProcess raises WinError 2
# (ERROR_FILE_NOT_FOUND) even though Git bash is right there on PATH — a flaky red during release
# verification. An absolute path skips the search entirely. It also lets the module skip cleanly where
# bash is genuinely absent instead of erroring mid-test.
BASH = shutil.which("bash")

pytestmark = pytest.mark.skipif(
    not UPSTREAM.is_file() or not BASH,
    reason="[upstream-checkout] vendor/runtime-source 是 gitignored 的本地构建输入；CI 上没有它（preflight 会跑这条）。另需 bash（mac/维护机有，纯 Windows runner 无）",
)


@pytest.fixture()
def manager(tmp_path: Path) -> HorosaRuntimeManager:
    return HorosaRuntimeManager(Settings(runtime_root=tmp_path / "runtime"))


@pytest.fixture()
def patched(manager: HorosaRuntimeManager, tmp_path: Path) -> str:
    script = tmp_path / "start_horosa_local.sh"
    shutil.copy2(UPSTREAM, script)
    assert manager._patch_mac_launcher(script) is True
    return script.read_text(encoding="utf-8")


def test_every_kill_is_guarded_by_ownership(patched: str) -> None:
    """reclaim_stale_port 里的 kill -9 之前必须先确认这个 pid 是我们这套安装的。"""
    body_start = patched.index("reclaim_stale_port() {")
    body = patched[body_start : patched.index("\n}\n", body_start)]
    assert "horosa_owns_pid" in body
    assert body.index("horosa_owns_pid") < body.index("kill -9"), "守卫必须在 kill 之前"


def test_root_marker_covers_every_jvm_launch(patched: str) -> None:
    """exploded 模式下 java 的 argv 是 `java -cp . JarLauncher`，不含 ROOT。

    少标一处 = 有一条启动路径判不出归属 → 那条路径上的进程会被当成外来者（或反过来）。
    """
    owners = patched.count("-Dhorosa.runtime.owner=")
    roots = patched.count('-Dhorosa.runtime.root="${ROOT}"')
    assert owners > 0 and roots == owners, f"root {roots} 个 ≠ owner {owners} 个"


def test_patched_script_is_valid_bash(patched: str, tmp_path: Path) -> None:
    probe = tmp_path / "probe.sh"
    probe.write_text(patched, encoding="utf-8")
    result = subprocess.run([BASH, "-n", str(probe)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_patch_is_idempotent(manager: HorosaRuntimeManager, tmp_path: Path) -> None:
    script = tmp_path / "s.sh"
    shutil.copy2(UPSTREAM, script)
    manager._patch_mac_launcher(script)
    once = script.read_text(encoding="utf-8")
    manager._patch_mac_launcher(script)
    assert script.read_text(encoding="utf-8") == once, "第二次打补丁改动了文件（每次 start 都会跑）"


def test_a_launcher_without_the_danger_is_left_untouched(manager: HorosaRuntimeManager, tmp_path: Path) -> None:
    """v0.36.0 随包那版没有 kill 路径 —— 一字都不该改。"""
    script = tmp_path / "old.sh"
    script.write_text(
        '#!/usr/bin/env bash\nset -euo pipefail\n\nROOT="$(cd "$(dirname "$0")" && pwd)"\n'
        'echo "port ${CHART_PORT} is already in use."\nexit 1\n',
        encoding="utf-8",
    )
    before = script.read_bytes()
    assert manager._patch_mac_launcher(script) is False
    assert script.read_bytes() == before


def test_anchor_drift_fails_loudly(manager: HorosaRuntimeManager, tmp_path: Path) -> None:
    """上游改了 kill 那一行的写法时必须报错。

    静默跳过等于回到误杀路径，而「补丁没打上」在日志里是看不见的 —— 这正是本仓
    「不许静默降级」那条纪律的运行时版本。
    """
    script = tmp_path / "drift.sh"
    script.write_text(
        UPSTREAM.read_text(encoding="utf-8").replace(
            'kill -9 "${pid}" >/dev/null 2>&1 && killed=1', 'kill -TERM "${pid}" && killed=1'
        ),
        encoding="utf-8",
    )
    with pytest.raises(RuntimeInstallError) as excinfo:
        manager._patch_mac_launcher(script)
    assert excinfo.value.code == "runtime.launcher_patch_anchor_missing"
    assert "next_action" in excinfo.value.details


# 上游 ≤ v3.16.1 的写法（已装出去的 runtime 仍是它）：按命令行子串杀，不看是不是自己这套安装。
_LEGACY_RECLAIM = """#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
reclaim_stale_port() {
  local port="$1" tag="$2" pids pid cmd killed=0
  port_listening "${port}" || return 0
  pids="$(netstat -anv -p tcp 2>/dev/null | awk -v port="${port}" '$6 == "LISTEN" && $4 ~ ("[.:]" port "$") { print $11 }' | sort -u)"
  for pid in ${pids}; do
    cmd="$(ps -p "${pid}" -o command= 2>/dev/null | tr 'A-Z' 'a-z')"
    case "${cmd}" in
      *"${tag}"*)
        diag_log "reclaiming stale ${tag} pid=${pid} on port ${port}"
        kill -9 "${pid}" >/dev/null 2>&1 && killed=1 ;;
    esac
  done
  port_listening "${port}" && return 1 || return 0
}

java -Dhorosa.runtime.owner=horosa-desktop -jar x.jar
"""


def _reclaim_kills(script: Path, tmp_path: Path, command_line: str, *, owned: bool | None = None) -> tuple[str, str]:
    """真跑脚本里的 reclaim_stale_port（netstat / ps / kill 打桩，set -u 照开），返回 (被杀的 pid, 诊断日志)。
    owned 给了就把补丁加的归属判断换成这个答案。"""
    text = script.read_text(encoding="utf-8")
    start = text.index("reclaim_stale_port() {")
    body = text[start : text.index("\n}\n", start) + 3]
    helper = ""
    if "horosa_owns_pid() {" in text:
        h = text.index("horosa_owns_pid() {")
        helper = text[h : text.index("\n}\n", h) + 3]
    if owned is not None:
        helper = f"horosa_owns_pid() {{ return {0 if owned else 1}; }}\n"
    killed = tmp_path / "killed.txt"
    killed.write_text("", encoding="utf-8")
    harness = tmp_path / "harness.sh"
    harness.write_text(
        "set -euo pipefail\nROOT=/opt/horosa-skill/runtime\n"
        "port_listening() { return 0; }\nsleep() { :; }\ndiag_log() { echo \"LOG $*\"; }\n"
        "netstat() { echo 'tcp4 0 0 127.0.0.1.8899 *.* LISTEN 1 1 1 1 4242'; }\n"
        f"ps() {{ echo '{command_line}'; }}\n"
        f"kill() {{ echo \"$2\" >> '{killed}'; }}\n"
        + helper + body + "reclaim_stale_port 8899 'webchartsrv' || true\n", encoding="utf-8")
    result = subprocess.run([BASH, str(harness)], capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 0, result.stderr
    return killed.read_text(encoding="utf-8").strip(), result.stdout + result.stderr


@pytest.mark.parametrize("shape", ["legacy", "vendored"])
def test_patched_reclaim_spares_other_installs_and_still_clears_its_own(manager: HorosaRuntimeManager, tmp_path: Path, shape: str) -> None:
    """两种上游写法打完补丁后行为一致：桌面端那份不杀、本安装的残留照杀，`set -u` 下不崩。
    新写法里上游自己先比 ROOT，补丁的拒绝分支平时走不到，所以单独让归属判断答「不是」再跑一次：不杀、照常返回。
    负向对照（都实跑过）：补丁只认旧写法 → vendored 这行报 anchor_missing；拒绝分支的文案引用新写法里没有的 `${tag}` → set -u 退出，vendored 这行红。"""
    script = tmp_path / "start.sh"
    script.write_text(_LEGACY_RECLAIM if shape == "legacy" else UPSTREAM.read_text(encoding="utf-8"), encoding="utf-8")
    assert manager._patch_mac_launcher(script) is True
    desktop = "/Applications/Other.app/python /Applications/Other.app/webchartsrv.py"
    assert _reclaim_kills(script, tmp_path, desktop)[0] == ""
    ours = "/opt/horosa-skill/runtime/python /opt/horosa-skill/runtime/webchartsrv.py"
    assert _reclaim_kills(script, tmp_path, ours)[0] == "4242"
    killed, log = _reclaim_kills(script, tmp_path, ours, owned=False)
    assert killed == "" and "is NOT ours; refusing to kill" in log


def test_the_legacy_launcher_really_kills_by_name(tmp_path: Path) -> None:
    """未打补丁的旧写法对另一份安装也下手 —— 已装出去的 runtime 还是它，所以补丁器不能退休。
    上游 359773e4 起自己先比 ROOT；等最低支持的 runtime 都带那版脚本时再删补丁器（连同本文件与 LESSONS 条目）。"""
    script = tmp_path / "start.sh"
    script.write_text(_LEGACY_RECLAIM, encoding="utf-8")
    desktop = "/Applications/Other.app/python /Applications/Other.app/webchartsrv.py"
    assert _reclaim_kills(script, tmp_path, desktop)[0] == "4242"
    raw = UPSTREAM.read_text(encoding="utf-8")
    start = raw.index("reclaim_stale_port() {")
    assert 'grep -Fq "${ROOT}"' in raw[start : raw.index("\n}\n", start)]


# --- v0.38.0 B1: the patch must survive a runtime root with spaces ----------------------------------

_ROOT_MARK = re.compile(r'-Dhorosa\.runtime\.root="\$\{ROOT\}"')


def test_root_marker_is_always_its_own_word(patched: str) -> None:
    """`-Dhorosa.runtime.root="${ROOT}"` must sit between whitespace so a spaced ROOT stays ONE argv token."""
    total = len(_ROOT_MARK.findall(patched))
    assert total >= 1
    delimited = len(re.findall(r'(?<=\s)-Dhorosa\.runtime\.root="\$\{ROOT\}"(?=\s|\\|$)', patched, re.M))
    assert delimited == total, "a root marker glued to a neighbour would split or merge under a spaced ROOT"


def test_root_marker_expands_to_one_token_with_a_spaced_root(tmp_path: Path) -> None:
    script = tmp_path / "expand.sh"
    script.write_text(
        'ROOT="/tmp/a b"\n'
        'args=( -Dhorosa.runtime.owner=x -Dhorosa.runtime.root="${ROOT}" )\n'
        'printf "%s\\n" "${args[@]}"\n',
        encoding="utf-8",
    )
    out = subprocess.run([BASH, str(script)], capture_output=True, text=True, check=True).stdout.splitlines()
    assert out == ["-Dhorosa.runtime.owner=x", "-Dhorosa.runtime.root=/tmp/a b"]


def test_owns_pid_helper_matches_a_spaced_root(patched: str, tmp_path: Path) -> None:
    """The injected horosa_owns_pid must recognise our processes when ROOT contains a space."""
    start = patched.index("horosa_owns_pid() {")
    helper = patched[start : patched.index("\n}\n", start) + 3]
    harness = tmp_path / "owns.sh"
    harness.write_text(
        'ROOT="/tmp/a b/runtime/current"\n'
        'ps() { echo "${FAKE_CMD}"; }\n'
        + helper
        + '\nif horosa_owns_pid 4242; then echo OURS; else echo FOREIGN; fi\n',
        encoding="utf-8",
    )
    def verdict(cmd: str) -> str:
        return subprocess.run([BASH, str(harness)], capture_output=True, text=True, check=True,
                              env={"FAKE_CMD": cmd, "PATH": "/usr/bin:/bin"}).stdout.strip()
    assert verdict("java -Dhorosa.runtime.root=/tmp/a b/runtime/current -cp . JarLauncher") == "OURS"
    assert verdict("python3 /tmp/a b/runtime/current/Horosa-Web/astropy/websrv/webchartsrv.py") == "OURS"
    assert verdict("java -Dhorosa.runtime.root=/tmp/other/runtime/current -cp . JarLauncher") == "FOREIGN"
    assert verdict("python3 -m http.server 8899") == "FOREIGN"
