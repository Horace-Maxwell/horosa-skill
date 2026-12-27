"""西洋衍生技法快照：骰子（otherbu）、泛音盘、合盘、衍生盘与迁移盘行。"""
from __future__ import annotations

import math
import re
from typing import Any

from horosa_skill.astro_rulers import HOUSE_SYSTEM_LABELS
from horosa_skill.astro_rulers import js_template_str as _js_template_str
from horosa_skill.astro_sidereal import zodiacal_display_text
from horosa_skill.engine import astro_snapshot as _astro_snap
from horosa_skill.engine.astroextra_snapshots import fmt_num
from horosa_skill.engine.pair_modes import PAIR_SECTIONS, WESTERN, relative_modes
from horosa_skill.service._common import (
    _join_lines,
    _js_round3,
    _msg,
    _render_snapshot_text,
)
from horosa_skill.service.text.astro_core import (
    _astro_msg,
    _astro_msg_short,
)
from horosa_skill.service.text.chart_family import _headerless_astro_snapshot_text

def _dice_split_degree(degree: Any) -> tuple[int, int]:
    """DiceMain.js:58 splitDegree：Number(degree) 非数 → [0,0]；负数先 +360；座内度/分向下取整。"""
    try:
        number = float(degree)
    except (TypeError, ValueError):
        return 0, 0
    if number != number:
        return 0, 0
    if number < 0:
        number += 360
    deg = math.floor(number % 30)
    return deg, math.floor(((number % 30) - deg) * 60)


def _dice_chart_object_lines(chart_obj: Any) -> list[str]:
    """DiceMain.js:72 buildChartObjectLines：逐宫星体 GFM 表（[Q-455/T-418] 逆行列：lonspeed<0 标「逆」，无速度字段为 —）。"""
    chart = chart_obj.get("chart") if isinstance(chart_obj, dict) else None
    if not isinstance(chart, dict):
        return []
    houses = chart.get("houses") if isinstance(chart.get("houses"), list) else []
    objects = chart.get("objects") if isinstance(chart.get("objects"), list) else []
    if not houses:
        return []
    lines = ["| 宫位 | 星体 | 度 | 座 | 分 | 逆行 |", "| --- | --- | --- | --- | --- | --- |"]
    for house in houses:
        house_id = house.get("id") if isinstance(house, dict) else None
        in_house = [obj for obj in objects if isinstance(obj, dict) and obj.get("house") == house_id]
        if not in_house:
            lines.append(f"| {_astro_msg_short(house_id)} | 无 | — | — | — | — |")
            continue
        for index, obj in enumerate(in_house):
            deg, minute = _dice_split_degree(obj.get("signlon"))
            speed = obj.get("lonspeed")
            retro = "逆" if isinstance(speed, (int, float)) and not isinstance(speed, bool) and math.isfinite(speed) and speed < 0 else "—"
            lines.append(
                f"| {_astro_msg_short(house_id) if index == 0 else '—'} | {_astro_msg_short(obj.get('id'))} | {deg} | "
                f"{_astro_msg_short(obj.get('sign'))} | {minute} | {retro} |"
            )
    return lines


