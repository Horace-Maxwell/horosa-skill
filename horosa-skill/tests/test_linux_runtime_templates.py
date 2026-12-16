"""linux-x64 payload (v0.56.0): the launchers and builder the release pipeline's build-linux job runs.

Guards the three Linux-only traps found while bringing the payload up on real hardware (docs/LESSONS.md v0.56.0):
* the macOS launcher cannot be reused — `netstat -anv` column layout and `stat -f%z` are BSD-only, so port and log-size
  checks silently misread on Linux; the Linux launchers use `ss` with a /proc/net/tcp fallback;
* pid ownership must be proven through /proc/<pid>/exe before any kill (never the desktop app on :8899 / :9999);
* native sdists (pyswisseph / sxtwl) built with the host gcc inherit the build host's glibc (2.38+ symbols on a current
  Ubuntu) — the builder compiles them with zig cc against glibc 2.28 and audits every ELF against that floor.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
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


def test_sdist_builds_cannot_see_the_build_box_libraries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """release-runtime 49637698186: the runner's libsqlite3-dev made pyswisseph skip its bundled sqlite3 and the build failed."""
    monkeypatch.syspath_prepend(str(BUILDER.parent))
    spec = importlib.util.spec_from_file_location("linux_builder_under_test", BUILDER)
    assert spec and spec.loader
    builder = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, builder)
    spec.loader.exec_module(builder)

    prefix = tmp_path / "build-python"
    zig = prefix / "lib" / "python3.12" / "site-packages" / "ziglang" / "zig"
    zig.parent.mkdir(parents=True)
    zig.touch()
    system_pc = tmp_path / "pkgconfig"
    system_pc.mkdir()
    (system_pc / "sqlite3.pc").write_text("Name: s\nDescription: s\nVersion: 1\nLibs: -lsqlite3\nCflags:\n", encoding="utf-8")
    monkeypatch.setenv("PKG_CONFIG_PATH", str(system_pc))
    monkeypatch.setenv("PKG_CONFIG_LIBDIR", str(system_pc))

    env = builder.sdist_build_env(prefix / "bin" / "python3")
    assert "PKG_CONFIG_PATH" not in env
    assert not Path(env["PKG_CONFIG_LIBDIR"]).exists()
    # Windows: `which` finds a pkg-config.BAT that CreateProcess cannot start by bare name; the builder only runs on Linux.
    if os.name != "nt" and shutil.which("pkg-config"):
        query = ["pkg-config", "--libs-only-l", "sqlite3"]
        assert subprocess.run(query, env=dict(os.environ), capture_output=True).returncode == 0, "the fixture .pc is visible"
        assert subprocess.run(query, env=env, capture_output=True).returncode != 0, "the build env must hide it"
