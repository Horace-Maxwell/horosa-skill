"""每周真机矩阵的补跑（v0.57.1，scripts/matrix_watch.py）。

旧检查抓不到什么：weekly-matrix-kick 只问「6 天内有没有 run」。GitHub 没给 macOS lane 分到机器时 run 是红的、什么都没测，
却算「这周跑过了」——五次定时跑里三次如此。守的另一半：真失败 / 超时 / 人手取消一律不重跑（重跑会把偶发红洗成绿）。
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "matrix_watch.py"
_spec = importlib.util.spec_from_file_location("matrix_watch", SCRIPT)
assert _spec and _spec.loader
watch = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(watch)

NOW = datetime(2026, 12, 21, 18, 0, tzinfo=UTC)
# 50795759146 的 macOS lane 原文
NO_MACHINE = ["The job was not acquired by Runner of type hosted even after multiple attempts",
              "Due to capacity constraints, jobs targeting macOS arm64 runners may experience longer queue times."]
VANISHED = ["The hosted runner lost communication with the server. Anything in your workflow that terminates the runner process, ..."]
MAC, ARM = "lane (macos-latest)", "lane (windows-11-arm)"


def _run(**over) -> dict:
    return {"databaseId": 7, "status": "completed", "conclusion": "failure", "attempt": 1, "createdAt": "2026-12-21T11:59:55Z", **over}


@pytest.mark.parametrize("notes", [NO_MACHINE, VANISHED])
def test_a_lane_without_a_machine_is_rerun(notes: list[str]) -> None:
    decision = watch.decide([_run()], {MAC: notes}, NOW)
    assert (decision.action, decision.run_id) == ("rerun", 7) and MAC in decision.reason


@pytest.mark.parametrize("failed", [
    {MAC: ["Process completed with exit code 1."]},                       # 真失败
    {MAC: NO_MACHINE, ARM: ["Process completed with exit code 1."]},      # 一条没机器、一条真失败：整个 run 不碰
    {MAC: ["The job has exceeded the maximum execution time of 3h20m0s"]},
    {MAC: ["The run was canceled by @someone."]},
    {MAC: [NO_MACHINE[1]]},                                               # 只有排队提示（绿 lane 上也有这条）不算
    {MAC: []},
    {},
])
def test_anything_else_stays_red(failed: dict[str, list[str]]) -> None:
    decision = watch.decide([_run()], failed, NOW)
    assert decision.action == "none" and decision.warn


def test_reruns_are_bounded_and_say_so() -> None:
    assert watch.decide([_run(attempt=watch.MAX_ATTEMPTS - 1)], {MAC: NO_MACHINE}, NOW).action == "rerun"
    done = watch.decide([_run(attempt=watch.MAX_ATTEMPTS)], {MAC: NO_MACHINE}, NOW)
    assert done.action == "none" and done.warn and "unverified" in done.reason


def test_only_the_newest_run_counts_and_a_silent_week_is_dispatched() -> None:
    old = _run(databaseId=1, createdAt="2026-12-14T21:11:30Z")
    assert watch.decide([], {}, NOW).action == watch.decide([old], {MAC: NO_MACHINE}, NOW).action == "dispatch"
    green = _run(databaseId=9, conclusion="success", createdAt="2026-12-21T15:00:00Z")
    assert watch.decide([_run(), green], {}, NOW).action == "none"
    running = _run(status="in_progress", conclusion="", attempt=2)
    assert watch.decide([running], {}, NOW) == watch.Decision("none", "run 7 is still in_progress")


def _fake_gh(monkeypatch, run: dict, notes: list[str], *, flaky: int = 0) -> list[list[str]]:
    writes: list[list[str]] = []
    failures = [flaky]

    def fake(cmd, **_kwargs):
        args = cmd[1:]
        if args[:2] in (["run", "rerun"], ["workflow", "run"]):
            writes.append(args)
            return subprocess.CompletedProcess(cmd, 0, "")
        if failures[0]:
            failures[0] -= 1
            raise subprocess.CalledProcessError(1, cmd)
        if args[:2] == ["run", "list"]:
            body: object = [run]
        elif "/jobs" in args[1]:
            body = {"jobs": [{"id": 1, "name": ARM, "conclusion": "success"}, {"id": 2, "name": MAC, "conclusion": "cancelled"}]}
        else:
            assert "/check-runs/2/" in args[1], "only the lane that did not succeed is looked up"
            body = [{"message": note} for note in notes]
        return subprocess.CompletedProcess(cmd, 0, json.dumps(body))

    monkeypatch.setattr(watch.subprocess, "run", fake)
    monkeypatch.setattr(watch.time, "sleep", lambda _s: None)
    return writes


def _fresh() -> dict:
    return _run(createdAt=datetime.now(UTC).isoformat())


def test_main_reruns_failed_lanes_once_even_when_reads_hiccup(monkeypatch) -> None:
    writes = _fake_gh(monkeypatch, _fresh(), NO_MACHINE, flaky=2)
    assert watch.main(["--repo", "o/r"]) == 0
    assert writes == [["run", "rerun", "7", "--repo", "o/r", "--failed"]]


def test_main_never_writes_on_a_real_failure_or_in_dry_run(monkeypatch, capsys) -> None:
    writes = _fake_gh(monkeypatch, _fresh(), ["Process completed with exit code 1."])
    assert watch.main(["--repo", "o/r"]) == 0 and writes == [] and "::warning::" in capsys.readouterr().out
    writes = _fake_gh(monkeypatch, _fresh(), NO_MACHINE)
    assert watch.main(["--repo", "o/r", "--dry-run"]) == 0 and writes == []
