"""verify_runtime_live.py 的纯函数（v0.38.0 A5）：矩阵 lane 的判据必须本身可测——负向对照各一。"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("verify_runtime_live", PKG_ROOT / "scripts" / "verify_runtime_live.py")
live = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(live)


def _envelope(**overrides):
    base = {
        "ok": True,
        "data": {
            "export_snapshot": {"sections": [{"title": "起盘信息", "body": "…"}], "missing_selected_sections": []},
            "technique_card": {"compute": {"matches_declaration": True, "declared_engines": ["java"], "measured": "java"}},
        },
    }
    base.update(overrides)
    return base


def test_engine_result_accepts_a_healthy_envelope() -> None:
    assert live.check_engine_result("nongli_time", _envelope()) == []


def test_engine_result_rejects_failure_empty_sections_missing_sections_and_engine_mismatch() -> None:
    assert live.check_engine_result("x", _envelope(ok=False, error={"code": "tool.internal_error", "message": "boom"}))[0].startswith("x: ok=False")
    empty = _envelope(); empty["data"]["export_snapshot"]["sections"] = []
    assert any("sections is empty" in p for p in live.check_engine_result("x", empty))
    missing = _envelope(); missing["data"]["export_snapshot"]["missing_selected_sections"] = ["八宫详解"]
    assert any("missing_selected_sections" in p for p in live.check_engine_result("x", missing))
    mismatch = _envelope(); mismatch["data"]["technique_card"]["compute"]["matches_declaration"] = False
    assert any("matches_declaration=False" in p for p in live.check_engine_result("x", mismatch))
    # techniques without a declared engine set report None (chart / nongli_time / bazi_birth on a real runtime) — not a failure
    undeclared = _envelope(); undeclared["data"]["technique_card"]["compute"] = {"matches_declaration": None, "declared_engines": [], "measured": {}}
    assert live.check_engine_result("x", undeclared) == []
    no_card = _envelope(); no_card["data"].pop("technique_card")
    assert any("technique_card missing" in p for p in live.check_engine_result("x", no_card))


def test_doctor_ready_requires_both_endpoints_and_no_degrade() -> None:
    ready = {"installed": True, "platform_supported": True, "issues": [], "degraded": None,
             "endpoints": [{"label": "java_backend", "reachable": True}, {"label": "python_chart", "reachable": True}]}
    assert live.doctor_ready(ready) == []
    chart_only = dict(ready, issues=["services:java_backend_not_running"], degraded="chart_only",
                      endpoints=[{"label": "java_backend", "reachable": False}, {"label": "python_chart", "reachable": True}])
    problems = live.doctor_ready(chart_only)
    assert any("chart-only is a failure" in p for p in problems) and any("java_backend not reachable" in p for p in problems)
    assert "not installed" in live.doctor_ready({"installed": False, "issues": [], "endpoints": []})


def test_forbidden_skips_catch_live_gates_that_never_ran() -> None:
    output = (
        "SKIPPED [12] tests/test_local_js_tools.py:94: [no-runtime] live gates only run against an explicitly named instance — export …\n"
        "SKIPPED [1] tests/test_ports.py:10: [platform] powershell.exe not on PATH\n"
        "SKIPPED [3] tests/test_local_js_tools.py:94: [no-runtime] Horosa runtime unusable — chart http://127.0.0.1:8899 (java_routes_dead)\n"
        "SKIPPED [9] tests/test_sync3131_bu.py:25: [upstream-checkout] HOROSA_SOURCE_ROOT (Horosa-Public checkout) not set\n"
        "900 passed, 25 skipped in 80.0s\n"
    )
    hits = live.forbidden_skips(output)
    assert len(hits) == 2 and all("test_local_js_tools" in h for h in hits)
    assert live.forbidden_skips("SKIPPED [1] tests/test_ports.py:10: [platform] powershell.exe not on PATH\n") == []


def test_live_lane_skips_are_an_allowlist_not_a_denylist() -> None:
    """C-18 #2：旧守卫是五个原因子串的黑名单，函数体里的 `pytest.skip("tieban backend unavailable")`、导入失败时的
    `mark.skip("test_local_js_tools gate unavailable")` 都不在名单上 → lane 绿着没测 runtime。现在只放行白名单里的标签；
    没标签、未知标签一律算没测。负向对照：换回黑名单写法，下面两行都放行（实跑过）。"""
    for line in (
        "SKIPPED [5] tests/test_live_shenshu_gender.py:25: tieban backend unavailable: transport.http_error",
        "SKIPPED [2] tests/test_sync3131_mingli.py:299: test_local_js_tools gate unavailable",
        "SKIPPED [1] tests/test_x.py:3: [made-up] whatever",
        "SKIPPED [1] tests/test_x.py:3: version-skew without brackets",
    ):
        assert live.forbidden_skips(line + "\n") == [line], line
    # 文件位置带不带行号都认（pytest 对 skipif 标记报函数行，对模块级报文件）
    assert live.forbidden_skips("SKIPPED [1] tests/test_x.py: [opt-in] set HOROSA_JEV_LIVE=1\n") == []


def test_live_lane_allowlist_is_in_lockstep_with_the_test_suite_tags() -> None:
    import skips

    assert live.LIVE_LANE_ALLOWED_SKIP_TAGS == skips.LIVE_LANE_ALLOWED
    assert "no-runtime" in skips.TAGS and "no-runtime" not in live.LIVE_LANE_ALLOWED_SKIP_TAGS


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("905 passed, 72 skipped, 1 warning in 87.11s (0:01:27)", {"passed": 905, "failed": 0, "error": 0, "skipped": 72}),
        ("2 failed, 900 passed, 3 skipped in 10s", {"passed": 900, "failed": 2, "error": 0, "skipped": 3}),
        ("1 error, 5 passed in 1s", {"passed": 5, "failed": 0, "error": 1, "skipped": 0}),
        ("no summary here", {"passed": 0, "failed": 0, "error": 0, "skipped": 0}),
    ],
)
def test_pytest_summary_parses_the_final_line(line: str, expected: dict) -> None:
    assert live.pytest_summary("noise\n" + line + "\n") == expected


def test_localize_manifest_points_urls_at_local_archives_and_keeps_hashes(tmp_path: Path) -> None:
    (tmp_path / "horosa-runtime-darwin-arm64-v1.tar.gz").write_bytes(b"a")
    (tmp_path / "horosa-runtime-win32-x64-v1.zip").write_bytes(b"b")
    manifest = {"version": "1", "platforms": {
        "darwin-arm64": {"url": "https://github.com/x/y/releases/download/v1/horosa-runtime-darwin-arm64-v1.tar.gz", "sha256": "aa", "size": 1},
        "win32-x64": {"url": "https://github.com/x/y/releases/download/v1/horosa-runtime-win32-x64-v1.zip", "sha256": "bb", "size": 1},
    }}
    localized = live.localize_manifest(manifest, tmp_path)
    assert localized["platforms"]["darwin-arm64"]["url"].startswith("file://")
    assert localized["platforms"]["darwin-arm64"]["sha256"] == "aa" and localized["platforms"]["win32-x64"]["size"] == 1
    assert manifest["platforms"]["darwin-arm64"]["url"].startswith("https://"), "input untouched"
    (tmp_path / "horosa-runtime-win32-x64-v1.zip").unlink()
    with pytest.raises(FileNotFoundError):
        live.localize_manifest(manifest, tmp_path)


def test_engine_cases_carry_the_gate_confirmation_and_cover_three_engine_families() -> None:
    assert set(live.ENGINE_CASES) == {"chart", "qimen", "nongli_time", "bazi_birth"}
    assert live.CONFIRM["agent_confirmed_settings"] is True and live.CONFIRM["clarification_notes"]
    # v0.38.1 R17：四家 → 九家（vscode / gemini / windsurf / cline / zed 此前没有任何真机 lane 跑过 setup）；v0.41.0 → 25 家
    # （与 cli._CLIENT_NAMES 的逐项锁步在 tests/test_client_lockstep.py）
    assert {"claude-code", "codex", "cursor", "claude-desktop"} <= set(live.CLIENTS) and len(live.CLIENTS) == 25


def test_origin_of_strips_the_probe_path() -> None:
    """首跑真机矩阵：把 `…/common/time` 整个当 HOROSA_SERVER_ROOT 导出，闸门探 `…/common/time/nongli/time` → 404 → java_routes_dead。"""
    assert live.origin_of("http://127.0.0.1:9999/common/time") == "http://127.0.0.1:9999"
    assert live.origin_of("http://127.0.0.1:8899") == "http://127.0.0.1:8899"
    assert live.origin_of("") == ""


def test_failed_tests_are_kept_in_the_report() -> None:
    output = "FAILED tests/test_a.py::test_x - AssertionError\nERROR tests/test_b.py::test_y\n2 failed in 1s\n"
    assert live.failed_tests(output) == ["FAILED tests/test_a.py::test_x - AssertionError", "ERROR tests/test_b.py::test_y"]


def test_pytest_env_carries_origins_and_node_but_not_the_lane_port_overrides(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """本机 lane #3：HOROSA_LOCAL_BACKEND_PORT 漏进 pytest 进程 → `test_auto_ports_avoid_a_held_default` 的 provenance 断言红。"""
    import argparse

    monkeypatch.setenv("HOROSA_SERVER_ROOT", "http://elsewhere:1")
    args = argparse.Namespace(work_dir=str(tmp_path), runtime_root=None, data_dir=None, start_timeout=900,
                              platform=None, backend_port=19999, chart_port=18899)
    lane = live.Lane(args)
    lane.endpoints = {"java_backend": "http://127.0.0.1:19999/common/time", "python_chart": "http://127.0.0.1:18899"}
    lane.node_bin = "/x/node"
    runtime_env = lane.env()
    assert runtime_env["HOROSA_LOCAL_BACKEND_PORT"] == "19999" and "HOROSA_SERVER_ROOT" not in runtime_env
    env = lane.pytest_env()
    assert env["HOROSA_SERVER_ROOT"] == "http://127.0.0.1:19999" and env["HOROSA_CHART_SERVER_ROOT"] == "http://127.0.0.1:18899"
    assert env["HOROSA_NODE_BIN"] == "/x/node"
    assert "HOROSA_LOCAL_BACKEND_PORT" not in env and "HOROSA_LOCAL_CHART_PORT" not in env


