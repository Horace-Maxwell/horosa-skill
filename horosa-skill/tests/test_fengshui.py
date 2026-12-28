"""风水理气（v0.58.0）：日常入参 → 各派的盘；缺事实就问、写错就指出来、取自问句的如实说明。

全部跑真的 vendored JS（node），不用替身：这一层要证的正是「入参换成引擎的键」没换错。盘值金标在 horosa-core-js/test/selfcheck.mjs。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from horosa_skill.agent_guidance import questions
from horosa_skill.agent_guidance.tool_table import _EXTRA_OPTIONS_DOC
from horosa_skill.engine.fengshui_query import is_fengshui_query, read_query
from horosa_skill.engine.query_text import normalize_query
from horosa_skill.errors import ToolValidationError
from horosa_skill.schemas.tools import FengshuiInput
from horosa_skill.service.runners.fengshui import FENGSHUI_ASK_EN
from node_esm import run_node_esm
from test_local_js_tools import _assert_clean_export, make_service

CONFIRMED = {"agent_confirmed_settings": True}
CORE_JS = Path(__file__).resolve().parents[1] / "horosa-core-js" / "src" / "tools" / "fengshui.js"


@pytest.fixture(scope="module")
def service(tmp_path_factory):
    return make_service(tmp_path_factory.mktemp("fengshui"))


def run(service, **payload):
    return service.run_tool("fengshui", {**CONFIRMED, **payload}, save_result=False)


def sections(result) -> list[str]:
    return [section["title"] for section in result.data["export_snapshot"]["sections"]]


def test_plain_facts_give_the_schools_people_ask_for(service) -> None:
    result = run(service, facing="坐北朝南", builtYear=2018, ownerBirth="1990-05-03", ownerGender="男", year=2026)
    assert result.ok, result.error
    assert sections(result) == ["起盘信息", "风水·八宅大游年", "风水·玄空飞星", "风水·命理派"]
    text = result.data["export_snapshot"]["export_text"]
    assert "坐子向午 8运 · 下卦 · 格局：双星到向" in text and "命主 1990年男 · 坎命" in text
    assert "未返回" not in text, "没选的派与户型图那半边不该占位"
    _assert_clean_export(result)
    applied = result.data["settings_applied"]
    assert applied["orientation"]["value"] == "坐子向午" and applied["yun"]["value"] == "8运"
    assert any("只给了八方" in warning for warning in result.warnings)


def test_traditional_input_keeps_qian_as_a_trigram(service) -> None:
    assert FengshuiInput(facing="坐乾向巽", school="乾坤國寶").model_dump(exclude_none=True)["facing"] == "坐乾向巽"
    result = run(service, school=["玄空飛星"], facing="坐乾向巽", yun="九")
    assert result.ok and "坐乾向巽 9运" in result.data["snapshot_text"], result.error


def test_missing_facts_come_back_as_questions_not_page_defaults(service) -> None:
    result = run(service)
    assert result.ok is False and result.error.code == "tool.fengshui_missing_inputs"
    fields = {item["field"]: item for item in result.error.details["fields"]}
    assert set(fields) == {"facing", "builtYear"} and all(item["ask_user"] for item in fields.values())
    assert "八宅大游年、玄空飞星" in fields["facing"]["message"]


@pytest.mark.parametrize(("payload", "field"), [
    ({"facing": "午", "sitting": "壬", "yun": 9}, "sitting"),
    ({"facing": "南", "degree": 90, "yun": 9}, "degree"),
    ({"facing": "午", "builtYear": 2010, "yun": 9}, "yun"),
    ({"school": "太上老君"}, "school"),
    ({"school": "形势", "options": {"xs": {"xueType": "随便"}}}, "options.xs.xueType"),
])
def test_contradictions_and_unknown_values_name_the_field(service, payload, field) -> None:
    result = run(service, **payload)
    assert result.ok is False and result.error.code == "tool.fengshui_invalid_option", result.error
    assert result.error.details["field"] == field


def test_what_was_decided_for_the_user_is_said(service) -> None:
    def warnings(**payload) -> str:
        result = run(service, **payload)
        assert result.ok, result.error
        return "\n".join(result.warnings)

    assert "替卦" in warnings(school="玄空飞星", degree=170.5, yun=9)
    assert "替卦" not in warnings(school="玄空飞星", degree=180, yun=9)
    assert "按 1989 年算" in warnings(school="mingli", facing="午", ownerBirth="1990-01-15", ownerGender="男")
    assert "命主只给了出生年" in warnings(school="mingli", facing="午", ownerBirth=1990, ownerGender="男")
    assert "正好换运" in warnings(school="玄空飞星", facing="午", builtYear=2024)
    assert "正好换运" not in warnings(school="玄空飞星", facing="午", builtYear="2024-06-01")
    assert "已忽略：xuankong.nope" in warnings(school="玄空飞星", facing="午", yun=9, options={"nope": 1})
    assert "没有改变这一盘的结果" in warnings(school="玄空飞星", facing="午", yun=9, options={"tiVariant": "youbi"})


def test_built_just_before_lichun_belongs_to_the_previous_period(service) -> None:
    assert run(service, school="玄空飞星", facing="午", builtYear="2024-01-20").data["settings_applied"]["yun"]["value"] == "8运"
    assert run(service, school="玄空飞星", facing="午", builtYear="2024-02-20").data["settings_applied"]["yun"]["value"] == "9运"


def test_year_defaults_to_the_service_clock(service, monkeypatch) -> None:
    from datetime import UTC, datetime

    from horosa_skill.service import _clock

    monkeypatch.setattr(_clock, "now", lambda *args, **kwargs: datetime(2031, 1, 10, tzinfo=UTC))
    result = run(service, school="紫白")
    assert "2030年入中" in result.data["snapshot_text"], "立春前仍属上一年"
    assert "取今年" in result.data["settings_applied"]["year"]["label"]


# --- 闸门：只问这一派真用得上的 --------------------------------------------------------------


def adapters() -> dict[str, str]:
    """tools/fengshui.js 的 ADAPTERS.needs（文本即契约：一派一行 needs）。"""
    body = CORE_JS.read_text(encoding="utf-8").split("const ADAPTERS = {", 1)[1]
    return {key: needs for key, needs in re.findall(r"\n  (\w+): \{\s*needs: \[(.*)\],", body)}


def test_gate_predicates_match_what_each_school_needs() -> None:
    needs = adapters()
    assert len(needs) == 18, sorted(needs)
    for school, text in needs.items():
        text = text.split("(s", 1)[0]  # 后面的函数式条件看的是 options，闸门不管
        asked = {
            field: questions.applies("fengshui", {"field": field}, {"school": school}) for field in ("facing", "builtYear")
        }
        assert asked["facing"] is ("'facing'" in text), school
        assert asked["builtYear"] is ("'yun'" in text), school
    assert questions.applies("fengshui", {"field": "facing"}, {}) and questions.applies("fengshui", {"field": "builtYear"}, {})
    # 中文名与键同判；多派取并集
    assert not questions.applies("fengshui", {"field": "builtYear"}, {"school": "紫白飞星"})
    assert questions.applies("fengshui", {"field": "builtYear"}, {"school": ["紫白飞星", "玄空飞星"]})


def test_gate_asks_only_for_what_is_missing(service, monkeypatch) -> None:
    from horosa_skill.service.api import gate

    monkeypatch.setattr(gate, "DEFAULT_GATE", "enforce")
    with pytest.raises(ToolValidationError) as caught:
        service.run_tool("fengshui", {"facing": "南"}, save_result=False)
    prompt = caught.value.details["agent_recovery"]["prompt_to_user"]
    assert "哪一年建成" in prompt and "房子坐向是什么" not in prompt
    assert service.run_tool("fengshui", {"school": "紫白"}, save_result=False).ok


def test_every_question_the_engine_can_ask_has_english() -> None:
    need = CORE_JS.read_text(encoding="utf-8").split("const NEED = {", 1)[1].split("\n};", 1)[0]
    assert set(re.findall(r"field: '([^']+)'", need)) == set(FENGSHUI_ASK_EN)


FROM_TOP_LEVEL = {
    "yun", "year", "month", "xiangShan", "zuoShan", "zuoGua", "deg", "zbDate", "zhaiZuoGua", "zuoShanForBosha", "dateStr", "mingYear", "isMale", "ming",
    # 由所给的键自动打开的开关
    "showDeep", "gran", "jsDeep", "lf", "ml",
    "m", "d", "zhuYear", "zhuMale",
}
OPTIONS_DOC_PROSE = {"true", "false", "ownerBirth", "ownerGender", "targetDate", "degree", "key", "gong", "wmm", "book"}


def test_options_doc_lists_every_key_the_engine_reads(service) -> None:
    """说明表（horosa_agent_guidance 的 options_keys）与引擎逐派对账：键在引擎里不存在、或有取值表的键没写进说明，都算漏。"""
    script = (
        "const v = await import(process.argv[1] + '/src/vendor/fengshui/castFengshui.js');"
        "const t = await import(process.argv[1] + '/src/tools/fengshui.js');"
        "const reg = await import(process.argv[1] + '/src/vendor/fengshui/liqi/registry.js');"
        "const o = await import(process.argv[1] + '/src/vendor/fengshui/liqiWorkspace/options.js');"
        "const out = {}; const d = o.liqiDefaultState();"
        "for (const s of v.FENGSHUI_SCHOOLS) { const impl = reg.implOf(s);"
        " out[s] = impl ? Object.keys(impl.defaults) : v.LIQI_SCHOOL_KEYS[s].flatMap((k) => d[k] && typeof d[k] === 'object' && !Array.isArray(d[k]) && Object.keys(d[k]).length ? [k, ...Object.keys(d[k])] : [k]); }"
        "console.log(JSON.stringify({ keys: out, values: t.FENGSHUI_OPTION_TABLES }));"
    )
    engine = json.loads(run_node_esm(script, CORE_JS.parents[2], timeout=60))
    docs = {re.search(r"（(\w+) ", key).group(1): text for key, text in _EXTRA_OPTIONS_DOC["fengshui"].items() if key.startswith("options（")}
    assert set(docs) == set(engine["keys"])
    undocumented, invented = {}, {}
    for school, text in docs.items():
        body = re.sub(r"\{key: [^}]*\}", "key gong", text)
        words = set(re.findall(r"[a-zA-Z][a-zA-Z0-9]*", body))
        # 坐向 / 元运 / 流年 / 命主走顶层字段，由 ADAPTERS 换算，说明里不重复
        engine_keys = set(engine["keys"][school]) - FROM_TOP_LEVEL
        if engine_keys - words:
            undocumented[school] = sorted(engine_keys - words)
        # 反过来：说明里写了、引擎的键与取值表里都没有的英文词 → 凭印象写的
        known = set(engine["keys"][school]) | set(re.findall(r"[a-zA-Z][a-zA-Z0-9]*", json.dumps(engine["values"]))) | OPTIONS_DOC_PROSE
        if words - known:
            invented[school] = sorted(words - known)
    assert not undocumented, undocumented
    assert not invented, invented


# --- 问句 ------------------------------------------------------------------------------------


@pytest.mark.parametrize(("query", "expected"), [
    ("我家坐北朝南，2018年建成，帮我看看风水", {"facing": "坐北向南", "builtYear": 2018}),
    ("子山午向的房子，2010年3月入住", {"facing": "坐子向午", "builtYear": 2010}),
    ("風水上坐乾向巽的八運宅怎麼樣", {"facing": "坐乾向巽", "yun": 8}),
    ("My house faces southeast, built in 2005", {"facing": "southeast", "builtYear": 2005}),
    ("大门向172.5度，2021年交房", {"degree": 172.5, "builtYear": 2021}),
    ("2026年紫白飞星五黄在哪", {"school": ["zibai"]}),
    ("玄空大卦和八宅怎么看", {"school": ["dagua", "bazhai"]}),
    ("朝南好还是朝东好", {}),
])
def test_query_facts_are_read_only_when_written_plainly(query, expected) -> None:
    assert read_query(query)[0] == expected


def test_built_year_is_not_mistaken_for_the_year_asked_about() -> None:
    assert "2005" not in read_query("built in 2005, what about 2027?")[1]


@pytest.mark.parametrize(("query", "hit"), [
    ("我家風水怎麼樣", True), ("feng shui for my bedroom", True), ("大门朝西好不好", True), ("坐乾向巽的宅子", True), ("财位在哪", True),
    ("风水涣是什么意思", False), ("奇门九星怎么看", False), ("飞星紫微怎么排", False), ("黄历今天宜什么", False), ("向东走能找到吗", False),
])
def test_routing_words(query, hit) -> None:
    assert is_fengshui_query(normalize_query(query)) is hit


def test_dispatch_discloses_what_it_took_from_the_question(service) -> None:
    result = service.dispatch({
        "query": "帮我看看房子风水，坐子向午，2010年入住", "agent_confirmed_settings": True,
        "birth": {"date": "1990-05-03", "time": "10:00", "place": "上海", "gender": "男"},
    })
    assert result.ok and result.selected_tools == ["fengshui"], result.error
    joined = "\n".join(result.warnings)
    assert all(part in joined for part in ("坐向取自问句", "建成 / 入住年取自问句", "命主取自出生数据")), joined


@pytest.mark.parametrize("school, options", [("zeri", {"zr": {"laiLong": "乾"}}), ("mingli", {"ml": {"mingYear": 1990, "isMale": True}}), ("jingyin", {"jy": {"long": "乾", "water": "坤"}})])
def test_a_detail_setting_is_not_mistaken_for_the_orientation(service, school: str, options: dict) -> None:
    """细项里没有坐向就得问：以前给了 options.zr 里任何一项都算给了坐向，照页面初值「子山」排。"""
    result = service.run_tool("fengshui", {"school": school, "options": options, "agent_confirmed_settings": True}, save_result=False)
    assert result.ok is False and "facing" in result.error.details["missing" if "missing" in result.error.details else "field"], result.error


def test_the_orientation_may_be_given_in_the_schools_own_words(service) -> None:
    options = {"jy": {"long": "乾", "xiang": "甲", "water": "坤"}}
    result = service.run_tool("fengshui", {"school": "jingyin", "options": options, "agent_confirmed_settings": True}, save_result=False)
    assert result.ok, result.error
