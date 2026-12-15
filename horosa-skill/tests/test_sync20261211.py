"""上游星阙公开主线 359773e4（v3.16.1 之后、尚未打新版本号）同步：技法更正与新选项的值级守卫。

范围（用户定「范围同前几次」= 只跟技法更正与新技法选项，典籍 / 验证页 / UI 不跟）：
八字 交节比较 / 禄刃定格 / 卦释配卦 / 命宫星命式 / 节气按纬度调整；太乙 年月计交界 / 日计积日；奇门 满盘旋转飞·戊宫起甲；
紫微 三盘命主；金口诀 贵人歌一档；印占 右栏取盘；黄历择日 三档吉凶；择日扫描与展示盘同口径。
每条都写了负向对照：旧代码怎么红。
"""

from __future__ import annotations

import json
import re
import shutil
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from node_esm import run_node_esm
from test_sync311_chinese import _bazi_local_text, _bazi_payload, _section
from test_sync311_divination import RecordingClient, _capture_base_calls, _zeri
from test_sync311_divination import _service as _scan_service
from test_sync311_mingli import _ZW, _service, _ZiweiJava
from test_sync314_zeri_derived import _offline_service
from test_sync3161 import _RecordingFakeClient, _RecordingJs, _settings, _svc

from horosa_skill.engine.js_client import HorosaJsEngineClient
from horosa_skill.errors import ToolValidationError
from horosa_skill.india_vocab import PANEL_BASIS
from horosa_skill.schemas.tools.astro import IndiaChartInput
from horosa_skill.service import options_cn as O
from horosa_skill.service.runners import sanshi as S
from horosa_skill.service.text.chart_family import _india_chart_remote_payload
from horosa_skill.testing_payloads import build_sample_payloads

CORE_JS = Path(__file__).resolve().parents[1] / "horosa-core-js" / "src"
VENDOR = CORE_JS / "vendor"
requires_node = pytest.mark.skipif(shutil.which("node") is None, reason="[host] node not on PATH")


def _exports(module: Path, *names: str) -> dict[str, Any]:
    """vendored 模块的导出值（真 node 加载，不读源码文本）。"""
    script = ("import(process.argv[1]).then((m) => { const out = {}; process.argv.slice(2).forEach((n) => { out[n] = m[n]; });"
              " process.stdout.write(JSON.stringify(out)); });")
    return json.loads(run_node_esm(script, module, *names))


def _lines(tmp_path: Path, **over: Any) -> list[str]:
    return _bazi_local_text(tmp_path, _bazi_payload(**over)).split("\n")


# ── 词表：skill 的入参词表 = vendored 上游表 ────────────────────────────────────────────────────────


@requires_node
def test_vocabularies_equal_the_vendored_tables() -> None:
    """负向对照：任一处少一个新值（如 _JINKOU_SCHOOL_VOCAB 去掉 gejue、_TAIYI_ACCUM_VOCAB 去掉 literal）→ 该行红（实跑过）。"""
    core = _exports(VENDOR / "taiyi" / "core" / "TaiYiCore.js", "TAIYI_YEAR_BOUND_OPTIONS", "TAIYI_DAY_CONST_OPTIONS")
    for key, name in (("yearBound", "TAIYI_YEAR_BOUND_OPTIONS"), ("dayConst", "TAIYI_DAY_CONST_OPTIONS")):
        assert S._TAIYI_ACCUM_VOCAB[key] == {o["value"]: o["label"] for o in core[name]}
    angan = _exports(VENDOR / "dunjia" / "calc" / "options.js", "ANGAN_MODE_OPTIONS")["ANGAN_MODE_OPTIONS"]
    assert tuple(o["value"] for o in angan) == O._QIMEN_ANGAN_MODES and "manpan_fei_wu" in O._QIMEN_ANGAN_MODES
    panel = _exports(VENDOR / "india" / "astroConst" / "indiaOptions.js", "INDIA_PANEL_BASIS_OPTIONS", "INDIA_PANEL_BASIS_DEFAULT")
    assert [o["value"] for o in PANEL_BASIS.accepted] == [o["value"] for o in panel["INDIA_PANEL_BASIS_OPTIONS"]]
    assert panel["INDIA_PANEL_BASIS_DEFAULT"] == "display"
    assert set(O._JINKOU_SCHOOL_VOCAB["schoolGuiTable"]) == {"shiwu", "liuren", "gejue"}


