"""contracts/release_platforms.json (v0.38.0 A1): the one place that says which payloads ship and what
other hosts do. A4 locks the installer's constants to it; release-completeness / sync_windows_release read it."""

from __future__ import annotations

import json
import re
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]
CONTRACT = json.loads((PKG_ROOT / "contracts" / "release_platforms.json").read_text(encoding="utf-8"))
_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def test_shipped_platforms_are_the_three_we_publish() -> None:
    # linux-x64 joined in v0.56.0 (derived from the darwin seed on ubuntu-latest, like win32-x64 on windows-latest).
    assert set(CONTRACT["platforms"]) == {"darwin-arm64", "win32-x64", "linux-x64"}
    assert CONTRACT["platforms"]["linux-x64"]["since"] == "0.56.0"
    for key, entry in CONTRACT["platforms"].items():
        assert _SEMVER.match(entry["since"]), key
        assert "{version}" in entry["asset"] and entry["archive_type"] in {"tar.gz", "zip"}
        assert key in entry["asset"]


def test_aliases_point_at_a_shipped_platform_with_evidence() -> None:
    assert CONTRACT["aliases"]["win32-arm64"]["installs"] == "win32-x64"
    assert CONTRACT["aliases"]["win32-arm64"]["mode"] == "x64-emulation"
    assert "runner-probe" in CONTRACT["aliases"]["win32-arm64"]["evidence"]
    for alias, entry in CONTRACT["aliases"].items():
        assert entry["installs"] in CONTRACT["platforms"], alias


def test_unsupported_platforms_carry_a_reason_and_are_not_also_shipped() -> None:
    assert "darwin-x64" in CONTRACT["unsupported"]
    assert "linux-x64" not in CONTRACT["unsupported"]
    for key, reason in CONTRACT["unsupported"].items():
        assert key not in CONTRACT["platforms"] and key not in CONTRACT["aliases"]
        assert "gateway" in reason.lower()


def test_ci_checks_the_contract_against_the_published_latest() -> None:
    # v0.56.0-dev（docs/LESSONS.md linux-x64 补记）：#59 的 since 指向已切出的 v0.55.0，契约自洽的测试全绿；只有拿契约比公开 latest 才红。
    ci = (PKG_ROOT.parent / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    test_job = ci.split("\n  test:", 1)[1].split("\n  windows-smoke:", 1)[0]
    step = re.search(r"- name: Contract platforms vs the published latest.*?\n(?=      - name:)", test_job, re.S)
    assert step, "ci.yml test job lost the contract-vs-published-latest step"
    assert "GH_TOKEN" in step.group(0)
    assert re.search(r"run: python3 horosa-skill/scripts/sync_windows_release\.py --check\s*$", step.group(0)), step.group(0)
