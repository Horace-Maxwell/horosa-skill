"""合盘的八字合婚 / 紫微合盘（relative 的 modes；上游 utils/pairChineseData.js，v0.58.0-dev）。

修前：上游 AI 助手能排这两门，skill 没接，路由对「八字合婚」直接回「目录里没有」。
负向对照（逐条实跑过）：runner 传错边 / 不剥西洋段 / 四柱不走单人八字的参数装配 / 分派不填 modes → 对应用例红。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from test_sync311_chartfamily import _RelativeCompClient

from horosa_skill.agent_guidance.preflight import open_questions
from horosa_skill.engine.dispatch_plan import PlanInputs, plan_tool
from horosa_skill.engine.js_client import HorosaJsEngineClient
from horosa_skill.engine.pair_modes import modes_in, parse_modes
from horosa_skill.engine.router import route
from horosa_skill.errors import ToolValidationError
from horosa_skill.schemas.tools import DispatchInput
from horosa_skill.service import HorosaSkillService
from tests.node_esm import run_node_esm

CORE = Path(__file__).resolve().parents[1] / "horosa-core-js" / "src"
INNER = {"date": "1990-05-15", "time": "10:30", "zone": "+08:00", "lat": "31n14", "lon": "121e28", "gender": 1, "name": "甲"}
OUTER = {"date": "1992-11-03", "time": "21:12", "zone": "+08:00", "lat": "39n55", "lon": "116e25", "gender": 0, "name": "乙"}


class _NoBackend:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def call(self, endpoint: str, payload: dict) -> dict:
        self.calls.append(endpoint)
        raise AssertionError(f"中式合参不该联后端：{endpoint}")


@pytest.fixture
def service(tmp_path, monkeypatch):
    from horosa_skill.config import Settings

    settings = Settings(db_path=tmp_path / "m.db", output_dir=tmp_path / "runs", runtime_root=tmp_path / "rt")
    return HorosaSkillService(settings, client=_NoBackend(), js_client=HorosaJsEngineClient(settings))


def _run(service, **extra):
    return service.run_tool("relative", {"inner": INNER, "outer": OUTER, "agent_confirmed_settings": True, **extra}, save_result=False)


def _sections(result) -> dict[str, str]:
    return {row["title"]: row["body"] for row in result.data["export_snapshot"]["sections"]}


def test_both_comparisons_run_without_a_backend(service) -> None:
    result = _run(service, modes=["bazi", "ziwei"])
    assert result.ok, result.error
    assert service.client.calls == []
    assert list(_sections(result)) == ["关系起盘信息", "八字合婚", "紫微合盘"]
    export = result.data["export_snapshot"]
    assert export["missing_selected_sections"] == [] and export["unknown_detected_sections"] == []
    header = _sections(result)["关系起盘信息"]
    assert "甲" in header and "乙" in header and "盘型" not in header and "宫制" not in header


def test_text_is_the_upstream_builder_output(service) -> None:
    """正文与上游 buildBaziHehunText 直接跑出来的逐字相同（只有段内小标题 [X] 写成 · X）；先本人后对方，不能传反。"""
    script = """