# ── 八字 ──────────────────────────────────────────────────────────────────────────────────────────


@requires_node
def test_bazi_jieqi_frame_decides_the_pillars_near_a_solar_term(tmp_path) -> None:
    """值：2024 立春 = 北京时 02-04 16:27。上海 16:30 出生，真太阳时约 16:02——
    缺省（按真太阳时）还在立春前 → 癸卯年乙丑月、生肖兔；按绝对时刻（钟表 16:30）已过立春 → 甲辰年、生肖龙。
    上游 359773e4 把缺省改回「按真太阳时」，v3.16.0–v3.16.1 固定按绝对时刻。
    负向对照：_bazi_params 不带 jieqiFrame → absolute 那一半红（实跑过）。"""
    moment = {"date": "2024-02-04", "time": "16:30:00", "timeAlg": 0}
    apparent = "\n".join(_lines(tmp_path, **moment))
    absolute = "\n".join(_lines(tmp_path, **moment, jieqiFrame="absolute"))
    assert "| 年柱 | 癸卯 |" in apparent and "| 月柱 | 乙丑 |" in apparent and "生肖：兔" in apparent
    assert "| 年柱 | 甲辰 |" in absolute and "| 月柱 | 丙寅 |" in absolute and "生肖：龙" in absolute
    assert "交节比较：按真太阳时" in apparent and "交节比较：按绝对时刻" in absolute
    # 中文叫法与规范值同一盘
    assert "\n".join(_lines(tmp_path, **moment, jieqiFrame="按绝对时刻")) == absolute


@requires_node
def test_bazi_lu_ren_gua_scheme_and_fengyou_change_the_text(tmp_path) -> None:
    """值：2024-02-10 甲辰年丙寅月甲辰日，月令寅 = 甲禄。按禄刃位写「月令禄位」，按本气写「月令本气比肩」（同为建禄格，依据不同）。
    卦释：甲 纳甲配乾（天）、按方位配震（雷）→ 甲辰年柱 天风姤 ↔ 雷风恒。命宫星命式（逢酉安身）把身宫移到卯。
    负向对照：_bazi_params 漏送三键任一 → 对应断言红（实跑过）。"""
    day = {"date": "2024-02-10", "time": "12:00:00"}
    base = "\n".join(_lines(tmp_path, **day))
    assert "建禄格（月令比·月令禄位）" in base and "年柱 甲辰:本卦 天风姤" in base
    assert "建禄格（月令比·月令本气比肩）" in "\n".join(_lines(tmp_path, **day, luRenGe="benqi"))
    assert "年柱 甲辰:本卦 雷风恒" in "\n".join(_lines(tmp_path, **day, guaScheme="fangwei"))
    fengyou = "\n".join(_lines(tmp_path, date="2024-02-20", time="12:00:00", minggongMethod="fengyou"))
    assert "起法：星命式（逢酉安身）" in fengyou and "身宫：丁卯" in fengyou


