"""问句里的农历日子与节日：「今年中秋是几号」以前答「目录里没有」，「1990年农历四月廿一」以前被拒，「端午节搬家好吗」以前要用户挑技法。

期望的公历日子取公开历表（2026 中秋 = 09-25、2027 春节 = 02-06、除夕 = 02-05、端午 = 06-09、2024 腊八 = 01-18）。
负向对照（逐条实跑过）：_lunar_target 直接 return None → 日子用例红；asks_which_day 恒 False → 换算不问地点的用例红；
is_birthday 恒 False → 生日用例红；remote.py 里补 0n00 那三行删掉 → 纬度用例红；_LUNAR_MARK_AFTER_YEAR 不换位 → 写法用例红。
"""
from __future__ import annotations

from typing import Any

import pytest

from horosa_skill.engine.dispatch_plan import PlanInputs, plan_tool, query_target, query_window
from horosa_skill.engine.lunar_in_question import asks_which_day, is_birthday, names_lunar_day
from horosa_skill.engine.query_text import normalize_query
from horosa_skill.engine.router import select_tools
from horosa_skill.input_fields import parse_date
from horosa_skill.schemas.tools import DispatchInput

TODAY = {"date": "2026-12-21"}


@pytest.mark.parametrize(("query", "day", "other"), [
    ("今年中秋是几号", "2026-09-25", None), ("除夕是哪天", "2027-02-05", None), ("2027年除夕是哪天", "2027-02-05", "2028-01-25"),
    # 年底说「今年除夕」，指还没到的那个
    ("今年除夕是哪天", "2027-02-05", "2026-02-16"),
    ("2024年腊八节是哪天", "2024-01-18", "2025-01-07"), ("明年端午节", "2027-06-09", None), ("when is chinese new year 2027", "2027-02-06", None),
    ("chinese new year's eve 2027 when", "2027-02-05", "2028-01-25"), ("農曆八月十五是哪天", "2027-09-15", None),
    ("which gregorian date is the 15th day of the 8th lunar month", "2027-09-15", None), ("农历2026年8月15日是公历哪天", "2026-09-25", None),
    ("正月初六开业", "2027-02-11", None), ("八月十五是几号", "2027-09-15", None),
])
def test_a_lunar_day_or_festival_becomes_the_gregorian_day(query: str, day: str, other: str | None) -> None:
    target = query_target(query, TODAY)
    assert (target["date"], target.get("other")) == (day, other)
    window = query_window(query, TODAY)
    assert (window["grain"], window["from"], window["to"]) == ("day", day, day)


@pytest.mark.parametrize("query", ["春节前哪天适合搬家", "国庆到春节期间", "农历生日怎么过", "十月怀胎", "3月15日运势", "八月十五号去旅游"])
def test_spans_and_gregorian_days_are_left_alone(query: str) -> None:
    assert names_lunar_day(normalize_query(query)) is False


@pytest.mark.parametrize("query", ["我农历1990年四月廿一上午十点生，看明年八字", "我1990年中秋出生，看明年八字", "生日是1990年农历四月廿一，明年八字怎么样",
                                   "生日是1990年中秋，明年八字怎么样"])
def test_a_lunar_birthday_is_not_the_day_asked_about(query: str) -> None:
    assert is_birthday(normalize_query(query)) and not asks_which_day(normalize_query(query))
    target = query_target(query, TODAY)
    assert target["year"] == 2027 and "date" not in target
    assert select_tools(DispatchInput(query=query)) == ["bazi_birth"]


def test_the_day_asked_about_survives_a_lunar_birthday_in_the_same_sentence() -> None:
    assert query_target("我农历1990年四月廿一生，今年中秋搬家好吗", TODAY)["date"] == "2026-09-25"
    assert select_tools(DispatchInput(query="我农历四月廿一生，今年中秋搬家好吗")) == ["huangli"]


def test_a_calendar_question_needs_no_place_or_hour() -> None:
    plan = plan_tool("nongli_time", PlanInputs(query="2027年除夕是哪天"))
    assert plan.payload == {"date": "2027-02-05", "time": "12:00", "zone": "+08:00", "lon": "120e00"} and not plan.missing
    assert any("2027-02-05" in line and "2028-01-25" in line for line in plan.warnings)
    # 提问时刻 23:30 不能把答案推到第二天
    late = plan_tool("nongli_time", PlanInputs(query="今年中秋是几号", context={**TODAY, "time": "23:30", "zone": "-05:00", "lat": "40n42", "lon": "74w00"}))
    assert (late.payload["date"], late.payload["time"]) == ("2026-09-25", "12:00")
    asked = plan_tool("nongli_time", PlanInputs(query="中秋是几号")).missing
    assert [fact["fact"] for fact in asked] == ["target_year"] and asked[0]["fields"] == ["context.date"]


@pytest.mark.parametrize("query", ["端午节搬家好吗", "农历八月十五适合搬家吗", "明天搬家好吗"])
def test_a_festival_counts_as_one_named_day(query: str) -> None:
    assert select_tools(DispatchInput(query=query)) == ["huangli"]


@pytest.mark.parametrize("text", ["1990年农历四月廿一", "1990年阴历四月二十一", "农历1990年四月二十一", "一九九〇年农历四月廿一日", "1990年農曆四月廿一",
                                  "1990年农历4月21日", "1990年四月二十一"])
def test_every_common_spelling_of_a_lunar_date_is_read(text: str) -> None:
    assert parse_date(text).value == "1990-05-15"


def test_a_plain_gregorian_date_stays_gregorian() -> None:
    assert parse_date("1990年4月21日").value == "1990-04-21"


def test_the_lunar_conversion_does_not_need_a_latitude(tmp_path) -> None:
    """纬度标着可不填，后端缺了却 HTTP 500（Index 1 out of bounds）。"""
    from horosa_skill.config import Settings
    from horosa_skill.service import HorosaSkillService

    sent: list[dict[str, Any]] = []

    class Client:
        server_root = "http://127.0.0.1:9"

        def probe(self, _endpoint: str) -> bool:
            return True

        def call(self, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
            sent.append(payload)
            return {"year": "二〇二六", "month": "八月", "day": "十五"}

    settings = Settings(server_root="http://127.0.0.1:9", chart_server_root="http://127.0.0.1:9", db_path=tmp_path / "m.db", output_dir=tmp_path / "runs")
    HorosaSkillService(settings, client=Client()).run_tool(
        "nongli_time", {"date": "2026-09-25", "time": "12:00", "zone": "+08:00", "lon": "120e00", "defaults_accepted": True}, save_result=False)
    assert sent and all(payload["lat"] == "0n00" for payload in sent)
