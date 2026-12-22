"""问句里的时段 → 确切的起止日期 → 八字 / 紫微 / 星历的入参（v0.58.0-dev）。

修前：「我1990年5月15日生，看明年八字」推的是 1990 年；「下周」「这个月」「3月15日」「下周三」都认不出，八字只回本命与大运；
period.liuri 给几号时 Python 把它转成日期字符串、引擎按数字比 → 流日整行悄悄没了。
负向对照（实跑过）：_without_birth 原样返回 → 出生日期用例红；_apply_luck_period 直接 return → 运限用例红；_luck_period 把 liuri
的几号改成引擎不认的字符串 → 流日用例红。
"""
from __future__ import annotations

import pytest

from horosa_skill.config import Settings
from horosa_skill.engine.dispatch_plan import PlanInputs, plan_tool, query_window
from horosa_skill.engine.hecan_select import select
from horosa_skill.errors import ToolValidationError
from horosa_skill.memory.store import MemoryStore
from horosa_skill.schemas.tools import DispatchInput
from horosa_skill.service import HorosaSkillService

TODAY = {"date": "2026-12-21"}   # 星期一
BIRTH = {"date": "1990-05-15", "time": "10:30", "zone": "+08:00", "lat": "31n14", "lon": "121e28", "gender": 1}


def _span(query: str, context: dict | None = None, birth_date: str | None = None):
    window = query_window(query, TODAY if context is None else context, birth_date)
    return window and (window.get("grain"), window.get("from"), window.get("to"))


@pytest.mark.parametrize(("query", "expected"), [
    ("今日运势", ("day", "2026-12-21", "2026-12-21")), ("大后天", ("day", "2026-12-24", "2026-12-24")),
    ("daily horoscope", ("day", "2026-12-21", "2026-12-21")),
    ("本周运势", ("week", "2026-12-21", "2026-12-27")), ("next week", ("week", "2026-12-28", "2027-01-03")),
    ("这个月", ("month", "2026-12-01", "2026-12-31")), ("下个月财运", ("month", "2027-01-01", "2027-01-31")),
    ("明年三月事业", ("month", "2027-03-01", "2027-03-31")), ("2028年2月", ("month", "2028-02-01", "2028-02-29")),
    ("明年运势", ("year", "2027-01-01", "2027-12-31")), ("2027 forecast", ("year", "2027-01-01", "2027-12-31")),
    ("明年3月15日", ("day", "2027-03-15", "2027-03-15")), ("3月15日适合搬家吗", ("day", "2027-03-15", "2027-03-15")),
    ("周三", ("day", "2026-12-23", "2026-12-23")), ("下周三", ("day", "2026-12-30", "2026-12-30")), ("next Friday", ("day", "2027-01-01", "2027-01-01")),
    # 不是公历时段的，不换
    ("明年农历三月", ("year", "2027-01-01", "2027-12-31")), ("农历三月十五", ("day", "2027-04-21", "2027-04-21")), ("农历", None), ("周日小限", None), ("每周一", None), ("十月怀胎", None),
    ("3个月内能不能升职", None), ("看看八字", None),
])
def test_windows(query, expected) -> None:
    assert _span(query) == expected


@pytest.mark.parametrize("query", [
    "我1990年5月15日生，看明年八字", "生于1990-05-15，明年运势", "1990年5月生的人，明年怎么样", "born 1990-05-15, forecast for 2027",
])
def test_the_birth_date_is_never_the_target(query) -> None:
    assert _span(query) == ("year", "2027-01-01", "2027-12-31")


def test_the_birth_date_given_in_the_payload_is_skipped_too() -> None:
    assert _span("1990年5月15日，明年八字", birth_date="1990-05-15")[1] == "2027-01-01"


@pytest.mark.parametrize("query", ["今日运势", "本周运势", "下个月", "明年", "3月15日", "周三"])
def test_without_today_nothing_is_guessed(query) -> None:
    assert query_window(query, {}).get("needs_context")


def _plan(tool: str, query: str, context: dict | None = None):
    return plan_tool(tool, PlanInputs(query=query, birth=dict(BIRTH), birth_fields=dict(BIRTH), context=TODAY if context is None else context))