def test_bazi_java_fallback_keeps_fengyou_and_the_frame(tmp_path) -> None:
    """Java 自己认得「星命式（逢酉安身）」（上游 javaBaziBody：shufa / fengyou 原样送，其余改 xingming）。
    负向对照：旧代码只放行 shufa → fengyou 被改成 xingming → 红（实跑过）。"""
    client = _RecordingFakeClient()
    svc = _svc(tmp_path, client, _RecordingJs())
    for method, sent in (("fengyou", "fengyou"), ("shufa", "shufa"), ("tongxing", "xingming")):
        client.calls.clear()
        env = svc.run_tool("bazi_direct", {**build_sample_payloads()["bazi_direct"], "byLon": True, "minggongMethod": method,
                                           "jieqiFrame": "absolute", "adjustJieqi": True}, save_result=False)
        assert env.ok, env.error
        [body] = [p for ep, p in client.calls if ep == "/bazi/direct"]
        assert (body["minggongMethod"], body["jieqiFrame"], body["adjustJieqi"]) == (sent, "absolute", 1)


@pytest.mark.parametrize(("key", "bad"), [("jieqiFrame", "x"), ("luRenGe", "禄"), ("guaScheme", "先天"), ("minggongMethod", "逢卯")])
def test_bazi_unknown_option_values_are_refused(tmp_path, key: str, bad: str) -> None:
    with pytest.raises(ToolValidationError) as exc:
        _svc(tmp_path, _RecordingFakeClient(), _RecordingJs())._bazi_params({"date": "2024-02-10", "time": "12:00:00", key: bad})
    assert exc.value.details["field"] == key


# ── 太乙 ──────────────────────────────────────────────────────────────────────────────────────────


def _taiyi_request(tmp_path: Path, tool: str = "taiyi", **extra: Any) -> dict[str, Any]:
    client = _RecordingFakeClient()
    env = _svc(tmp_path, client, _RecordingJs()).run_tool(tool, {**build_sample_payloads()[tool], **extra}, save_result=False)
    assert env.ok, env.error
    return [p for ep, p in client.calls if ep == "/taiyi/pan"][-1]


def test_taiyi_accum_options_are_sent_only_where_they_apply(tmp_path) -> None:
    """上游 fetchTaiyiPan：缺省不发；yearBound 除命法盘（5）外都发；dayConst 只在日计盘（2）发。
    负向对照：_run_taiyi_tool 不并 _taiyi_accum_request → 第二、三行红（实跑过）。"""
    def keys(**options: Any) -> dict[str, Any]:
        body = _taiyi_request(tmp_path, options=options)
        return {k: body[k] for k in ("yearBound", "dayConst") if k in body}

    assert keys() == {} == keys(yearBound="pillar", dayConst="sync")
    assert keys(yearBound="按农历") == {"yearBound": "lunar"}
    assert keys(yearBound="lunar", dayConst="literal", style=2) == {"yearBound": "lunar", "dayConst": "literal"}
    assert keys(yearBound="lunar", dayConst="literal", style=3) == {"yearBound": "lunar"}
    assert keys(yearBound="lunar", dayConst="literal", style=5) == {}


def test_taiyi_accum_options_refuse_unknown_values(tmp_path) -> None:
    env = _svc(tmp_path, _RecordingFakeClient(), _RecordingJs()).run_tool(
        "taiyi", {**build_sample_payloads()["taiyi"], "options": {"yearBound": "冬至"}}, save_result=False)
    assert not env.ok and env.error.code == "tool.taiyi_invalid_option" and env.error.details["field"] == "yearBound"


def test_sanshi_page_names_reach_the_taiyi_request(tmp_path) -> None:
    """三式合一页的键名 taiyiYearBound / taiyiDayConst（上游 SANSHI_TAIYI_RENAME）与 taiyi_options 同义，后者优先。
    负向对照：去掉 _run_sanshiunited 的改名循环 → 红（实跑过）。"""
    assert _taiyi_request(tmp_path, "sanshiunited", taiyiYearBound="lunar")["yearBound"] == "lunar"
    both = _taiyi_request(tmp_path, "sanshiunited", taiyiYearBound="lunar", taiyi_options={"yearBound": "pillar"})
    assert "yearBound" not in both


# ── 奇门 / 金口诀 / 紫微 ─────────────────────────────────────────────────────────────────────────────