def _dice_chart_aspect_lines(chart_obj: Any) -> list[str]:
    """DiceMain.js:102 buildChartAspectLines（[Q-455/T-418]）：两盘 normalAsp 四态各成行，无数据 → []（不产段）。

    ⚠ 声明式 deviation（v0.40.0，用户拍板）：上游只读 `chartObj.chart.aspects.normalAsp`（DiceMain.js:102），而后端
    /predict/dice 的 diceChart/chart 是 getChartObj 形——aspects 在 chartObj **顶层**（AstroChartCircle 画相位线读的也是顶层），
    上游 jest 夹具把 aspects 嵌错了层所以照样绿，真实响应下这两段恒不产出。本仓先读顶层（真实形状），再退回上游路径
    （夹具形状），两段因此在真数据下可达；详见 tests/test_sync311_chartfamily.py。
    """
    chart = chart_obj.get("chart") if isinstance(chart_obj, dict) else None
    top_aspects = chart_obj.get("aspects") if isinstance(chart_obj, dict) else None
    aspects = top_aspects if isinstance(top_aspects, dict) else (chart.get("aspects") if isinstance(chart, dict) else None)
    normal = aspects.get("normalAsp") if isinstance(aspects, dict) else None
    if not isinstance(normal, dict) or not normal:
        return []
    ids = [obj.get("id") for obj in (chart.get("objects") or []) if isinstance(obj, dict) and normal.get(obj.get("id"))]
    ids.extend(key for key in normal if key not in ids)
    rows: list[str] = []
    for object_id in ids:
        one = normal.get(object_id)
        if not isinstance(one, dict) or not one:
            continue
        subject = _astro_msg_short(object_id)
        # 上游 Exact 与 Separative 同折「离相」（DiceMain.js:113-118；与星盘 [相位] 段的「正合」不同，照抄不统一）。
        for key, state in (("Applicative", "入相"), ("Exact", "离相"), ("Separative", "离相"), ("None", "—")):
            for asp in one.get(key) or []:
                if isinstance(asp, dict):
                    rows.append(
                        f"| {subject} | {_js_template_str(asp.get('asp'))}˚ | {_astro_msg_short(asp.get('id'))} | {state} | {_js_round3(asp.get('orb'))} |"
                    )
    if not rows:
        return []
    return ["| 主体 | 相位 | 对象 | 相态 | 误差 |", "| --- | --- | --- | --- | --- |", *rows]


def _build_otherbu_snapshot_text(payload: dict[str, Any], response: dict[str, Any]) -> str:
    """上游 DiceMain.js:127-170 buildDiceSnapshotText（v3.11：逆行列 / 掷星星池 / 两盘相位段）。"""
    house = response.get("house")
    # [Q-145/T-52] 说清作用域：tradition 只决定**掷出的那颗星**从哪个池里抽；背景盘面恒按完整星集绘制。
    pool = "传统七政 + 交点 / 虚点(不含三王星)" if payload.get("tradition") else "含三王星的完整星集"
    sections: list[tuple[str, str]] = [
        (
            "起盘信息",
            "\n".join(
                [
                    f"日期：{payload.get('date', '—')} {payload.get('time', '—')}",
                    f"时区：{payload.get('zone', '—')}",
                    f"经纬度：{payload.get('lon', '—')} {payload.get('lat', '—')}",
                    f"掷星星池：{pool}(背景盘面仍按完整星集绘制)",
                    f"问题：{payload.get('question') or '未填写'}",
                ]
            ),
        ),
        (
            "骰子结果",
            "\n".join(
                [
                    f"行星：{_astro_msg_short(response.get('planet'))}",
                    f"星座：{_astro_msg_short(response.get('sign'))}",
                    f"宫位：{_astro_msg_short('House' + (_js_template_str(int(house) + 1) if isinstance(house, (int, float)) and not isinstance(house, bool) else ''))}",
                ]
            ),
        ),
        ("骰子盘宫位与星体", "\n".join(_dice_chart_object_lines(response.get("diceChart")))),
        ("天象盘宫位与星体", "\n".join(_dice_chart_object_lines(response.get("chart")))),
    ]
    # 两盘相位段：有相位数据才产段（缺数据时既有输出逐字不变，上游同）。
    dice_aspects = _dice_chart_aspect_lines(response.get("diceChart"))
    if dice_aspects:
        sections.append(("骰子盘相位", "\n".join(dice_aspects)))
    sky_aspects = _dice_chart_aspect_lines(response.get("chart"))
    if sky_aspects:
        sections.append(("天象盘相位", "\n".join(sky_aspects)))
    return _render_snapshot_text(sections)