# ---------------------------------------------------------------- v0.38.1 B3


def test_lane_covers_every_client_the_cli_knows() -> None:
    from horosa_skill.client_config.locations import _CLIENT_NAMES

    assert set(live.CLIENTS) == set(_CLIENT_NAMES) and len(live.CLIENTS) == 25  # v0.41.0：9 → 25


def test_http_probe_verdict_requires_401_421_and_the_full_surface() -> None:
    assert live.evaluate_http_probe(no_auth_status=401, bad_host_status=421, tools=116, expected_tools=116) == []
    assert live.evaluate_http_probe(no_auth_status=200, bad_host_status=421, tools=116, expected_tools=116), "无令牌放行 = 红"
    assert live.evaluate_http_probe(no_auth_status=401, bad_host_status=200, tools=116, expected_tools=116), "错 Host 放行 = 红"
    assert live.evaluate_http_probe(no_auth_status=401, bad_host_status=421, tools=11, expected_tools=116), "精简面冒充全量 = 红"
    assert live.evaluate_http_probe(no_auth_status=None, bad_host_status=None, tools=None, expected_tools=116)


def test_release_mode_install_must_record_a_real_download() -> None:
    remote = ["--manifest-url", "https://github.com/x/y/releases/download/v1/runtime-manifest.json"]
    assert live.download_problems(remote, None), "旧 lane 的空白必红"
    assert live.download_problems(remote, {"bytes": 0})
    assert live.download_problems(remote, {"bytes": 737084051, "url": "https://…", "mirror_used": False}) == []
    assert live.download_problems(["--manifest-url", "file:///tmp/lane-manifest.json"], None) == [], "artifact 模式（file://）不要求下载"
    assert live.download_problems(["--archive", "/x.tar.gz"], None) == []


