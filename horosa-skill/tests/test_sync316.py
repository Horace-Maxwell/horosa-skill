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


# ── 七政 [天星择日双轮]（用户 2026-12-03 定：这次就做）────────────────────────────────────────────────────


@requires_node
def test_guolao_election_wheel_section_follows_the_gear(tmp_path) -> None:
    """上游 v3.16.0 guolao/main/snapshot.js buildGuolaoElectionSectionHeadless：择时时刻 = 流年时刻，借 /qizhengelection/pan +
    流年盘 + Moira 规则，vendored electionRows 出 [天星择日双轮]，缀在七政正文最后。headless 缺省不出（无「页面停在双轮盘式」）。
    负向对照：未接时 guolaoElectionWheel=1 也没有这一段；坏值不报错。"""
    svc = HorosaSkillService(_settings(tmp_path), client=FakeClient(), store=MemoryStore(_settings(tmp_path)))
    base = {**build_sample_payloads()["guolao_chart"], "moiraTransitDate": "2028-04-06", "moiraTransitTime": "10:00:00"}
    plain = svc.run_tool("guolao_chart", base, save_result=False)
    assert plain.ok and "[天星择日双轮]" not in plain.data["snapshot_text"]
    on = svc.run_tool("guolao_chart", {**base, "guolaoElectionWheel": 1}, save_result=False)
    assert on.ok, on.error
    text = on.data["snapshot_text"]
    section = text[text.index("[天星择日双轮]"):]
    assert text.rstrip().endswith(section.rstrip()), "双轮段缀在七政正文最后"
    lines = section.split("\n")
    assert lines[1] == "择时时刻:2028-04-06 10:00:00"
    assert lines[2] == "动盘:地平动盘 · 子正:正北 · 二十四山:地盘 · 日出立命" and lines[3] == "座山:0.0° 子山"
    assert lines[4] == "| 星 | 黄道静盘 | 动盘 | 态 |" and any(ln.startswith("| 日 | ") and "山" in ln for ln in lines[6:])
    tuned = svc.run_tool("guolao_chart", {**base, "guolaoElectionWheel": "1", "guolaoEleZiZheng": "magnetic", "guolaoElePlate": "tian",
                                          "guolaoEleZuoShan": 135, "guolaoEleLifeMode": "noon"}, save_result=False)
    head = tuned.data["snapshot_text"].split("[天星择日双轮]", 1)[1].split("\n")
    assert head[2].startswith("动盘:地平动盘 · 子正:磁北(磁偏 ") and "二十四山:天盘 · 正午立命" in head[2]
    assert head[3] == "座山:135.0° 巽山"
    for key, bad in (("guolaoElePlate", "x"), ("guolaoEleZuoShan", 400), ("guolaoElectionWheel", "maybe"), ("guolaoEleLifeMode", "custom")):
        env = svc.run_tool("guolao_chart", {**base, "guolaoElectionWheel": 1, key: bad}, save_result=False)
        assert not env.ok and env.error.code == "tool.guolao_invalid_setting", (key, env.error)


# ── 外部接口扩展（用户 2026-12-03 定：这次就做）：sky_at center / find / stars、玄史多值筛选、日子馆无当事人榜 ──────────


class _SkyPlusClient(FakeClient):
    """/chart3d/state、/qizhengelection/azimuthsearch|eclipses、/planetarium/state 回真实形状的小桩，并记请求。"""

    def __init__(self) -> None:
        super().__init__()
        self.requests: list[tuple[str, dict]] = []

    def call(self, endpoint: str, payload: dict) -> dict:
        self.requests.append((endpoint, dict(payload)))
        if endpoint == "/chart3d/state":
            return {"bodies": [{"id": "Earth", "lon": 71.37, "lat": 0.0, "dist": 0.9858, "speed": 1.0143},
                               {"id": "Mars", "lon": 200.5, "lat": 1.2, "dist": 1.52, "speed": 0.52}],
                    "aspects": [{"a": "Earth", "b": "Mars", "aspect": 120}]}
        if endpoint == "/qizhengelection/eclipses":
            return {"ResultCode": 0, "Result": [{"date": "2027-02-06", "time": "23:59:39", "kindFlag": 33}]}
        if endpoint == "/qizhengelection/azimuthsearch":
            return {"ResultCode": 0, "Result": [{"date": "2026-12-04", "time": "07:51:35", "azimuth": 180.0}]}
        if endpoint == "/planetarium/state":
            from test_sync315_sky_at import STATE
            return json.loads(json.dumps(STATE))
        return super().call(endpoint, payload)