def _harmonic_section_lines(harmonic: Any, response: dict[str, Any]) -> list[str]:
    """上游 utils/derivedAstroLabs.js harmonicSnapshotLines（段头之后的行）：调波数 / 位置 / 同频。"""
    return [
        f"调波数：H{_js_template_str(harmonic)}",
        *_derived_position_lines(response.get("positions"), "调波"),
        *_derived_conjunction_lines(response.get("conjunctions")),
    ]


def _build_harmonic_snapshot_text(payload: dict[str, Any], response: dict[str, Any]) -> str:
    """后端没回盘面时的调波盘正文；有盘面时走整盘快照（[调波盘] 同一份行）。"""
    setup = [
        f"日期：{payload.get('date', '—')} {payload.get('time', '—')}",
        f"时区：{payload.get('zone', '—')}",
        f"经纬度：{payload.get('lon', '—')} {payload.get('lat', '—')}",
        f"容许度(orb)：{payload.get('orb', 2)}°",
    ]
    lines = _harmonic_section_lines(response.get("harmonic", payload.get("harmonic", 9)), response)
    return _render_snapshot_text([("起盘信息", "\n".join(setup)), ("调波盘", "\n".join(lines))])


def _relation_name(value: Any) -> str:
    mapping = {
        0: "比较盘",
        1: "组合盘",
        2: "影响盘",
        3: "时空中点盘",
        4: "马克斯盘",
        "0": "比较盘",
        "1": "组合盘",
        "2": "影响盘",
        "3": "时空中点盘",
        "4": "马克斯盘",
        "Comp": "比较盘",
        "Composite": "组合盘",
        "Synastry": "影响盘",
        "TimeSpace": "时空中点盘",
        "Marks": "马克斯盘",
    }
    return mapping.get(value, _msg(value) or "关系盘")


# ── 合盘快照 helpers：逐字镜像上游 components/astro/AstroRelative.js:28-133（本文件的 msg/round3/aspectText 与
# astroAiSnapshot 同名函数略有不同：aspectText 对 null 回 '0˚'、对非数回 `${asp || ''}`）。表格一律 GFM，空列表不产段。
def _rel_aspect_text(asp: Any) -> str:
    """AstroRelative.js:38-44 aspectText。"""
    num = _js_number_undef(asp)
    if math.isnan(num):
        return _js_template_str(asp) if asp not in (None, "", 0, False) and asp is not _REL_UNDEF else ""
    return f"{_js_template_str(num)}˚"


_REL_UNDEF = object()


def _js_number_undef(value: Any) -> float:
    # JS Number(v)：缺键（undefined）→ NaN、null → 0（与 astroextra_snapshots._js_number 同，但本处以 _REL_UNDEF 表缺键）。
    if value is _REL_UNDEF:
        return math.nan
    if value is None:
        return 0.0
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return 0.0
        try:
            return float(text)
        except ValueError:
            return math.nan
    return math.nan


def _rel_get(obj: Any, key: str) -> Any:
    return obj[key] if isinstance(obj, dict) and key in obj else _REL_UNDEF


def _rel_id(obj: Any, key: str, alt: str) -> Any:
    """`obj.key !== undefined ? obj.key : obj.alt`。"""
    value = _rel_get(obj, key)
    return value if value is not _REL_UNDEF else _rel_get(obj, alt)


def _rel_msg(value: Any) -> str:
    return "" if value is _REL_UNDEF else _astro_snap.msg(value)


def _rel_round3(value: Any) -> str:
    return "" if value is _REL_UNDEF else _astro_snap.round3(value)


_REL_ASPECT_HEAD = ["| 星A | 星B | 相位 | 误差 |", "| --- | --- | --- | --- |"]


