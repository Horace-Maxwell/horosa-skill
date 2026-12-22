#!/usr/bin/env python3
"""Bump the package version everywhere it is pinned — the `SITES` checklist as code (v0.40.0 doc-currency institution).

`scripts/verify_docs_sync.py` (check_versions / check_pinned_install_commands / check_root_manifest_version) is the JUDGE that
every site agrees; this script is the HAND that performs the bump so the file list lives in exactly one place instead of in
each maintainer's memory. History lines ("as of v0.39.0", "v0.39.0 起", "Since v0.39.0") are deliberately left alone.

    python scripts/bump_version.py 0.41.0            # rewrite every site from the current version to 0.41.0
    python scripts/bump_version.py --check           # exit 1 when any site disagrees with pyproject (no writes)
    python scripts/bump_version.py --tool-counts     # after adding a technique: rewrite every prose tool count, re-render the mirrors

After a bump: `uv lock` (refreshes uv.lock's own version line), `npm --prefix horosa-core-js install --package-lock-only`
is NOT needed (package-lock.json is rewritten here), then `python scripts/verify_docs_sync.py`.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    _reconfigure = getattr(_stream, "reconfigure", None)
    if _reconfigure is not None:
        _reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
PKG = ROOT / "horosa-skill"

# Every file that carries the package version. Keep in lockstep with verify_docs_sync.check_versions.
SITES: tuple[str, ...] = (
    "horosa-skill/pyproject.toml",
    "horosa-skill/src/horosa_skill/__init__.py",
    "horosa-skill/uv.lock",
    "horosa-skill/manifest.json",
    "horosa-skill/horosa-core-js/package.json",
    "horosa-skill/horosa-core-js/package-lock.json",
    "horosa-skill/contracts/upstream_provenance.json",
    "server.json",
    "CITATION.cff",
    ".claude-plugin/plugin.json",
    # Agent Plugins v1 根清单 + 它的 mcp.json（钉版本的 wheel URL）。
    "plugin.json",
    "mcp.json",
    "README.md",
    "README_EN.md",
    "skills/horosa-agent/SKILL.md",
    # 生成件（scripts/gen_agent_mirrors.py）：与上一行逐行同改，渲染仍相等，docs-sync 的 bundle_drift 才不红。
    "horosa-skill/src/horosa_skill/agent_skill/horosa-agent/SKILL.md",
    "docs/INSTALL_RESTRICTED_NETWORK.md",
    "docs/runtime-manifest.example.json",
    "docs/runtime-payload-manifest.example.json",
)
# Lines that mention an OLD version as history and must not be rewritten.
# "from v"：README_EN「from v0.41.0 every release is listed …」是历史起点，此前每次 bump 都被改成当前版本（0.45.1 → 0.46.0 → 0.46.1）。
HISTORY_MARKERS = ("as of v", " 起", "Since v", "自 v", "v0.27.0–", "from v")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")


def current_version() -> str:
    m = re.search(r'^version = "([^"]+)"', (PKG / "pyproject.toml").read_text(encoding="utf-8"), re.M)
    assert m, "pyproject.toml: version line not found"
    return m.group(1)


def _is_history(line: str, old: str) -> bool:
    # 写着「本仓版本 `vX`」的行必有要改的那一处，同行的「自 0.56.0 起」不能让整行被跳过（逐处判会留住它）。
    return any(marker in line for marker in HISTORY_MARKERS) and f"v{old}" in line and f"本仓版本 `v{old}`" not in line


# 逐处判：上面的整行判只认带 v 的写法，「自 0.50.0 起」「since 0.50.0」「(v0.41.0;」「before v0.41.0」「0.50.0 之前的发布」
# 每次 bump 都被改成当前版本——v0.52.0 发版时 README / 受限网络文档里十几处「从哪版起」全成了 0.52.0（原文是 0.50.0 / 0.41.0，已按首次写入的提交恢复）。
# 一处出现紧跟在 自 / since / from / before / pre- / as of / 左括号 之后，或紧接 之前 / 以前 / 及以后 / 起 / on 之前，就是历史，不改。
_HISTORY_BEFORE = re.compile(r"(?:自|[Ss]ince|[Ff]rom|[Bb]efore|[Uu]p to|pre-|[Aa]s of|（|\()\s*v?$")
_HISTORY_AFTER = re.compile(r"^\s*(?:之前|以前|及更早|(?:and|or) earlier|及以后|以后|起|on\b|onward)")


def _rewrite_occurrences(line: str, old: str, new: str) -> str:
    out, pos = [], 0
    for match in re.finditer(re.escape(old), line):
        start, end = match.span()
        history = _HISTORY_BEFORE.search(line[max(0, start - 12):start]) or _HISTORY_AFTER.match(line[end:])
        out.append(line[pos:start] + (old if history else new))
        pos = end
    return "".join(out) + line[pos:]


def _lock_scoped(path: Path, text: str, old: str, new: str) -> str:
    """uv.lock / package-lock.json: only the horosa-skill / horosa-core-js package's own version lines."""
    if path.name == "uv.lock":
        return re.sub(r'(\[\[package\]\]\nname = "horosa-skill"\nversion = )"' + re.escape(old) + '"', r'\1"' + new + '"', text)
    if path.name == "package-lock.json":
        return text.replace(f'"version": "{old}"', f'"version": "{new}"')
    return text


