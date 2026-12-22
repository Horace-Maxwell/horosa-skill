"""问句里的目的地 / 日月食 / 节气 / 生命牌，以及「没触发的条件段不占位」（v0.58.0-dev）。

修前（真机实测）：「搬到纽约以后的重置盘」给的是出生地的盘；「占星地图看看东京」没有落点分析；「下一次日食」回的是此刻的择日动盘；
「2027 年立春是几点」十二段全写「未返回」；「我的生命牌」没有生命牌；世俗盘一份印 28 句「本次本地计算结果未返回」。
负向对照（逐条实跑过）：_apply_destination / _apply_eclipse_search / _apply_solar_terms / _apply_birth_cards 直接 return → 各自的分派用例红；
_resolve_destination 原样返回 → 坐标用例红；去掉 relocation 的缺地点拒绝 → 拒绝用例红；不补四个分至 → 节气盘用例红；
_conditional_section_failed 恒真 → 条件段用例红；router 里不看 RELOCATING → 选技法用例红。
"""
from __future__ import annotations

from pathlib import Path

import pytest
from test_sync313_predictive import BIRTH, RecordingClient, RecordingJs, _js, _service

from horosa_skill.engine.dispatch_plan import PlanInputs, plan_tool
from horosa_skill.engine.places_in_question import destinations_in
from horosa_skill.engine.router import select_tools
from horosa_skill.errors import DispatchResolutionError, ToolValidationError
from horosa_skill.exports.parser import parse_export_content
from horosa_skill.schemas.tools import DispatchInput
from horosa_skill.schemas.tools.cn_divination import TarotInput
from horosa_skill.service._context import _degrade_collector
from horosa_skill.service.export import _build_generated_export_snapshot

NATAL = {"date": "1990-05-15", "time": "08:30", "zone": "+09:00", "lat": "31n14", "lon": "121e28", "gender": 1}
CONTEXT = {"date": "2026-12-21", "time": "12:00", "zone": "+08:00", "lat": "31n14", "lon": "121e28"}


def _plan(tool: str, query: str, **extra):
    return plan_tool(tool, PlanInputs(query=query, birth=dict(NATAL), birth_fields=dict(NATAL), context=dict(CONTEXT), **extra))


# ─────────────────────────── 目的地 ───────────────────────────

@pytest.mark.parametrize(("query", "cities"), [
    ("搬到纽约以后的重置盘", ["纽约"]), ("紐約適合我嗎", ["紐約"]), ("东京和大阪哪个更适合我", ["东京", "大阪"]), ("relocation chart for London", ["London"]),
    ("I was born in Paris and want to move to New York", ["New York"]), ("我1990年5月15日生在上海，搬到旧金山后的重置盘", ["旧金山"]),
    ("上海人，想去成都定居", ["成都"]), ("从北京搬到深圳好不好", ["深圳"]),
    # 没有点名城市，或只是普通词
    ("占星地图", []), ("看看我的占星地图平安吗", []), ("去国外发展", []), ("到底去哪里好", []), ("我想移民加拿大", []), ("去和平的地方住", []), ("", []),
])
def test_destinations_named_in_the_question(query, cities) -> None:
    assert destinations_in(query) == cities


def test_a_named_city_becomes_the_place_to_look_at() -> None:
    plan = _plan("relocation", "搬到纽约以后的重置盘")
    assert plan.payload["relocPlace"] == "纽约" and not plan.missing
    plan = _plan("acg", "占星地图，东京和大阪哪个更好")
    assert plan.payload["clickPlace"] == "东京" and any("大阪" in note for note in plan.warnings)
    given = _plan("relocation", "搬到纽约以后的重置盘", preferences={"relocLat": "51n30", "relocLon": "0w07"})
    assert "relocPlace" not in given.payload


def test_a_relocation_chart_without_a_city_asks_which() -> None:
    assert _plan("relocation", "重置盘").missing
    assert not _plan("acg", "占星地图").missing


