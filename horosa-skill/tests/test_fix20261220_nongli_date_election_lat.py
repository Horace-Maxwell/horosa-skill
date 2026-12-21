"""v0.57.1 两处：农历换算写出农历月日（按钟表日期）；择时单盘把纬度交给恒星交映。

1. nongli_time：引擎算了 month / day / leap，正文以前只写干支，用户问「今天农历几号」答不出。带地点按真太阳时时，
   引擎的农历字段跟真太阳时走（乌鲁木齐 2026-02-17 01:00 → 前一天 22:36 → 腊月廿九），所以真太阳时跨日时按直接时间再取
   一次，农历行按钟表日期写（正月初一），干支照旧按真太阳时。
2. election：paransModule 从 chart.params.gpsLat 取纬度，/chart 回显的 params 没有它 → 给了地点也写「缺地理纬度」。
"""
from __future__ import annotations

from typing import Any

import pytest
from fakes import FakeClient, FakeJsClient

from horosa_skill.config import Settings
from horosa_skill.memory.store import MemoryStore
from horosa_skill.service import HorosaSkillService
from horosa_skill.service.runners.horary_election import _with_chart_latitude
from horosa_skill.service.text.chinese import _build_nongli_snapshot_text, _nongli_date_line

SHANGHAI = {"date": "2025-08-01", "time": "12:00:00", "zone": "+08:00", "lon": "121e28", "lat": "31n13"}


def _engine(date: str, year: str, month: str, day: str, *, leap: bool = False, birth: str | None = None) -> dict[str, Any]:
    """真后端 /nongli/time 的形状（nongli 键为 None；见 2026-12-20 对 vendored 实例的实测）。"""
    return {"date": date, "birth": birth or f"{date} 12:00:00", "ad": 1, "nongli": None, "year": year, "month": month,
            "day": day, "leap": leap, "yearJieqi": year, "monthGanZi": "癸未", "dayGanZi": "壬寅", "time": "丙午"}


# 与黄历 / 历书核对过的日期
@pytest.mark.parametrize(("data", "line"), [
    (_engine("2025-08-01", "乙巳", "六月", "初八", leap=True), "农历：二〇二五年（乙巳年）闰六月初八"),
    (_engine("2026-02-16", "乙巳", "腊月", "廿九"), "农历：二〇二五年（乙巳年）腊月廿九"),
    (_engine("2026-02-17", "丙午", "正月", "初一"), "农历：二〇二六年（丙午年）正月初一"),
    (_engine("2026-12-20", "丙午", "冬月", "十二"), "农历：二〇二六年（丙午年）冬月十二"),
    (_engine("2027-01-20", "丙午", "腊月", "十三"), "农历：二〇二六年（丙午年）腊月十三"),
    (_engine("1984-02-02", "甲子", "正月", "初一"), "农历：一九八四年（甲子年）正月初一"),
])
def test_lunar_date_line(data: dict[str, Any], line: str) -> None:
    assert _nongli_date_line(data) == line


def test_lunar_date_line_refuses_unknown_shapes() -> None:
    base = _engine("2025-08-01", "乙巳", "六月", "初八", leap=True)
    for broken in ({"month": 6}, {"day": "8"}, {"leap": "true"}, {"year": "乙"}, {"month": "十三月"}, {"day": "三十一"}):
        assert _nongli_date_line({**base, **broken}) is None, broken
    assert _nongli_date_line(None) is None
    # 年干支对不上这个公历年或上一年 / 公元前：不写年份数字，只写干支（不编年份）
    assert _nongli_date_line({**base, "year": "甲子"}) == "农历：甲子年闰六月初八"
    assert _nongli_date_line({**base, "ad": -1}) == "农历：乙巳年闰六月初八"


