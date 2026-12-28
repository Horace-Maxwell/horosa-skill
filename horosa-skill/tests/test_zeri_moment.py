"""择日：后端三家的扫描编排跑上游 scanOrchestrator（精确到秒），十个择日技法都能对任一时刻逐条判读（v3.18.0 同步）。

修前：分段与拼接是 Python 手写的，请求恒按分钟——上游改到秒之后，天星 / 七政 / 印度择日的起止与星阙差几十秒，23:59 那一分钟搜不到；
逐条判读只有三家有，其中两家只放在 data 里、正文没有（AI 只读正文，等于没有）。
负向对照（实跑过）：zeriSegments.js 去掉 scanEndTime → 前两条红；zeriMoment.js 去掉 withSeen → 补问那条红；
_zeri_js 里去掉 input_error 两行 → explainAt 写错那条红。
"""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest

from fakes import FakeClient, FakeJsClient, real_app_text_client
from horosa_skill.config import Settings
from horosa_skill.memory.store import MemoryStore
from horosa_skill.service import HorosaSkillService
from horosa_skill.testing_payloads import build_sample_payloads

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="[host] node not installed")
CFG = {"startDate": "2028-04-20", "startTime": "08:30", "endDate": "2028-05-31", "endTime": "23:59"}


def _js(tool: str, **payload: Any) -> dict[str, Any]:
    return real_app_text_client().run(tool, payload)


@pytest.mark.parametrize("technique", ["tianxing", "qizhengzeri", "indiazeri"])
def test_the_scan_is_split_by_month_to_the_second(technique: str) -> None:
    data = _js("zeri_segments", action="plan", technique=technique, cfg=CFG)["data"]
    shown = [(s["startDate"].replace("/", "-"), s["startTime"], s["endDate"].replace("/", "-"), s["endTime"]) for s in data["segments"]]
    # 「到 23:59」= 到这一天完：终点是次日 0 点，最后一分钟不丢
    assert shown == [("2028-04-20", "08:30:00", "2028-05-01", "00:00:00"), ("2028-05-01", "00:00:00", "2028-06-01", "00:00:00")]
    assert {(s["precision"], s["_v"]) for s in data["segments"]} == {("second", 3)}


@pytest.mark.parametrize("technique", ["qizhengzeri", "indiazeri"])
def test_a_row_crossing_the_month_is_one_row(technique: str) -> None:
    answers = [
        {"intervals": [{"start": "2028-04-20 08:30:00", "end": "2028-04-21 00:00:00", "pick": "2028-04-20 08:30:00"},
                       {"start": "2028-04-30 20:00:07", "end": "2028-05-01 00:00:00", "pick": "2028-04-30 20:00:07"}]},
        {"intervals": [{"start": "2028-05-01 00:00:00", "end": "2028-05-01 02:00:09", "pick": "2028-05-01 00:00:00"}], "truncated": True},
    ]
    data = _js("zeri_segments", action="finish", technique=technique, cfg=CFG, answers=answers)["data"]
    first, joined = data["intervals"]
    assert first["openStart"] is True and "openEnd" not in first   # 顶到搜索范围的起点：不是真起点
    assert (joined["start"], joined["end"], joined["durationSec"]) == ("2028-04-30 20:00:07", "2028-05-01 02:00:09", 21602)
    assert data["truncated"] is True


def test_a_window_that_ends_before_it_starts_is_refused() -> None:
    data = _js("zeri_segments", action="plan", technique="tianxing", cfg={**CFG, "endDate": "2028-04-20", "endTime": "06:00"})["data"]
    assert data["ok"] is False and data["error"]["code"] == "invalid_range" and "结束须晚于起始" in data["error"]["message"]


def _leaf(kind: str, params: dict[str, Any], **more: Any) -> dict[str, Any]:
    return {"kind": "group", "joiner": "all", "children": [{"kind": "leaf", "type": kind, "params": params, **more}]}


