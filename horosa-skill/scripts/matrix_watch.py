#!/usr/bin/env python3
"""Keep the weekly real-machine matrix honest (release-completeness.yml → weekly-matrix-kick, every 6 hours).

Two holes in GitHub's side of the weekly run:

* the cron slot is best-effort and can be dropped → no matrix run in 6 days: dispatch one (v0.38.1 R2);
* a hosted machine is never assigned, or vanishes mid-job → the lane ends `cancelled` / `failure` without testing anything.
  3 of 5 scheduled runs (2026-11-30, 12-14, 12-21) lost the macOS lane that way, and the old kick only asked "was there a
  run?", so nobody made up for it. Now: `gh run rerun --failed` on that run, up to MAX_ATTEMPTS attempts in total.

A lane is re-run ONLY when every job that did not succeed carries GitHub's own "no machine" / "machine lost" annotation. A
real failure, a timeout or a run somebody cancelled is left alone and stays red: a retry must never turn a flaky test green.
release-runtime.yml is not covered on purpose — re-running it can publish, which stays a human decision.

    python3 horosa-skill/scripts/matrix_watch.py --repo OWNER/NAME [--dry-run]

Stdlib only (the workflow runs the runner's python3).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from datetime import UTC, datetime, timedelta
from typing import Any, NamedTuple

WORKFLOW = "runtime-matrix.yml"
WINDOW = timedelta(days=6)
MAX_ATTEMPTS = 4   # the first run + 3 re-runs; the 6-hourly schedule spaces them out
FINE = {"success", "skipped", "neutral"}
# GitHub's wording, as seen on 46453911520 / 49393834769 / 50795759146 and on v0.57.0's draft run 50388437749
MACHINE_LOST = (
    "was not acquired by Runner",
    "lost communication with the server",
)


class Decision(NamedTuple):
    action: str   # none | dispatch | rerun
    reason: str
    run_id: int | None = None
    warn: bool = False


def machine_lost(messages: list[str]) -> bool:
    return any(marker in message for message in messages for marker in MACHINE_LOST)


def decide(runs: list[dict[str, Any]], failed_jobs: dict[str, list[str]], now: datetime) -> Decision:
    """`runs`: recent matrix runs (gh run list --json). `failed_jobs`: the newest run's jobs that did not succeed → annotations."""
    recent = [run for run in runs if now - datetime.fromisoformat(run["createdAt"]) <= WINDOW]
    if not recent:
        return Decision("dispatch", "no matrix run in 6 days")
    run = max(recent, key=lambda item: item["createdAt"])
    run_id = run["databaseId"]
    if run["status"] != "completed":
        return Decision("none", f"run {run_id} is still {run['status']}")
    if run["conclusion"] == "success":
        return Decision("none", f"run {run_id} is green")
    real = sorted(name for name, messages in failed_jobs.items() if not machine_lost(messages))
    if real or not failed_jobs:
        return Decision("none", f"run {run_id} is {run['conclusion']} for a reason a re-run must not hide: {', '.join(real) or 'no job details'}", run_id, True)
    lanes = ", ".join(sorted(failed_jobs))
    if run["attempt"] >= MAX_ATTEMPTS:
        return Decision("none", f"run {run_id} never got a machine in {run['attempt']} attempts ({lanes}); these lanes are unverified this week", run_id, True)
    return Decision("rerun", f"run {run_id} attempt {run['attempt']}: GitHub gave no machine to {lanes}", run_id)


def _gh(*args: str, tries: int = 1) -> str:
    """stderr is left alone: when gh fails, its own message has to be in the job log."""
    for left in range(tries - 1, -1, -1):
        try:
            return subprocess.run(["gh", *args], stdout=subprocess.PIPE, text=True, encoding="utf-8", check=True, timeout=30).stdout
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            if not left:
                raise
            time.sleep(5)
    raise AssertionError("tries must be >= 1")


def _read(*args: str) -> Any:
    """Reads are retried (the API hiccups); dispatch / rerun are not — a retried write could start two runs."""
    return json.loads(_gh(*args, tries=3))


def _failed_jobs(repo: str, run_id: int) -> dict[str, list[str]]:
    jobs = _read("api", f"repos/{repo}/actions/runs/{run_id}/jobs?per_page=100")["jobs"]
    return {
        job["name"]: [note.get("message") or "" for note in _read("api", f"repos/{repo}/check-runs/{job['id']}/annotations")]
        for job in jobs if job["conclusion"] not in FINE
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--repo", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    runs = _read("run", "list", "--repo", args.repo, "--workflow", WORKFLOW, "--limit", "20",
                 "--json", "databaseId,status,conclusion,attempt,createdAt")
    newest = max(runs, key=lambda run: run["createdAt"], default=None)
    broken = newest is not None and newest["status"] == "completed" and newest["conclusion"] != "success"
    decision = decide(runs, _failed_jobs(args.repo, newest["databaseId"]) if broken else {}, datetime.now(UTC))
    print(f"{'::warning::' if decision.warn else ''}{decision.action}: {decision.reason}")
    if args.dry_run:
        return 0
    if decision.action == "dispatch":
        _gh("workflow", "run", WORKFLOW, "--repo", args.repo)
    elif decision.action == "rerun":
        _gh("run", "rerun", str(decision.run_id), "--repo", args.repo, "--failed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
