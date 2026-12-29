"""逐段对照（续）：不走「AI 挂载」的几门——世俗盘十个盘种、合盘五个子盘、骰子、占星地图、印度校时。

做法同 `test_upstream_mount_parity.py`，只是星阙那边跑的是页面自己的出稿函数 / 它的 AI 助手取数工具
（tests/upstream_entries/pages.js）。容许的差别逐条写在本文件里，每条带理由；没写的一律算漂移。
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from app_mount import SAMPLES, _record, _same, _sections, comparable, page_texts
from node_esm import run_node_esm
from skips import needs_upstream_run
from test_local_js_tools import make_service, requires_runtime

pytestmark = [requires_runtime, needs_upstream_run]
CORE_JS = Path(__file__).resolve().parents[1] / "horosa-core-js"
A, B = SAMPLES["day-male"], SAMPLES["night-female"]


def _run(home: Path, tool: str, payload: dict[str, Any]) -> str:
    env = make_service(home).run_tool(tool, {**payload, "agent_confirmed_settings": True}, save_result=False)
    assert env.ok, env.error
    return f"{env.data['export_snapshot']['export_text']}"


def _drift(ours: dict[str, list[str]], theirs: dict[str, list[str]], *, extra: set[str] = frozenset(), skip: re.Pattern[str] | None = None) -> list[str]:
    """两边段名、段内各行都要相同；extra = skill 有意多给的段，skip = 两边都不比的行。"""
    def keep(rows: list[str]) -> list[str]:
        return [row for row in rows if not (skip and skip.search(row))]

    found = [f"缺段 [{name}]" for name in theirs if name and name not in ours and name != "可能性"]   # [可能性] 只有 Java 聚合才给
    found += [f"多段 [{name}]" for name in ours if name and name not in theirs and name not in extra]
    for name in theirs:
        a = keep(ours.get(name, []))
        b = comparable(a, keep(theirs[name]))
        if name in ours and (len(a) != len(b) or not all(map(_same, a, b))):
            found.append(f"[{name}] 缺 {[x for x in b if x not in a][:3]}；多 {[x for x in a if x not in b][:3]}")
    return found


# ───────────────────────────── 世俗盘：十个盘种 ─────────────────────────────

_PLACE = {"zone": "+08:00", "lat": "39n54", "lon": "116e23", "gpsLat": 39.9, "gpsLon": 116.3833}
_ASKED = "2026-08-15 10:20:30"
MUNDANE: dict[str, dict[str, Any]] = {
    **{kind: {"mundaneType": kind} for kind in (
        "ingress", "newmoon", "fullmoon", "solecl", "lunecl", "cycles", "solunar", "vedicmundane", "mundanehorary", "region")},
    "autumn": {"mundaneType": "ingress", "ingressTerm": "秋分"}, "ptolemaic": {"mundaneType": "ingress", "mundaneRuleset": "ptolemaic"},
    "medieval": {"mundaneType": "region", "regionKey": "philadelphia_1776", "mundaneRuleset": "medieval"},
    "moon ingress": {"mundaneType": "solunar", "solunarType": "arilunar", "solunarWeights": "scheme_b"},
    "winter": {"mundaneType": "vedicmundane", "vedicEvent": "ingress_270"},
    "weather": {"mundaneType": "mundanehorary", "mhKind": "weather"}, "price": {"mundaneType": "mundanehorary", "mhKind": "price"},
}
# skill 有意多给的行：入宫时刻、选了别的季时说明是哪一季；上游要点按钮才算、skill 一并取了的「相位格局」与食时长；没给地区时的地区名。
# 不比的行：时主星（上游 Java 给每个请求都塞了七政的键，西占盘落回旧算法——已报上游）；恒星盘的黄道 / 宫制标注
# （挂载按存档写「回归黄道，整宫制」，盘其实是恒星黄道，skill 照实写）。
_MUNDANE_SKIP = re.compile(r"^(入宫时刻：|入境盘：|相位格局：|- .+：.+[。；].*$|时长：约 |时主星：|回归黄道，|恒星黄道·)")
_MUNDANE_EXTRA = {
    "ingress": {"新月图", "满月图", "日食图", "月食图", "地区盘", "行星周期", "地区盘推运", "四季入境盘"},   # 入宫盘附的子盘与四季时刻
    "cycles": {"Barbault 聚散指数"},   # 页面点「绘制」才有
    "solunar": {"月宿"}, "vedicmundane": {"月宿"},   # 恒星盘另列四轴的宿
}


@pytest.fixture(scope="module")
def mundane_texts() -> dict[str, Any]:
    record = {**_PLACE, "hsys": 0, "birth": _ASKED, "divTime": _ASKED, "sourceModule": "mundane"}   # 宫制写死：页面与挂载缺省不同
    return page_texts({name: {"page": "mundane", "record": record, "payload": {**options, "extra": options, "settings": {"hsys": 0, "zodiacal": 0}}}
                       for name, options in MUNDANE.items()})


@pytest.mark.parametrize("name", list(MUNDANE))
def test_mundane_chart_matches_the_app(tmp_path: Path, mundane_texts: dict[str, Any], name: str) -> None:
    options, theirs = MUNDANE[name], mundane_texts[name]
    assert isinstance(theirs, str) and theirs.strip(), theirs
    date, time = _ASKED.split()
    target = {"regionTargetYear": 2026} if name == "medieval" else {}   # 给了地区键：上游缺省起课那年
    ours = _run(tmp_path, "mundane", {**_PLACE, "date": date, "time": time, "hsys": 0, **options, **target})
    mine, app = _sections(ours), _sections(theirs)
    if options["mundaneType"] == "solunar":   # 挂载以为是整宫制，写成「同上不再列」；盘是 Campanus，skill 照列
        mine.pop("分宫制宫神星表"), app.pop("分宫制宫神星表")
    found = _drift(mine, app, extra=_MUNDANE_EXTRA.get(options["mundaneType"], set()), skip=_MUNDANE_SKIP)
    assert not found, "\n".join(found)


# ───────────────────────────── 合盘：五个子盘 + 关系量化 + 八重合 ─────────────────────────────

RELATIVE: dict[str, dict[str, Any]] = {"default": {}, "whole sign": {"hsys": 0}, "terms": {"termsVariant": 1}, "orb scale": {"orbScale": 2}, "lots": {"lotReversal": 0}}


@pytest.fixture(scope="module")
def relative_texts() -> dict[str, Any]:
    return page_texts({name: {"page": "relative", "a": _record("day-male", options), "b": _record("night-female", options), "extra": {"timeSpace": True, "marks": True}}
                       for name, options in RELATIVE.items()})


@pytest.mark.parametrize("name", list(RELATIVE))
def test_synastry_matches_the_app(tmp_path: Path, relative_texts: dict[str, Any], name: str) -> None:
    """星阙把五个子盘写在一份里，skill 一次一个盘型：每次的段都要在那一份里逐行找得到，五次合起来不缺段。"""
    theirs = relative_texts[name]
    assert isinstance(theirs, str), theirs
    app, seen, found = _sections(theirs), set(), []
    if name != "default":
        assert theirs != relative_texts["default"], "样值没改动星阙正文，这条等于没比"
    for code in range(5):
        mine = _sections(_run(tmp_path, "relative", {"inner": A, "outer": B, "relative": code, **RELATIVE[name]}))
        seen |= set(mine)
        # 头段写各自的盘型；「口径：两盘统一按星盘 A……」一行说的是两份存档口径不同时怎么办，skill 两人共用一组设置，没有这回事。
        found += _drift(mine, {k: v for k, v in app.items() if k in mine and k != "关系起盘信息"}, extra={"关系起盘信息"})
    assert not found and set(app) <= seen, ("\n".join(found), sorted(set(app) - seen))


# ───────────────────────────── 骰子 / 占星地图 / 印度校时 ─────────────────────────────

def test_dice_matches_the_app(tmp_path: Path) -> None:
    cast = {**{k: v for k, v in A.items() if k not in ("gender", "name")}, "planet": "Mars", "sign": "Leo", "house": 4, "hsys": 1}
    question = "第一行\n第二行  问一下"   # 问题并成一行（上游 oneLineText）：另起一行会被当成别的段
    raw = make_service(tmp_path)._call_remote("/predict/dice", {**cast, "zodiacal": 0, "tradition": False})
    theirs = page_texts({"dice": {"page": "dice", "params": {**cast, "tradition": False}, "result": raw, "text": question}})["dice"]
    assert isinstance(theirs, str), theirs
    assert "问题：第一行 第二行  问一下" in theirs
    found = _drift(_sections(_run(tmp_path, "otherbu", {**cast, "question": question})), _sections(theirs))
    assert not found, "\n".join(found)


def _source(sample: str) -> dict[str, Any]:
    birth = SAMPLES[sample]
    return {"kind": "natal", "birth": f"{birth['date']} {birth['time']}", "zone": birth["zone"], "gpsLat": birth["gpsLat"], "gpsLon": birth["gpsLon"],
            "gender": "male" if birth["gender"] else "female"}


_POINT = ({"point": {"lat": 35.68, "lon": 139.77}}, {"clickLat": 35.68, "clickLon": 139.77})
# 名字 → (星阙工具的参数, skill 的参数)
ACG: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {
    "plain": ({}, {}), "point": _POINT,
    "local space": ({"options": {"showLS": True, "lsMode": "rhumb"}}, {"showLS": True, "lsMode": "rhumb"}),
    "geodetic": ({"options": {"showGeodetic": True, "geodetic": "mcrae", "geodeticVar": "ra"}}, {"showGeodetic": True, "geodetic": "mcrae", "geodeticVar": "ra"}),
    "stars": ({"options": {"showStars": True, "showStarParans": True}}, {"stars": True, "showStarParans": True}),
    "zodiac draconic": ({"options": {"mode": "zodiac", "draconic": "true"}}, {"mode": "zodiac", "draconic": "true"}),
    "climes": ({"options": {"climes": "klimata", "climesObliquity": "ptolemy"}}, {"climes": "klimata", "climesObliquity": "ptolemy"}),
    "eclipse": ({"options": {"eclipse": "prenatal"}}, {"eclipse": "prenatal"}),
    "transits": ({"timeMap": {"date": "2026-05-01", "time": "08:00", "mode": "transit"}}, {"ccgDate": "2026-05-01", "ccgTime": "08:00", "ccgMix": "transit"}),
    "partner": ({"partner": {"source": _source("night-female"), "mode": "davison"}},
                {"relMode": "davison", "relDate": B["date"], "relTime": B["time"], "relZone": B["zone"], "relLat": B["lat"], "relLon": B["lon"]}),
}


@pytest.fixture(scope="module")
def acg_texts() -> dict[str, Any]:
    return page_texts({name: {"page": "tool", "tool": "cast_acg", "args": {"source": _source("day-male"), "maxChars": 60000, **asked}}
                       for name, (asked, _) in ACG.items()})


@pytest.mark.parametrize("name", list(ACG))
def test_astrocartography_matches_the_app(tmp_path: Path, acg_texts: dict[str, Any], name: str) -> None:
    got = acg_texts[name]
    assert "content" in got, got
    app = {"占星地图": _sections(got["content"])["占星地图"]}
    if name != "plain":
        assert got["content"] != acg_texts["plain"]["content"], "样值没改动星阙正文，这条等于没比"
    mine = {"占星地图": _sections(_run(tmp_path, "acg", {**A, **ACG[name][1]}))["占星地图"]}
    found = _drift(mine, app)
    assert not found, "\n".join(found)


@pytest.mark.parametrize("sample", list(SAMPLES))
def test_india_rectification_finds_the_same_moments(tmp_path: Path, sample: str) -> None:
    got = page_texts({"x": {"page": "tool", "tool": "rectify_india", "args": {"source": _source(sample), "windowMinutes": 30, "stepSeconds": 60, "rpSource": "anchor"}}})["x"]
    assert got.get("candidates"), got
    text = _run(tmp_path, "india_rectify", {**SAMPLES[sample], "rectifyWindowMinutes": 30, "rectifyStepSeconds": 60, "rectifyRpSource": "anchor"})
    missing = [row["time"] for row in got["candidates"] if f"{row['time']}" not in text]
    assert not missing, (missing, text[:800])


# ───────────────────────────── 择日九家：同一棵条件树、同一段日子 ─────────────────────────────

_SPOT = {"gpsLat": 31.2167, "gpsLon": 121.4667, "zone": "+08:00"}
_BORN = {"date": "1990-05-04", "time": "12:30:00", "zone": "+08:00"}
_SCHOOL = {"bazizeri": "bazi", "ziweizeri": "ziwei", "liurengzeri": "liureng", "taiyizeri": "taiyi", "qimenzeri": "qimen", "sanshizeri": "sanshi",
           "huanglizeri": "huangli", "qizhengzeri": "qizheng", "indiazeri": "india"}


def _any(*rows: Any) -> dict[str, Any]:
    return {"op": "any", "conditions": [{"type": row} if isinstance(row, str) else row for row in rows]}


# 名字 → (技法, 条件树, options, 用事人性别 | None)
ZERI: dict[str, tuple[str, dict[str, Any], dict[str, Any], int | None]] = {
    "bazi natal": ("bazizeri", {"type": "bm_bu_chong"}, {}, 1),
    "bazi any": ("bazizeri", _any("bm_he", {"type": "day_ganzhi", "params": {"values": ["甲子", "乙丑"]}}), {"timeAlg": 1}, 0),
    "ziwei natal": ("ziweizeri", _any("bm_ming_he", {"type": "wuxing_ju", "params": {"values": ["3"]}, "negate": True}), {"yearBoundary": "lichun"}, 1),
    "liureng year": ("liurengzeri", {"type": "bm_in_chuan"}, {}, 1), "liureng year female": ("liurengzeri", {"type": "bm_shang_jiang"}, {}, 0),
    "liureng xor": ("liurengzeri", {"op": "xor", "conditions": [{"type": "ke_name", "params": {"values": ["元首课"]}}, {"type": "bm_in_chuan", "negate": True}]}, {"guirengType": 0, "yinyangSystem": "yinyang"}, 1),
    "taiyi": ("taiyizeri", {"op": "xor", "conditions": [{"type": "yinyang_ju", "params": {"value": "阳"}}, {"type": "geju_kind"}]}, {"tn": 1}, None),
    "qimen": ("qimenzeri", _any({"type": "pattern_ji", "params": {"names": ["青龙回首"]}}, {"type": "pattern_xiong", "params": {"names": ["白虎猖狂"]}}), {}, None),
    "sanshi": ("sanshizeri", _any("lr_bm_in_chuan", {"type": "ty_yinyang_ju", "params": {"value": "阴"}}), {"taiyiAccum": 2}, 0),
    "huangli": ("huanglizeri", _any({"type": "yi_has", "params": {"values": ["嫁娶"]}}, {"type": "yi_has", "params": {"values": ["入宅"]}}), {}, None),
    "qizheng": ("qizhengzeri", {"type": "day_night", "params": {"value": "day"}}, {"nodeType": "true"}, None),
    "india natal": ("indiazeri", {"op": "all", "conditions": [{"type": "tara_bala"}, {"type": "chandra_bala"}]}, {"ayanamsa": "raman"}, 1),
}
_ZERI_ROW = ("start", "end", "pick", "pickEnd", "durationSec", "openStart", "openEnd", "keText", "chuanText", "juText", "taiyiText", "sanshiText", "pillarText", "mingText", "badge")


@pytest.fixture(scope="module")
def zeri_answers() -> dict[str, Any]:
    jobs = {}
    for name, (tool, tree, options, gender) in ZERI.items():
        asked: dict[str, Any] = {**_SPOT, "school": _SCHOOL[tool], "conditions": tree, **({"options": options} if options else {})}
        if gender is not None:   # 印度只要月宿 / 月座：1990-05-04 12:30 月在狮子、张宿（第 11）
            asked |= {"indiaNatal": {"moonNak": 11, "moonSign": 5}} if tool == "indiazeri" else {
                "natalBirth": f"{_BORN['date']} {_BORN['time'][:5]}", "natalGender": "male" if gender else "female"}
        jobs[name] = {"page": "tool", "tool": "search_zeri", "args": {**asked, "start": "2028-04-01", "end": "2028-04-10", "limit": 200}}
        jobs[f"{name}?"] = {"page": "tool", "tool": "explain_zeri", "args": {**asked, "time": "2028-04-03 10:20:30"}}
    return page_texts(jobs)


@pytest.mark.parametrize("name", list(ZERI))
def test_date_selection_finds_the_same_windows(tmp_path: Path, zeri_answers: dict[str, Any], name: str) -> None:
    tool, tree, options, gender = ZERI[name]
    app, judged = zeri_answers[name], zeri_answers[f"{name}?"]
    assert "intervals" in app and not app.get("ignoredOptions"), app
    env = make_service(tmp_path).run_tool(tool, {
        **_SPOT, "lat": "31n13", "lon": "121e28", "startDate": "2028-04-01", "endDate": "2028-04-10", "conditions": tree, "options": options,
        "explainAt": "2028-04-03 10:20:30", "agent_confirmed_settings": True, **({"natal": {**_BORN, "gender": gender}} if gender is not None else {}),
        **({"gender": 1} if tool == "ziweizeri" else {})}, save_result=False)
    assert env.ok, env.error
    assert app["intervals"], "一个都没搜到，这条等于没比"

    def rows(intervals: list[dict[str, Any]]) -> list[tuple[Any, ...]]:
        return [tuple(row.get(key) or None for key in _ZERI_ROW) for row in intervals]

    assert rows(env.data["intervals"]) == rows(app["intervals"])
    assert bool(env.data["explain"]["tree"].get("pass")) is judged["pass"]


# ───────────────────────────── 天象 / 万年历 / 日子馆 / 择优扫描 ─────────────────────────────

_NOW = {"date": "2026-05-01", "time": "21:30:00", "zone": "+08:00", "lat": "31n14", "lon": "121e30", "gpsLat": 31.2333, "gpsLon": 121.5}
SKY: dict[str, dict[str, Any]] = {
    "plain": {}, "helio": {"center": "helio"}, "mars": {"center": "mars"}, "bodies": {"bodies": ["Moon", "North Node"]},
    "stars": {"fixedStars": True, "brightestStars": 5, "visibleOnly": True, "stars": ["织女一", "Vega", "HR 2491", "没有这颗"]},
    "azimuth": {"find": {"kind": "azimuth", "body": "Jupiter", "targetAz": 90, "days": 2}},
    "solar eclipse": {"find": {"kind": "solarEclipse", "count": 3}}, "lunar eclipse": {"find": {"kind": "lunarEclipse", "count": 3}},
}
MONTHS: dict[str, dict[str, Any]] = {"2026-05": {}, "1582-10": {}, "0618-06": {}, "-0044-03": {}, "2026-08": {"zone": "-05:00", "lon": "74w00"}}
PEOPLE: dict[str, list[tuple[str, str]]] = {"nobody": [], "one": [("day-male", "")], "pair": [("day-male", "self"), ("night-female", "spouse")]}
SCAN = {"hours": ("hours", {}), "days": ("days", {}), "topic": ("hours", {"topicId": "travel"}), "houses": ("days", {"hsys": 1})}


@pytest.fixture(scope="module")
def tool_answers() -> dict[str, Any]:
    spot = {"zone": _NOW["zone"], "gpsLat": _NOW["gpsLat"], "gpsLon": _NOW["gpsLon"], "divTime": f"{_NOW['date']} {_NOW['time']}"}

    def person(sample: str, role: str) -> dict[str, Any]:
        who = SAMPLES[sample]
        return {"birth": f"{who['date']} {who['time']}", "zone": who["zone"], "gender": "male" if who["gender"] else "female", "name": who["name"], **({"role": role} if role else {})}

    jobs = {f"sky {k}": ("sky_at", {**spot, **v}) for k, v in SKY.items()}
    jobs |= {f"month {k}": ("get_lunar_month", {"month": k, "maxChars": 60000, **v}) for k, v in MONTHS.items()}
    jobs |= {f"rizi {k}": ("search_rizi", {"event": "marriage", "year": 2027, "topN": 10, "persons": [person(*who) for who in v]}) for k, v in PEOPLE.items()}
    jobs |= {f"scan {k}": ("scan_election_moments", {"source": {"kind": "timepoint", **spot}, "mode": mode, "limit": 17, "options": {"hsys": 0, "tradition": 1, **more}})
             for k, (mode, more) in SCAN.items()}
    return page_texts({name: {"page": "tool", "tool": tool, "args": args} for name, (tool, args) in jobs.items()})


@pytest.mark.parametrize("name", list(SKY))
def test_the_sky_reads_the_same(tmp_path: Path, tool_answers: dict[str, Any], name: str) -> None:
    app = tool_answers[f"sky {name}"]
    assert make_service(tmp_path).sky_at({**_NOW, **SKY[name], "agent_confirmed_settings": True})["content"] == app["content"]


@pytest.mark.parametrize("name", list(MONTHS))
def test_the_almanac_month_reads_the_same(tmp_path: Path, tool_answers: dict[str, Any], name: str) -> None:
    app = _sections(tool_answers[f"month {name}"]["content"])
    mine = _sections(_run(tmp_path, "calendar_month", {"date": f"{name}-01", **MONTHS[name]}))
    # skill 一次把各子页都给了，星阙那边按页要：多出来的段、[方法说明] 里别的子页的说明不算
    mine["方法说明"] = [row for row in mine["方法说明"] if row in app["方法说明"]]
    found = _drift(mine, app, extra=set(mine) - set(app))
    assert not found, "\n".join(found)


@pytest.mark.parametrize("name", list(PEOPLE))
def test_good_days_for_a_wedding_are_the_same(tmp_path: Path, tool_answers: dict[str, Any], name: str) -> None:
    persons = [{**{k: SAMPLES[s][k] for k in ("date", "time", "zone", "gender", "name")}, **({"role": role} if role else {})} for s, role in PEOPLE[name]]
    app = _sections(tool_answers[f"rizi {name}"]["content"])
    mine = _sections(_run(tmp_path, "calendar_month", {"date": "2027-01-01", "rizi": {"event": "marriage", "year": 2027, "topN": 10, "persons": persons}}))
    body = [row for rows in app.values() for row in rows if re.match(r"^\d+[.、]|^\| ?\d{4}-", row)]
    text = "\n".join(row for rows in mine.values() for row in rows)
    assert body and not [row for row in body if row not in text], [row for row in body if row not in text][:3]


@pytest.mark.parametrize("name", list(SCAN))
def test_the_best_moment_scan_ranks_the_same(tmp_path: Path, tool_answers: dict[str, Any], name: str) -> None:
    mode, more = SCAN[name]
    app = tool_answers[f"scan {name}"]
    text = "\n".join(_sections(_run(tmp_path, "election", {**_NOW, "scanMode": mode, "scanLimit": 17, "hsys": 0, "tradition": 1, **more}))["择优扫描"])
    mine = [(when, int(score)) for when, score in re.findall(r"^\d+\. (\S+ \S+?)（.*?· (\d+) 分", text, re.M)]
    assert mine == [(row["time"], row["score"]) for row in app["ranked"]] and app["recommendation"] in text


# ───────────────────────────── 行年：立春换年、起课早于出生不算 ─────────────────────────────

RUNYEAR = [("1990-05-04", "12:30:00", "2026-05-01", "21:30:00", 1), ("1990-01-20", "12:30:00", "2026-01-15", "10:00:00", 0),
           ("1990-02-04", "09:00:00", "2026-02-04", "03:00:00", 0), ("1990-02-04", "11:00:00", "2026-02-04", "05:00:00", 1),
           ("2026-05-01", "08:00:00", "2026-05-01", "21:30:00", 1), ("1955-12-31", "23:30:00", "2026-01-01", "00:10:00", 1)]


@pytest.mark.parametrize("row", RUNYEAR, ids=[f"{r[0]}→{r[2]}" for r in RUNYEAR])
def test_running_year_matches_the_app(tmp_path: Path, row: tuple[Any, ...]) -> None:
    script = """