def test_attached_client_is_recognised_by_a_new_registry_entry_not_by_the_popen_pid() -> None:
    """Windows 上 Popen 拿到的是 venv launcher 的 pid，登记表里是子进程 pid —— 按 pid 相等去找必然落空（负向对照）。"""
    before = {"111"}
    after = {"111": {"transport": "stdio"}, "4242": {"transport": "stdio"}}
    launcher_pid = 4000  # the Popen pid on Windows: never what `serve` registers
    assert {pid for pid in after if int(pid) == launcher_pid} == set(), "the old pid-equality lookup finds nothing"
    assert live.new_client_entries(before, after) == {"4242": {"transport": "stdio"}}
    assert live.new_client_entries(set(after), after) == {}


def _lane(tmp_path: Path, work: str):
    import argparse

    args = argparse.Namespace(work_dir=str(tmp_path / work), runtime_root=None, data_dir=None, start_timeout=900,
                              backend_port=19999, chart_port=18899, platform=None, archive=None, assets_dir=None,
                              manifest_url=None, expect_payload_platform=None, expect_emulated=False, skip_pytest=True, pytest_args=[])
    return live.Lane(args)


def test_non_ascii_root_refusal_step_requires_the_refusal_code(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Windows 专属步骤：中文 runtime 根下 install 必须以 runtime.path_not_ascii 拒绝；放行 = 红（负向对照）。"""
    # Lane 先建（Path() 在 os.name 被改成 nt 时会选 WindowsPath 并在 POSIX 上报错），再伪装成 Windows 主机
    lane = _lane(tmp_path, "horosa lane")
    lenient = _lane(tmp_path / "again", "horosa lane")
    seen: dict[str, object] = {}

    def refused(*args, **kwargs):  # noqa: ANN002, ANN003
        seen["args"], seen["env"] = args, kwargs.get("env") or {}
        return 2, {"ok": False, "code": "runtime.path_not_ascii"}, ""

    monkeypatch.setattr(lane, "cli_json", refused)
    monkeypatch.setattr(lenient, "cli_json", lambda *a, **k: (0, {"ok": True}, ""))
    monkeypatch.setattr(live.os, "name", "nt")
    assert lane.non_ascii_root_refusal() is True and lane.report["steps"]["non_ascii_root_refusal"]["code"] == "runtime.path_not_ascii"
    assert seen["args"][0] == "install" and not seen["env"]["HOROSA_RUNTIME_ROOT"].isascii()
    assert lenient.non_ascii_root_refusal() is False, "an install that is NOT refused under a non-ASCII root must fail the lane"


def test_non_ascii_root_refusal_step_does_nothing_off_windows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    posix = _lane(tmp_path, "horosa 测试 lane")
    monkeypatch.setattr(posix, "cli_json", lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not run install")))
    # 显式伪装 POSIX：windows-smoke 上 os.name 本来就是 nt（d9e9aa5 的 CI 在那里真跑了一次中文根 install，拿到了拒绝码）
    monkeypatch.setattr(live.os, "name", "posix")
    assert posix.non_ascii_root_refusal() is True and "non_ascii_root_refusal" not in posix.report["steps"]


def test_client_setup_keeps_the_skill_inside_the_lane_and_requires_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """v0.41.0：setup 第 4 步装 skill。lane 环境继承真 HOME（uv 缓存要用），所以每个 setup 都必须带 `--skill-dir <lane 工作目录>`——
    否则维护机上本地跑 lane 会写进维护者自己的 ~/.agents/skills。负向对照：setup 报 ok 但 skill 没落盘 → 本步红。"""
    lane = _lane(tmp_path, "lane")
    seen: list[list[str]] = []

    def fake_cli_json(*args, timeout, env=None):  # noqa: ANN002
        argv = list(args)
        seen.append(argv)
        skill_dir = Path(argv[argv.index("--skill-dir") + 1])
        (skill_dir / "horosa-agent").mkdir(parents=True, exist_ok=True)
        (skill_dir / "horosa-agent" / "SKILL.md").write_text("x", encoding="utf-8")
        return 0, {"ok": True, "steps": {"skill": {"targets": [{"action": "installed"}]}, "stdio_probe": {"tools": 11}}}, ""

    monkeypatch.setattr(lane, "cli_json", fake_cli_json)
    assert lane.client_setup() is True
    work = lane.work.resolve()
    assert len(seen) == len(live.CLIENTS)
    for argv in seen:
        assert "--skill-dir" in argv, argv
        assert Path(argv[argv.index("--skill-dir") + 1]).resolve().is_relative_to(work), argv

    hollow = _lane(tmp_path / "again", "lane")
    monkeypatch.setattr(hollow, "cli_json", lambda *a, timeout, env=None: (0, {"ok": True, "steps": {"skill": {"targets": [{"action": "installed"}]}}}, ""))
    assert hollow.client_setup() is False, "setup 报 installed 但磁盘上没有 SKILL.md，本步必须红"


def test_claude_user_scope_step_never_touches_the_invoking_users_claude_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """R6 的 user scope 步骤在维护机上（`claude` 在 PATH）会真跑 `claude mcp add --scope user`——旧实现继承真 HOME，写的是维护者自己的
    ~/.claude.json，清理那句 `claude mcp remove --scope user horosa` 还会删掉维护者**原本就有**的 horosa 条目。托管 runner 上没有 claude，
    所以矩阵从没暴露它（2026-09-14 一次本机误跑的 lane 在 install 步骤被中止，才顺着看到）。负向对照：旧代码传给 setup 的 HOME = 真 HOME。"""
    lane = _lane(tmp_path, "horosa lane")
    real_home = os.environ.get("HOME") or os.environ.get("USERPROFILE") or str(Path.home())
    seen: list[tuple[str, dict[str, str]]] = []

    def fake_cli_json(*args, timeout, env=None):  # noqa: ANN002
        seen.append(("setup", dict(env or {})))
        return 0, {"ok": True, "steps": {"config": {"mode": "claude-mcp-add", "executed": True, "command": "claude mcp add ..."}}}, ""

    def fake_cli_wrap(command, *, timeout, env=None):  # noqa: ANN001
        seen.append((" ".join(command[:3]), dict(env or {})))
        return 0, "horosa: uv run ...", ""

    monkeypatch.setattr(lane, "cli_json", fake_cli_json)
    monkeypatch.setattr(lane, "cli_wrap", fake_cli_wrap)
    assert lane.claude_code_user_scope() is True
    assert [name for name, _env in seen] == ["setup", "claude mcp get", "claude mcp remove"]
    work = lane.work.resolve()
    for name, env in seen:
        for key in ("HOME", "USERPROFILE", "CLAUDE_CONFIG_DIR"):
            assert env.get(key), f"{name}: {key} must be set to an isolated location"
            assert Path(env[key]).resolve().is_relative_to(work), f"{name}: {key}={env[key]!r} escapes the lane work dir"
            assert Path(env[key]).resolve() != Path(real_home).resolve()
        assert env.get("HOROSA_RUNTIME_ROOT") == str(lane.runtime_root), f"{name}: the isolated env must still be the lane env"


def test_pytest_budget_is_host_aware() -> None:
    """2026-09-28 schedule matrix: both Windows lanes hit the flat 1500 s pytest budget (darwin needed 583 s for the same 1771
    tests; Windows runners are 4–5× slower on this suite). The ceiling is per host, and BUDGET reads it for the current one."""
    assert live.PYTEST_BUDGET_SECONDS["posix"] >= 3000          # v0.51.0: 1500 killed darwin at 74% of the v3.14.0 suite
    assert live.PYTEST_BUDGET_SECONDS["nt"] >= 2 * live.PYTEST_BUDGET_SECONDS["posix"]
    assert live.PYTEST_BUDGET_SECONDS["posix"] < live.PYTEST_BUDGET_SECONDS["linux"] < live.PYTEST_BUDGET_SECONDS["nt"]
    assert live.BUDGET["pytest"] == live.PYTEST_BUDGET_SECONDS[live.pytest_budget_key()]


class _FakePytestProc:
    """Stands in for subprocess.Popen: writes some pytest output to the stdout handle it was given, then either finishes
    (returncode 0) or times out on the first wait() and dies on kill()."""

    instances: list["_FakePytestProc"] = []

    def __init__(self, command, *, stdout=None, stderr=None, **kwargs):  # noqa: ANN001
        self.command = command
        self.returncode = None
        self.kills = 0
        self.hang = getattr(_FakePytestProc, "hang", False)
        stdout.write(getattr(_FakePytestProc, "output", "....F..s\n"))
        stdout.flush()
        _FakePytestProc.instances.append(self)

    def wait(self, timeout=None):  # noqa: ANN001
        if self.hang and self.kills == 0:
            raise subprocess.TimeoutExpired(cmd=self.command, timeout=timeout)
        self.returncode = -9 if self.kills else 0
        return self.returncode

    def kill(self) -> None:
        self.kills += 1


def test_live_pytest_keeps_the_partial_log_when_it_times_out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Negative control = the 2026-09-28 artifact: `subprocess.run(capture_output=True)` + TimeoutExpired left no pytest.log at
    all, so nobody could tell a slow suite from a hung one. Now the output streams into pytest.log and the timeout step keeps
    the tail plus the budget it was measured against."""
    lane = _lane(tmp_path, "horosa lane")
    lane.work.mkdir(parents=True, exist_ok=True)
    lane.args.skip_pytest = False
    monkeypatch.setattr(lane, "pytest_env", lambda: {"HOROSA_SERVER_ROOT": "http://127.0.0.1:1", "HOROSA_CHART_SERVER_ROOT": "http://127.0.0.1:2"})
    monkeypatch.setattr(_FakePytestProc, "hang", True, raising=False)
    monkeypatch.setattr(_FakePytestProc, "output", "....F..s\ntests/test_slow.py::test_x FAILED\n", raising=False)
    monkeypatch.setattr(live.subprocess, "Popen", _FakePytestProc)
    monkeypatch.setitem(live.BUDGET, "pytest", 7)

    assert lane.live_pytest() is False
    step = lane.report["steps"]["pytest"]
    assert (lane.work / "pytest.log").read_text(encoding="utf-8").startswith("....F..s")
    assert "timed out after 7 s" in step["problems"][0] and "pytest.log" in step["problems"][0]
    assert step["budget_seconds"] == 7 and "test_slow.py" in step["tail"]
    assert _FakePytestProc.instances[-1].kills == 1, "a timed-out pytest must be killed, not left running under the lane"


def test_emulated_lane_gets_the_extra_pytest_budget_and_it_fits_the_job(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """v0.45.1 draft：windows-11-arm（x64 仿真）pytest 在 2700 s 处被杀，进度 ~98%、零失败；windows-latest 同批只用 1389 s。
    v0.48.0 draft：同一 lane 在 3600 s 处被杀，进度 86%、零失败（加时 900 → 2700，job 90 → 120 分钟）。
    只给仿真 lane 加时，并且加完仍要在 runtime-matrix.yml 的 job 超时里留出 ≥15 分钟给安装 / 启动 / 客户端步骤。"""
    lane = _lane(tmp_path, "horosa lane")
    lane.work.mkdir(parents=True, exist_ok=True)
    lane.args.skip_pytest = False
    lane.args.expect_emulated = True
    monkeypatch.setattr(lane, "pytest_env", lambda: {"HOROSA_SERVER_ROOT": "http://127.0.0.1:1", "HOROSA_CHART_SERVER_ROOT": "http://127.0.0.1:2"})
    monkeypatch.setattr(_FakePytestProc, "hang", False, raising=False)
    monkeypatch.setattr(_FakePytestProc, "output", "........\n8 passed in 1.23s\n", raising=False)
    monkeypatch.setattr(live.subprocess, "Popen", _FakePytestProc)

    assert lane.live_pytest() is True
    assert lane.report["steps"]["pytest"]["budget_seconds"] == live.BUDGET["pytest"] + live.EMULATED_PYTEST_EXTRA_SECONDS
    assert live.EMULATED_PYTEST_EXTRA_SECONDS > 0

    workflow = (Path(live.__file__).resolve().parents[2] / ".github" / "workflows" / "runtime-matrix.yml").read_text(encoding="utf-8")
    job_minutes = int(re.search(r"timeout-minutes:\s*(\d+)", workflow).group(1))
    emulated_budget = live.PYTEST_BUDGET_SECONDS["nt"] + live.EMULATED_PYTEST_EXTRA_SECONDS
    assert emulated_budget <= (job_minutes - 15) * 60, (emulated_budget, job_minutes)


def _clock(*values: float):
    it = iter(values)
    return lambda: next(it)


@pytest.mark.parametrize("used_fraction, warned", [(0.9, True), (0.5, False)])
def test_lane_pytest_near_its_budget_warns_in_the_report_and_as_an_annotation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], used_fraction: float, warned: bool
) -> None:
    """v0.47.x: the emulated lane ran at 3466 / 3496 s of 3600 (96–97%) for two releases and nobody looked; v0.48.0's draft then
    killed it at 86%. A lane above PYTEST_BUDGET_WARN_FRACTION now says so in lane-report.json and as a GitHub annotation."""
    lane = _lane(tmp_path, "horosa lane")
    lane.work.mkdir(parents=True, exist_ok=True)
    lane.args.skip_pytest = False
    lane.args.expect_emulated = True
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(lane, "pytest_env", lambda: {"HOROSA_SERVER_ROOT": "http://127.0.0.1:1", "HOROSA_CHART_SERVER_ROOT": "http://127.0.0.1:2"})
    monkeypatch.setattr(_FakePytestProc, "hang", False, raising=False)
    monkeypatch.setattr(_FakePytestProc, "output", "........\n8 passed in 1.23s\n", raising=False)
    monkeypatch.setattr(live.subprocess, "Popen", _FakePytestProc)
    budget = live.BUDGET["pytest"] + live.EMULATED_PYTEST_EXTRA_SECONDS
    monkeypatch.setattr(live.time, "perf_counter", _clock(1000.0, 1000.0 + used_fraction * budget))

    assert lane.live_pytest() is True  # near the ceiling is a warning, never a failure
    step = lane.report["steps"]["pytest"]
    assert step["budget_fraction"] == pytest.approx(used_fraction, abs=0.001)
    out = capsys.readouterr().out
    if warned:
        assert step["warnings"] and "raise the budget" in step["warnings"][0]
        assert "::warning title=lane pytest near its budget" in out and "emulated" in out
    else:
        assert step["warnings"] == [] and "::warning" not in out