def _relative_aspect_lines(items: Any) -> list[str]:
    """AstroRelative.js:64-84 pushAspectArray（A对B相位 / B对A相位）：空列表 → []（不产段）。"""
    if not isinstance(items, list) or not items:
        return []
    lines = list(_REL_ASPECT_HEAD)
    for obj in items:
        obj_id = _rel_id(obj, "id", "directId")
        objs = _rel_get(obj, "objects")
        objs = objs if isinstance(objs, list) else []
        if not objs:
            lines.append(f"| {_rel_msg(obj_id)} | 无 | — | — |")
            continue
        for k, natal in enumerate(objs):
            natal_id = _rel_id(natal, "id", "natalId")
            lines.append(
                f"| {_rel_msg(obj_id) if k == 0 else '—'} | {_rel_msg(natal_id)} | "
                f"{_rel_aspect_text(_rel_get(natal, 'aspect'))} | {_rel_round3(_rel_get(natal, 'delta'))} |"
            )
    return lines


def _relative_midpoint_lines(mapping: Any) -> list[str]:
    """AstroRelative.js:86-108 pushMidpointMap（A对B中点相位 / B对A中点相位）：无键 → []。"""
    if not isinstance(mapping, dict) or not mapping:
        return []
    lines = ["| 星A | 中点 | 相位 | 误差 |", "| --- | --- | --- | --- |"]
    for key, arr in mapping.items():
        arr = arr if isinstance(arr, list) else []
        if not arr:
            lines.append(f"| {_rel_msg(key)} | 无 | — | — |")
            continue
        for k, asp in enumerate(arr):
            midpoint = _rel_get(asp, "midpoint")
            midpoint = midpoint if isinstance(midpoint, dict) else {}
            lines.append(
                f"| {_rel_msg(key) if k == 0 else '—'} | {_rel_msg(_rel_get(midpoint, 'idA'))}·{_rel_msg(_rel_get(midpoint, 'idB'))} | "
                f"{_rel_aspect_text(_rel_get(asp, 'aspect'))} | {_rel_round3(_rel_get(asp, 'delta'))} |"
            )
    return lines


def _relative_antiscia_lines(items: Any, type_label: str) -> list[str]:
    """AstroRelative.js:110-123 pushAntisciaArray（映点 / 反映点）：空列表 → []。"""
    if not isinstance(items, list) or not items:
        return []
    return [*_REL_ASPECT_HEAD, *(
        f"| {_rel_msg(_rel_get(item, 'idA'))} | {_rel_msg(_rel_get(item, 'idB'))} | {type_label} | {_rel_round3(_rel_get(item, 'delta'))} |"
        for item in items
    )]


def _relative_score_lines(items: Any) -> list[str]:
    """AstroRelative.js:212-225 pushScoreAsps（顺畅连接 / 张力连接）：全部列出，先 B 后 A；空 → []。"""
    arr = items if isinstance(items, list) else []
    if not arr:
        return []
    return ["| 星A | 星B | 相位 | 权重 | 误差 |", "| --- | --- | --- | --- | --- |", *(
        f"| {_rel_msg(_rel_get(it, 'b'))} | {_rel_msg(_rel_get(it, 'a'))} | {_rel_aspect_text(_rel_get(it, 'aspect'))} | "
        f"{_rel_round3(_rel_get(it, 'impact'))} | {_rel_round3(_rel_get(it, 'orb'))} |"
        for it in arr
    )]


# 本仓 relative 的 `relative` 码 → 上游合盘页签（AstroRelative.js:276-316 hook：Comp 0 / Composite 1 / Synastry 2 /
# TimeSpace 3 / Marks 4）。页签决定 buildRelativeSnapshotText 出哪几段（:160-206）。
_RELATIVE_TAB_BY_CODE = {"0": "Comp", "1": "Composite", "2": "Synastry", "3": "TimeSpace", "4": "Marks"}