class _RealPlaces(RecordingJs):
    """地名解析走真的 JS 地名库，其余照旧是桩。"""

    def __init__(self, tmp_path: Path) -> None:
        super().__init__()
        self.places = _js(tmp_path)

    def run(self, tool_name: str, payload: dict) -> dict:
        return self.places.run(tool_name, payload) if tool_name == "place_search" else super().run(tool_name, payload)


def test_the_city_reaches_the_engine_as_coordinates(tmp_path: Path) -> None:
    service = _service(tmp_path, js=_RealPlaces(tmp_path))
    env = service.run_tool("relocation", {**BIRTH, "relocPlace": "伦敦"}, save_result=False)
    assert env.input_normalized["relocLat"] == "51n30" and env.input_normalized["relocLon"].startswith("0w")
    assert any("relocPlace" in note for note in env.warnings)
    env = service.run_tool("acg", {**BIRTH, "clickPlace": "东京"}, save_result=False)
    assert env.input_normalized["clickLat"] == pytest.approx(35.68, abs=0.1) and env.input_normalized["clickLon"] == pytest.approx(139.7, abs=0.2)


def test_a_relocation_chart_without_a_place_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ToolValidationError) as caught:
        _service(tmp_path).run_tool("relocation", dict(BIRTH), save_result=False)
    assert caught.value.code == "tool.missing_field" and "relocPlace" in str(caught.value.details)


@pytest.mark.parametrize("query", ["我去伦敦发展合适吗", "我想移民加拿大，哪个城市好", "东京适合我吗"])
def test_where_to_live_is_the_users_choice_of_technique(query) -> None:
    with pytest.raises(DispatchResolutionError) as caught:
        select_tools(DispatchInput(query=query))
    assert caught.value.details["candidates"][:2] == ["acg", "relocation"]


def test_moving_house_is_still_a_matter_of_dates() -> None:
    assert select_tools(DispatchInput(query="明天适合搬家吗")) == ["huangli"]


def test_the_eclipse_path_is_drawn_when_asked() -> None:
    assert _plan("acg", "占星地图的日食路径").payload["eclipse"] == "prenatal"
    assert "eclipse" not in _plan("acg", "占星地图").payload


# ─────────────────────────── 日月食 ───────────────────────────

@pytest.mark.parametrize(("query", "kind", "start"), [
    ("下一次日食是什么时候", "solar", "2026-12-21"), ("2027年有几次月食", "lunar", "2027-01-01"), ("什么时候有日全食", "solar", "2026-12-21"),
    ("when is the next lunar eclipse", "lunar", "2026-12-21"), ("2025年的日食", "solar", "2025-01-01"), ("今年的日月食", "solar", "2026-01-01"),
])
def test_an_eclipse_question_searches_eclipses(query, kind, start) -> None:
    plan = _plan("qizhengelection", query)
    assert (plan.payload["action"], plan.payload["kind"], plan.payload["date"]) == ("eclipses", kind, start)
    assert any("kind=lunar" in note and "另调一次" in note for note in plan.warnings) is (query == "今年的日月食")


def test_an_election_question_is_left_alone() -> None:
    assert "action" not in _plan("qizhengelection", "七政择日").payload


# ─────────────────────────── 节气 ───────────────────────────

def test_a_solar_term_question_gets_the_table_or_the_one_chart() -> None:
    assert _plan("jieqi_year", "2027年立春是几点").payload.get("seedOnly") is True
    chart = _plan("jieqi_year", "2027年春分盘").payload
    assert chart["jieqis"] == ["春分"] and not chart.get("seedOnly")