@requires_node
def test_qimen_day_boundary_lunar_carries_the_year(tmp_path) -> None:
    """阴盘·时间起局取「农历年支 + 月 + 日 + 时」；23 点算第二天时除夕夜 23 点后已是次年正月初一，年支要随之进位。
    值：2024-02-09 = 癸卯年除夕，23:30（钟表时、23 点换日）→ 甲辰年正月初一。后端农历没有 ziwei* 键，年支只能由补键带进去。
    负向对照：completeNongliLocalFields 的 dayBoundaryLunar 不带 yearGZ → 仍按癸卯起数，两盘局数相同 → 红（实跑过）。"""
    payload = json.loads((Path(__file__).resolve().parent / "fixtures" / "sync316_qimen_yinpan_2330.json").read_text(encoding="utf-8"))
    stamp = "2024-02-09 23:30:00"
    payload.update({"date": "2024-02-09", "time": "23:30:00", "timeAlg": 1})
    payload["options"]["timeAlg"] = 1
    payload["nongli"].update({
        "date": "2024-02-09", "birth": stamp, "solarTime": stamp, "clockTime": stamp, "year": "癸卯", "yearJieqi": "甲辰", "monthGanZi": "丙寅",
        "dayGanZi": "甲辰", "time": "甲子", "month": "十二月", "monthInt": 12, "day": "三十", "dayInt": 30, "jieord": 0, "jiedelta": "立春后第5天"})
    assert "ziweiDayNum" not in payload["nongli"]
    text = HorosaJsEngineClient(_settings(tmp_path)).run("qimen", payload).get("snapshot_text") or ""
    line = next(ln for ln in text.split("\n") if ln.startswith("定局法："))
    assert "年支 5 + 农历月 1 + 农历日 1" in line, line


@requires_node
def test_ziwei_sanpan_life_master_follows_the_observed_chart(tmp_path) -> None:
    """三盘命主：地盘 / 人盘时 follow 按新命宫支重取，缺省保留天盘命主；命主取法是生年支时两档相同。
    负向对照：_ZIWEI_OPTION_KEYS / ZW_ENGINE_SWITCH_KEYS 任一少了 sanPanLifeMaster，或 deriveSanPan 不接第三参 → follow 与缺省同值 → 红（实跑过）。"""
    def master(**opts: Any) -> str:
        service = _service(tmp_path, client=_ZiweiJava(), real={"ziwei_birth"})
        env = service.run_tool("ziwei_birth", {**_ZW, **opts}, save_result=False)
        assert env.ok, env.error
        [hit] = set(re.findall(r"命主[：:]\s*([贪巨禄文廉武破][^\s，；、|]*)", env.data["export_snapshot"]["export_text"]))
        return hit

    for observed in ("di", "ren"):
        kept = master(sanPan=observed)
        assert kept == master(daxianSpan="ju"), "缺省保留天盘命主"
        assert master(sanPan=observed, sanPanLifeMaster="follow", lifeMasterBy="year_branch") == master(sanPan=observed, lifeMasterBy="year_branch")
    assert any(master(sanPan=o, sanPanLifeMaster="follow") != master(sanPan=o) for o in ("di", "ren"))


# ── 印占 ──────────────────────────────────────────────────────────────────────────────────────────


def test_india_panel_basis_is_validated_and_sent_only_when_not_default() -> None:
    """上游 request.js fieldsToParams：只在 time_d1 / d1 才下发。后端对认不出的值静默归 display → 在入口拦。
    负向对照：去掉 _india_chart_remote_payload 里的 pop → display 也下发 → 红（实跑过）。"""
    base = {"date": "1990-05-15", "time": "10:30:00", "zone": "+08:00", "lat": "31n13", "lon": "121e28"}
    assert "panelBasis" not in _india_chart_remote_payload({**base, "panelBasis": "display"})
    assert _india_chart_remote_payload({**base, "chartnum": 9, "panelBasis": "d1"})["panelBasis"] == "d1"
    assert IndiaChartInput(**base, panelBasis="全取本命 D1").panelBasis == "d1"
    with pytest.raises(Exception, match="panelBasis"):
        IndiaChartInput(**base, panelBasis="d9")


