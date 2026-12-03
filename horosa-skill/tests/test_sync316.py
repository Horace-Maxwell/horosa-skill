"""上游星阙 v3.16.0 同步：技法更正与新选项的值级守卫（每条都写了负向对照：旧代码怎么红）。

范围（用户定「这次只跟技法更正」）：奇门阴盘·时间起局、择日扫描一票否决、天文地占传本注记、七政罗计南北、占星地图两块新正文、
黄道释放解结、金口诀 / 六壬起课时区、塔罗实体牌局、紫微活盘太极与宫干飞化、六壬十干长生、量化盘 15° 固定星座镜轴。
"""
from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path
import pytest
from fakes import FakeClient, FakeJsClient

from horosa_skill.config import Settings
from horosa_skill.engine.js_client import HorosaJsEngineClient
from horosa_skill.memory.store import MemoryStore
from horosa_skill.service import HorosaSkillService
from horosa_skill.service.options_cn import _qimen_effective_options
from horosa_skill.service.runners.horary_election import HoraryElectionRunners
from horosa_skill.service.runners.sanshi import _stamp_lesson_zone
from horosa_skill.service.text.divination import _build_geomancy_snapshot_text
from horosa_skill.service.text.pd_zr import _zr_is_loosing_node
from horosa_skill.service.text.western import _dial_spiegel
from horosa_skill.testing_payloads import build_sample_payloads

FIXTURES = Path(__file__).resolve().parent / "fixtures"
requires_node = pytest.mark.skipif(shutil.which("node") is None, reason="[host] node not on PATH")


def _settings(tmp_path: Path) -> Settings:
    return Settings(server_root="http://127.0.0.1:9", chart_server_root="http://127.0.0.1:9", db_path=tmp_path / "m.db",
                    output_dir=tmp_path / "o", runtime_root=tmp_path / "r")


class _RecordingFakeClient(FakeClient):
    def __init__(self) -> None:
        super().__init__()
        self.calls: list[tuple[str, dict]] = []

    def call(self, endpoint: str, payload: dict) -> dict:
        self.calls.append((endpoint, dict(payload)))
        return super().call(endpoint, payload)


class _RecordingJs(FakeJsClient):
    def __init__(self) -> None:
        super().__init__()
        self.runs: list[tuple[str, dict]] = []

    def run(self, tool_name: str, payload: dict[str, object]) -> dict:
        self.runs.append((tool_name, json.loads(json.dumps(payload, ensure_ascii=False, default=str))))
        return super().run(tool_name, payload)


# ── 奇门「阴盘·时间起局」 ──────────────────────────────────────────────────────────────────────────


@requires_node
@pytest.mark.parametrize(("after23", "day", "ju"), [(1, 27, "阳遁三局"), (0, 26, "阳遁二局")])
def test_qimen_yinpan_time_reads_the_lunar_day_after_the_day_boundary(tmp_path, after23: int, day: int, ju: str) -> None:
    """上游 preciseCalcBridge.ensureYearGZByLunar 给后端农历补 dayBoundaryLunar（随日界进位的农历月日），yinpanTimeJu 读它。
    夹具 = live /nongli/time 2026-06-11 23:30（后端农历四月廿六，没有 ziwei* 键）。值与上游 nongliYearGZByLunarOnline.test 同：
    「23 点算第二天」开 → 农历日 27、关 → 26。负向对照：tools/qimen.js 去掉 completeNongliLocalFields → 两档都是 26，开档红。"""
    payload = json.loads((FIXTURES / "sync316_qimen_yinpan_2330.json").read_text(encoding="utf-8"))
    assert "ziweiDayNum" not in payload["nongli"] and payload["nongli"]["dayInt"] == 26
    payload = copy.deepcopy(payload)
    payload["options"]["after23NewDay"] = after23
    out = HorosaJsEngineClient(_settings(tmp_path)).run("qimen", payload)
    text = out.get("snapshot_text") or ""
    line = next(ln for ln in text.split("\n") if ln.startswith("定局法："))
    assert f"农历日 {day}" in line and "年支 7 + 农历月 4" in line, line
    assert f"局数：{ju}中元" in text