@pytest.mark.parametrize(("technique", "tree", "said"), [
    ("huanglizeri", None, "· 设定 宜含事项·宜:嫁娶 → 实际 宜:扫舍、塞穴、馀事勿取 ✗"),
    ("bazizeri", None, "· 设定 日柱干支·日柱:甲子/乙丑/丙寅 → 实际 日柱:丙辰 ✗"),
    ("ziweizeri", None, "· 设定 五行局·五行局:3 → 实际 水二局 ✗"),
    ("liurengzeri", None, "· 设定 课名(九宗门)·课名:元首课 → 实际 课名:重审课 ✗"),
    ("taiyizeri", None, "· 设定 阴阳遁·阳遁 → 实际 局:阳遁五十四局 ✓"),
    ("sanshizeri", None, "· 设定 六壬·课名(九宗门)·课名:元首课 → 实际 课名:重审课 ✗"),
    ("qimenzeri", None, "· 设定 吉格·青龙回首 → 实际 青龙回首:无 ✗"),
])
def test_every_local_technique_reads_one_moment(technique: str, tree: Any, said: str) -> None:
    sample = build_sample_payloads()[technique]
    geo = {key: sample.get(key) for key in ("zone", "lat", "lon", "gpsLat", "gpsLon")}
    out = _js("zeri_moment", technique=technique, tree=sample["conditions"], t="2028-04-01 09:30", geo=geo,
              options=HorosaSkillService._ZERI_PAGE_DEFAULT_OPTIONS.get(technique, {}))
    assert out["snapshot_text"].splitlines()[0] == "[单时判读]" and out["snapshot_text"].splitlines()[-1] == said


def test_a_condition_the_backend_only_judges_is_asked_value_by_value() -> None:
    sent = {"type": "all", "conditions": [{"type": "day_night", "params": {"value": "day"}}]}
    probes = _js("zeri_moment", action="probes", technique="qizhengzeri", sent=sent)["data"]["conditions"]
    assert [c["params"]["value"] for c in probes["conditions"]] == ["day", "night"]
    leaf = {"kind": "leaf", "type": "day_night"}
    out = _js("zeri_moment", action="remote", technique="qizhengzeri", t="2028/04/01 21:30:00", tree=_leaf("day_night", {"value": "day"}), sent=sent,
              explain={"kind": "group", "op": "all", "pass": False, "children": [{**leaf, "pass": False}]},
              probed={"kind": "group", "op": "any", "pass": True, "children": [{**leaf, "pass": False}, {**leaf, "pass": True}]})
    assert out["snapshot_text"].splitlines()[-2:] == ["且(全部满足) ✗", "  · 设定 昼占/夜占·昼占 → 实际 夜占 ✗"]


def _service(tmp_path: Path) -> HorosaSkillService:
    settings = Settings(server_root="http://127.0.0.1:9", chart_server_root="http://127.0.0.1:9", db_path=tmp_path / "m.db", output_dir=tmp_path / "r")
    return HorosaSkillService(settings, client=FakeClient(), store=MemoryStore(settings), js_client=FakeJsClient())


@pytest.mark.parametrize("technique", ["huanglizeri", "bazizeri", "ziweizeri", "liurengzeri", "qimenzeri", "qizhengzeri", "indiazeri", "tianxing"])
def test_the_reading_reaches_the_text(tmp_path: Path, technique: str) -> None:
    payload = {**build_sample_payloads()[technique], "explainAt": "2028-04-01 09:30", "agent_confirmed_settings": True}
    result = _service(tmp_path).run_tool(technique, payload, save_result=False)
    assert result.ok, result.error
    export = result.data["export_snapshot"]
    assert "单时判读" in export["section_titles_detected"] and export["unknown_detected_sections"] == []
    assert result.data["explain"]["tree"]["pass"] in (True, False)


@pytest.mark.parametrize(("technique", "code"), [("bazizeri", "tool.bazizeri_bad_explain_at"), ("qimenzeri", "tool.qimenzeri_bad_explain_at")])
def test_a_moment_that_cannot_be_read_names_the_field(tmp_path: Path, technique: str, code: str) -> None:
    payload = {**build_sample_payloads()[technique], "explainAt": "明天早上", "agent_confirmed_settings": True}
    result = _service(tmp_path).run_tool(technique, payload, save_result=False)
    assert not result.ok and result.error.code == code, result.error
    assert [issue["field"] for issue in result.error.details["fields"]] == ["explainAt"]
