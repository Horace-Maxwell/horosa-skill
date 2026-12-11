"""linux-x64 payload (v0.56.0): the launchers and builder the release pipeline's build-linux job runs.

Guards the three Linux-only traps found while bringing the payload up on real hardware (docs/LESSONS.md v0.56.0):
* the macOS launcher cannot be reused — `netstat -anv` column layout and `stat -f%z` are BSD-only, so port and log-size
  checks silently misread on Linux; the Linux launchers use `ss` with a /proc/net/tcp fallback;
* pid ownership must be proven through /proc/<pid>/exe before any kill (never the desktop app on :8899 / :9999);
* native sdists (pyswisseph / sxtwl) built with the host gcc inherit the build host's glibc (2.38+ symbols on a current
  Ubuntu) — the builder compiles them with zig cc against glibc 2.28 and audits every ELF against that floor.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

PKG = Path(__file__).resolve().parents[1]
TEMPLATES = PKG / "scripts" / "runtime_templates" / "linux"
BUILDER = PKG / "scripts" / "build_runtime_release_linux.py"
CONTRACT = json.loads((PKG / "contracts" / "release_platforms.json").read_text(encoding="utf-8"))
TOOLCHAIN = json.loads((PKG / "contracts" / "runtime_toolchain.json").read_text(encoding="utf-8"))


def _read(name: str) -> str:
    return (TEMPLATES / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", ["start_horosa_local.sh", "stop_horosa_local.sh"])
def test_launchers_are_posix_sh_without_bsd_only_tools(name: str) -> None:
    text = _read(name)
    assert text.startswith("#!/usr/bin/env bash\n") or text.startswith("#!/bin/bash\n"), name
    assert "\r\n" not in text, "CRLF breaks the shebang on Linux"
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    for bsd_only in ("netstat -anv", "stat -f%z", "stat -f %z", "lsof -nP"):
        assert bsd_only not in code, f"{name} uses BSD-only `{bsd_only}`"


def test_start_uses_ss_with_a_proc_fallback_and_refuses_busy_ports() -> None:
    text = _read("start_horosa_local.sh")
    assert "ss -Hltn" in text and "/proc/net/tcp" in text
    assert "exit 3" in text, "a busy port is exit 3, same contract as the Windows launcher"
    assert "HOROSA_CHART_PORT" in text and "HOROSA_SERVER_PORT" in text
    assert "services are ready." in text and "degraded: chart-only" in text
    assert "--server.address=127.0.0.1" in text


@pytest.mark.parametrize("name", ["start_horosa_local.sh", "stop_horosa_local.sh"])
def test_kills_only_pids_whose_exe_is_our_runtime(name: str) -> None:
    text = _read(name)
    assert "/proc/${pid}/exe" in text
    for line in text.splitlines():
        if re.search(r"\bkill\b", line) and not line.lstrip().startswith("#"):
            assert "pkill" not in line and "killall" not in line, line
            assert ":9999" not in line and ":8899" not in line, line


def test_launchers_parse_under_bash() -> None:
    bash = shutil.which("bash")
    if not bash:
        pytest.skip("[host] bash not available")
    for name in ("start_horosa_local.sh", "stop_horosa_local.sh"):
        subprocess.run([bash, "-n", str(TEMPLATES / name)], check=True)


def test_builder_targets_the_contract_glibc_floor_with_zig() -> None:
    text = BUILDER.read_text(encoding="utf-8")
    floor = CONTRACT["platforms"]["linux-x64"]["min_glibc"]
    assert TOOLCHAIN["platforms"]["linux-x64"]["min_glibc"] == floor
    major, minor = floor.split(".")
    assert f"GLIBC_FLOOR = ({major}, {minor})" in text
    assert '"-target x86_64-linux-gnu.%d.%d" % GLIBC_FLOOR' in text, "the zig target is derived from the floor constant"
    assert "def audit_glibc" in text, "every ELF in the payload is checked against the floor"
    assert 'PLATFORM_KEY = "linux-x64"' in text
    assert CONTRACT["platforms"]["linux-x64"]["asset"] == "horosa-runtime-linux-x64-v{version}.tar.gz"
