"""v3.18.0 同步的回落与拒绝：平时跑不到的分支，跑到时要么换一条路并说明，要么说清缺什么。

盘面数值另有连后端的对照；这里不连后端。每条都做过负向对照（把被测的那一行改坏，对应用例变红）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from test_local_js_tools import make_service
from test_sync311_divination import RecordingClient
from test_sync311_divination import _service as sixyao_service
from test_sync311_mundane_election import MUNDANE, ScriptedClient
from test_sync311_mundane_election import _service as mundane_service

from horosa_skill.exports.registry import map_legacy_section_title
from horosa_skill.schemas.tools.astro import GermanyInput
from horosa_skill.service._context import _degrade_collector
from horosa_skill.service.export import _auto_snapshot_text_for_tool
from horosa_skill.service.text.predictive import _build_firdaria_snapshot_text, _build_predictive_snapshot_text
from horosa_skill.service.xuanshi_filters import settle_filters

MOMENT = {"date": "2028-04-06", "time": "09:33:00", "zone": "+08:00", "lat": "31n13", "lon": "121e28"}


# ── 六爻按报的东西起卦：起不出来说清缺什么、给一个能用的例子，不改用随机起一卦 ──
@pytest.mark.parametrize(("method", "given", "says"), [
    ("dice", {"nums": [9, 9, 9]}, "1–8"), ("number", {"number": "abc"}, "1–30 位的数字"), ("fangwei", {"fang": "天上"}, "东北"),
    ("zizhan", {"text": "西林", "strokes": [0, 2]}, "画数"), ("duanfa", {"wu": "桌子", "fang": "东南"}, "哪一方"),
])
def test_a_cast_that_cannot_be_made_says_what_is_missing(tmp_path: Path, method: str, given: dict[str, Any], says: str) -> None:
    client = RecordingClient()
    env = sixyao_service(tmp_path, client).run_tool(
        "sixyao", {**MOMENT, "castMethod": method, "castInput": given, "agent_confirmed_settings": True}, save_result=False)
    assert not env.ok and env.error.code == "tool.sixyao_invalid_cast"
    assert says in env.error.message and env.error.details["field"] == "castInput", env.error
    assert not client.endpoints("/gua/desc"), "没有卦就不该去取卦辞"


def test_a_meihua_setting_it_does_not_know_lists_the_choices(tmp_path: Path) -> None:
    env = sixyao_service(tmp_path).run_tool(
        "sixyao", {**MOMENT, "numbers": [3, 8], "meihua": {"topic": "weather"}, "agent_confirmed_settings": True}, save_result=False)
    assert not env.ok and env.error.details["field"].endswith("topic") and "tianshi" in env.error.message, env.error


# ── 世俗盘判读引擎坏了：盘面照给，盘名、规则集、起盘时刻还在，缺的那部分写进 warnings ──
def test_a_mundane_chart_survives_without_its_reading(tmp_path: Path) -> None:
    service = mundane_service(tmp_path, ScriptedClient())
    run = service.js_client.run

    def broken(tool: str, payload: dict[str, Any], *args: Any, **kwargs: Any) -> Any:
        if tool == "mundane_cards" and payload.get("action") == "analysis":
            raise RuntimeError("engine down")
        return run(tool, payload, *args, **kwargs)

    service.js_client.run = broken  # type: ignore[method-assign]
    env = service.run_tool("mundane", {**MUNDANE, "mundaneType": "cycles", "date": "2025-04-05", "time": "10:20:30"}, save_result=False)
    assert env.ok, env.error
    head = env.data["snapshot_text"].splitlines()[:3]
    assert head[0] == "[行星周期]" and any("规则集" in line for line in head) and "[起盘信息]" in env.data["snapshot_text"], head
    assert any("analysis" in w or "分析" in w for w in env.warnings), env.warnings


# ── 节气年表逐节气起盘：Java → Python → 节气表自带的盘；给了岁差时自带的盘是别的岁差，不冒充 ──
def _term_charts(tmp_path: Path, answers: dict[str, Any], **settings: Any) -> tuple[dict[str, Any], list[str], list[str]]:
    service, asked = make_service(tmp_path), []

    def call(endpoint: str, _payload: dict[str, Any], *, backend: str = "") -> dict[str, Any]:
        asked.append(backend or "python")
        answer = answers.get(backend or "python")
        if answer is None:
            raise RuntimeError("down")
        return answer

    service._call_remote = call  # type: ignore[method-assign]
    with _degrade_collector() as notes:
        out = service._jieqi_term_charts({"zone": "+08:00", "lat": "31n13", "lon": "121e28", **settings}, {"春分": {"params": {"birth": "2026-03-20 22:45:53"}, "own": True}})
    return out, notes, asked


def test_term_charts_fall_back_one_step_at_a_time(tmp_path: Path) -> None:
    chart = {"params": {}, "chart": {"objects": [{"id": "Sun", "lon": 0.0}], "houses": []}}
    out, notes, asked = _term_charts(tmp_path, {"python": chart})
    assert asked == ["java", "python"] and notes == [] and out["春分"]["chart"] == chart["chart"] and "own" not in out["春分"]
    out, notes, asked = _term_charts(tmp_path, {})
    assert asked == ["java", "python"] and out["春分"]["own"] is True and any("节气表自带的盘" in n for n in notes), notes


def test_a_term_chart_in_another_ayanamsa_is_not_passed_off(tmp_path: Path) -> None:
    out, notes, _ = _term_charts(tmp_path, {}, zodiacal=1, siderealAyanamsa="raman")
    assert not out.get("春分") and any("raman" in n for n in notes), (out, notes)


# ── 玄史故事筛选：库里没有的朝代要列出有的 ──
def test_story_filters_are_checked_against_the_stories(tmp_path: Path) -> None:
    def call(endpoint: str, body: dict[str, Any]) -> dict[str, Any]:
        assert endpoint == "/xuanshi/stories"
        return {"items": [{"dynasty": "东汉"}, {"dynasty": "唐"}]} if body.get("limit") else {"items": [], "total": 0}

    with pytest.raises(Exception) as caught:
        settle_filters("stories", {"dynasty": "维京"}, {"items": [], "total": 0}, call)
    assert "东汉" in str(caught.value) and "唐" in str(caught.value)


# ── 量化盘合盘对象、调波盘没回盘面、返照与法达的边角 ──
def test_a_midpoint_partner_needs_time_and_place() -> None:
    with pytest.raises(ValueError, match="partner 缺 lat / lon"):
        GermanyInput.model_validate({**MOMENT, "partner": {"date": "1990-01-01", "time": "12:00"}})


def test_a_harmonic_answer_without_a_chart_still_gives_its_section() -> None:
    text = _auto_snapshot_text_for_tool("harmonic", {**MOMENT, "harmonic": 9, "orb": 2}, {"harmonic": 9, "positions": [], "conjunctions": []}) or ""
    assert text.startswith("[起盘信息]\n日期：2028-04-06 09:33:00") and "\n[调波盘]\n调波数：H9" in text


def test_a_second_lunar_return_in_the_month_is_named() -> None:
    text = _build_predictive_snapshot_text("lunarreturn", dict(MOMENT), {"date": "2028-04-02 01:00:00", "secLuneReturn": {"date": "2028-04-29 08:00:00"}})
    assert "返照时刻：2028-04-02 01:00:00\n同月第二次返照：2028-04-29 08:00:00" in text


def test_a_firdaria_period_without_subperiods_keeps_its_row() -> None:
    text = _build_firdaria_snapshot_text({**MOMENT, "predictives": {"firdaria": [{"mainDirect": "North Node", "subDirect": []}]}})
    row = next(line for line in text.splitlines() if line.endswith("| 无 | 无 |"))
    assert "北交" in row, text


@pytest.mark.parametrize(("technique", "old", "new"), [
    ("harmonic", "调波位置", "调波盘"), ("harmonic", "同频合相", "调波盘"), ("xianqin", "神煞·待校", "神煞"),
    ("primarydirchart", "本命盘星与虚点", "本命盘配置"), ("primarydirchart", "主限法盘星体表格", "主限法盘配置"),
])
def test_old_section_names_still_parse(technique: str, old: str, new: str) -> None:
    assert map_legacy_section_title(technique, old) == new and map_legacy_section_title("tarot", old) == old