def test_qimen_yinpan_time_couples_the_upstream_preset() -> None:
    """上游 qijuMethodOptionPatch：选阴盘·时间起局连带转盘 / 坤寄 / 白虎玄武，原来没开暗干的换成阴盘隐干；调用方自选的不动。
    缺省 paiPanType 落成 3（时家）——此前不传时 vendored 快照首行印成「奇门遁甲方盘（）」。负向对照：删 _QIMEN_YINPAN_PRESET → 红。"""
    o = _qimen_effective_options({"options": {"qijuMethod": "yinpan_time"}})
    assert (o["school"], o["jiGongMode"], o["godsPreset"], o["anGanMode"], o["paiPanType"]) == \
        ("转盘", "kun", "baihu_xuanwu", "yinpan_yingan", 3)
    mine = _qimen_effective_options({"options": {"qijuMethod": "yinpan_time", "anGanMode": "off", "school": "飞盘"}})
    assert (mine["anGanMode"], mine["school"]) == ("off", "飞盘")
    assert _qimen_effective_options({})["paiPanType"] == 3


# ── 择日扫描：一票否决 ────────────────────────────────────────────────────────────────────────────


@requires_node
def test_election_scan_rows_carry_the_topic_veto_and_rank_it_last(tmp_path) -> None:
    """上游 v3.16.0 scanElectionMoments / ElectionMain：每行 vetoed = scoring.vetoedByTopic(flags, topic)，rankResults 先按它排。
    负向对照：旧 tools/election.js 行里没有 vetoed → KeyError；排名键少第一位。"""
    from test_sync311_mundane_election import ScriptedClient, _service

    svc = _service(tmp_path, ScriptedClient())
    env = svc.run_tool("election", {"date": "2028-04-06", "time": "09:33:00", "zone": "+08:00", "lat": "31n13", "lon": "121e28",
                                    "topicId": "marriage", "school": "persian", "scanMode": "hours", "scanLimit": 17}, save_result=False)
    assert env.ok, env.error
    ranked = env.data["scan"]["ranked"]
    assert ranked and all(isinstance(r["vetoed"], bool) for r in ranked)
    keys = [(r["vetoed"], -r["score"], r["crit"], r["high"], r["time"]) for r in ranked]
    assert keys == sorted(keys)


def test_election_scan_section_marks_vetoed_rows() -> None:
    scan = {"total": 2, "failed": 0, "recommendation": "已评出的 2 个时刻都被本用事的红线一票否决。"}
    rows = [{"time": "2028-04-06 06:00:00", "label": "06:00", "score": 40, "grade": "差", "crit": 1, "high": 0, "vetoed": True},
            {"time": "2028-04-06 07:00:00", "label": "07:00", "score": 30, "grade": "差", "crit": 1, "high": 0, "vetoed": True}]
    body = HoraryElectionRunners._election_scan_section(scan, rows, "hours")
    assert "1. 2028-04-06 06:00:00（06:00）· 40 分 · 差 · 一票否决 · 严重红线 1" in body


# ── 天文地占：传本注记 ────────────────────────────────────────────────────────────────────────────


def test_geomancy_snapshot_writes_every_upstream_setting_tag() -> None:
    """上游 geomancy/main/snapshot.js GNAME：图形入宫 / 上升来源 / 起卦诸法（v3.16 补「时间起卦」）+ 行星归属·乙 + 另起行星地占盘。
    负向对照：skill 此前只镜像前六表 → 这几个注记一个都不出。"""
    reading = {"profileId": "european_classical", "zodiacSystem": "planetary_alt", "readingScope": "L3",
               "settings": {"house_placement": "angular", "asc_source": "judge_figure", "cast_method": "time", "planetary_chart": True}}
    text = _build_geomancy_snapshot_text({"reading": reading})
    tags = next(ln for ln in text.split("\n") if ln.startswith("传本设置："))
    for tag in ("黄道=行星归属·乙(另一传本对应表)", "入宫=四正入宫(四果宫取合成卦)", "上升=取法官之图",
                "起卦=时间起卦(起卦时刻定盘)", "另起行星地占盘"):
        assert tag in tags, (tag, tags)


def test_geomancy_accepts_the_planetary_alt_zodiac(tmp_path) -> None:
    svc = HorosaSkillService(_settings(tmp_path), client=FakeClient(), store=MemoryStore(_settings(tmp_path)), js_client=FakeJsClient())
    env = svc.run_tool("geomancy", {**build_sample_payloads()["geomancy"], "zodiacSystem": "行星乙"}, save_result=False)
    assert env.error is None or env.error.code != "tool.invalid_input", env.error


# ── 七政择日动盘：罗计南北 ────────────────────────────────────────────────────────────────────────