# 代码站点只有一行是版本本身；其余行里的版本号都是历史（如 pyproject 注释「# v0.40.0 P1：运行期契约此前不在 wheel 里」，
# 不含任何 HISTORY_MARKERS，v0.40.1 的 bump 把它改成了 v0.40.1）。这两个文件只改版本赋值行。
_VERSION_LINE = {
    "pyproject.toml": 'version = "{v}"',
    "__init__.py": '__version__ = "{v}"',
}


def rewrite(text: str, path: Path, old: str, new: str) -> tuple[str, int]:
    if path.name in ("uv.lock", "package-lock.json"):
        out = _lock_scoped(path, text, old, new)
        return out, (1 if out != text else 0)
    if path.name in _VERSION_LINE:
        before, after = _VERSION_LINE[path.name].format(v=old), _VERSION_LINE[path.name].format(v=new)
        lines = text.split("\n")
        hits = [i for i, line in enumerate(lines) if line == before]
        for i in hits:
            lines[i] = after
        return "\n".join(lines), len(hits)
    lines = text.split("\n")
    changed = 0
    for i, line in enumerate(lines):
        if old in line and not _is_history(line, old):
            rewritten = _rewrite_occurrences(line, old, new)
            if rewritten != line:
                lines[i] = rewritten
                changed += 1
    return "\n".join(lines), changed


def disagreeing_sites(version: str) -> list[str]:
    out: list[str] = []
    for rel in SITES:
        path = ROOT / rel
        if not path.is_file():
            out.append(f"{rel}: missing")
            continue
        text = path.read_text(encoding="utf-8")
        if path.name == "uv.lock":
            ok = f'name = "horosa-skill"\nversion = "{version}"' in text
        elif path.name == "package-lock.json":
            ok = f'"version": "{version}"' in text
        elif path.name == "upstream_provenance.json":
            ok = f'"upstream_checked_at_package_version": "{version}"' in text
        else:
            ok = version in text
        if not ok:
            out.append(f"{rel}: does not carry {version}")
    return out


def _load_script(name: str):
    """verify_docs_sync / gen_agent_mirrors import the package; only --tool-counts needs them, so a plain version bump stays stdlib."""
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def count_changes(root: Path, *, techniques: int, full: int, gated: int, exempt: int) -> tuple[dict[int, int], dict[int, int]]:
    """({old: new} for totals, {old: new} for the gated count). The stated numbers come from what the repo says today: the README badge
    and the README's full-surface sentence (the budget baseline only when that sentence is missing — read it first and a baseline
    refreshed before this step makes old == new, and every 「全量 N」 stays stale)."""
    found = re.search(r"badge/(?:tools|技法|工具)-(\d+)-", (root / "README.md").read_text(encoding="utf-8"))
    assert found, "README.md: tools badge not found"
    stated_full = re.search(r"个门面（共 (\d+)；", (root / "README.md").read_text(encoding="utf-8"))
    was = int(found.group(1))
    budget = json.loads((root / "horosa-skill" / "contracts" / "mcp_list_budget.json").read_text(encoding="utf-8"))
    return {was: techniques, int(stated_full.group(1) if stated_full else budget["full_tools"]): full}, {was - exempt: gated}


def run_tool_counts() -> int:
    judge = _load_script("verify_docs_sync")
    mirrors = _load_script("gen_agent_mirrors")
    techniques = len(judge.TOOL_DEFINITIONS)
    totals, gated = count_changes(ROOT, techniques=techniques, full=judge.FULL_SURFACE_TOOL_COUNT, gated=judge.expected_gated(),
                                  exempt=techniques - judge.expected_gated())
    touched = judge.sync_tool_counts(ROOT, totals=totals, gated=gated)
    for rel, n in touched:
        print(f"{rel}: {n} line(s)")
    for rel in judge.sync_claims(ROOT):
        print(f"{rel}: registered counts")
    mirrors.main([])
    print(f"bump-version: totals {totals}, gated {gated} across {len(touched)} files; now run scripts/verify_mcp_list_budget.py "
          "--update-baseline, scripts/gen_readme_diagrams.py and scripts/verify_docs_sync.py")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("new_version", nargs="?", help="target version, e.g. 0.41.0")
    ap.add_argument("--check", action="store_true", help="only verify every site carries the pyproject version")
    ap.add_argument("--tool-counts", action="store_true", help="rewrite the prose tool counts from the registry (no version change)")
    args = ap.parse_args(argv)
    if args.tool_counts:
        return run_tool_counts()
    old = current_version()
    if args.check or not args.new_version:
        bad = disagreeing_sites(old)
        if bad:
            print("bump-version: sites disagreeing with pyproject " + old + ":\n  - " + "\n  - ".join(bad))
            return 1
        print(f"bump-version: ok ({len(SITES)} sites carry {old})")
        return 0
    new = args.new_version
    if not VERSION_RE.match(new):
        print(f"bump-version: {new!r} is not X.Y.Z", file=sys.stderr)
        return 2
    total = 0
    for rel in SITES:
        path = ROOT / rel
        text = path.read_text(encoding="utf-8")
        out, n = rewrite(text, path, old, new)
        if n:
            path.write_text(out, encoding="utf-8", newline="\n")
            total += n
            print(f"{rel}: {n} line(s)")
    print(f"bump-version: {old} → {new} ({total} lines across {len(SITES)} sites); now run `uv lock` and scripts/verify_docs_sync.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
