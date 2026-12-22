"""问句里点名的东西都要用上：牌组、卦名、印度盘格局名、逆行 / 行运，以及目录里没有的技法（v0.58.0-dev）。

修前：「用雷诺曼看感情」「风水涣是什么意思」「我是不是 manglik」都回「没有匹配的技法」，而引擎一直会算；「帮我算称骨」同样
只说没对上，不说目录里没有、也不给最接近的。负向对照（实跑过）：decks_in 恒 [] → 牌组用例红；NOT_IN_CATALOGUE 的 nearest 写错
一个工具名 → 第一个用例红；_plan_sky_events 恒 None → 逆行用例红。
"""
from __future__ import annotations

import pytest

from horosa_skill.engine import intents
from horosa_skill.engine.dispatch_plan import PlanInputs, plan_tool
from horosa_skill.engine.named_in_question import DECK_WORDS, asks_hexagram_meaning, decks_in, hexagrams_in
from horosa_skill.engine.query_text import normalize_query
from horosa_skill.engine.registry import TOOL_DEFINITIONS
from horosa_skill.engine.router import route
from horosa_skill.errors import DispatchResolutionError
from horosa_skill.schemas.tools import DispatchInput

NOW = {"date": "2026-12-21", "time": "20:00", "zone": "+08:00", "lat": "31n14", "lon": "121e28"}
BIRTH = {"date": "1990-05-15", "time": "10:30", "zone": "+08:00", "lat": "31n14", "lon": "121e28", "gender": 1}


def _plan(tool: str, query: str, *, birth: bool = False, context: dict | None = None):
    given = dict(BIRTH) if birth else {}
    return plan_tool(tool, PlanInputs(query=query, birth=given, birth_fields=dict(given), context=NOW if context is None else context))


@pytest.mark.parametrize("key", sorted(intents.NOT_IN_CATALOGUE))
def test_a_missing_technique_names_only_real_neighbours(key) -> None:
    """说「没有」的那一项真的没有，给的「最接近」真的都在。"""
    pattern, zh, en, nearest, note_zh, note_en = intents.NOT_IN_CATALOGUE[key]
    assert key not in TOOL_DEFINITIONS
    assert nearest and all(tool in TOOL_DEFINITIONS for tool in nearest), nearest
    assert all((pattern, zh, en, note_zh, note_en))


@pytest.mark.parametrize(("query", "nearest"), [
    ("帮我抽一支观音灵签", "lingqian"), ("诸葛神数", "lingqian"), ("算一下我的生命灵数", "zhufang"), ("what is my life path number", "zhufang"), ("称骨算命", "bazi_birth"),
    ("cast the runes for me", "tarot"), ("我的本命宿是哪一宿", "xianqin"), ("纳迪叶占星", "india_chart"),
    ("my MBTI type", "chart"), ("看看生物节律", "ephemeris"),
])
def test_a_missing_technique_is_said_plainly_with_the_nearest_ones(query, nearest) -> None:
    with pytest.raises(DispatchResolutionError) as excinfo:
        route(DispatchInput(query=query))
    assert excinfo.value.code == "dispatch.no_matching_tool"
    candidates = [row["tool"] if isinstance(row, dict) else row for row in excinfo.value.details["candidates"]]
    assert nearest in candidates


def test_character_divination_stays_out_of_scope() -> None:
    with pytest.raises(DispatchResolutionError) as excinfo:
        route(DispatchInput(query="测字：福"))
    assert excinfo.value.code == "dispatch.out_of_scope"


@pytest.mark.parametrize(("key", "words"), [(key, words) for key, _label, words in DECK_WORDS])
def test_every_deck_word_reaches_tarot_with_that_deck(key, words) -> None:
    for word in words:
        query = f"{word} reading" if word.isascii() else f"用{word}看看感情"
        assert [found for found, _ in decks_in(normalize_query(query))] == [key], word
        assert "tarot" in route(DispatchInput(query=query)).tools, word
        assert _plan("tarot", query).payload["deck"] == key, word


def test_two_decks_named_leaves_the_choice_open() -> None:
    assert "deck" not in _plan("tarot", "雷诺曼和韦特塔罗哪个准").payload


@pytest.mark.parametrize(("query", "names"), [
    ("风水涣是什么意思", ["风水涣"]), ("第五十九卦", ["风水涣"]), ("hexagram 59 meaning", ["风水涣"]), ("乾为天什么意思", ["乾为天"]),
    ("晋卦怎么解", ["火地晋"]), ("帮我解卦", []), ("第六十五卦", []), ("水地比之坎为水", ["水地比", "坎为水"]),
])
def test_hexagram_names_and_numbers(query, names) -> None:
    assert hexagrams_in(query) == names


def test_asking_what_a_hexagram_means_does_not_cast_one() -> None:
    assert route(DispatchInput(query="风水涣是什么意思")).tools == ["gua_desc"]
    assert asks_hexagram_meaning("风水涣是什么意思") and not asks_hexagram_meaning("用六爻看看能不能升职")
    plan = _plan("gua_desc", "风水涣是什么意思")
    assert plan.payload.get("name") and plan.warnings


@pytest.mark.parametrize(("query", "tool"), [
    ("am I manglik", "india_chart"), ("Sade Sati 什么时候开始", "india_chart"), ("金星回归在哪天", "extrareturns"),
    ("水星什么时候逆行", "ephemeris"), ("transits this week", "ephemeris"),
])
def test_named_ideas_reach_the_technique_that_computes_them(query, tool) -> None:
    assert route(DispatchInput(query=query)).tools == [tool]


def test_a_retrograde_question_needs_no_birth_data() -> None:
    plan = _plan("ephemeris", "2027 年水星什么时候逆行")
    assert not plan.missing and plan.payload["includeTransits"] is False
    assert (plan.payload["startDate"], plan.payload["endDate"]) == ("2027-01-01", "2027-12-31")
    assert any("没有出生数据" in warning for warning in plan.warnings)
    assert "includeTransits" not in _plan("ephemeris", "2027 年行运", birth=True).payload
