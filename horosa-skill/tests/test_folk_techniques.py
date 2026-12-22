"""灵签、姓名学、五运六气（v0.58.0）：用户的说法 → 入参 → 真引擎的正文；缺什么问什么，错在哪说哪。

全部跑真的 vendored JS（node）。盘值金标（原书例子）在 horosa-core-js/test/selfcheck.mjs。
负向对照（逐条实跑过）：_plan_folk 直接 return → 问句用例红；_own_name 恒带出生数据 → 给宝宝起名那条红；runner 不传 seed → 重开用例红；
_name_failure 恒回第一条 → 拒算用例红；dongya 去掉 ahead_ref 退回 pin 的文件 → 东亚诸术用例红；enrich 不调 _wuyun_year → 年表用例红。
"""
from __future__ import annotations

import pytest

from horosa_skill.engine.dispatch_plan import PlanInputs, plan_tool
from horosa_skill.engine.folk_query import cn_int, lots_in, name_in, sign_number
from horosa_skill.engine.registry import TOOL_DEFINITIONS
from horosa_skill.engine.router import select_tools
from horosa_skill.errors import DispatchResolutionError
from horosa_skill.schemas.tools import DispatchInput
from tests.test_local_js_tools import _assert_clean_export, make_service

CONFIRMED = {"agent_confirmed_settings": True}
TODAY = {"date": "2026-12-22"}
ME = {"date": "1990-05-15", "time": "10:30", "zone": "+08:00", "lat": "31n14", "lon": "121e28", "gender": 1, "name": "王建国"}


@pytest.fixture(scope="module")
def service(tmp_path_factory):
    return make_service(tmp_path_factory.mktemp("folk"))


def run(service, tool, **payload):
    result = service.run_tool(tool, {**CONFIRMED, **payload}, save_result=False)
    assert result.ok, result.error
    return result


def text(result) -> str:
    return result.data["export_snapshot"]["export_text"]


def titles(result) -> list[str]:
    return [section["title"] for section in result.data["export_snapshot"]["sections"]]


def plan(tool: str, query: str, **birth):
    return plan_tool(tool, PlanInputs(query=query, birth=dict(birth), birth_fields=dict(birth), context=TODAY))


def refused(service, tool, **payload) -> dict:
    result = service.run_tool(tool, {**CONFIRMED, **payload}, save_result=False)
    assert not result.ok, "应当报错"
    return result.error.details["fields"][0]


# ── 灵签 ──

def test_a_drawn_lot_is_random_and_comes_back_with_everything_needed_to_reopen_it(service) -> None:
    first = run(service, "lingqian", question="能不能升职", category="事业")
    assert titles(first) == ["起盘信息", "求签", "签题", "签诗", "解签", "分类断", "典故"]
    _assert_clean_export(first)
    cast = first.data["cast"]
    assert cast["random"] is True and cast["method"] == "random" and cast["replay"]["seed"].startswith("tr1-")
    assert "问类:功名" in text(first) and "确认:一次圣筊" in text(first)
    again = run(service, "lingqian", question="能不能升职", category="事业", **cast["replay"])
    assert text(again) == text(first) and again.data["cast_method"] == "seed"
    assert len({run(service, "lingqian", question="x").data["seed"] for _ in range(3)}) == 3


def test_a_lot_already_drawn_at_the_temple_is_only_looked_up(service) -> None:
    result = run(service, "lingqian", no="第二十三签", set="关帝")
    assert "第二十三签 · 下下" in text(result) and "本机未摇签" in text(result)
    assert result.data["cast"] == {"method": "number", "random": False, "source": None, "replay": {"set": "guandi", "no": 23}}
    assert any("没有重新摇签" in line for line in result.warnings)


def test_a_number_outside_the_set_says_how_many_lots_there_are(service) -> None:
    issue = refused(service, "lingqian", set="洪恩", no=54)
    assert issue["field"] == "no" and "只有 53 签" in issue["message"] and issue["ask_user"] is True
    assert refused(service, "lingqian", seedMode="time_seed")["field"] == "date"


def test_a_lot_cast_by_time_is_the_same_within_the_minute(service) -> None:
    when = {"seedMode": "time_seed", "date": "2026-12-22", "time": "09:30", "zone": "+08:00"}
    assert text(run(service, "lingqian", **when)) == text(run(service, "lingqian", **when))


@pytest.mark.parametrize(("query", "found"), [
    ("帮我求一支关帝灵签，问事业", {"set": "guandi", "category": "career"}), ("抽到關帝第二十三籤，什麼意思", {"set": "guandi", "no": 23}),
    ("注生娘娘第64签", {"set": "zhusheng", "no": 64}), ("求签问姻缘", {"category": "marriage"}), ("求一支签", {}),
])
def test_what_the_question_says_about_the_lot(query, found) -> None:
    assert lots_in(query) == found and select_tools(DispatchInput(query=query)) == ["lingqian"]


@pytest.mark.parametrize("query", ["帮我抽一支观音灵签", "黄大仙第3签", "诸葛神数"])
def test_a_set_we_do_not_have_is_not_answered_from_another_one(query) -> None:
    with pytest.raises(DispatchResolutionError) as caught:
        select_tools(DispatchInput(query=query))
    assert "lingqian" in caught.value.details["candidates"]


def test_sign_numbers() -> None:
    assert [sign_number(value) for value in (7, "23", "第一百签", "一百零一", "六十四", "上上签")] == [7, 23, 100, 101, 64, None]
    assert cn_int("一百一十") == 110