def _build_relative_snapshot_text(payload: dict[str, Any], response: dict[str, Any]) -> str:
    """上游 components/astro/AstroRelative.js:125-234 buildRelativeSnapshotText 逐字移植（本仓一次只起一个盘型 +
    上游无头合盘 buildRelativeSnapshotForRecords（aiAnalysisContext.js:1225-1260）同款把「关系量化」接在后面）。

    - 比较盘（Comp）：A/B 互摄相位 · 中点相位 · 映点/反映点 八张 GFM 表（空列表不产段）+ [比较盘-星盘A/B] 无头整盘
      （fields = {hsys}，[Q-441/T-404]）；
    - 组合盘/时空中点盘：[合成图盘]/[时空中点·合成图盘] = 响应盘的无头整盘（fields = {hsys}）；
    - 影响盘/马克斯盘：[影响图盘-星盘A/B]（马克斯前缀）= inner/outer 的无头整盘（fields = null）；
    - 关系量化：契合分数 + 顺畅/张力连接（GFM 表）。
    上游不出的段（别的页签的段、空列表）一律不产；这些段在 registry 双登记为条件段。
    """
    lines: list[str] = ["[关系起盘信息]"]
    western = WESTERN in relative_modes(payload)
    if western:
        lines.append(f"盘型：{_relation_name(payload.get('relative'))}")
    inner = payload.get("inner") if isinstance(payload.get("inner"), dict) else {}
    outer = payload.get("outer") if isinstance(payload.get("outer"), dict) else {}
    if inner:
        lines.append(f"星盘A：{inner.get('name') or 'A'} {inner.get('date', '')} {inner.get('time', '')}".strip())
        lines.append(f"星盘A经纬度：{inner.get('lon', '—')} {inner.get('lat', '—')}")
    if outer:
        lines.append(f"星盘B：{outer.get('name') or 'B'} {outer.get('date', '')} {outer.get('time', '')}".strip())
        lines.append(f"星盘B经纬度：{outer.get('lon', '—')} {outer.get('lat', '—')}")
    # 双人中式合参（上游 utils/pairChineseData.js，AI 助手 cast_relative 的 modes = bazi / ziwei）：各成一段，正文逐字；
    # 段内小标题的 [X] 写成 · X（与嵌套盘同一写法；[ ] 与 【 】 都会被切成并列的导出段）。
    pair_texts = response.get("pair_chinese") if isinstance(response.get("pair_chinese"), dict) else {}
    pair = [(title, re.sub(r"^\[([^\]\n]+)\]", r"· \1", pair_texts[mode], flags=re.M)) for mode, title in PAIR_SECTIONS.items() if pair_texts.get(mode)]
    if not western:
        return _render_snapshot_text([("关系起盘信息", _join_lines(lines[1:])), *pair])
    # [Q-255/T-238·AS-22⑪]（上游 AstroRelative.js:151-159）：出人话标签，
    # 与主命盘快照同源表：宫制 = HouseSys 选项标签；黄道 = zodiacalDisplayText（恒星黄道带岁差名）。
    hsys_raw = payload.get("hsys")
    zodiacal_raw = payload.get("zodiacal")
    zodiacal_key = {"0": "Tropical", "1": "Sidereal"}.get(_js_template_str(zodiacal_raw)) if zodiacal_raw is not None else None
    hsys_text = (HOUSE_SYSTEM_LABELS.get(_js_template_str(hsys_raw)) or hsys_raw) if hsys_raw is not None else "—"
    if zodiacal_raw is None:
        zodiacal_text: Any = "—"
    elif zodiacal_key:
        zodiacal_text = zodiacal_display_text(zodiacal_key, payload.get("siderealAyanamsa") or "")
    else:
        zodiacal_text = zodiacal_raw
    tab = _RELATIVE_TAB_BY_CODE.get(f"{payload.get('relative', 0)}", "Comp")
    # v3.13.0（AstroRelative.js:146-150）：组合盘所选宫制合不出 / 属整宫一类时后端回落（响应带 compositeHouseNote 与
    # 回显的实际宫制 params.hsys）→ 表头如实写「所选 X,本盘实际 Y」（逗号是上游原文的半角「,」）。
    house_note = response.get("compositeHouseNote")
    res_params = response.get("params") if isinstance(response.get("params"), dict) else None
    sel_hsys_str = _js_template_str(hsys_raw) if hsys_raw is not None else "undefined"
    actual_hsys = (
        res_params.get("hsys")
        if tab in ("Composite", "TimeSpace") and house_note and res_params is not None and "hsys" in res_params
        and _js_template_str(res_params.get("hsys")) != sel_hsys_str
        else None
    )
    if actual_hsys is not None:
        actual_text = HOUSE_SYSTEM_LABELS.get(_js_template_str(actual_hsys)) or _js_template_str(actual_hsys)
        lines.append(f"宫制：所选 {hsys_text}，本盘实际 {actual_text}")
    else:
        lines.append(f"宫制：{hsys_text}")
    lines.append(f"黄道：{zodiacal_text}")
    # v3.13.0（:154）：AI 双盘挂载（aiAnalysisContext/pair.js 传 unifiedByA）才出的口径行；合盘页 / 本仓 relative 工具不传。
    if payload.get("unifiedByA"):
        lines.append("口径：两盘统一按星盘A的宫制 / 黄道 / 古典口径起盘(星盘B 的单盘段仍按它自己记录的口径)")
    rendered: list[tuple[str, str]] = [("关系起盘信息", _join_lines(lines[1:])), *pair]

    def add(title: str, body_lines: list[str]) -> None:
        body = "\n".join(body_lines).strip()
        if body:
            rendered.append((title, body))

    # 合成盘/比较盘响应无请求 fields：上游把工作台宫制数字位喂进去（:174/:191，`{ hsys: comp.params.hsys }`），
    # 否则 [分宫制宫神星表] 只能靠后端回显文本反查（hsys 8/24 与 1/0 撞名）。影响盘两盘传 null（:199/:204）。
    hsys_fields = {"hsys": payload.get("hsys")} if payload.get("hsys") is not None else {}
    if tab == "Comp":
        add("A对B相位", _relative_aspect_lines(response.get("inToOutAsp")))
        add("B对A相位", _relative_aspect_lines(response.get("outToInAsp")))
        add("A对B中点相位", _relative_midpoint_lines(response.get("inToOutMidpoint")))
        add("B对A中点相位", _relative_midpoint_lines(response.get("outToInMidpoint")))
        add("A对B映点", _relative_antiscia_lines(response.get("inToOutAnti"), "映点"))
        add("A对B反映点", _relative_antiscia_lines(response.get("inToOutCAnti"), "反映点"))
        add("B对A映点", _relative_antiscia_lines(response.get("outToInAnti"), "映点"))
        add("B对A反映点", _relative_antiscia_lines(response.get("outToInCAnti"), "反映点"))
        for title, key in (("比较盘-星盘A", "inner"), ("比较盘-星盘B", "outer")):
            one = response.get(key)
            if isinstance(one, dict) and isinstance(one.get("chart"), dict):
                add(title, [_headerless_astro_snapshot_text(hsys_fields, one)])
    if tab in ("Composite", "TimeSpace") and isinstance(response.get("chart"), dict):
        # v3.13.0（:187-193）：后端回落整宫 / Porphyry 时先写「宫制说明：…」，宫制数字位改取回显的实际值（snapHsys）。
        composite_lines: list[str] = [f"宫制说明：{_js_template_str(house_note)}"] if house_note else []
        if house_note and res_params is not None and "hsys" in res_params:
            snap_fields: dict[str, Any] = {"hsys": res_params.get("hsys")}
        else:
            snap_fields = hsys_fields
        composite_lines.append(_headerless_astro_snapshot_text(snap_fields, response))
        add("时空中点·合成图盘" if tab == "TimeSpace" else "合成图盘", composite_lines)
    if tab in ("Synastry", "Marks"):
        prefix = "马克斯·" if tab == "Marks" else ""
        for title, key in ((f"{prefix}影响图盘-星盘A", "inner"), (f"{prefix}影响图盘-星盘B", "outer")):
            one = response.get(key)
            if isinstance(one, dict) and isinstance(one.get("chart"), dict):
                add(title, [_headerless_astro_snapshot_text({}, one)])
    # 关系量化（AstroRelative.js:207-226 Score 页签；/astroextra/relative 由 `_attach_relative_score` 另取）。
    score = response.get("_relativeScore") if isinstance(response.get("_relativeScore"), dict) else None
    if score and score.get("score") is not None:
        add("关系量化", [f"契合分数：{_js_template_str(score.get('score'))}（0–100，50 为中性；越高越顺畅，越低张力越大）"])
        add("顺畅连接", _relative_score_lines(score.get("highlights")))
        add("张力连接", _relative_score_lines(score.get("challenges")))
    # 八重合（v3.14.0，上游无头合盘 pair.js:186-205：`[八重合]` 接在全部段之后；行 = vendored buildAshtakootaLines，
    # /astroextra/ashtakoota 由 `_attach_relative_ashtakoota` 另取）。
    koota_lines = response.get("_relativeAshtakootaLines")
    if isinstance(koota_lines, list) and koota_lines:
        add("八重合", [f"{line}" for line in koota_lines])
    return _render_snapshot_text(rendered)


