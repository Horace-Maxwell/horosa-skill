"""问句点名的行星 / 长区间的星历 / 「下一次某星回归」/ 逆行退回上一座的入座时刻（v0.58.0-dev）。

修前（真机实测）：问「金星回归是哪天」列的是土木交；引擎从出生数起最多 12 回，三十多岁的人查不到下一次；「明年行运」的触发表
60 行到一月中旬就断了，正文没说后面还有；星历里逆行退回上一座的入座恒写成当日零点（2027 年四次全晚一天）。
负向对照（逐条实跑过，见各用例）：_apply_named_bodies 直接 return → 分派用例红；_ephemeris_cut_notes 返回 [] → 截断用例红；
入座时刻自 v3.18.0 起由后端直接给准，skill 的订正已退役（金标在 test_sync311_newtools）；_extrareturns_after 不筛 transitBody == natalPoint → 回归用例红。
"""
from __future__ import annotations

from pathlib import Path

import pytest
from test_sync313_predictive import BIRTH, RecordingClient, _section, _service

from horosa_skill.engine.dispatch_plan import PlanInputs, plan_tool
from horosa_skill.engine.named_in_question import bodies_in

EPH = "/astroextra/ephemeris"
NATAL = {"date": "1990-05-15", "time": "10:30", "zone": "+08:00", "lat": "31n14", "lon": "121e28"}
CONTEXT = {"date": "2026-12-21", "time": "12:00", "zone": "+08:00", "lat": "31n14", "lon": "121e28"}
NO_MOON = ["Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"]


@pytest.mark.parametrize(("query", "expected"), [
    ("金星回归是哪天", ["Venus"]), ("水逆什么时候", ["Mercury"]), ("木星土星合相", ["Jupiter", "Saturn"]), ("天王星过宫", ["Uranus"]),
    ("when is my next Saturn return", ["Saturn"]), ("Mars and Venus transits", ["Venus", "Mars"]), ("月亮行运", ["Moon"]),
    # 不是在点名那颗星
    ("太阳返照", []), ("月亮返照", []), ("新月满月", []), ("next full moon", []), ("Sunday", []), ("水瓶座运势", []), ("金牛座", []),
    ("明年行运", []), ("", []),
])
def test_bodies_named_in_the_question(query, expected) -> None:
    assert bodies_in(query) == expected


def _plan(tool: str, query: str, context: dict | None = None, birth: dict | None = None):
    return plan_tool(tool, PlanInputs(query=query, birth_fields=dict(NATAL if birth is None else birth), context=dict(CONTEXT if context is None else context)))


@pytest.mark.parametrize(("query", "planets", "transit"), [
    ("明年行运", NO_MOON, NO_MOON[3:]), ("下个月行运", NO_MOON, None), ("本周行运", None, None), ("明年土星行运", ["Saturn"], None),
])
def test_long_windows_leave_out_the_fast_bodies(query, planets, transit) -> None:
    plan = _plan("ephemeris", query)
    assert plan.payload.get("planets") == planets and plan.payload.get("transitPlanets") == transit
    assert bool(planets) == any("planets" in note for note in plan.warnings)


def test_a_planet_return_asks_for_that_body_from_today() -> None:
    plan = _plan("extrareturns", "下一次金星回归")
    assert plan.payload["erBodies"] == ["Venus"] and plan.payload["erAfter"] == "2026-12-21"
    plain = _plan("extrareturns", "行星回归", context={})
    assert "erBodies" not in plain.payload and "erAfter" not in plain.payload


# ─────────────────────────── 星历 ───────────────────────────

def _eph(tmp_path: Path, answer, **extra):
    client = RecordingClient({EPH: answer})
    env = _service(tmp_path, client).run_tool("ephemeris", {**BIRTH, "startDate": "2027-01-01", "endDate": "2027-12-31", **extra}, save_result=False)
    return env, client.payloads(EPH)