# ── 姓名学 ──

def test_a_name_gets_its_five_grids(service) -> None:
    result = run(service, "xingming", name="张伟", gender="男")
    assert titles(result) == ["姓名与笔画", "五格", "八十一数理", "三才", "提醒"]
    _assert_clean_export(result)
    assert "张 → 張 11 画" in text(result) and "人格 22 · 阴木 · 凶" in text(result)
    assert "候选比较" not in text(result) and "起名参考" not in text(result)


def test_candidates_may_be_given_with_or_without_the_surname(service) -> None:
    full = run(service, "xingming", name="张子涵", candidates="张子涵、张宇轩")
    bare = run(service, "xingming", name="张子涵", candidates=["子涵", "宇轩"])
    assert text(full) == text(bare) and "张宇轩:人 17 吉" in text(full)
    # 复姓：去掉的是「欧阳」，不是第一个字
    assert "欧阳明:" in text(run(service, "xingming", name="欧阳修", candidates=["欧阳修", "欧阳明"]))
    assert "王宇轩:" in text(run(service, "xingming", surname="王", candidates=["子涵", "宇轩"]))


def test_only_a_surname_lists_stroke_combinations_and_characters(service) -> None:
    result = run(service, "xingming", surname="欧阳", pickLen=1)
    assert titles(result) == ["起名参考"] and "画的字：" in text(result)
    # 单姓单名外格恒为 2（凶）：不能只说「没有」，要说为什么、怎么办
    assert "外格两头都是假数" in text(run(service, "xingming", surname="王", pickLen=1))
    chosen = run(service, "xingming", surname="王", pickLen=2, pickFrom="一诺沐宸若曦")
    assert "你给的字" in text(chosen) and "国标一级" not in text(chosen)


@pytest.mark.parametrize(("payload", "field", "says"), [
    ({}, "name", "要看哪个名字"), ({"surname": "王"}, "pickLen", "一个字还是两个字"), ({"name": "张"}, "name", "请给全名"), ({"name": "John Smith"}, "name", "没有汉字"),
    ({"name": "田中さくら"}, "name", "非汉字"),
])
def test_a_name_that_cannot_be_counted_says_why(service, payload, field, says) -> None:
    issue = refused(service, "xingming", **payload)
    assert issue["field"] == field and says in issue["message"] and issue["ask_user"] is True


def test_dropped_candidates_are_mentioned(service) -> None:
    result = run(service, "xingming", name="张伟", candidates=["子涵", "abc"])
    assert any("abc" in line for line in result.warnings)


@pytest.mark.parametrize(("query", "found"), [
    ("张伟这个名字好不好", {"name": "张伟"}), ("張子涵和張宇軒哪個名字好", {"name": "張子涵", "candidates": ["張子涵", "張宇軒"]}),
    ("给宝宝起名，姓王，男孩", {"surname": "王", "pickLen": 2, "gender": "男"}), ("姓李女宝宝起单名", {"surname": "李", "pickLen": 1, "gender": "女"}),
    ("名字打分 李小龙", {"name": "李小龙"}), ("我叫欧阳修远，测一下名字", {"name": "欧阳修远"}), ("给宝宝起名", {}),
])
def test_what_the_question_says_about_the_name(query, found) -> None:
    assert name_in(query) == found and select_tools(DispatchInput(query=query)) == ["xingming"]


def test_the_users_own_birth_data_is_not_put_on_someone_elses_name() -> None:
    assert plan("xingming", "给宝宝起名，姓王", **ME).payload == {"surname": "王", "pickLen": 2}
    assert "gender" not in plan("xingming", "张子涵和张宇轩哪个名字好", **ME).payload
    own = plan("xingming", "给我的姓名打分", **ME)
    assert own.payload == {"name": "王建国", "gender": 1} and any("取自出生资料" in line for line in own.warnings)


# ── 五运六气 ──

def test_the_birth_year_reading_is_part_of_the_east_asian_arts(service) -> None:
    from horosa_skill.exports.registry import AI_EXPORT_PRESET_SECTIONS

    assert AI_EXPORT_PRESET_SECTIONS["dongya"][-2:] == ["五运六气", "易卦星盘"]
    result = service.js_client.run("dongya", {**ME, "now_ms": 1797900000000})
    body = result["snapshot_text"]
    assert "[五运六气]\n出生运气年:庚午 年(1990-01-20" in body and "中运 太商(金运太过);司天 少阴君火 · 在泉 阳明燥金" in body


def test_a_year_question_needs_no_birth_data(service) -> None:
    assert select_tools(DispatchInput(query="2027年的五运六气")) == ["jieqi_year"]
    assert select_tools(DispatchInput(query="我出生那年的五运六气")) == ["dongya"]
    asked = plan("jieqi_year", "2027年的五运六气").payload
    assert (asked["year"], asked["wuyun"], asked["seedOnly"]) == (2027, True, True)
    year = service._wuyun_year({"year": 2027, "zone": "+08:00"})
    assert year.startswith("[五运六气]\n2027 年（丁未）") and "六步气" in year
    # 换时区，交运时刻跟着换（同一瞬间）
    assert "2027-01-20 02:29 大寒起" in service._wuyun_year({"year": 2027, "zone": "-05:00"})


def test_the_two_new_techniques_are_registered() -> None:
    assert {"lingqian", "xingming"} <= set(TOOL_DEFINITIONS)
