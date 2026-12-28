"""逐段对照（续）：不走「AI 挂载」的几门——世俗盘十个盘种、合盘五个子盘、骰子、占星地图、印度校时。

做法同 `test_upstream_mount_parity.py`，只是星阙那边跑的是页面自己的出稿函数 / 它的 AI 助手取数工具
（tests/upstream_entries/pages.js）。容许的差别逐条写在本文件里，每条带理由；没写的一律算漂移。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from app_mount import SAMPLES, _record, _same, _sections, page_texts
from skips import needs_upstream_run
from test_local_js_tools import make_service, requires_runtime

pytestmark = [requires_runtime, needs_upstream_run]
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
        a, b = keep(ours.get(name, [])), keep(theirs[name])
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