def test_lane_pytest_lists_the_slowest_tests(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The v0.48.0 ARM timeout could say only THAT the suite grew, not which tests: the lane log had no durations."""
    lane = _lane(tmp_path, "horosa lane")
    lane.work.mkdir(parents=True, exist_ok=True)
    lane.args.skip_pytest = False
    monkeypatch.setattr(lane, "pytest_env", lambda: {"HOROSA_SERVER_ROOT": "http://127.0.0.1:1", "HOROSA_CHART_SERVER_ROOT": "http://127.0.0.1:2"})
    monkeypatch.setattr(_FakePytestProc, "hang", False, raising=False)
    monkeypatch.setattr(_FakePytestProc, "output", "8 passed in 1.23s\n", raising=False)
    monkeypatch.setattr(_FakePytestProc, "instances", [], raising=False)
    monkeypatch.setattr(live.subprocess, "Popen", _FakePytestProc)

    assert lane.live_pytest() is True
    assert f"--durations={live.PYTEST_DURATIONS_SHOWN}" in _FakePytestProc.instances[-1].command
    assert live.PYTEST_DURATIONS_SHOWN > 0


def test_live_pytest_streams_the_log_on_success_too(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lane = _lane(tmp_path, "horosa lane")
    lane.work.mkdir(parents=True, exist_ok=True)
    lane.args.skip_pytest = False
    monkeypatch.setattr(lane, "pytest_env", lambda: {"HOROSA_SERVER_ROOT": "http://127.0.0.1:1", "HOROSA_CHART_SERVER_ROOT": "http://127.0.0.1:2"})
    monkeypatch.setattr(_FakePytestProc, "hang", False, raising=False)
    monkeypatch.setattr(_FakePytestProc, "output", "........\n8 passed in 1.23s\n", raising=False)
    monkeypatch.setattr(live.subprocess, "Popen", _FakePytestProc)

    assert lane.live_pytest() is True
    step = lane.report["steps"]["pytest"]
    assert step["counts"]["passed"] == 8 and step["budget_seconds"] == live.BUDGET["pytest"]
    assert (lane.work / "pytest.log").read_text(encoding="utf-8").endswith("8 passed in 1.23s\n")