const { runYearByDates } = await import(process.argv[1]);
const [born, at, cast, castAt, gender] = JSON.parse(process.argv[2]);
const fields = (day, clock) => { const [year, month, date] = day.split('-').map(Number);
  return { date: { value: { year, month, date, ad: 1, zone: '+08:00' } }, time: { value: { format: () => clock } }, lon: { value: '121e30' }, gender: { value: gender } }; };
console.log(JSON.stringify(runYearByDates(fields(born, at), fields(cast, castAt))));
"""
    app = json.loads(run_node_esm(script, CORE_JS / "src" / "vendor" / "utils" / "runYear.js", json.dumps(row), cwd=CORE_JS))
    born, at, cast, cast_at, gender = row
    env = make_service(tmp_path).run_tool("liureng_runyear", {
        "zone": "+08:00", "lat": "31n14", "lon": "121e30", "date": born, "time": at, "gender": gender, "agent_confirmed_settings": True,
        "guaDate": cast, "guaTime": cast_at, "guaZone": "+08:00", "guaLat": "31n14", "guaLon": "121e30"}, save_result=False)
    assert env.ok, env.error
    assert app and (env.data["runyear"]["year"], env.data["runyear"]["age"]) == (app["year"], app["age"])


# ───────────────────────────── 风水 18 派 / 玄史检索 ─────────────────────────────

FENGSHUI: dict[str, dict[str, Any]] = {
    "bazhai": {"zuoGua": "离", "ming": {"year": 1990, "isMale": False}}, "xuankong": {"yun": 8, "xiangShan": "丙", "year": 2026, "month": 5}, "sanhe": {"shuiKou": "辰"},
    "jinsuo": {"sectors": {"坎": "water", "离": "sand"}}, "qiankun": {"zuoGua": "兑"}, "zibai": {"year": 2026, "month": 5, "zbDate": {"m": 3, "d": 9}}, "fuxing": {}, "dagua": {}, "xingshi": {},
    "jingyin": {"jy": {"long": "乾", "xiang": "甲", "water": "坤"}}, "zeri": {"zr": {"year": 2027, "m": 3, "d": 9, "zuoShan": "艮"}}, "liufa": {}, "mingli": {"ml": {"mingYear": 1990, "isMale": False, "zhaiZuoGua": "离"}},
    "luopan": {}, "daxuankong": {}, "shuilong": {}, "huasha": {}, "zhaiduan": {},
}


@pytest.fixture(scope="module")
def fengshui_texts() -> dict[str, Any]:
    pages = page_texts({name: {"page": "tool", "tool": "cast_fengshui", "args": {"school": name, "showDefaults": True}} for name in FENGSHUI})
    given = {name: {**pages[name]["defaults"], **asked} for name, asked in FENGSHUI.items()}   # 页面初值写明：skill 不拿它顶替没给的坐向
    return {name: (given[name], got) for name, got in page_texts(
        {name: {"page": "tool", "tool": "cast_fengshui", "args": {"school": name, "params": params, "maxChars": 60000}} for name, params in given.items()}).items()}


@pytest.mark.parametrize("name", list(FENGSHUI))
def test_fengshui_reads_the_same(tmp_path: Path, fengshui_texts: dict[str, Any], name: str) -> None:
    params, app = fengshui_texts[name]
    assert app.get("content"), app
    mine = [row.strip() for row in _run(tmp_path, "fengshui", {"school": name, "options": params}).splitlines()]
    missing = [row.strip() for row in app["content"].splitlines() if row.strip() and row.strip() not in mine]
    assert not missing, missing[:5]


XUANSHI: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {
    "history": ({"history": "旧唐书"}, {"action": "events", "history": "旧唐书"}),
    "many": ({"dynasties": ["唐", "宋"], "techniques": ["占夢"]}, {"action": "events", "dynasties": ["唐", "宋"], "techniques": ["占夢"]}),
    "evidence": ({"evidence": "中", "tradition": "正史"}, {"action": "events", "evidence": "中", "tradition": "正史"}),
    "celestial": ({"kind": "celestial", "omen": "日食", "dynasty": "唐", "yearFrom": 700, "yearTo": 800}, {"action": "celestial", "omen": "日食", "dynasty": "唐", "year_from": 700, "year_to": 800}),
    "search": ({"query": "荧惑"}, {"q": "荧惑"}), "figures": ({"kind": "figures", "query": "郭璞"}, {"action": "figures", "q": "郭璞"}),
}


@pytest.mark.parametrize("name", list(XUANSHI))
def test_the_history_library_finds_the_same_entries(tmp_path: Path, name: str) -> None:
    asked, ours = XUANSHI[name]
    app = page_texts({"x": {"page": "tool", "tool": "search_xuanshi", "args": {**asked, "limit": 20}}})["x"]
    assert app.get("items"), app
    env = make_service(tmp_path).run_tool("xuanshi", {**ours, "limit": 20, "page_size": 20}, save_result=False)
    assert env.ok, env.error
    rows = env.data["xuanshi"].get("items") or env.data["xuanshi"].get("events")
    assert [f"{row.get('event_id') or row.get('slug')}" for row in rows][:20] == [row["id"] for row in app["items"]]