def test_the_year_charts_default_to_the_four_quarters(tmp_path: Path) -> None:
    sent = []
    for extra in ({}, {"jieqis": ["立春"]}, {"seedOnly": True}):
        client = RecordingClient()
        _service(tmp_path, client).run_tool("jieqi_year", {"year": "2027", "zone": "+08:00", "lat": "31n14", "lon": "121e28", "agent_confirmed_settings": True, **extra},
                                            save_result=False)
        sent.append(next(payload.get("jieqis") for endpoint, payload in client.calls if endpoint.endswith("/jieqi/year")))
    assert sent == [["春分", "夏至", "秋分", "冬至"], ["立春"], None]


# ─────────────────────────── 生命牌 ───────────────────────────

def test_birth_cards_take_the_birth_date() -> None:
    assert _plan("tarot", "我的塔罗生命牌是什么").payload["birth"] == {"year": 1990, "month": 5, "day": 15}
    assert _plan("tarot", "我的生命牌和今年的流年牌").payload["birth"]["refYear"] == 2026
    assert "birth" not in _plan("tarot", "用塔罗看感情").payload
    assert plan_tool("tarot", PlanInputs(query="我的生命牌", context=dict(CONTEXT))).missing


@pytest.mark.parametrize("given", ["1990-05-15", {"date": "1990-05-15"}, {"year": 1990, "month": 5, "day": 15}])
def test_a_plain_birth_date_is_understood(given) -> None:
    birth = TarotInput(**CONTEXT, birth=given).birth
    assert {key: birth[key] for key in ("year", "month", "day")} == {"year": 1990, "month": 5, "day": 15}


# ─────────────────────────── 条件段 ───────────────────────────

def _export(*notes: str, sections: str = "[世俗入宫]\n木星主事") -> dict:
    text = f"[起盘信息]\n日期：2026-03-20\n\n{sections}"
    with _degrade_collector() as collected:
        collected.extend(notes)
        return _build_generated_export_snapshot(
            technique="mundane", tool_name="mundane", input_normalized={}, response_data={}, snapshot_text=text,
            parsed_snapshot=parse_export_content(technique="mundane", content=text),
        )


def test_an_untriggered_conditional_section_is_named_not_faked() -> None:
    export = _export()
    titles = [section["title"] for section in export["sections"]]
    assert "日食图" in export["absent_conditional_sections"] and "日食图" not in titles and "日食图" not in export["selected_sections"]
    assert "未返回「日食图」" not in export["export_text"] and "不是计算失败" in export["absent_conditional_note"]
    assert [section["index"] for section in export["sections"]] == list(range(1, len(titles) + 1))
    # 每次都该有的段没出来，照旧明说
    assert "未返回「宫位宫头」" in export["export_text"] and "宫位宫头" not in export["absent_conditional_sections"]


@pytest.mark.parametrize("note", ["[日食图] 计算失败：后端 500", "段「日食图」本次未生成"])
def test_a_conditional_section_that_failed_keeps_its_placeholder(note) -> None:
    export = _export(note)
    assert "日食图" not in export["absent_conditional_sections"] and "未返回「日食图」" in export["export_text"]


def test_a_conditional_section_that_was_computed_stays() -> None:
    export = _export(sections="[日食图]\n食甚 2026-08-12")
    assert "食甚 2026-08-12" in export["export_text"] and "日食图" not in export["absent_conditional_sections"]


@pytest.mark.parametrize(("given", "asks"), [({}, True), ({"relocPlace": "伦敦"}, False), ({"relocLat": "51n30", "relocLon": "0w07"}, False), ({"relocLat": "51n30"}, True)])
def test_the_gate_accepts_a_city_or_coordinates_for_the_new_place(given: dict[str, str], asks: bool) -> None:
    """给了经纬度还问「重置到哪个城市」。负向对照（实跑过）：字段写回 relocPlace → 坐标那条红。"""
    from horosa_skill.agent_guidance import validate_agent_preflight

    birth = {key: value for key, value in BIRTH.items() if key not in ("agent_confirmed_settings", "defaults_accepted")}
    result = validate_agent_preflight("relocation", {**birth, **given})
    assert (not result["ok"]) is asks, result