def test_qizhengelection_pan_sends_node_mode(tmp_path) -> None:
    """后端 /qizhengelection/pan v3.16 按 nodeMode 把升交点标成计或罗（缺省北计南罗）。负向对照：旧 runner 不发 nodeMode。"""
    client = _RecordingFakeClient()
    svc = HorosaSkillService(_settings(tmp_path), client=client, store=MemoryStore(_settings(tmp_path)), js_client=FakeJsClient())
    base = build_sample_payloads()["qizhengelection"]
    svc.run_tool("qizhengelection", {**base, "nodeMode": "northRahuSouthKetu"}, save_result=False)
    [pan] = [p for ep, p in client.calls if ep == "/qizhengelection/pan"]
    assert pan["nodeMode"] == "northRahuSouthKetu"
    client.calls.clear()
    svc.run_tool("qizhengelection", {**base, "guolaoNodeMode": "northKetuSouthRahu"}, save_result=False)
    assert [p for ep, p in client.calls if ep == "/qizhengelection/pan"][0]["nodeMode"] == "northKetuSouthRahu"
    bad = svc.run_tool("qizhengelection", {**base, "nodeMode": "south"}, save_result=False)
    assert not bad.ok and bad.error.code == "tool.qizhengelection_bad_nodemode"


# ── 占星地图：阿拉伯点线 / 寻宝图评分 ──────────────────────────────────────────────────────────────


def test_acg_ui_state_carries_the_two_v316_blocks(tmp_path) -> None:
    """上游 AstroAcg.snapshotUiState 新增 showLots / showTreasure / lines（开着才进正文，vendored acgSnapshot 读它）。
    负向对照：旧 runner 的 uiState 没有这两个键 → 两块恒不出。"""
    js = _RecordingJs()
    svc = HorosaSkillService(_settings(tmp_path), client=FakeClient(), store=MemoryStore(_settings(tmp_path)), js_client=js)
    base = build_sample_payloads()["acg"]
    svc.run_tool("acg", base, save_result=False)
    svc.run_tool("acg", {**base, "showLots": True, "showTreasure": True, "clickLat": 40.0, "clickLon": 116.4}, save_result=False)
    states = [p["uiState"] for tool, p in js.runs if tool == "acg_section"]
    assert (states[0]["showLots"], states[0]["showTreasure"]) == (False, False)
    assert (states[-1]["showLots"], states[-1]["showTreasure"], states[-1]["lines"]) == (True, True, None)


# ── 黄道释放：解结只在第 13 段 ─────────────────────────────────────────────────────────────────────


def test_zr_loosing_node_is_the_thirteenth_sibling_on_the_opposite_sign() -> None:
    """上游 utils/zodiacalReleasingLb.zrIsLoosingNode：下标 12、且落在起始座的对座。负向对照：旧口径（第二个对冲父座的子期）
    会把下标 6（起始座 +6）也标成 LB。"""
    signs = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn",
             "Aquarius", "Pisces", "Libra", "Scorpio"]
    sib = [{"sign": s} for s in signs]
    assert [i for i in range(len(sib)) if _zr_is_loosing_node(sib, i)] == [12]
    assert not _zr_is_loosing_node([{"sign": s} for s in signs[:12] + ["Aries"]], 12)


# ── 金口诀 / 六壬：起课时区 ────────────────────────────────────────────────────────────────────────


def test_stamp_lesson_zone_only_fills_a_missing_zone() -> None:
    lr = {"nongli": {"dayGanZi": "戊申"}}
    _stamp_lesson_zone(lr, "+09:00")
    assert lr["nongli"]["zone"] == "+09:00"
    _stamp_lesson_zone(lr, "+08:00")
    assert lr["nongli"]["zone"] == "+09:00"
    junk = {"nongli": {}}
    _stamp_lesson_zone(junk, "Asia/Tokyo")
    assert "zone" not in junk["nongli"]


# ── 塔罗：实体牌局 ────────────────────────────────────────────────────────────────────────────────