const m = await import(process.argv[1]);
const [a, b] = JSON.parse(process.argv[2]);
process.stdout.write(m.buildBaziHehunText(a, b, { selfName: '甲', otherName: '乙' }));
"""
    people = [{**{k: v for k, v in who.items() if k != "name"}, "timeAlg": 0, "after23NewDay": 1, "lateZiHourUseNextDay": 1} for who in (INNER, OUTER)]
    done = run_node_esm(script, CORE / "vendor" / "utils" / "pairChineseData.js", json.dumps(people))
    expected = re.sub(r"^\[([^\]\n]+)\]", r"· \1", done.strip(), flags=re.M)
    assert _sections(_run(service, modes="bazi"))["八字合婚"].strip() == expected
    assert "本人「甲」:庚午年" in expected and "对方「乙」:壬申年" in expected


@pytest.mark.parametrize("person", [INNER, OUTER, {**OUTER, "time": "23:20", "lon": "87e36", "lat": "43n48"}, {**INNER, "date": "1984-02-04", "time": "22:50"}])
def test_pillars_match_the_single_chart(service, person) -> None:
    """合婚里的四柱 = 各自 bazi_birth 的四柱（同一条参数装配：真太阳时、子时换日、交节）。"""
    single = service.run_tool("bazi_birth", {**{k: v for k, v in person.items() if k != "name"}, "agent_confirmed_settings": True}, save_result=False)
    table = dict(re.findall(r"^\| ([年月日时]柱) \| (\S\S) \|", single.data["export_snapshot"]["export_text"], flags=re.M))
    result = service.run_tool("relative", {"inner": person, "outer": OUTER, "modes": "bazi", "agent_confirmed_settings": True}, save_result=False)
    pair = dict(re.findall(r"^([年月日时]柱) (\S\S) ×", _sections(result)["八字合婚"], flags=re.M))
    assert len(table) == 4 and pair == table


def test_options_reach_the_engine(service) -> None:
    late = {**OUTER, "time": "23:20", "lon": "87e36", "lat": "43n48"}
    solar = service.run_tool("relative", {"inner": INNER, "outer": late, "modes": "bazi", "agent_confirmed_settings": True}, save_result=False)
    clock = service.run_tool("relative", {"inner": INNER, "outer": late, "modes": "bazi", "baziOptions": {"timeAlg": 1},
                                          "agent_confirmed_settings": True}, save_result=False)
    assert "日柱 庚辰 × 癸未" in _sections(solar)["八字合婚"] and "日柱 庚辰 × 甲申" in _sections(clock)["八字合婚"]
    assert any("钟表时 庚辰 × 甲申" in note for note in solar.warnings), "两种时间算法四柱不同时要说"
    assert not any("钟表时" in note for note in clock.warnings)
    flying, middle = (_sections(_run(service, modes="ziwei", ziweiOptions={"sihuaSchool": school}))["紫微合盘"] for school in ("beipai", "zhongzhou"))
    assert flying != middle, "四化流派没有传到引擎"


def test_card_lists_only_settings_that_took_part(service) -> None:
    settings = _run(service, modes=["bazi"]).data["technique_card"]["settings"]
    assert settings["modes"]["text"] == "八字合婚" and settings["baziOptions.timeAlg"]["text"] == "真太阳时"
    assert not {"relative", "zodiacal", "hsys"} & set(settings), "没起西洋盘，西洋设置不该印"


def test_rejections_and_notes(service) -> None:
    refused = _run(service, modes="bazi", baziOptions={"tiemAlg": 1})
    assert not refused.ok and refused.error.code == "tool.invalid_option" and "timeAlg" in refused.error.details["options"]
    assert not {"period", "date", "profile", "response_view"} & set(refused.error.details["options"])
    with pytest.raises(ToolValidationError) as caught:
        _run(service, modes="塔罗")
    assert caught.value.code == "tool.invalid_option"
    ancient = service.run_tool("relative", {"inner": {**INNER, "ad": -1}, "outer": OUTER, "modes": "ziwei", "agent_confirmed_settings": True}, save_result=False)
    assert not ancient.ok and ancient.error.code == "tool.invalid_option" and ancient.error.details["field"] == "inner.date"
    unused = _run(service, modes="ziwei", baziOptions={"timeAlg": 1})
    assert unused.ok and any("baziOptions" in note and "没有用到" in note for note in unused.warnings)


def test_engine_failure_is_reported_not_silent(service, monkeypatch) -> None:
    real = service.js_client.run

    def broken(tool, payload):
        out = real(tool, payload)
        if tool == "pair_chinese":
            for mode in out["data"]:
                if mode in failing:
                    out["data"][mode] = {"text": "", "error": "year out of range"}
        return out

    monkeypatch.setattr(service.js_client, "run", broken)
    failing = {"ziwei"}
    partial = _run(service, modes=["bazi", "ziwei"])
    assert partial.ok and "未返回「紫微合盘」" in _sections(partial)["紫微合盘"]
    assert any("[紫微合盘] 本次未产出" in note for note in partial.warnings)
    failing = {"bazi", "ziwei"}
    nothing = _run(service, modes=["bazi", "ziwei"])
    assert not nothing.ok and nothing.error.code == "tool.pair_chinese_failed"


def test_western_text_is_unchanged_when_chinese_sections_are_added(tmp_path) -> None:
    from horosa_skill.config import Settings

    settings = Settings(db_path=tmp_path / "m.db", output_dir=tmp_path / "runs", runtime_root=tmp_path / "rt")

    class Recording(_RelativeCompClient):
        sent: list[dict] = []

        def call(self, endpoint: str, payload: dict) -> dict:
            if endpoint == "/modern/relative":
                self.sent.append(payload)
            return super().call(endpoint, payload)

    svc = HorosaSkillService(settings, client=Recording(), js_client=HorosaJsEngineClient(settings))
    alone, both = _run(svc), _run(svc, modes="all", ziweiOptions={"sihuaSchool": "zhongzhou"})
    assert alone.ok and both.ok, (alone.error, both.error)
    west, every = _sections(alone), _sections(both)
    assert set(every) - set(west) == {"八字合婚", "紫微合盘"}
    assert {title: body for title, body in every.items() if title in west} == west
    assert Recording.sent[0] == Recording.sent[1], "中式合参的键漏进了西洋合盘请求"
    assert both.data["technique_card"]["settings"]["modes"]["text"] == "西洋合盘、八字合婚、紫微合盘"


@pytest.mark.parametrize(("query", "modes"), [
    ("八字合婚", ["bazi"]), ("测一下我们的八字合婚", ["bazi"]), ("測一下我們的八字合婚", ["bazi"]), ("合婚", ["bazi"]), ("紫微合盘", ["ziwei"]),
    ("我们的八字和紫微合盘看看", ["bazi", "ziwei"]), ("bazi compatibility for two people", ["bazi"]), ("西洋合盘", None),
    ("我们俩合不合", ["western", "bazi", "ziwei"]), ("帮我和对象做个合盘", ["western", "bazi", "ziwei"]),
])
def test_the_question_picks_the_systems(query, modes) -> None:
    assert route(DispatchInput(query=query, birth=INNER)).tools == ["relative"]
    plan = plan_tool("relative", PlanInputs(query=query, inner=INNER, outer=OUTER))
    assert plan.payload.get("modes") == modes
    assert plan_tool("relative", PlanInputs(query=query, inner=INNER, outer=OUTER, preferences={"modes": ["ziwei"]})).payload["modes"] == ["ziwei"]


def test_single_person_questions_stay_single() -> None:
    assert route(DispatchInput(query="我的八字怎么样", birth=INNER)).tools == ["bazi_birth"]
    assert modes_in("合作伙伴") == []


def test_the_western_chart_type_is_only_asked_when_western_runs() -> None:
    def asked(**extra) -> set[str]:
        return {str(item["field"]) for item in open_questions("relative", {"inner": INNER, "outer": OUTER, **extra}, confirmed=False)}

    assert "relative" in asked() and "relative" in asked(modes="all") and "relative" in asked(modes="看不懂")
    assert "relative" not in asked(modes="八字合婚") and "relative" not in asked(modes=["bazi", "ziwei"])


def test_modes_vocabulary() -> None:
    assert parse_modes("紫微、八字") == ["bazi", "ziwei"] and parse_modes(["全部"]) == ["western", "bazi", "ziwei"] and parse_modes("") is None


def test_cross_check_counts_the_systems_inside_one_comparison(service) -> None:
    """合参问「合不合」只起一个合盘工具，但里面是几门独立的体系：各给一个结论槽，算交叉印证；只排一门就不算。"""
    base = {"subject": {"inner": INNER, "outer": OUTER}, "agent_confirmed_settings": True, "save_result": False}
    both = service.hecan({"query": "我们的八字和紫微合盘看看", **base})
    assert both["cross_validation"] is True
    assert [slot["label"] for slot in both["synthesis_contract"]["ai_fillable"]["cross_validation"]] == ["八字合婚", "紫微合盘"]
    one = service.hecan({"query": "八字合婚", **base})
    assert one["cross_validation"] is False and len(one["synthesis_contract"]["ai_fillable"]["cross_validation"]) == 1