def test_lunar_line_sits_before_the_year_pillar_and_is_written_once() -> None:
    text = _build_nongli_snapshot_text(SHANGHAI, _engine("2025-08-01", "乙巳", "六月", "初八", leap=True))
    rows = text.splitlines()
    at = rows.index("农历：二〇二五年（乙巳年）闰六月初八")
    assert rows[at + 1] == "农历年干支：乙巳" and text.count("农历：") == 1 and "换日说明" not in text
    # 后端自己给了 nongli 串：照旧写那一行，不再加第二行
    legacy = _build_nongli_snapshot_text(SHANGHAI, {**_engine("2025-08-01", "乙巳", "六月", "初八"), "nongli": "乙巳年六月初八"})
    assert legacy.count("农历：") == 1 and "农历：乙巳年六月初八" in legacy


def test_true_solar_shift_writes_the_clock_dates_lunar_day() -> None:
    shifted = {**_engine("2026-02-16", "乙巳", "腊月", "廿九", birth="2026-02-16 22:36:21"),
               "civil_lunar": {"year": "丙午", "month": "正月", "day": "初一", "leap": False, "ad": 1, "date": "2026-02-17"}}
    text = _build_nongli_snapshot_text({**SHANGHAI, "date": "2026-02-17", "time": "01:00:00"}, shifted)
    assert "农历：二〇二六年（丙午年）正月初一" in text and "腊月廿九" not in text
    assert "换日说明：农历日期按钟表日期 2026-02-17；真太阳时落在 2026-02-16，年月日时干支按真太阳时计。" in text
    # 按钟表日期再取失败（civil_lunar=None）：不拿真太阳时那天的农历冒充，干脆不写农历行
    failed = _build_nongli_snapshot_text(SHANGHAI, {**shifted, "civil_lunar": None})
    assert "农历：" not in failed and "农历年干支：乙巳" in failed


@pytest.mark.parametrize(("after23", "note"), [
    (None, "换日说明：农历日期按零点换日（仍是当天）；日柱按 23 点换日，已是次日的日柱。"),
    (1, "换日说明：农历日期按零点换日（仍是当天）；日柱按 23 点换日，已是次日的日柱。"),
    (0, "换日说明：农历日期与日柱都按零点换日。"),
])
def test_late_hour_note_follows_the_day_boundary_setting(after23: Any, note: str) -> None:
    payload = {**SHANGHAI, "date": "2026-02-16", "time": "23:30:00", "after23NewDay": after23}
    text = _build_nongli_snapshot_text(payload, _engine("2026-02-16", "乙巳", "腊月", "廿九", birth="2026-02-16 23:30:00"))
    assert note in text and "农历：二〇二五年（乙巳年）腊月廿九" in text


class _ShiftingClient(FakeClient):
    """真太阳时把乌鲁木齐 2026-02-17 01:00 推回前一天；timeAlg=1 时按钟表日期回答。"""

    def __init__(self, *, civil_date: str = "2026-02-17", fail: bool = False) -> None:
        super().__init__()
        self.nongli_calls: list[dict[str, Any]] = []
        self.civil_date, self.fail = civil_date, fail

    def call(self, endpoint: str, payload: dict[str, Any]) -> Any:
        if endpoint != "/nongli/time":
            return super().call(endpoint, payload)
        self.nongli_calls.append(dict(payload))
        if payload.get("timeAlg") == 1:
            if self.fail:
                raise RuntimeError("backend restarting")
            return _engine(self.civil_date, "丙午", "正月", "初一", birth=f"{self.civil_date} 01:00:00")
        return _engine("2026-02-16", "乙巳", "腊月", "廿九", birth="2026-02-16 22:36:21")


def _service(tmp_path, client: FakeClient) -> HorosaSkillService:
    settings = Settings(server_root="http://127.0.0.1:9", db_path=tmp_path / "m.db", output_dir=tmp_path / "runs")
    return HorosaSkillService(settings, client=client, store=MemoryStore(settings), js_client=FakeJsClient())


URUMQI = {"date": "2026-02-17", "time": "01:00", "zone": "+08:00", "lat": "43n48", "lon": "87e36", "defaults_accepted": True}