def _derived_cn(value: Any) -> str:
    """上游 v3.15.0 utils/derivedAstroLabs.js `cn(id)`：星 / 点 / 星座写中文——AstroTxtMsg（日 / 月 / 室女…）→ AstroMsgCN → 原样；
    空值写空串。与快照「星与虚点」表同一张名表（v3.14.0 以前这三段印英文 id：Sun / Virgo）。"""
    if not value:
        return _js_template_str(value or "")
    return _astro_msg(value, short=True)


def _derived_sign_pos(sign: Any, signlon: Any) -> str:
    """derivedAstroLabs.js `signPos`：`${sign ? cn(sign) + ' ' : ''}${signlon != null ? Number(signlon).toFixed(2) + '°' : ''}`。"""
    head = f"{_derived_cn(sign)} " if sign else ""
    return f"{head}{fmt_num(signlon, 2)}°" if signlon is not None else head


def _derived_position_lines(positions: Any, label: str) -> list[str]:
    """派生盘位置行——镜像 derivedAstroLabs.js positionAndConjunctionLines（v3.15.0 起调波 / 龙盘共用）：
    `${cn(row.id)}：本命黄经 ${fix2(natalLon)}° → {label} ${signPos(sign, signlon)}`。
    toFixed 取 double 精确值、平局取大（fmt_num），不是 Python `:.2f` 的银行家舍入。"""
    out: list[str] = []
    for row in positions if isinstance(positions, list) else []:
        if not isinstance(row, dict) or not row.get("id"):
            continue
        natal = fmt_num(row["natalLon"], 2) if row.get("natalLon") is not None else "—"
        out.append(f"{_derived_cn(row['id'])}：本命黄经 {natal}° → {label} {_derived_sign_pos(row.get('sign'), row.get('signlon'))}")
    return out


