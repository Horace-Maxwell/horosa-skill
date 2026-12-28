"""Skip reasons carry a tag; the tag says whether a skip is legitimate where it happened.

Why (v0.50.0-dev, C-18 #2 / #10): a skipped test is indistinguishable from a passing one in a green run. The live-lane
gate (`scripts/verify_runtime_live.py`) used a *denylist* of five reason substrings, so a new way of not testing the
runtime — an in-body `pytest.skip("backend unavailable")`, a fallback `pytest.mark.skip("gate unavailable")` — passed
the lane silently. And about fifty tests that need the upstream checkout (`HOROSA_SOURCE_ROOT`) skipped in CI under a
dozen different spellings, so nobody could say what CI covers; one of them guessed a maintainer path instead of
skipping and failed outright on a machine where that guess was stale.

Now every skip reason starts with one of `TAGS` (`tests/conftest.py` turns an untagged skip into a failure, and prints
the skips per tag at the end of the run), and the live lane accepts only `LIVE_LANE_ALLOWED` — an allowlist
(`scripts/verify_runtime_live.py` keeps a copy; `tests/test_verify_runtime_live.py` holds the two in lockstep).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

import pytest

TAGS: dict[str, str] = {
    "upstream-checkout": "needs the upstream Horosa-Public checkout (HOROSA_SOURCE_ROOT) or the gitignored vendor/runtime-source",
    "platform": "only meaningful on another operating system",
    "host": "a capability this machine lacks (node on PATH, a CJK font, symlink privilege, IPv6, a free port …)",
    "opt-in": "an explicitly opted-in external dependency (Jev API key, veraPDF, an embedding model)",
    "version-skew": "the installed runtime payload predates this tree's export contract (not a regression)",
    "not-applicable": "a parametrized case that does not apply to this input",
    "no-runtime": "the live engine is not reachable / not explicitly named",
}
# A live lane exists to test the runtime: a skip for `no-runtime` (or an untagged one) means it did not.
LIVE_LANE_ALLOWED = frozenset(TAGS) - {"no-runtime"}

_TAG_RE = re.compile(r"^\[([a-z-]+)\] ")


def tag_of(reason: str) -> str | None:
    """The tag at the start of a skip reason, or None when it is untagged / unknown."""
    match = _TAG_RE.match(reason or "")
    return match.group(1) if match and match.group(1) in TAGS else None


def reason(tag: str, text: str) -> str:
    if tag not in TAGS:
        raise ValueError(f"unknown skip tag {tag!r}; known: {sorted(TAGS)}")
    return f"[{tag}] {text}"


# ---- the upstream checkout ----------------------------------------------------------------------------------------
# Unset means "not available" — never a guess at a maintainer path (test_sync311_mundane_election guessed
# ~/Desktop/Horosa-Public and failed on a machine whose copy there was another version).
_SOURCE_ENV = os.environ.get("HOROSA_SOURCE_ROOT") or ""
SOURCE_ROOT: Path | None = Path(_SOURCE_ENV) if _SOURCE_ENV and Path(_SOURCE_ENV).is_dir() else None
UPSTREAM_REASON = reason("upstream-checkout", "HOROSA_SOURCE_ROOT (Horosa-Public checkout) not set")


def upstream_path(relative: str) -> Path | None:
    """`<HOROSA_SOURCE_ROOT>/<relative>` when the checkout is configured, else None."""
    return SOURCE_ROOT / relative if SOURCE_ROOT is not None else None


_SOURCE_SET_BASES = (("Horosa-Web/astrostudyui/src/", "sets"), ("Horosa-Web/astropy/", "pySets"))


def source_set_files(path: Path) -> list[Path]:
    """Upstream's「门面 + 子模块」全集 for one file (v0.53.0, upstream v3.15.0 split ~40 big files).

    Same rule as upstream's own `src/utils/__tests__/helpers/sourceSet.js` (registry =
    `Horosa-Web/astrostudyui/scripts/source-sets.json`): a registered facade → its submodules in registered order, then the
    facade itself; anything else → just the file. Works for any checkout root (matched on the path tail), so tests that read
    an older pin or the gitignored vendor tree keep working."""
    norm = path.as_posix()
    for base, group in _SOURCE_SET_BASES:
        marker = "/" + base
        cut = norm.rfind(marker)
        if cut < 0:
            continue
        root, rel = Path(norm[: cut + len(marker)]), norm[cut + len(marker):]
        registry = Path(norm[:cut]) / "Horosa-Web" / "astrostudyui" / "scripts" / "source-sets.json"
        if not registry.is_file():
            return [path]
        import json

        entry = (json.loads(registry.read_text(encoding="utf-8")).get(group) or {}).get(rel)
        if not entry:
            return [path]
        return [root / entry["dir"] / name for name in entry["files"]] + [path]
    return [path]


def upstream_source(path: Path | str) -> str:
    """Text of an upstream source file read the way upstream reads it: a split facade comes back as its full source set
    (submodules + facade, concatenated). Reading only the facade after v3.15.0 sees import lines and re-exports — a
    port-parity test then either fails on a missing function or, worse, passes because the pattern it forbids moved away."""
    path = upstream_path(path) if isinstance(path, str) else path
    return "".join(part.read_text(encoding="utf-8") for part in source_set_files(path))


def needs_upstream(*relatives: str, why: str = "") -> pytest.MarkDecorator:
    """skipif the checkout is not configured or lacks any of `relatives` (paths under the checkout root)."""
    missing = SOURCE_ROOT is None or any(not (SOURCE_ROOT / rel).exists() for rel in relatives)
    detail = f" ({why})" if why else (f" (needs {', '.join(relatives)})" if relatives and SOURCE_ROOT is not None else "")
    return pytest.mark.skipif(missing, reason=UPSTREAM_REASON + detail)


_UPSTREAM_UI = "Horosa-Web/astrostudyui"
needs_upstream_run = needs_upstream(f"{_UPSTREAM_UI}/node_modules/esbuild", why="the upstream checkout needs its node_modules")


_running: pytest.Item | None = None


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_protocol(item: pytest.Item) -> None:
    """记下正在跑的用例，给 `run_upstream` 查它有没有标 `needs_upstream_run`。"""
    global _running
    _running = item


def run_upstream(entry: str, data: object) -> object:
    """在 node 里直接跑上游页面模块（tests/upstream_run.mjs + tests/upstream_entries/<entry>.js），回它的 JSON 结果。

    金标从这里来：上游代码原样打包，只把界面库换成空壳、把发请求换成回放 `data` 里录好的回包。
    它要上游检出装过 node_modules。CI 的检出只有源码，维护机的装过——漏标 `needs_upstream_run` 的用例本机全绿、CI 才红
    （v0.58.1-dev 首推红过 3 条），所以这里不看装没装，没标就当场失败。"""
    wanted = needs_upstream_run.kwargs["reason"]
    if _running is not None and all(mark.kwargs.get("reason") != wanted for mark in _running.iter_markers("skipif")):
        pytest.fail(f"{_running.nodeid} runs upstream code through run_upstream(): mark it @needs_upstream_run "
                    "(CI's upstream checkout has no node_modules)", pytrace=False)
    root = upstream_path(_UPSTREAM_UI)
    assert root is not None
    here = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as tmp:
        given = Path(tmp) / "input.json"
        given.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        done = subprocess.run(["node", "--no-warnings", str(here / "upstream_run.mjs"), str(root), str(here / "upstream_entries" / f"{entry}.js"), str(given)],
                              capture_output=True, text=True, encoding="utf-8", timeout=180, check=False)
    if done.returncode:
        raise RuntimeError(done.stderr[-4000:])
    return json.loads(done.stdout)


# ---- pytest hooks (re-exported by tests/conftest.py) ---------------------------------------------------------------
SKIPS_BY_TAG: Counter[str] = Counter()


def _skip_reason(report: pytest.TestReport) -> str:
    longrepr = report.longrepr
    if isinstance(longrepr, tuple) and len(longrepr) == 3:
        text = str(longrepr[2])
        return text[len("Skipped: "):] if text.startswith("Skipped: ") else text
    return str(longrepr or "")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo) -> object:
    """An untagged skip becomes a failure; tagged ones are counted."""
    outcome = yield
    report = outcome.get_result()
    if not report.skipped or hasattr(report, "wasxfail"):
        return
    why = _skip_reason(report)
    tag = tag_of(why)
    if tag is None:
        report.outcome = "failed"
        report.longrepr = (
            f"untagged skip: {why!r}\nEvery skip reason starts with one of "
            f"{', '.join(f'[{t}]' for t in TAGS)} (tests/skips.py) — say why this is not tested here."
        )
        return
    SKIPS_BY_TAG[tag] += 1


def pytest_terminal_summary(terminalreporter: object, exitstatus: int, config: pytest.Config) -> None:
    if SKIPS_BY_TAG:
        counts = ", ".join(f"{tag} {n}" for tag, n in sorted(SKIPS_BY_TAG.items(), key=lambda kv: (-kv[1], kv[0])))
        terminalreporter.write_line(f"skipped by reason: {counts}")  # type: ignore[attr-defined]
