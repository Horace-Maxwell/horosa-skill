"""查资料的问句读成检索条件：玄史（朝代 + 天象类 / 史书）、名人库（星座 / 职业 / 生日 / 出生年）、名词解释（v0.58.0-dev）。

修前（真机实测）：整句话直接当检索词——「唐朝有多少次日食」0 条（按条件查 611 条），「物理学家里谁和我一样太阳金牛」0 条（22 人），
「晋书」与库里的繁体「晉書」对不上恒为 0 条；「什么是空亡」列五种排盘让用户挑，知识库里明明有 43 段。
负向对照（逐条实跑过）：_plan_library_lookup 直接 return → 分派用例红；_stored_history 原样返回 → 史书用例红；_astrodata_patterns 只留原词
→ 繁体用例红；_attach_term_passages 直接 return → 名词用例红；「asc」不加 has_time → 上升用例红；asks_history 恒假 → 路由用例红。
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from test_sync313_predictive import RecordingClient, _service

from horosa_skill.engine.dispatch_plan import PlanInputs, plan_tool
from horosa_skill.engine.lookup_question import asks_celebrity, asks_history, asks_meaning, celebrity_lookup, history_lookup
from horosa_skill.engine.query_text import normalize_query
from horosa_skill.engine.router import select_tools
from horosa_skill.errors import DispatchResolutionError, ToolTransportError, ToolValidationError
from horosa_skill.schemas.tools import DispatchInput
from horosa_skill.schemas.tools.facades import XuanshiInput


# ─────────────────────────── 玄史 ───────────────────────────

@pytest.mark.parametrize(("query", "expected"), [
    ("唐朝有多少次日食", {"action": "celestial", "omen": "日食", "dynasty": "唐"}),
    ("《晋书》里荧惑守心的记录", {"action": "celestial", "omen": "五星", "history": "晉書", "q": "荧惑守心"}),
    ("《晉書》裡熒惑守心的記錄", {"action": "celestial", "omen": "五星", "history": "晉書", "q": "荧惑守心"}),
    ("旧唐书里的日食", {"action": "celestial", "omen": "日食", "history": "舊唐書"}),
    ("玄史：汉朝的彗星", {"action": "celestial", "omen": "彗孛", "year_from": -206, "year_to": 220}),
    ("宋代流星记录", {"action": "celestial", "omen": "流星", "history": "宋史"}),
    ("历史上五星连珠发生过几次", {"action": "celestial", "omen": "五星"}),
    ("古代的彗星有什么说法", {"action": "celestial", "omen": "彗孛"}),
    ("史书里关于李淳风的记载", {"action": "search", "q": "李淳风"}),
    ("唐代相术故事", {"action": "events", "dynasty": "唐", "q": "相术"}),
    ("", {}),
])
def test_history_questions_become_conditions(query, expected) -> None:
    assert history_lookup(query) == expected


@pytest.mark.parametrize(("query", "expected"), [
    ("唐朝有多少次日食", True), ("《晋书》里荧惑守心的记录", True), ("古代的彗星有什么说法", True), ("玄史里郭璞是谁", True),
    ("下一次日食是什么时候", False), ("今年有几次月食", False), ("明朝那些事", False), ("流星雨许愿灵吗", False), ("金代表什么", False), ("占验是什么意思", False),
])
def test_what_counts_as_a_history_question(query, expected) -> None:
    assert asks_history(normalize_query(query)) is expected


@pytest.mark.parametrize(("given", "stored"), [("晋书", "晉書"), ("《后汉书》", "後漢書"), ("晉書", "晉書"), ("太平廣記", "太平廣記"), (None, None)])
def test_a_simplified_book_name_finds_the_stored_one(given, stored) -> None:
    assert XuanshiInput(history=given).history == stored
    if given:
        assert XuanshiInput(histories=[given]).histories == [stored]


# ─────────────────────────── 名人库：问句 ───────────────────────────

@pytest.mark.parametrize(("query", "expected"), [
    ("物理学家里有谁和我一样太阳金牛", {"sun": "tau", "query": "物理学家", "scope": "bio"}),
    ("哪些名人和我同一天生日", {"category": "生日:5月15日"}),
    ("3月14日出生的名人", {"category": "生日:3月14日"}),
    ("名人库里的爱因斯坦", {"query": "爱因斯坦", "scope": "name"}),
    ("celebrity birth data of Albert Einstein", {"query": "albert einstein", "scope": "name"}),
    ("1960年代出生的女演员", {"birthYearFrom": 1960, "birthYearTo": 1969, "personGender": "female", "query": "演员", "scope": "bio"}),
    ("太阳双鱼月亮射手的科学家有哪些", {"sun": "pis", "moon": "sag", "query": "科学家", "scope": "bio"}),
    ("上升天蝎的歌手", {"asc": "sco", "query": "歌手", "scope": "bio"}),
    ("天蝎座的作家", {"sun": "sco", "query": "作家", "scope": "bio"}),
    ("famous people with sun in taurus", {"sun": "tau"}),
    ("名人库", {}),
])
def test_celebrity_questions_become_conditions(query, expected) -> None:
    assert celebrity_lookup(query, "1990-05-15") == expected


@pytest.mark.parametrize(("query", "expected"), [
    ("爱因斯坦的出生时间", True), ("查一下 Marilyn Monroe 的出生资料", True), ("1960年代出生的女演员", True),
    ("我的出生时间", False), ("孩子的出生时间", False), ("我老公的生日", False), ("出生时间校正", False), ("1990年5月15日出生", False), ("他的出生日期", False),
])
def test_only_other_people_are_looked_up(query, expected) -> None:
    assert asks_celebrity(normalize_query(query)) is expected


@pytest.mark.parametrize(("query", "tools"), [
    ("唐朝有多少次日食", ["xuanshi"]), ("古代的彗星有什么说法", ["xuanshi"]), ("下一次日食是什么时候", ["qizhengelection"]),
    ("爱因斯坦的出生时间", ["astrodata"]), ("物理学家里有谁和我一样太阳金牛", ["astrodata"]), ("1960年代出生的女演员", ["astrodata"]),
])
def test_routing_of_lookup_questions(query, tools) -> None:
    assert select_tools(DispatchInput(query=query)) == tools


# ─────────────────────────── 分派 ───────────────────────────

def test_the_plan_sends_conditions_and_says_so() -> None:
    plan = plan_tool("astrodata", PlanInputs(query="物理学家里有谁和我一样太阳金牛"))
    assert {key: plan.payload[key] for key in ("query", "scope", "sun")} == {"query": "物理学家", "scope": "bio", "sun": "tau"}
    assert any("太阳=金牛" in note for note in plan.warnings)
    plan = plan_tool("xuanshi", PlanInputs(query="唐朝有多少次日食"))
    assert plan.payload["action"] == "celestial" and "q" not in plan.payload


def test_explicit_conditions_win_and_unreadable_questions_keep_the_words() -> None:
    plan = plan_tool("astrodata", PlanInputs(query="天蝎座的作家", preferences={"query": "Goethe"}))
    assert plan.payload.get("query") == "Goethe" and "sun" not in plan.payload
    assert plan_tool("astrodata", PlanInputs(query="名人库")).payload.get("query") == "名人库"


def test_same_as_me_without_a_point_is_asked_not_guessed() -> None:
    missing = plan_tool("astrodata", PlanInputs(query="哪些名人和我一样")).missing
    assert [fact["key"] if "key" in fact else fact.get("fact") for fact in missing] and missing
    born = plan_tool("astrodata", PlanInputs(query="哪些名人和我同一天生日", birth_fields={"date": "1990-05-15"}))
    assert not born.missing and born.payload["category"] == "生日:5月15日"
    assert plan_tool("astrodata", PlanInputs(query="哪些名人和我同一天生日")).missing


# ─────────────────────────── 名人库：检索 ───────────────────────────

PEOPLE = [
    # title, name, name_zh, birth, year, has_time, gender, rodden, sun, moon, asc, summary_zh, wiki
    ("Curie, Marie", "Marie Curie", "玛丽·居里", "1867-11-07 12:00:00", 1867, 1, 0, "AA", "sco", "pis", "cap", "物理学家、化学家", "physicist"),
    ("Tau, Alan", "Alan Tau", "阿兰·陶", "1902-05-03 13:45:00", 1902, 1, 1, "A", "tau", "pis", "vir", "法国物理学家", "physicist"),
    ("Noon, Nora", "Nora Noon", "诺拉·努恩", "1902-05-04 12:00:00", 1902, 0, 0, "A", "tau", "ari", "vir", "歌手", ""),
    ("Zed, Zoe", "Zoe Zed", "佐伊·泽德", "1950-05-15 08:00:00", 1950, 1, 0, "B", "tau", "leo", "sco", "與阿兰·陶共事的作家", "writer"),
]


@pytest.fixture()
def library(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "people.sqlite"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE person (id INTEGER PRIMARY KEY, title TEXT, name TEXT, name_zh TEXT, birth_chart TEXT, birth_year INTEGER, has_time INTEGER, "
                "gender INTEGER, rodden TEXT, sun TEXT, moon TEXT, asc TEXT, summary_zh TEXT, wiki_summary TEXT, pos TEXT, pos_zh TEXT, born_zh TEXT, "
                "born_display TEXT, zone TEXT, lat TEXT, lon TEXT, adb_url TEXT, wiki_url TEXT, evt_json TEXT, rel_json TEXT)")
    con.execute("CREATE TABLE category (person_title TEXT, category TEXT)")
    con.execute("CREATE TABLE category_zh (en TEXT PRIMARY KEY, zh TEXT)")
    events = json.dumps([{"date": "1903", "type": "Work : Prize", "notes": "Nobel"}] + [{"date": f"19{n}", "type": "Work"} for n in range(10, 24)])
    for row in PEOPLE:
        con.execute("INSERT INTO person (title,name,name_zh,birth_chart,birth_year,has_time,gender,rodden,sun,moon,asc,summary_zh,wiki_summary,evt_json,rel_json) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (*row, events if row[0].startswith("Curie") else "[]", "not json"))
    con.execute("INSERT INTO category VALUES ('Zed, Zoe', 'Birthday 15 May')")
    con.execute("INSERT INTO category VALUES ('Zed, Zoe', 'Birthplace Paris, FR')")
    con.execute("INSERT INTO category VALUES ('Curie, Marie', 'Birthplace Paris, FR')")
    con.execute("INSERT INTO category_zh VALUES ('Birthday 15 May', '生日:5月15日')")
    con.commit()
    con.close()
    monkeypatch.setenv("HOROSA_ASTRODATA_DB", str(path))
    return tmp_path


def _titles(tmp_path: Path, **payload) -> list[str]:
    env = _service(tmp_path).run_tool("astrodata", payload, save_result=False)
    assert env.ok, env.error
    return [row["title"] for row in env.data["astrodata"]["results"]]


@pytest.mark.parametrize(("payload", "titles"), [
    ({"query": "物理学家", "scope": "bio"}, ["Tau, Alan", "Curie, Marie"]),
    ({"query": "物理学家", "scope": "bio", "sun": "金牛座"}, ["Tau, Alan"]),
    ({"query": "物理學家"}, ["Tau, Alan", "Curie, Marie"]),
    ({"sun": "Taurus", "personGender": "女"}, ["Zed, Zoe", "Noon, Nora"]),          # 有简介的在前
    ({"asc": "处女"}, ["Tau, Alan"]),                                               # 没有出生时刻的不算
    ({"birthYear": 1902}, ["Tau, Alan", "Noon, Nora"]),
    ({"birthYearFrom": 1903}, ["Zed, Zoe"]),
    ({"category": "生日:5月15日"}, ["Zed, Zoe"]),
    ({"category": "paris"}, ["Curie, Marie", "Zed, Zoe"]),
    ({"categories": ["Birthplace Paris, FR", "生日:5月15日"]}, ["Zed, Zoe"]),
    ({"query": "阿兰·陶"}, ["Tau, Alan", "Zed, Zoe"]),                              # 本人在前，简介里提到的在后
    ({"query": "阿兰·陶", "scope": "name"}, ["Tau, Alan"]),
    ({"sun": "tau", "sort": "birth_desc"}, ["Zed, Zoe", "Tau, Alan", "Noon, Nora"]),
    ({"rodden": "b"}, ["Zed, Zoe"]),
    ({"query": "100%"}, []),
])
def test_celebrity_filters(library, payload, titles) -> None:
    assert _titles(library, **payload) == titles


def test_a_rising_sign_without_a_birth_time_is_not_shown(library) -> None:
    env = _service(library).run_tool("astrodata", {"query": "Nora"}, save_result=False)
    assert env.data["astrodata"]["results"][0]["asc"] is None
    assert "| 金牛/白羊/— |" in env.data["snapshot_text"]


def test_person_detail_carries_dated_life_events(library) -> None:
    env = _service(library).run_tool("astrodata", {"personTitle": "Curie, Marie"}, save_result=False)
    text = env.data["snapshot_text"]
    assert "生平事件：1903 Work : Prize Nobel" in text and "（另有 3 件）" in text and "日 天蝎 / 月 双鱼 / 升 摩羯" in text
    assert len(env.data["astrodata"]["person"]["events"]) == 15 and env.data["astrodata"]["person"]["relations"] == []


def test_an_unknown_sign_is_refused(library) -> None:
    with pytest.raises(ToolValidationError):
        _service(library).run_tool("astrodata", {"sun": "火星"}, save_result=False)


def test_the_history_tool_receives_the_conditions(tmp_path: Path) -> None:
    client = RecordingClient({"/xuanshi/celestial": {"events": [], "total": 0}})
    _service(tmp_path, client).run_tool("xuanshi", {"action": "celestial", "history": "晋书", "omen": "五星", "q": "荧惑守心"}, save_result=False)
    assert client.payloads("/xuanshi/celestial") == [{"history": "晉書", "omen": "五星", "q": "荧惑守心"}]


# ─────────────────────────── 名词解释 ───────────────────────────

@pytest.mark.parametrize(("query", "expected"), [
    ("什么是空亡", True), ("伤官见官是什么意思", True), ("海中金", True), ("what is a trine", True), ("合盘和比较盘有什么区别", True),
    ("我是什么命", False), ("今天天气怎么样啊朋友", False), ("hello", False),
])
def test_what_counts_as_a_term_question(query, expected) -> None:
    assert asks_meaning(query) is expected


def test_a_term_question_brings_the_passages(tmp_path: Path) -> None:
    out = _service(tmp_path).dispatch({"query": "什么是空亡", "save_result": False})
    assert out.code == "dispatch.no_matching_tool"
    found = out.details["knowledge"]
    assert found["matches"] and all(match["read"] and match["citation"] for match in found["matches"])
    assert out.details["agent_recovery"]["must_ask_user"] is False and "knowledge" in out.details["hint"]


@pytest.mark.parametrize("query", ["你好呀", "帮我写一首诗", "我是什么命"])
def test_other_misses_still_ask_which_technique(tmp_path: Path, query: str) -> None:
    out = _service(tmp_path).dispatch({"query": query, "save_result": False})
    assert "knowledge" not in out.details and out.details["agent_recovery"]["must_ask_user"] is True


def test_a_question_about_a_classic_brings_its_text(tmp_path: Path, monkeypatch) -> None:
    """「三命通会怎么讲七杀」以前回「没有匹配的技法」、列几种排盘。负向对照（实跑过）：_attach_classics 直接 return False → 红。"""
    from test_knowledge_classics import Shelf

    service, shelf = _service(tmp_path), Shelf({"smth": ["七煞有制化為權", "偏官論"]})
    monkeypatch.setattr(service, "_call_remote", shelf)
    monkeypatch.setattr(service.chart_client, "probe", lambda _endpoint: True)
    out = service.dispatch({"query": "三命通会怎么讲七煞", "save_result": False})
    assert out.code == "dispatch.no_matching_tool" and out.details["agent_recovery"]["reason"] == "classics_question"
    assert out.details["classics"]["matches"][0]["title"].startswith("《三命通會》") and "classics" in out.details["hint"]
    # 没点名书、也没说古籍：不去书库里找，照旧让用户选技法
    assert "classics" not in service.dispatch({"query": "帮我写一首诗", "save_result": False}).details


def test_a_closed_engine_does_not_break_an_unmatched_question(tmp_path: Path, monkeypatch) -> None:
    """引擎没开：不为了认书名去启动它；直接说了「古籍」就把取不到的原因说出来。"""
    def closed(endpoint: str, _payload: dict) -> dict:
        assert endpoint.startswith("/dianji/")
        asked_engine.append(endpoint)
        raise ToolTransportError("engine is closed", code="transport.connection_error", details={"endpoint": endpoint})

    service, asked_engine = _service(tmp_path), []
    monkeypatch.setattr(service, "_call_remote", closed)
    monkeypatch.setattr(service.chart_client, "probe", lambda _endpoint: False)
    assert "classics" not in service.dispatch({"query": "三命通会怎么讲七煞", "save_result": False}).details and asked_engine == []
    asked = service.dispatch({"query": "古籍里怎么说天乙贵人", "save_result": False}).details
    assert asked["classics"]["matches"] == [] and asked["classics"]["warnings"]


def test_routing_errors_from_the_router_are_untouched() -> None:
    with pytest.raises(DispatchResolutionError) as caught:
        select_tools(DispatchInput(query="什么是空亡"))
    assert "knowledge" not in caught.value.details