def _derived_conjunction_lines(conjunctions: Any) -> list[str]:
    """derivedAstroLabs.js 同频行：`同频：${cn(c.a)} 合 ${cn(c.b)}（误差 ${Number(orb).toFixed(3)}）`。"""
    out: list[str] = []
    seen: set[frozenset[Any]] = set()
    for c in conjunctions if isinstance(conjunctions, list) else []:
        # 引擎逐点对找，「日合月」「月合日」是同一对，写一次（上游同）。
        if isinstance(c, dict) and c.get("a") and c.get("b") and frozenset((c["a"], c["b"])) not in seen:
            seen.add(frozenset((c["a"], c["b"])))
            orb = fmt_num(c["orb"], 3) if c.get("orb") is not None else "—"
            out.append(f"同频：{_derived_cn(c['a'])} 合 {_derived_cn(c['b'])}（误差 {orb}）")
    return out


def _chart_angles(chart_shaped: Any) -> dict[str, dict[str, Any]]:
    """四角（Asc/MC/Desc/IC）——镜像 AstroRelocationLab.anglesOf：读 chart.objects 按 id 过滤。"""
    chart = chart_shaped.get("chart") if isinstance(chart_shaped, dict) else None
    objects = chart.get("objects") if isinstance(chart, dict) else None
    out: dict[str, dict[str, Any]] = {}
    for obj in objects if isinstance(objects, list) else []:
        if isinstance(obj, dict) and obj.get("id") in ("Asc", "MC", "Desc", "IC"):
            out[obj["id"]] = obj
    return out