def _transits(count: int) -> list[dict]:
    return [{"datetime": f"2027-01-{1 + i // 4:02d} {i % 4:02d}:00:00", "type": "transit_aspect", "transitBody": "Mars", "natalPoint": "Sun",
             "aspect": 90.0, "orb": 0.0, "lon": 1.0, "speed": 1.0} for i in range(count)]


def test_the_chosen_bodies_reach_the_backend(tmp_path: Path) -> None:
    env, calls = _eph(tmp_path, {"ingresses": [], "transitAspects": _transits(3)}, planets="mars, Sun", transitPlanets=["Mars"])
    assert env.ok, env.error
    assert calls[0]["planets"] == ["Sun", "Mars"] and calls[0]["includeTransits"] is False
    assert calls[1]["planets"] == ["Mars"] and calls[1].get("includeTransits") is not False
    assert "行运触发只列 火" in env.data["snapshot_text"]


def test_an_unknown_body_is_refused_before_the_ephemeris_runs(tmp_path: Path) -> None:
    env, calls = _eph(tmp_path, {"ingresses": []}, planets=["Chiron"])
    assert env.ok is False and env.error.code == "tool.predictive_invalid_option" and calls == []


def test_every_event_of_the_window_is_listed(tmp_path: Path) -> None:
    """v3.18.0 起正文列全区间内的事件（此前每张表只列前 60 行）；逆行退回上一座的时刻由引擎算准，skill 不再另发校正请求。"""
    env, calls = _eph(tmp_path, {"ingresses": [], "transitAspects": _transits(75)})
    assert env.ok, env.error
    assert env.data["snapshot_text"].count("| 火 | 90° | 日 |") == 75 and env.warnings == [] and len(calls) == 1


# ─────────────────────────── 指定日期后的回归 ───────────────────────────

def _returns(tmp_path: Path, **extra):
    rows = [{"transitBody": a, "natalPoint": b, "datetime": when, "speed": speed} for a, b, when, speed in (
        ("Venus", "Mercury", "2027-02-01 00:00:00", 1.2), ("Venus", "Venus", "2027-04-30 16:40:00", 1.2),
        ("Mercury", "Mercury", "2027-04-29 08:00:00", 1.1), ("Mercury", "Mercury", "2027-05-20 08:00:00", -0.4))]
    client = RecordingClient({EPH: {"transitAspects": rows}, "/astroextra/planetreturn": {"returns": [], "natalLon": 10.0}})
    env = _service(tmp_path, client).run_tool("extrareturns", {**BIRTH, **extra}, save_result=False)
    return env, client


def test_the_next_returns_after_a_date(tmp_path: Path) -> None:
    env, client = _returns(tmp_path, erBodies=["Venus", "Mercury", "Pluto", "Node"], erAfter="2026-12-21")
    assert env.ok, env.error
    lines = _section(env.data["snapshot_text"], "指定日期后的回归").splitlines()
    assert lines[0].startswith("区间：2026-12-21 至 2028-12-21") and "月交返照：这里不列，见 [多重回归]" in lines
    assert "金星返照：2027-04-30 16:40:00" in lines and "冥王星返照：这段时间内没有" in lines
    assert "水星返照：2027-04-29 08:00:00、2027-05-20 08:00:00（逆行经过）" in lines
    ask = client.payloads(EPH)[0]
    assert ask["aspects"] == [0] and sorted(ask["planets"]) == sorted(ask["natalPoints"]) == ["Mercury", "Pluto", "Venus"]
    assert all("erAfter" not in payload for _endpoint, payload in client.calls)


def test_without_a_date_there_is_no_such_section_and_no_placeholder(tmp_path: Path) -> None:
    env, client = _returns(tmp_path)
    assert env.ok, env.error
    text = env.data["export_snapshot"]["export_text"]
    assert "指定日期后的回归" not in text and "日月返照年表" not in text and client.payloads(EPH) == []


def test_a_bad_date_is_refused_before_any_call(tmp_path: Path) -> None:
    env, client = _returns(tmp_path, erAfter="next year")
    assert env.ok is False and env.error.code == "tool.extrareturns_invalid_date" and client.calls == []
