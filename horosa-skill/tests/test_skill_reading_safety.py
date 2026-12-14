"""SKILL.md「Reading responsibly」四条解读边界必须在场（v0.56.0-dev）。

策略源 SKILL.md 是 AI 客户端读的唯一行为规则；这四条管的是**怎么讲**盘（排盘本身由工具负责）：
每句话落到盘面因素（不说放之四海皆准的空话）、讲成该技法的说法而非定命、不断死期与绝症、危机信号先于解读。
它们最容易在日后压缩 SKILL.md 时被当成「软文字」删掉——本测试逐条锁关键句，wheel 内随包副本同样要带。
负向对照：删掉任意一条，对应断言即红。
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SOURCES = {
    "policy source": ROOT / "skills" / "horosa-agent" / "SKILL.md",
    "wheel copy": ROOT / "horosa-skill" / "src" / "horosa_skill" / "agent_skill" / "horosa-agent" / "SKILL.md",
}
HEADING = "### Reading responsibly"
RULES = {
    "claims tied to the chart": r"\*\*Tie every claim to the chart\.\*\*",
    "no one-size-fits-all lines": r"would fit anyone",
    "a tradition's view, not fate": r"\*\*A tradition's view, not a certainty\.\*\*",
    "no date of death": r"\*\*No date of death, no fatal diagnosis\.\*\*",
    "professional referral": r"doctor, lawyer or adviser",
    "crisis first": r"\*\*Crisis signals come first\.\*\*",
    "crisis line": r"emergency services\s+or a crisis line",
}


def _section(text: str) -> str:
    start = text.find(HEADING)
    assert start >= 0, f"missing {HEADING!r}"
    rest = text[start + len(HEADING):]
    nxt = re.search(r"\n#{2,3} ", rest)
    return rest[: nxt.start()] if nxt else rest


@pytest.mark.parametrize("label", sorted(SOURCES))
def test_reading_rules_are_in_the_skill(label: str) -> None:
    section = _section(SOURCES[label].read_text(encoding="utf-8"))
    missing = [name for name, pattern in RULES.items() if not re.search(pattern, section)]
    assert not missing, f"{label}: {HEADING} lost {missing}"


def test_the_section_sits_under_reading_a_result() -> None:
    text = SOURCES["policy source"].read_text(encoding="utf-8")
    reading = text.find("## 5. Reading a result")
    refused = text.find("## 6. When a call is refused")
    assert 0 <= reading < text.find(HEADING) < refused