def _angle_text(obj: dict[str, Any] | None) -> str:
    """derivedAstroLabs.js relocationSnapshotSpecialty `pos`：`o ? signPos(o.sign, o.signlon) : '—'`（角点在而空 → 空串，不补 —）。"""
    if not isinstance(obj, dict):
        return "—"
    return _derived_sign_pos(obj.get("sign"), obj.get("signlon"))


def _with_natal_planet_sign(reloc_chart: dict[str, Any], natal: Any) -> dict[str, Any]:
    """上游 v3.14.0 AstroRelocationLab.js:55-64 withNatalPlanetSign：重置盘的「可能性」借本命的星座断语。

    重置只换地点、出生 UT 不变 → 各星所落星座与本命相同，断语就是本命那份；后端重置盘不跑推断（predictive=false），所以
    [可能性] 此前恒空。只借 `predict.PlanetSign`（与宫位 / 地点有关的推断一概不借）；重置盘自己已有就不动。
    `predict.PlanetSign` 是 Java 聚合层给 /chart 补的字段（PlanetSignPredictHelper）——本命盘走 Python chart 服务时没有它，
    此时无可借、[可能性] 照旧不出（与本命盘工具同）。"""
    if not isinstance(reloc_chart, dict):
        return reloc_chart
    own_predict = reloc_chart.get("predict") if isinstance(reloc_chart.get("predict"), dict) else {}
    natal_predict = natal.get("predict") if isinstance(natal, dict) and isinstance(natal.get("predict"), dict) else {}
    natal_signs = natal_predict.get("PlanetSign")
    if own_predict.get("PlanetSign") or not natal_signs:
        return reloc_chart
    return {**reloc_chart, "predict": {**own_predict, "PlanetSign": natal_signs}}


def _reloc_display_degree(value: Any, *, lat: bool) -> str:
    """AstroRelocationLab.js:51-55/139：页面 state 存十进制度 `Number(deg.toFixed(4))`，[重置盘] 地点行按它出
    （如 40n43 → 40.7167、74w00 → -74）。字符串走 AstroHelper.convertLat/LonStrToDegree（n/s·e/w 分隔，整数度分）。"""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        degree = float(value)
    else:
        text = f"{value if value is not None else ''}".lower().strip()
        pos, neg = ("n", "s") if lat else ("e", "w")
        parts = text.split(pos)
        sign = 1
        if len(parts) == 1:
            parts = text.split(neg)
            sign = -1

        def js_int(raw: str) -> int:
            m = re.match(r"\s*[+-]?\d+", raw)
            return int(m.group(0)) if m else 0

        degree = (js_int(parts[0]) + (js_int(parts[1]) if len(parts) > 1 else 0) / 60.0) * sign
    if not math.isfinite(degree):
        return "0"
    return _js_template_str(float(fmt_num(degree, 4)))