@pytest.mark.parametrize("tool", ["bazi_birth", "ziwei_birth"])
def test_the_window_becomes_the_luck_period(tool) -> None:
    week = _plan(tool, "下周运势")
    assert week.payload["period"] == {"from": "2026-12-28", "to": "2027-01-03"} and week.warnings
    assert _plan(tool, "明年运势").payload["period"] == {"liunian": [2027], "liuyue": list(range(1, 13))}
    assert "period" not in _plan(tool, "看看命盘").payload
    unknown = _plan(tool, "下周运势", {})
    assert "period" not in unknown.payload and not unknown.missing and "context.date" in unknown.warnings[0]


def test_the_ephemeris_covers_the_whole_window() -> None:
    assert (lambda p: (p["startDate"], p["endDate"]))(_plan("ephemeris", "下周行运").payload) == ("2026-12-28", "2027-01-03")


def test_a_date_without_a_year_is_disclosed() -> None:
    plan = plan_tool("huangli", PlanInputs(query="3月15日适合搬家吗", context=TODAY))
    assert plan.payload["date"] == "2027-03-15" and any("没写年份" in warning for warning in plan.warnings)


def test_timing_questions_cross_check_three_systems() -> None:
    assert select(DispatchInput(query="本周运势"), max_tools=5).tools == ["bazi_birth", "ziwei_birth", "ephemeris"]


# ── period 入参 ──────────────────────────────────────────────────────────


def _service(tmp_path) -> HorosaSkillService:
    settings = Settings(server_root="http://127.0.0.1:9", chart_server_root="http://127.0.0.1:9", data_dir=tmp_path,
                        runtime_root=tmp_path / "runtime", db_path=tmp_path / "memory.db", output_dir=tmp_path / "runs", trace_enabled=False)
    return HorosaSkillService(settings, store=MemoryStore(settings))


def _bazi(tmp_path, period) -> str:
    result = _service(tmp_path).run_tool("bazi_birth", {**BIRTH, "agent_confirmed_settings": True, "period": period}, save_result=False)
    assert result.ok, result.error
    text = result.data["export_snapshot"]["export_text"]
    return text[text.index("[多运限·指定时段]"):] if "[多运限·指定时段]" in text else ""


def test_flow_days_are_printed_by_number_and_by_date(tmp_path) -> None:
    by_number = _bazi(tmp_path, {"liunian": [2027], "liuyue": [2], "liuri": [15]})
    by_date = _bazi(tmp_path, {"liuri": ["2027-03-15"]})
    assert "流日：2027-03-15 癸巳" in by_number and by_number == by_date


def test_a_week_across_a_solar_term_shows_both_months(tmp_path) -> None:
    text = _bazi(tmp_path, {"from": "2027-02-01", "to": "2027-02-07"})
    assert text.count("流日：") == 7 and text.count("流月：") == 2


@pytest.mark.parametrize("tool", ["bazi_birth", "ziwei_birth"])
@pytest.mark.parametrize(("period", "field"), [
    ({"from": "2027-03-01"}, "to"), ({"from": "2027-03-07", "to": "2027-03-01"}, "to"), ({"from": "2027-01-01", "to": "2027-12-31"}, "to"),
    ({"from": "下周", "to": "2027-03-01"}, "from"), ({"liuri": ["2027-02-30"]}, "liuri"), ({"liuri": [40]}, "liuri"),
    ({"liunian": ["明年"]}, "liunian"), ({"month": [3]}, "month"),
])
def test_an_unreadable_period_is_refused(tmp_path, tool, period, field) -> None:
    with pytest.raises(ToolValidationError) as excinfo:
        _service(tmp_path)._luck_period(tool, period)
    assert excinfo.value.code == "tool.invalid_option" and excinfo.value.details["field"] == f"period.{field}"


def test_zi_wei_keeps_its_own_keys(tmp_path) -> None:
    service = _service(tmp_path)
    assert service._luck_period("ziwei_birth", {"daxianOrd": 3, "liunian": "2027"}) == {"daxianOrd": [3], "liunian": [2027]}
    with pytest.raises(ToolValidationError):
        service._luck_period("bazi_birth", {"daxianOrd": 3})
