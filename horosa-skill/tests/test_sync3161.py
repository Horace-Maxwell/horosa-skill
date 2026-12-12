"""上游星阙 v3.16.1 同步：技法更正与新选项的值级守卫（每条都写了负向对照：旧代码怎么红）。

范围（用户定「范围同上次」= 只跟技法更正与新技法选项，典籍 / 验证页 / UI 不跟）：
太乙请求带盘上四柱 + 钟面时刻 + 时区（出生地不在东八区时年计 / 月计不再差一柱）、太乙流派撤「始击坐标」、
太乙「这一天排不出」（局日计起点之前）在三式合一里只标太乙「未排」、紫微晚子时「照《全书》」一档。
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fakes import FakeClient, FakeJsClient

from horosa_skill.config import Settings
from horosa_skill.engine.js_client import HorosaJsEngineClient
from horosa_skill.memory.store import MemoryStore
from horosa_skill.service import HorosaSkillService
from horosa_skill.testing_payloads import build_sample_payloads

requires_node = pytest.mark.skipif(shutil.which("node") is None, reason="[host] node not on PATH")


def _settings(tmp_path: Path) -> Settings:
    return Settings(server_root="http://127.0.0.1:9", chart_server_root="http://127.0.0.1:9", db_path=tmp_path / "m.db",
                    output_dir=tmp_path / "o", runtime_root=tmp_path / "r")


class _RecordingFakeClient(FakeClient):
    def __init__(self, overrides: dict[str, dict] | None = None) -> None:
        super().__init__()
        self.calls: list[tuple[str, dict]] = []
        self.overrides = overrides or {}

    def call(self, endpoint: str, payload: dict) -> dict:
        self.calls.append((endpoint, dict(payload)))
        if endpoint in self.overrides:
            return self.overrides[endpoint]
        return super().call(endpoint, payload)


class _RecordingJs(FakeJsClient):
    def __init__(self, ctx: dict | None = None) -> None:
        super().__init__()
        self.runs: list[tuple[str, dict]] = []
        self.ctx = ctx

    def run(self, tool_name: str, payload: dict[str, object]) -> dict:
        self.runs.append((tool_name, json.loads(json.dumps(payload, ensure_ascii=False, default=str))))
        if tool_name == "taiyi_context" and self.ctx is not None:
            return self.ctx
        return super().run(tool_name, payload)


def _svc(tmp_path: Path, client: FakeClient, js: FakeJsClient) -> HorosaSkillService:
    return HorosaSkillService(_settings(tmp_path), client=client, store=MemoryStore(_settings(tmp_path)), js_client=js)


# ── 太乙：/taiyi/pan 带盘上四柱 + 钟面时刻 + 时区 ───────────────────────────────────────────────────


@requires_node
def test_taiyi_context_pillars_follow_the_birthplace_zone(tmp_path) -> None:
    """上游 fetchTaiyiPan：pillars = displayPillars(nongli, buildTaiyiBaziLocal(fields, opt), null, opt)。
    值：1990-02-04 08:00 —— 东八区还在立春（北京时 11:14）之前 → 己巳年丁丑月；纽约（-05:00）同一钟面时刻已过立春 → 庚午年戊寅月。
    计算服务以前一律按东八区自己取柱，纽约这一盘的年计 / 月计就差一柱。负向对照：旧 tools/index.js 没有 taiyi_context → 抛未知工具。"""
    js = HorosaJsEngineClient(_settings(tmp_path))
    base = {"date": "1990-02-04", "time": "08:00:00", "lat": "40n43", "lon": "74w00", "ad": 1,
            "options": {"timeBasis": "direct"}, "nongli": None}
    east8 = js.run("taiyi_context", {**base, "zone": "+08:00"})
    nyc = js.run("taiyi_context", {**base, "zone": "-05:00"})
    assert (east8["pillars"]["year"], east8["pillars"]["month"]) == ("己巳", "丁丑")
    assert (nyc["pillars"]["year"], nyc["pillars"]["month"]) == ("庚午", "戊寅")
    assert nyc["zone"] == "-05:00"
    assert nyc["clock"] == {"year": 1990, "month": 2, "day": 4, "hour": 8, "minute": 0, "second": 0,
                            "date": "1990-02-04", "time": "08:00:00"}


def test_taiyi_pan_request_carries_the_context(tmp_path) -> None:
    """Python 侧把 taiyi_context 的 pillars / clock 并进 /taiyi/pan 请求体（上游 webtaiyisrv._moment_context 读这三键）。
    负向对照：旧 _run_taiyi_tool 不调 taiyi_context、请求里没有 pillars / clock → 红。"""
    ctx = {"pillars": {"year": "庚午", "month": "戊寅", "day": "庚子", "time": "庚辰"},
           "clock": {"year": 1990, "month": 2, "day": 4, "hour": 8, "minute": 0, "second": 0}, "zone": "-05:00"}
    client = _RecordingFakeClient()
    js = _RecordingJs(ctx)
    env = _svc(tmp_path, client, js).run_tool("taiyi", build_sample_payloads()["taiyi"], save_result=False)
    assert env.ok, env.error
    [pan] = [p for ep, p in client.calls if ep == "/taiyi/pan"]
    assert pan["pillars"] == ctx["pillars"] and pan["clock"] == ctx["clock"]
    assert pan["zone"] == build_sample_payloads()["taiyi"]["zone"], "zone 仍取调用方的出生地时区"
    assert [t for t, _ in js.runs].index("taiyi_context") < [t for t, _ in js.runs].index("taiyi")


# ── 太乙流派：撤「始击坐标」shijiCoord ───────────────────────────────────────────────────────────────


@requires_node
def test_taiyi_retired_shiji_coord_is_ignored_not_rejected(tmp_path) -> None:
    """上游 v3.16.1 taiyiSchool.js 撤去 shijiCoord 轴（旧存案里的这一项读回时忽略）。
    值：给 shijiCoord=十六神 → 照常出盘、回报 school_ignored=[shijiCoord]、【太乙盘】与不给时逐字相同；其余轴认不出照旧报错。
    负向对照：旧 resolveTaiyiSchool 照新词表校验 → 「太乙流派未知轴 shijiCoord」invalid_option → 红。"""
    from test_sync311_sanshi import BASE_QM, _recorded, _section

    js = HorosaJsEngineClient(_settings(tmp_path))
    nongli = _recorded("/nongli/time", {"date": "2026-09-24", "time": "10:57:00", "timeAlg": 0})
    ken = _recorded("/taiyi/pan", {"year": 2026, "month": 9, "day": 24, "hour": 10, "minute": 57,
                                   "style": 3, "tn": 0, "timeBasis": "direct"})
    base = {**BASE_QM, "time": "10:57:00", "nongli": nongli, "ken_response": ken}
    plain = js.run("taiyi", {**base, "options": {"timeBasis": "direct"}})
    retired = js.run("taiyi", {**base, "options": {"timeBasis": "direct", "school": {"shijiCoord": "十六神"}}})
    assert retired.get("school_ignored") == ["shijiCoord"], retired.get("data")
    assert _section(retired["snapshot_text"], "太乙盘") == _section(plain["snapshot_text"], "太乙盘")
    assert "school_ignored" not in plain or not plain["school_ignored"]
    bad = js.run("taiyi", {**base, "options": {"school": {"shijiCoord": "九宫", "sanji": "nope"}}})
    assert bad["data"]["ok"] is False and bad["data"]["error"]["field"] == "sanji"


def test_taiyi_retired_axis_surfaces_a_warning(tmp_path) -> None:
    """服务层把 school_ignored 写成用户看得见的 warning（不静默吞）。负向对照：旧 runner 不读 school_ignored → 无该 warning → 红。"""
    class _Js(_RecordingJs):
        def run(self, tool_name, payload):
            out = super().run(tool_name, payload)
            if tool_name == "taiyi":
                out = {**out, "school_ignored": ["shijiCoord"]}
            return out

    env = _svc(tmp_path, _RecordingFakeClient(), _Js()).run_tool(
        "taiyi", {**build_sample_payloads()["taiyi"], "options": {"school": {"shijiCoord": "九宫"}}}, save_result=False)
    assert env.ok, env.error
    assert any("shijiCoord" in w for w in env.warnings), env.warnings


# ── 太乙「这一天排不出」：三式合一只标太乙未排 ────────────────────────────────────────────────────────

_EPOCH_MSG = "太乙局的日计积日从公元 423 年 12 月 19 日(当年冬至前后)起算,这一天在它之前、书里没有积日;可改用金镜 / 统宗 / 淘金歌的日计,或换年计 / 月计 / 时计"
_EPOCH = {"ResultCode": 1, "Result": _EPOCH_MSG, "reason": "accum_before_epoch"}


def test_taiyi_accum_before_epoch_is_a_readable_validation_error(tmp_path) -> None:
    """计算服务回 reason=accum_before_epoch（v3.16.1 webtaiyisrv）→ 太乙报 tool.taiyi_accum_before_epoch，原因原样带出。
    负向对照：旧 runner 走 _require_ken_pan → 笼统的 tool.ken_compute_failed → 红。"""
    env = _svc(tmp_path, _RecordingFakeClient({"/taiyi/pan": _EPOCH}), _RecordingJs()).run_tool(
        "taiyi", build_sample_payloads()["taiyi"], save_result=False)
    assert not env.ok
    assert env.error.code == "tool.taiyi_accum_before_epoch"
    assert env.error.details["backend_reason"] == _EPOCH_MSG


def test_sanshiunited_marks_only_taiyi_unavailable(tmp_path) -> None:
    """上游 v3.16.1 三式 recalc：太乙 accum_before_epoch → taiyiUnavailable=原因，奇门 / 六壬照出，【太乙】段写「未排：原因」。
    负向对照：旧 runner 不往 JS 传 taiyiUnavailable → 红；JS 侧 builder 的「未排」行由下一条真引擎用例守。"""
    js = _RecordingJs()
    env = _svc(tmp_path, _RecordingFakeClient({"/taiyi/pan": _EPOCH}), js).run_tool(
        "sanshiunited", build_sample_payloads()["sanshiunited"], save_result=False)
    assert env.ok, env.error
    [sent] = [p for t, p in js.runs if t == "sanshiunited"]
    assert sent["taiyiUnavailable"] == _EPOCH_MSG and sent["taiyi"] is None


@requires_node
def test_sanshiunited_builder_writes_the_unavailable_line(tmp_path) -> None:
    """真引擎全链路（live 录制回放，只把 /taiyi/pan 换成 accum_before_epoch 回包）：【太乙】一行「未排：原因」，
    奇门 / 六壬照出（上游 SanShiUnitedMain 快照 builder :112-113）。
    负向对照：旧 sanshiUnited.js 不读 taiyiUnavailable → 无太乙盘时【太乙】整段缺席 → 红。"""
    from test_sync311_sanshiunited import ReplayClient, _block, _run, _settings as _su_settings

    class _EpochReplay(ReplayClient):
        def call(self, endpoint: str, payload: dict) -> dict:
            if endpoint == "/taiyi/pan":
                self.calls.append((endpoint, dict(payload)))
                return dict(_EPOCH)
            return super().call(endpoint, payload)

    settings = _su_settings(tmp_path)
    service = HorosaSkillService(settings, client=_EpochReplay(), store=MemoryStore(settings),
                                 js_client=HorosaJsEngineClient(settings))
    env = _run(service, "default")
    assert env.ok, env.error
    text = env.data["snapshot_text"]
    assert _block(text, "太乙") == [f"未排：{_EPOCH_MSG}"]
    assert _block(text, "大六壬") and _block(text, "八宫详解") and _block(text, "概览")
    assert "【太乙十六宫】" not in text


# ── 紫微：晚子时「照《全书》」quanshu_hai ─────────────────────────────────────────────────────────────


@requires_node
def test_ziwei_quanshu_hai_writes_the_hai_hour_line(tmp_path) -> None:
    """上游 v3.16.1 LATE_ZI_OPTIONS 加 quanshu_hai：23 点段安星作亥时（《全书》卷三），四柱时柱仍随全局；快照多一行「安星时辰：亥时」。
    负向对照：旧 vendored 词表没有 quanshu_hai → invalid_option；旧 ziweiSnapshotText 没有这一行 → 红。"""
    from test_sync311_mingli import _ZW, _service, _ZiweiJava

    service = _service(tmp_path, client=_ZiweiJava(), real={"ziwei_birth"})
    hai = service.run_tool("ziwei_birth", {**_ZW, "lateZi": "quanshu_hai"}, save_result=False)
    assert hai.ok, hai.error
    text = hai.data["export_snapshot"]["export_text"]
    assert "安星时辰：亥时（晚子时照《全书》：23 点段作亥时，不换日；上面四柱的时柱仍按子时）" in text
    assert "照《全书》23 点安星作亥时(柱随全局)" in text
    plain = service.run_tool("ziwei_birth", {**_ZW, "daxianSpan": "ju"}, save_result=False)
    assert "安星时辰：" not in plain.data["export_snapshot"]["export_text"]