_SKY_BASE = {"date": "2026-12-03", "time": "21:00", "zone": "+08:00", "lat": "31n13", "lon": "121e28"}


@requires_node
def test_sky_at_center_mode_reads_chart3d_and_the_upstream_text(tmp_path) -> None:
    """上游 v3.16.0 sky_at center：≠geo 走 /chart3d/state {date, time, zone, lat, lon, center, orbitSamples: 8} → centerStateText。
    负向对照：旧 sky.py 不认 center → 照走天文馆（请求里没有 /chart3d/state）。"""
    client = _SkyPlusClient()
    svc = HorosaSkillService(_settings(tmp_path), client=client, store=MemoryStore(_settings(tmp_path)))
    out = svc.sky_at({**_SKY_BASE, "center": "helio"})
    [(ep, body)] = [r for r in client.requests if r[0] == "/chart3d/state"]
    assert (body["center"], body["orbitSamples"], body["time"]) == ("helio", 8, "21:00:00")
    assert out["center"] == "helio" and out["content"].startswith("■ 日心视角 · 2026-12-03 21:00:00")
    assert "| 地球 | 双子 11°22′(71.37°) |" in out["content"] and "■ 相位(1 组)" in out["content"]
    with pytest.raises(Exception) as bad:
        svc.sky_at({**_SKY_BASE, "center": "sirius"})
    assert getattr(bad.value, "code", "") == "sky.invalid_payload"


@requires_node
def test_sky_at_find_mode_searches_and_formats_like_upstream(tmp_path) -> None:
    """上游 sky_at find：azimuth → /qizhengelection/azimuthsearch（body 发单字），日食 / 月食 → /qizhengelection/eclipses；只回搜索结果。"""
    client = _SkyPlusClient()
    svc = HorosaSkillService(_settings(tmp_path), client=client, store=MemoryStore(_settings(tmp_path)))
    az = svc.sky_at({**_SKY_BASE, "find": {"kind": "azimuth", "body": "Moon", "targetAz": 180, "days": 2}})
    req = [b for e, b in client.requests if e == "/qizhengelection/azimuthsearch"][-1]
    assert (req["body"], req["targetAz"], req["days"]) == ("月", 180.0, 2)
    assert az["content"].split("\n")[0] == "■ 月亮到达方位 180.0°(或其对面 0.0°)· 自 2026-12-03 21:00:00 起 2 天 · +08:00"
    ecl = svc.sky_at({**_SKY_BASE, "find": {"kind": "solarEclipse", "count": 1}})
    assert [b for e, b in client.requests if e == "/qizhengelection/eclipses"][-1] == {"date": "2026-12-03", "zone": "+08:00", "kind": "solar", "count": 1}
    assert "- 2027-02-06 23:59:39 · 日全环食(中心食)" in ecl["content"]
    assert not any(e == "/planetarium/state" for e, _ in client.requests), "给了 find 只回搜索结果"
    for bad in ({"kind": "comet"}, {"kind": "azimuth", "body": "Pluto"}, {"kind": "azimuth", "days": 31}, {"kind": "lunarEclipse", "count": 0}):
        with pytest.raises(Exception) as err:
            svc.sky_at({**_SKY_BASE, "find": bad})
        assert getattr(err.value, "code", "") == "sky.invalid_payload", bad