# ── 择日：扫描口径 = 展示盘口径 ──────────────────────────────────────────────────────────────────────


@requires_node
@pytest.mark.parametrize(
    ("tool", "base_tool", "options", "expected"),
    [
        ("bazizeri", "bazi_birth", {"jieqiFrame": "absolute"}, {"jieqiFrame": "absolute"}),
        ("ziweizeri", "ziwei_birth", {"lateZi": "dual", "yearBoundary": "lichun"}, {"lateZi": "global", "yearBoundary": "lichun"}),
        ("taiyizeri", "taiyi", {"yearBound": "lunar"}, {"options.yearBound": "lunar"}),
        ("liurengzeri", "liureng_gods", {"seHaiMethod": "mengzhong"}, {"options.seHaiMethod": "mengzhong"}),
        ("sanshizeri", "sanshiunited", {"taiyiYearBound": "lunar", "seHaiMethod": "mengzhong"},
         {"taiyi_options.yearBound": "lunar", "liureng_options.seHaiMethod": "mengzhong"}),
    ],
)
def test_page_calibre_options_reach_the_display_chart(
    tmp_path: Path, tool: str, base_tool: str, options: dict[str, Any], expected: dict[str, Any],
) -> None:
    """扫描按 options 里的页面口径起盘，选中时刻那一盘也要同一口径——否则「扫的」与「看到的」不是一张盘。
    负向对照：JS 不回传 page_options → 八字 / 紫微 / 太乙 / 六壬四行红（实跑过；三式走 option_split，不受影响）。"""
    service = _scan_service(tmp_path, RecordingClient())
    seen = _capture_base_calls(service)
    env = service.run_tool(tool, {**_zeri(tool, startDate="2028-04-01", endDate="2028-04-01", options=options),
                                  "agent_confirmed_settings": True}, save_result=False)
    assert env.ok, env.error
    display = [payload for name, payload in seen if name == base_tool][-1]
    for path, value in expected.items():
        node: Any = display
        for part in path.split("."):
            node = (node or {}).get(part)
        assert node == value, (path, display)


# ── 黄历择日：吉凶三档 ────────────────────────────────────────────────────────────────────────────────


@requires_node
def test_huangli_zhixiu_luck_has_three_grades(tmp_path) -> None:
    """值宿条件的吉凶多出三档（老黄历卡片着色用的古法表）。28 天一轮，28 宿各值一天：三档加起来正好 28 天、互不重叠，
    老两档（吉 / 凶）也各自照旧、加起来 28 天。负向对照：vendored 条件表退回旧版 → 「三档平」是表外值、报错 → 红。"""
    def days(luck: str) -> int:
        env = _offline_service(tmp_path).run_tool("huanglizeri", {
            **_zeri("huanglizeri", startDate="2028-04-01", endDate="2028-04-28"), "agent_confirmed_settings": True,
            "conditions": {"kind": "group", "joiner": "all", "children": [{"kind": "leaf", "type": "zhixiu", "params": {"values": [], "luck": luck}}]}},
            save_result=False)
        assert env.ok, env.error
        stats = env.data["intervals"]
        return sum((date.fromisoformat(i["end"][:10]) - date.fromisoformat(i["start"][:10])).days + 1 for i in stats)

    three = {k: days(k) for k in ("三档吉", "三档平", "三档凶")}
    assert all(three.values()) and sum(three.values()) == 28, three
    assert days("吉") + days("凶") == 28


def test_info_section_names_the_frame(tmp_path) -> None:
    if shutil.which("node") is None:
        pytest.skip("[host] node not on PATH")
    info = _section(_bazi_local_text(tmp_path, _bazi_payload(timeAlg=1)), "起盘信息")
    assert "交节比较" not in info, "钟表时档没有两种比法，不写这一行"