@requires_node
def test_tarot_physical_cards_build_the_spread_without_shuffling(tmp_path) -> None:
    """上游 v3.16.0 实体牌（逐张录入）：报出的牌按位成阵，不洗牌、不取种子。负向对照：旧 runner 忽略 cards → seed_mode random。"""
    svc = HorosaSkillService(_settings(tmp_path), store=MemoryStore(_settings(tmp_path)))
    base = {**build_sample_payloads()["tarot"], "spread": "three"}
    env = svc.run_tool("tarot", {**base, "cards": ["愚者", "魔术师 逆位", "女祭司"]}, save_result=False)
    assert env.ok, env.error
    assert env.data["cast_method"] == "physical_cards"
    text = env.data["snapshot_text"]
    assert "愚者" in text and "魔术师" in text and "女祭司" in text
    bad = svc.run_tool("tarot", {**base, "cards": ["愚者", "愚者", "女祭司"]}, save_result=False)
    assert not bad.ok and bad.error.code == "tool.tarot_invalid_cards"


# ── 紫微：活盘太极点 / 宫干飞化表 ─────────────────────────────────────────────────────────────────


def test_ziwei_taiji_and_feihua_keys_reach_the_snapshot_builder(tmp_path) -> None:
    """上游 buildChartZiweiParams：挂载显式给了 taijiPalace / feihuaTable 才挂上。负向对照：旧 _ZIWEI_OPTION_KEYS 没有两键 → 不进 JS。"""
    js = _RecordingJs()
    svc = HorosaSkillService(_settings(tmp_path), client=FakeClient(), store=MemoryStore(_settings(tmp_path)), js_client=js)
    svc.run_tool("ziwei_birth", {**build_sample_payloads()["ziwei_birth"], "huoPan": 1, "taijiPalace": "财帛", "feihuaTable": 1},
                 save_result=False)
    sent = json.dumps([p for tool, p in js.runs if tool.startswith("ziwei")], ensure_ascii=False)
    assert '"taijiPalace": "财帛"' in sent and '"feihuaTable": 1' in sent


# ── 六壬：十干长生 ────────────────────────────────────────────────────────────────────────────────


@requires_node
def test_liureng_auto_gan_writes_the_ten_stem_label(tmp_path) -> None:
    """上游 LRZhangSheng auto_gan：随日干本身（阴干逆行），快照写取法全名而不是「十二长生五行：X」。负向对照：旧 liureng.js 只认五行。"""
    from test_sync311_sanshi import _lr

    five = _lr(tmp_path, options={"wuxing": "auto"})
    gan = _lr(tmp_path, options={"wuxing": "auto_gan"})
    assert "十二长生五行：" in five["snapshot_text"]
    assert any(ln.startswith("十二长生：") for ln in gan["snapshot_text"].split("\n")), gan["snapshot_text"][:800]


# ── 量化盘：15° 固定星座镜轴 ──────────────────────────────────────────────────────────────────────


def test_spiegel_fixed15_axes_follow_the_dial_base() -> None:
    """上游 spiegelContacts(extendedAxes)：k − λ（k ∈ 90 / 270）；盘基整除 90° 不另列，整除 180° 只取 90。负向对照：旧版无 extended。"""
    pts = [{"id": "Sun", "lon": 10.0}, {"id": "Moon", "lon": 80.0}]
    assert not any(p.get("axis") for p in _dial_spiegel(pts, 90.0, 1.0, extended=True))
    on360 = [p for p in _dial_spiegel(pts, 360.0, 1.0, extended=True) if p.get("axis") == "fixed15"]
    assert on360 and on360[0]["sep"] < 1e-9
    assert not any(p.get("axis") for p in _dial_spiegel(pts, 360.0, 1.0))


# ── 铁板神数框架推演：双胞胎分 / 过房 ─────────────────────────────────────────────────────────────


@requires_node
def test_tieban_framework_writes_twin_and_adoption_lines(tmp_path) -> None:
    """上游 v3.16.0 kinastro/main/snapshot.js 挂载键 tiebanTwinFen / tiebanGuofang → tiebanFrameworkLocal 多两行。
    负向对照：旧 tools/tiebanFramework.js 不传 twinFen / guofang → 两行都不出。"""
    js = HorosaJsEngineClient(_settings(tmp_path))
    base = {"fourPillars": {"year": "庚午", "month": "辛巳", "day": "丙寅", "hour": "壬辰"}, "birthYear": 1990, "gender": "1"}
    plain = js.run("tieban_framework", base)["text"]
    marked = js.run("tieban_framework", {**base, "tiebanTwinFen": "zhong", "tiebanGuofang": 1})["text"]
    assert "双胞胎" not in plain and "过房" not in plain
    assert "双胞胎:中分(条文按这一分查)" in marked and "过房 / 养子:是(六亲条文按过房对条)" in marked
