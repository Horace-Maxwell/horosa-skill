"""按钟表时间起盘（timeAlg=1「直接时间」）时，「真太阳时」一行仍要写真太阳时（v0.59.1-dev）。

`/nongli/time` 回的 `birth` 是**起局用的**那一刻：直接时间档它就是钟表时。单独的奇门与奇门择时拿它当「真太阳时」写，农历换算把标签写死成
「真太阳时」——东经 87.6° 钟表 09:30，正文写真太阳时 09:30，实为 07:18。盘没起错、返回也 ok，缺省档又看不出来，所以一直没发现
（公共插件会话在 v0.58.0 上实测撞见）。上游奇门页另取一次真太阳时来显示（resolveDisplaySolarTime），三式合一早就照做了。
负向对照（实跑过）：`_run_qimen_tool` 不放 context.displaySolarTime → 奇门第一条红；农历标签写死 → 标签那几条红。
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from test_local_js_tools import make_service, requires_chart, requires_current_runtime_contract
from test_sync311_sanshi import ReplayClient, _calls, _replay_service, _run, requires_node

from horosa_skill.engine.registry import TOOL_DEFINITIONS
from horosa_skill.errors import ToolTransportError
from horosa_skill.service import HorosaSkillService
from horosa_skill.service.text.chinese import _build_nongli_snapshot_text
from horosa_skill.testing_payloads import build_sample_payloads

CLOCK, SOLAR = "2026-09-24 10:57:00", "2026-09-24 11:10:43"   # 录制自 live：同一刻的两档


def _named(text: str, name: str) -> list[str]:
    return re.findall(rf"{name}：\s*(-?\d+-\d+-\d+ \d+:\d+(?::\d+)?)", text)


@requires_node
def test_a_clock_time_qimen_chart_still_names_the_true_solar_time(tmp_path: Path) -> None:
    service, client = _replay_service(tmp_path)
    env = _run(service, "qimen_clock")
    assert env.ok and not env.warnings, (env.error, env.warnings)
    text = env.data["snapshot_text"]
    assert (_named(text, "直接时间"), _named(text, "真太阳时")) == ([CLOCK], [SOLAR])
    assert env.data["pan"]["realSunTime"] == SOLAR   # 盘图读这个字段
    assert [call["timeAlg"] for call in _calls(client, "/nongli/time")] == [1, 0]
    [ken] = _calls(client, "/qimen/pan")             # 只改显示：起局仍按钟表时
    assert (ken["hour"], ken["minute"], ken["realSunTime"]) == (10, 57, SOLAR)


@requires_node
def test_a_true_solar_qimen_chart_asks_for_the_moment_once(tmp_path: Path) -> None:
    service, client = _replay_service(tmp_path)
    env = _run(service, "qimen_default")
    assert _named(env.data["snapshot_text"], "真太阳时") == [SOLAR]
    assert [call["timeAlg"] for call in _calls(client, "/nongli/time")] == [0]


@requires_node
@pytest.mark.parametrize("failure", ["raises", "no_birth"])
def test_a_missing_display_time_is_disclosed_and_the_chart_still_comes_out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: str) -> None:
    replay = ReplayClient.call

    def call(self: ReplayClient, endpoint: str, payload: dict) -> dict:
        if endpoint == "/nongli/time" and payload.get("timeAlg") == 0:
            if failure == "raises":
                raise ToolTransportError("backend away", code="transport.http_error")
            return {}
        return replay(self, endpoint, payload)

    monkeypatch.setattr(ReplayClient, "call", call)
    env = _run(_replay_service(tmp_path)[0], "qimen_clock")
    assert env.ok, env.error
    assert _named(env.data["snapshot_text"], "真太阳时") == [CLOCK]
    assert any("真太阳时没取到" in str(note) for note in env.warnings), env.warnings


@pytest.mark.parametrize(("alg", "moment", "pillars"), [
    (None, "真太阳时", "真太阳时"), (0, "真太阳时", "真太阳时"), (1, "直接时间", "直接时间"), ("1", "直接时间", "直接时间"),
    (2, "直接时间", "直接时间"), (3, "真太阳时", "平太阳时")])
def test_the_calendar_text_names_the_time_it_prints(alg: Any, moment: str, pillars: str) -> None:
    """档位读法照 NongliController.nongliTimeAlgCode（2 春分定卯时 = 直接时间）；平太阳时档引擎回的时刻仍是真太阳时，四柱按平太阳时。"""
    payload = {"date": "2026-02-17", "time": "01:00", "zone": "+08:00", "timeAlg": alg}
    plain = _build_nongli_snapshot_text(payload, {"birth": CLOCK})
    assert [key for key in ("真太阳时", "直接时间") if f"\n{key}：{CLOCK}" in plain] == [moment]
    assert ("时间算法：平太阳时" in plain) is (pillars == "平太阳时")
    shifted = _build_nongli_snapshot_text(payload, {"birth": "2026-02-16 22:36:00", "date": "2026-02-16", "civil_lunar": {
        "year": "丙午", "month": "正月", "day": "初一", "leap": False, "date": "2026-02-17"}})
    assert f"{pillars}落在 2026-02-16，年月日时干支按{pillars}计" in shifted


@pytest.mark.parametrize(("birth", "date", "hour", "late"), [
    ("1976-07-05 23:59:13", "1976-07-06", "甲子", False),   # live：平太阳时 00:03，已过零点
    ("1976-07-06 22:58:00", "1976-07-06", "丙子", True),    # 平太阳时 23:02
    ("1976-07-06 23:01:00", "1976-07-06", "乙亥", False),   # 平太阳时 22:57
    ("1976-07-07 00:05:00", "1976-07-06", "丙子", True),    # 平太阳时 23:51
    ("1976-07-06 00:20:00", "1976-07-06", "甲子", False)])
def test_the_midnight_note_follows_the_mean_time_near_midnight(birth: str, date: str, hour: str, late: bool) -> None:
    text = _build_nongli_snapshot_text({"date": "1976-07-06", "time": "00:10", "timeAlg": 3}, {
        "birth": birth, "date": date, "time": hour, "year": "丙辰", "month": "六月", "day": "初十", "leap": False})
    assert ("换日说明" in text) is late, text


def _takes_time_alg(tool: str) -> bool:
    return "timeAlg" in TOOL_DEFINITIONS[tool].input_model.model_fields


@requires_chart
@requires_current_runtime_contract
def test_live_no_tool_calls_the_clock_time_true_solar(tmp_path: Path) -> None:
    """所有自己收 timeAlg 的技法在乌鲁木齐按直接时间起一次：写出「真太阳时」的，都不能等于同一份正文里的钟表时。"""
    service: HorosaSkillService = make_service(tmp_path)
    samples = build_sample_payloads()
    wrong, named = {}, set()
    for tool in sorted(t for t in samples if t in TOOL_DEFINITIONS and _takes_time_alg(t)):
        payload = {**samples[tool], "lon": "87e36", "lat": "43n48", "timeAlg": 1, "agent_confirmed_settings": True}
        for key in ("gpsLon", "gpsLat", "place"):
            payload.pop(key, None)
        env = service.run_tool(tool, payload, save_result=False)
        assert env.ok, (tool, env.error)
        text = env.data["export_snapshot"]["export_text"]
        solar = _named(text, "真太阳时")
        clock = {moment for name in ("直接时间", "钟表时间") for moment in _named(text, name)}
        clock |= {f"{payload.get('date')} {str(payload.get('time') or '')}"[:16]}
        if solar:
            named.add(tool)
        if bad := [moment for moment in solar if any(moment[:16] == c[:16] for c in clock)]:
            wrong[tool] = bad
    assert not wrong
    assert {"qimen", "qimenzeri", "sanshiunited"} <= named