@requires_node
def test_sky_at_named_stars_and_the_upstream_tables(tmp_path) -> None:
    """stars 指名查星（星表原文写法）；sky_meta 与 Python 的中心 / 搜索档逐项同上游 SKY_CENTERS / SKY_FIND_KINDS。"""
    from horosa_skill.service.api.sky import SKY_CENTERS, SKY_FIND_KINDS

    client = _SkyPlusClient()
    svc = HorosaSkillService(_settings(tmp_path), client=client, store=MemoryStore(_settings(tmp_path)))
    out = svc.sky_at({**_SKY_BASE, "stars": ["Vega", "不存在星"], "bodies": ["Sun"]})
    assert [b for e, b in client.requests if e == "/planetarium/state"][-1]["starLimit"] == 9000
    assert "■ 指名恒星" in out["content"] and "Vega" in out["content"] and "星表里没找到:不存在星" in out["content"]
    [meta] = svc.js_client.run_app_texts([{"name": "sky_meta"}])
    assert meta["ok"] and tuple(meta["value"]["centers"]) == SKY_CENTERS and tuple(meta["value"]["findKinds"]) == SKY_FIND_KINDS


def test_sky_find_bodies_equal_the_upstream_private_tables() -> None:
    """FIND_BODY / BODY_CN 上游没导出，Python 照抄七颗；对上游源逐项核（没有上游检出时跳过）。"""
    from skips import upstream_path

    from horosa_skill.service.api.sky import SKY_FIND_BODIES

    try:
        src = upstream_path("Horosa-Web/astrostudyui/src/utils/aiTools/tools/skyAt.js").read_text(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pytest.skip("[upstream-checkout] 需要上游 skyAt.js")
    import re
    find_body = dict(re.findall(r"(\w+): '(.)'", re.search(r"const FIND_BODY = \{([^}]*)\}", src).group(1)))
    body_cn = dict(re.findall(r"(\w+): '([^']+)'", re.search(r"const BODY_CN = \{([^}]*)\}", src).group(1)))
    assert {k: v[0] for k, v in SKY_FIND_BODIES.items()} == find_body
    assert all(body_cn[k] == v[1] for k, v in SKY_FIND_BODIES.items())


def test_xuanshi_events_forward_the_multi_value_filters(tmp_path) -> None:
    """上游 v3.16.0 search_xuanshi dynasties / techniques / histories → /xuanshi/events（后端 _list 早已收）。负向对照：旧白名单不发。"""
    client = _RecordingFakeClient()
    svc = HorosaSkillService(_settings(tmp_path), client=client, store=MemoryStore(_settings(tmp_path)), js_client=FakeJsClient())
    svc.run_tool("xuanshi", {"action": "events", "dynasties": ["唐", "宋"], "techniques": ["占星"], "histories": ["新唐书"],
                             "agent_confirmed_settings": True}, save_result=False)
    body = [p for e, p in client.calls if e == "/xuanshi/events"][-1]
    assert (body["dynasties"], body["techniques"], body["histories"]) == (["唐", "宋"], ["占星"], ["新唐書"])   # 史书名库里存繁体


@requires_node
def test_rizi_without_persons_gives_the_year_auspicious_table(tmp_path) -> None:
    """上游 v3.16.0 search_rizi：不给当事人 = 年度黄道吉日榜（buildYearAuspicious，黄历页同一函数）；表头 / 依据串同上游。
    负向对照：旧 calendarExtras 只在有 persons 时出日子馆段 → 没有这一段。"""
    out = HorosaJsEngineClient(_settings(tmp_path)).run("calendar_extras", {"year": 2027, "month": 3, "day": 1, "rizi": {"event": "marriage", "year": 2027, "topN": 3}})
    text = out["text"]
    block = text[text.index("[年度黄道吉日榜]"):].split("\n\n")[0].split("\n")
    assert block[1] == "2027 年 · 婚嫁(不结合个人八字)"
    assert block[2] == "| 公历 | 星期 | 农历 | 日干支 | 建除 | 值宿 | 黄黑道 | 评分 | 依据 |" and len(block) == 4 + 3
    assert all(row.count(" | ") == 8 for row in block[4:])