def test_service_looks_up_the_clock_date_only_when_true_solar_time_moved_it(tmp_path) -> None:
    client = _ShiftingClient()
    result = _service(tmp_path, client).run_tool("nongli_time", URUMQI, save_result=False)
    assert result.ok, result.error
    assert [call.get("timeAlg") for call in client.nongli_calls] == [0, 1]
    assert result.data["civil_lunar"]["date"] == "2026-02-17"
    text = result.data["export_snapshot"]["export_text"]
    assert "农历：二〇二六年（丙午年）正月初一" in text and "换日说明：农历日期按钟表日期 2026-02-17" in text

    same_day = FakeClient()   # 回答的日期 = 请求日期：不多算一次
    calls: list[str] = []
    original = same_day.call
    same_day.call = lambda endpoint, payload: (calls.append(endpoint), original(endpoint, payload))[1]  # type: ignore[method-assign]
    _service(tmp_path, same_day).run_tool("nongli_time", {**URUMQI, "date": "2026-03-06"}, save_result=False)
    assert calls.count("/nongli/time") == 1


@pytest.mark.parametrize("client", [_ShiftingClient(fail=True), _ShiftingClient(civil_date="2026-02-18")])
def test_a_failed_or_mismatched_second_lookup_drops_the_line_not_the_chart(tmp_path, client: _ShiftingClient) -> None:
    result = _service(tmp_path, client).run_tool("nongli_time", URUMQI, save_result=False)
    assert result.ok and result.data["civil_lunar"] is None
    text = result.data["export_snapshot"]["export_text"]
    assert "农历：" not in text and "腊月廿九" not in text and "日柱：壬寅" in text


def _chart(params: dict[str, Any], geo_lat: Any = 31.23) -> dict[str, Any]:
    return {"params": params, "chart": {"geo": {"lat": geo_lat, "lon": 121.47}}}


def test_election_chart_gets_the_latitude_parans_reads() -> None:
    echo = {"birth": "2026-12-25 10:00:00", "lat": "31n13", "lon": "121e28"}
    filled = _with_chart_latitude(_chart(echo), {"gpsLat": 31.2304, "gpsLon": 121.4737})
    assert filled["params"]["gpsLat"] == 31.2304 and filled["params"]["gpsLon"] == 121.4737
    assert "gpsLat" not in echo   # 不改原对象
    assert _with_chart_latitude(_chart(echo), {})["params"]["gpsLat"] == 31.23           # 请求里没有：取盘面 geo
    assert _with_chart_latitude(_chart({**echo, "gpsLat": 10.0}), {"gpsLat": 31.2})["params"]["gpsLat"] == 10.0   # 已有不动
    for bad in ({"gpsLat": True}, {"gpsLat": "31n13"}, {"gpsLat": 120.0}):
        assert "gpsLat" not in _with_chart_latitude(_chart(echo, geo_lat=None), bad)["params"], bad
    assert _with_chart_latitude(None, {"gpsLat": 1.0}) is None


@pytest.mark.parametrize("extra", [{}, {"scanMode": "hours", "scanLimit": 3}])
def test_election_engine_receives_the_latitude(tmp_path, extra: dict[str, Any]) -> None:
    js = FakeJsClient()
    sent: list[dict[str, Any]] = []
    original = js.run

    def spy(tool: str, payload: dict[str, Any]) -> Any:
        if tool == "election" and payload.get("action") in (None, "scan"):
            sent.append(payload)
        return original(tool, payload)

    js.run = spy  # type: ignore[method-assign]
    settings = Settings(server_root="http://127.0.0.1:9", db_path=tmp_path / "m.db", output_dir=tmp_path / "runs")
    service = HorosaSkillService(settings, client=FakeClient(), store=MemoryStore(settings), js_client=js)
    service.run_tool("election", {"date": "2026-12-25", "time": "10:00", "zone": "+08:00", "lat": "31n13", "lon": "121e28",
                                  "gpsLat": 31.2304, "gpsLon": 121.4737, "topicId": "marriage", "defaults_accepted": True, **extra},
                     save_result=False)
    assert sent, "election engine was not called"
    charts = [sent[0]["chart"]] if not extra else [row["chart"] for row in sent[0]["candidates"] if row.get("chart")]
    assert charts and all(chart["params"]["gpsLat"] == 31.2304 for chart in charts)
