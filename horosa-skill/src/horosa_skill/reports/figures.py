"""排盘报告的盘图：从引擎结果里**取**现成的位置数据（不算任何东西），画成星盘轮（合盘双圈）/ 紫微十二宫 / 六壬天地盘 /
奇门九宫 / 太乙十六宫 / 七政四余十二宫 / 南印方盘 / 量化盘 90° 度盘；择日结果画「择时盘」（data.base 那一刻的盘）。

分两半：
- `extract_figures(tool_name, data, technique_label)` 在 builder 里跑，产出可 JSON 序列化的图规格，挂在报告文档
  `figures` 上。给人读的字放在 `title` / `label` / `lines` / `text` 键里；繁体输出时 localize_document 转写报告里
  除机器键以外的所有字符串，位置 / 类型键（`branch` / `gua` / `kind` / `emphasis` / `cell_style`）已登记为机器键、
  不转——渲染器按简体地支与卦名定格。
- `pdf_flowables(...)` 在 PDF 渲染器里跑，把规格画成 reportlab flowable。

铁律 1（不手算）：这里只读引擎给的经度、宫头、相位、宫位内容；逆行看引擎给的 lonspeed 正负；
相位线只画引擎 aspects.normalAsp 里列出的相位，不自己量角度。
图文一致：引擎正文里有同一份位置表（太乙十六宫、七政庙旺表、七政择日动盘、90° 盘因子）时逐项对照，对不上整张不画。
"""
from __future__ import annotations

import math
import re
from contextvars import ContextVar
from typing import Any

# 西洋星盘轮：只给西洋体系画。七政四余 / 印度 / 宿占另有盘式（宫制、星名、方向都不同），套西洋轮是误导。
_WHEEL_EXCLUDED = frozenset({
    "guolao_chart", "india_chart", "india_rectify", "indiazeri", "suzhan", "qizhengzeri", "qizhengelection",
    "qizhengkin", "otherbu",
})
# 有星座与行星、但**没有十二宫与上升**的体系（巴比伦：引擎起盘信息明写「本体系无十二宫位、无相位、无上升点」）：只画星座环与行星。
_WHEEL_NO_HOUSES = frozenset({"babylon"})
_JIEQI_ORDER = ("春分", "夏至", "秋分", "冬至")
# 星座译名与引擎导出正文一致（牡羊 / 室女 / 宝瓶，见 knowledge/store.py 等处的对照表），盘图与文字不打架。
_SIGN_LABELS = ("牡羊", "金牛", "双子", "巨蟹", "狮子", "室女", "天秤", "天蝎", "射手", "摩羯", "宝瓶", "双鱼")
_BODY_LABELS = {
    "Sun": "日", "Moon": "月", "Mercury": "水", "Venus": "金", "Mars": "火", "Jupiter": "木", "Saturn": "土",
    "Uranus": "天", "Neptune": "海", "Pluto": "冥", "North Node": "北交", "South Node": "南交",
}
_NODES = frozenset({"North Node", "South Node"})
_LINE_ASPECTS = frozenset({60, 90, 120, 180})
# 推运 / 返照类：dirChart 是本次要看的盘，natalChart 是本命；有 dirChart 就两张都画。
_WHEEL_PATHS = (
    ("dirChart", "chart"), ("chart",), ("chart", "chart"), ("natalChart", "chart"), ("raw", "natalChart", "chart"),
    ("inner", "chart"), ("base", "chart"),
)

GRID12_POS = {  # 地支 → 4×4 外圈格位（行, 列）：巳午未申在上，寅丑子亥在下（紫微 / 六壬通行盘式）
    "巳": (0, 0), "午": (0, 1), "未": (0, 2), "申": (0, 3),
    "辰": (1, 0), "酉": (1, 3),
    "卯": (2, 0), "戌": (2, 3),
    "寅": (3, 0), "丑": (3, 1), "子": (3, 2), "亥": (3, 3),
}
GRID9_POS = {"巽": (0, 0), "离": (0, 1), "坤": (0, 2), "震": (1, 0), "中": (1, 1), "兑": (1, 2),
              "艮": (2, 0), "坎": (2, 1), "乾": (2, 2)}
_GUA_NUMBER = {"坎": "一", "坤": "二", "震": "三", "巽": "四", "中": "五", "乾": "六", "兑": "七", "艮": "八", "离": "九"}
_QIMEN_GODS = {"符": "值符", "蛇": "螣蛇", "阴": "太阴", "合": "六合", "虎": "白虎", "勾": "勾陈", "玄": "玄武",
               "雀": "朱雀", "地": "九地", "天": "九天"}


def _dig(data: Any, path: tuple[str, ...]) -> Any:
    for key in path:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def _is_wheel_chart(chart: Any) -> bool:
    return isinstance(chart, dict) and isinstance(chart.get("houses"), list) and isinstance(chart.get("objects"), list)


def _num(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _wheel(chart: dict[str, Any], title: str, aspects: Any = None, *, houses: bool = True) -> dict[str, Any] | None:
    cusps: list[tuple[int, float]] = []
    for house in chart.get("houses") or []:
        if not isinstance(house, dict):
            continue
        house_id = str(house.get("id") or "")
        lon = _num(house.get("lon"))
        if house_id.startswith("House") and house_id[5:].isdigit() and lon is not None:
            cusps.append((int(house_id[5:]), lon % 360))
    cusps.sort()
    if [n for n, _ in cusps] != list(range(1, 13)):
        return None
    objects = {str(o.get("id")): o for o in chart.get("objects") or [] if isinstance(o, dict)}
    bodies = []
    for body_id, label in _BODY_LABELS.items():
        obj = objects.get(body_id)
        lon = _num(obj.get("lon")) if obj else None
        if lon is None:
            continue
        speed = _num(obj.get("lonspeed"))
        bodies.append({"id": body_id, "label": label, "lon": lon % 360,
                       "retro": bool(speed is not None and speed < 0)})  # 交点逆行与引擎位置表的「逆行」一致
    if len(bodies) < 7:
        return None
    asc = _num((objects.get("Asc") or {}).get("lon"))
    mc = _num((objects.get("MC") or {}).get("lon"))
    axes = [{"label": "上升", "lon": (asc if asc is not None else cusps[0][1]) % 360},
            {"label": "天顶", "lon": (mc if mc is not None else cusps[9][1]) % 360}]
    lines = []
    seen: set[tuple[str, str]] = set()
    present = {b["id"] for b in bodies}
    if isinstance(aspects, dict):
        for body_id, groups in aspects.items():
            if body_id not in present or not isinstance(groups, dict):
                continue
            for group in groups.values():
                for item in group if isinstance(group, list) else []:
                    other = str((item or {}).get("id"))
                    asp = _num((item or {}).get("asp"))
                    pair = tuple(sorted((body_id, other)))
                    if other in present and asp is not None and int(asp) in _LINE_ASPECTS and pair not in seen:
                        seen.add(pair)  # type: ignore[arg-type]
                        lines.append({"a": body_id, "b": other, "asp": int(asp)})
    return {
        "kind": "wheel",
        "title": title,
        "houses": houses,
        "cusps": [lon for _, lon in cusps],
        "axes": axes,
        "signs": [{"label": label} for label in _SIGN_LABELS],
        "bodies": bodies,
        "aspects": lines,
    }


def _chart_title(technique_label: str) -> str:
    # 「推运盘-太阳返照」→「太阳返照盘」；名字里已有「盘」（星盘、量化盘（…））不再叠字；纯西文名（Balbillus）加空格。
    name = technique_label.rsplit("-", 1)[-1].strip() or "星"
    if "盘" in name:
        return name
    return f"{name} 盘" if name.isascii() else f"{name}盘"


def _wheels(tool_name: str, data: dict[str, Any], technique_label: str) -> list[dict[str, Any]]:
    if tool_name in _WHEEL_EXCLUDED:
        return []
    charts = data.get("charts")
    if isinstance(charts, dict):  # 节气盘：一年四张（二分二至）
        ordered = sorted(charts.items(), key=lambda kv: _JIEQI_ORDER.index(kv[0]) if kv[0] in _JIEQI_ORDER else 99)
        out = [_sourced(_wheel(item.get("chart"), f"{name}盘"), ("charts", name)) for name, item in ordered
               if isinstance(item, dict) and _is_wheel_chart(item.get("chart"))]
        return [w for w in out if w][:4]
    # 相位：本命类在 data.aspects，卜卦 / 择日把整份原始结果放在 data.raw（同一张盘）。
    aspects = _dig(data, ("aspects", "normalAsp")) or _dig(data, ("raw", "aspects", "normalAsp"))
    if _is_wheel_chart(_dig(data, ("inner", "chart"))) and _is_wheel_chart(_dig(data, ("outer", "chart"))):
        # 合盘双圈：内圈甲方（宫位 + 行星），外圈乙方行星；跨盘相位见正文「A对B相位」，不在图上连线。
        inner, outer = _wheel(data["inner"]["chart"], ""), _wheel(data["outer"]["chart"], "")
        if not (inner and outer):
            return []
        names = [str(_dig(data, (side, "params", "name")) or default) for side, default in (("inner", "甲方"), ("outer", "乙方"))]
        inner["title"] = f"比较盘：内圈 {names[0]} · 外圈 {names[1]}"
        inner["outer_bodies"] = outer["bodies"]
        return [inner]
    direct = _dig(data, ("dirChart", "chart"))
    natal = _dig(data, ("natalChart", "chart"))
    if _is_wheel_chart(direct):
        out = [_sourced(_wheel(direct, _chart_title(technique_label)), ("dirChart",))]
        if _is_wheel_chart(natal):
            out.append(_sourced(_wheel(natal, "本命盘"), ("natalChart",)))
        return [w for w in out if w]
    for path in _WHEEL_PATHS:
        chart = _dig(data, path)
        if _is_wheel_chart(chart):
            plain = tool_name in _WHEEL_NO_HOUSES  # 无宫位体系同样「无相位」：不画相位线
            wheel = _wheel(chart, _chart_title(technique_label) if path[0] != "natalChart" else "本命盘",
                           aspects if path == ("chart",) and not plain else None, houses=not plain)
            return [_sourced(wheel, path[:-1])] if wheel else []
    return []


def _sourced(wheel: dict[str, Any] | None, source: tuple[str, ...]) -> dict[str, Any] | None:
    """记下这张轮取自结果的哪一层（app 原版画法要拿同一层整份去画，reports/app_charts.py）。"""
    if wheel:
        wheel["source"] = list(source)
    return wheel


def _star_text(star: Any) -> str:
    if not isinstance(star, dict) or not star.get("name"):
        return ""
    text = str(star["name"])
    if star.get("starlight"):
        text += str(star["starlight"])
    if star.get("sihua"):
        text += f"·{star['sihua']}"
    return text


def _ziwei(data: dict[str, Any]) -> list[dict[str, Any]]:
    chart = data.get("chart")
    if not isinstance(chart, dict) or not isinstance(chart.get("houses"), list):
        return []
    cells = []
    for house in chart["houses"]:
        if not isinstance(house, dict) or "starsMain" not in house:
            return []
        ganzi = str(house.get("ganzi") or "")
        branch = ganzi[-1:] if ganzi else ""
        if branch not in GRID12_POS:
            return []
        main = [t for t in (_star_text(s) for s in house.get("starsMain") or []) if t]
        assist = [t for t in (_star_text(s) for s in (house.get("starsAssist") or []) + (house.get("starsEvil") or [])) if t]
        others = [str(s.get("name")) for s in (house.get("starsOthersGood") or []) + (house.get("starsOthersBad") or [])
                  if isinstance(s, dict) and s.get("name")]
        direction = house.get("direction") if isinstance(house.get("direction"), list) else []
        foot = " ".join(part for part in (
            str(house.get("phase") or ""),
            f"大限 {direction[0]}–{direction[1]}" if len(direction) == 2 else "",
        ) if part)
        name = str(house.get("name") or "")
        if house.get("isBody"):
            name += "（身）"
        cells.append({
            "branch": branch,
            "title": name,
            "label": ganzi,
            "lines": ["、".join(main) or "（空宫）", "、".join(assist), "、".join(others), foot],
            "emphasis": "main" if house.get("isLife") else "",
        })
    if len(cells) != 12:
        return []
    center = [line for line in (
        " ".join(str(chart.get(k) or "") for k in ("wuxingJuText",)).strip(),
        f"命主 {chart.get('lifeMaster')} · 身主 {chart.get('bodyMaster')}" if chart.get("lifeMaster") else "",
        f"子年斗君 {chart.get('zidou')} · 斗君 {chart.get('doujun')}" if chart.get("zidou") else "",
        str(chart.get("birth") or ""),
    ) if line]
    return [{"kind": "grid12", "title": "紫微命盘", "cells": cells, "center": {"title": "命盘", "lines": center}}]


def _liureng(data: dict[str, Any]) -> list[dict[str, Any]]:
    source = data.get("headless_liureng") if isinstance(data.get("headless_liureng"), dict) else data.get("liureng")
    if not isinstance(source, dict):
        return []
    layout = source.get("layout") if isinstance(source.get("layout"), dict) else {}
    down, up, gods = layout.get("downZi"), layout.get("upZi"), layout.get("houseTianJiang")
    if not (isinstance(down, list) and isinstance(up, list) and isinstance(gods, list) and len(down) == len(up) == len(gods) == 12):
        return []
    cells = []
    for branch, upper, god in zip(down, up, gods):
        if str(branch) not in GRID12_POS:
            return []
        cells.append({"branch": str(branch), "title": str(god), "label": str(upper), "lines": [f"地盘 {branch}"],
                      "emphasis": ""})
    center_lines = []
    ke_columns: list[dict[str, Any]] = []
    ke = source.get("ke")
    raw_ke = ke.get("raw") if isinstance(ke, dict) else ke
    if isinstance(raw_ke, list) and len(raw_ke) == 4 and all(isinstance(k, list) and len(k) >= 3 for k in raw_ke):
        # 四课传统竖格：右起一课，每课自上而下 天将 / 上神（天盘） / 下神（地盘）。
        names = ("一课", "二课", "三课", "四课")
        ke_columns = [{"title": names[i], "lines": [str(k[0]), str(k[1]), str(k[2])]} for i, k in enumerate(raw_ke)][::-1]
    chuan = source.get("sanChuan") if isinstance(source.get("sanChuan"), dict) else {}
    cuang, jiang, qin = chuan.get("cuang"), chuan.get("tianJiang"), chuan.get("liuQin")
    if isinstance(cuang, list) and len(cuang) == 3:
        for i, label in enumerate(("初传", "中传", "末传")):
            parts = [label, str(cuang[i])]
            if isinstance(jiang, list) and i < len(jiang):
                parts.append(str(jiang[i]))
            if isinstance(qin, list) and i < len(qin):
                parts.append(str(qin[i]))
            center_lines.append(" ".join(parts))
    title = str(chuan.get("name") or source.get("panStyleName") or "四课三传")
    return [{"kind": "grid12", "title": "六壬天地盘", "cells": cells,
             "center": {"title": title, "lines": center_lines, "columns": ke_columns}, "cell_style": "liureng"}]


def _qimen(data: dict[str, Any]) -> list[dict[str, Any]]:
    # 只认技法自己的 `data.pan`。三式合一的 data.qimen 与合盘自己的概览对不上（旬首 / 空亡不同，合盘还把「奇门遁甲」段标成未产出），
    # 画出来就是一份自相矛盾的报告（v0.43 第三轮评审）——宁可不画。
    pan = data.get("pan") if isinstance(data.get("pan"), dict) else None
    if pan is None or not isinstance(pan.get("cells"), list):
        return []
    cells = []
    for cell in pan["cells"]:
        if not isinstance(cell, dict) or str(cell.get("palaceName")) not in GRID9_POS:
            return []
        gua = str(cell["palaceName"])
        flags = [label for key, label in (
            ("isZhiFu", "值符"), ("isZhiShi", "值使"), ("hasKongWang", "空亡"), ("isYiMa", "马星"),
            ("hasJiXing", "击刑"), ("hasRuMu", "入墓"), ("hasMenPo", "门迫"),
        ) if cell.get(key)]
        if _QIMEN_GODS.get(str(cell.get("god") or "")) == "值符" or cell.get("god") == "值符":
            flags = [f for f in flags if f != "值符"]  # 八神值符已写在宫里，不再重复标
        if cell.get("isCenter"):
            lines = [f"天盘 {cell.get('tianGan') or ''}　地盘 {cell.get('diGan') or ''}"]
        else:
            god = str(cell.get("god") or "")
            star = str(cell.get("tianXing") or "")
            door = str(cell.get("door") or "")
            lines = [
                _QIMEN_GODS.get(god, god),
                f"{'天' + star if star and not star.startswith('天') else star}　{cell.get('tianGan') or ''}",
                f"{door + '门' if door and not door.endswith('门') else door}　{cell.get('diGan') or ''}",
            ]
        if cell.get("anGan"):
            lines.append(f"暗干 {cell['anGan']}")
        cells.append({"gua": gua, "title": f"{gua}{_GUA_NUMBER[gua]}宫", "lines": lines, "label": "　".join(flags),
                      "emphasis": "main" if cell.get("isZhiFu") or cell.get("isZhiShi") else ""})
    if len(cells) != 9:
        return []
    caption = "　".join(part for part in (
        str(pan.get("juText") or ""),
        f"值符 {pan.get('zhiFu')}" if pan.get("zhiFu") else "",
        f"值使 {pan.get('zhiShi')}" if pan.get("zhiShi") else "",
        f"旬首 {pan.get('xunShou')}" if pan.get("xunShou") else "",
        f"空亡 {pan.get('kongWang')}" if pan.get("kongWang") else "",
    ) if part)
    return [{"kind": "grid9", "title": "奇门盘", "cells": cells, "text": caption,
             "legend": ["每宫自上而下：八神 / 九星 天盘干 / 八门 地盘干"]}]


def _hexagram(data: dict[str, Any]) -> list[dict[str, Any]]:
    """六爻：本卦 / 变卦的爻画。爻画取引擎卦库的 `yao`（自下而上），动爻与六神取引擎 `lines`。"""
    descriptions = data.get("descriptions")
    current, changed = str(data.get("current_code") or ""), str(data.get("changed_code") or "")
    lines = data.get("lines")
    if not (isinstance(descriptions, dict) and isinstance(lines, list) and len(lines) == 6 and current in descriptions):
        return []
    moving = [bool(line.get("change")) for line in lines if isinstance(line, dict)]
    base = descriptions.get(current) if isinstance(descriptions.get(current), dict) else {}
    other = descriptions.get(changed) if isinstance(descriptions.get(changed), dict) else {}
    # 变卦只在「数据里的变卦码」与「本卦 + 动爻」对得上时才画：结果里没有引擎推出的之卦码，changed_code 可能是调用方
    # 另给的、与动爻不符（样例载荷就是这样：动爻得兑为泽，changed_code 却是既济）。对不上就只画本卦，之卦以正文「卦象」为准——
    # 绝不在这里自己翻爻推之卦（铁律 1）。
    consistent = (
        len(moving) == 6 and isinstance(base.get("yao"), list) and isinstance(other.get("yao"), list)
        and len(base["yao"]) == len(other["yao"]) == 6
        and all(bool(a) != bool(b) if m else bool(a) == bool(b) for a, b, m in zip(base["yao"], other["yao"], moving))
    )
    columns = []
    for code, label in ((current, "本卦"), (changed, "变卦")):
        entry = descriptions.get(code)
        if label == "变卦" and not consistent:
            continue
        if not isinstance(entry, dict) or not isinstance(entry.get("yao"), list) or len(entry["yao"]) != 6:
            continue
        columns.append({
            "title": f"{label} · {entry.get('desc') or entry.get('name') or ''}".strip(" ·"),
            "yao": [int(bool(v)) for v in entry["yao"]],
            "moving": [bool(line.get("change")) for line in lines] if label == "本卦" else [False] * 6,
            # 六神不从 data.lines 取：它与引擎「断卦结构」表的六神（按日干起）可以不一致（样例里就不一致），六神以正文为准。
            "lines": [""] * 6,
        })
    if not columns:
        return []
    note = "○ = 动爻（自下而上 初爻 → 上爻）；六神、六亲、世应见下文「断卦结构」" + ("" if len(columns) == 2 else "；之卦见下文「卦象」")
    return [{"kind": "hexagram", "title": "卦象", "columns": columns, "legend": [note]}]


def _section_body(data: dict[str, Any], *titles: str) -> str | None:
    """引擎导出正文里某段的原文（按段名前缀找）；没有这段返回 None——图文对照只在正文真有这份表时才做。"""
    sections = _dig(data, ("export_snapshot", "sections"))
    for section in sections if isinstance(sections, list) else []:
        title = str((section or {}).get("title") or "") if isinstance(section, dict) else ""
        if any(title.startswith(t) for t in titles):
            return str(section.get("body") or "")
    return None


# 太乙十六宫：上游 TaiyiBoardSvg 的环序（午起顺时针）与两层固定环（九宫数 / 十六神）。
TAIYI_RING = ("午", "未", "坤", "申", "酉", "戌", "乾", "亥", "子", "丑", "艮", "寅", "卯", "辰", "巽", "巳")
_TAIYI_NUMBERS = ("二", "七", "六", "一", "八", "三", "四", "九")
_TAIYI_NAMES = ("大威", "天道", "大武", "武德", "太簇", "阴主", "阴德", "大义", "地主", "阳德", "和德", "吕申", "高丛", "太阳",
                "大炅", "大神")


def _taiyi(data: dict[str, Any], whole: dict[str, Any]) -> list[dict[str, Any]]:
    """太乙十六宫盘：每宫的神煞取引擎 palace16（与正文「十六宫标记」同源）；正文在场就逐宫对照。"""
    pan = data.get("pan") if isinstance(data.get("pan"), dict) else data.get("taiyi")
    if not isinstance(pan, dict):
        return []
    rows = pan.get("palace16") if isinstance(pan.get("palace16"), list) else pan.get("palaces")
    if not isinstance(rows, list):
        return []
    items = {str(r.get("palace")): [str(i) for i in r.get("items") or [] if i] for r in rows if isinstance(r, dict)}
    if set(items) - {"中"} != set(TAIYI_RING):
        return []
    body = _section_body(whole, "十六宫标记", "太乙十六宫")
    if body is not None:
        listed = {}
        for line in body.splitlines():
            name, sep, rest = line.partition("：")
            if sep and name.strip() in TAIYI_RING:
                listed[name.strip()] = [x for x in rest.strip().split("、") if x and x != "—"]
        if any(listed.get(name) != items[name] for name in TAIYI_RING):
            return []
    kook = pan.get("kook") if isinstance(pan.get("kook"), dict) else {}
    caption = "　".join(part for part in (
        str(pan.get("methodLabel") or ""),
        f"{kook.get('text')}（{kook.get('year')}）" if kook.get("text") and kook.get("year") else str(kook.get("text") or ""),
        f"太乙数 {pan.get('taiyiNum')}" if pan.get("taiyiNum") is not None else "",
    ) if part)
    calc = "　".join(f"{label} {pan.get(key)}" for key, label in (("homeCal", "主算"), ("awayCal", "客算"), ("setCal", "定算"))
                    if pan.get(key) is not None)
    return [{
        "kind": "taiyi",
        "title": "太乙十六宫盘",
        "palaces": [{"branch": name, "lines": items[name], "emphasis": "main" if "太乙" in items[name] else ""}
                    for name in TAIYI_RING],
        "numbers": list(_TAIYI_NUMBERS),
        "names": list(_TAIYI_NAMES),
        "center": {"title": "五", "lines": ["中宫"]},
        "text": caption,
        "lines": [calc] if calc else [],
        "legend": ["外圈为各宫神煞（引擎十六宫标记），太乙所在宫着色。"],
    }]


# 七政四余：星座 ↔ 地支 / 星次与引擎正文「戌—降娄—白羊座」同一张对照；星名与正文庙旺表同一套（罗计已按所选命名换位）。
_SIGN_IDS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius",
             "Pisces")
_SIGN_BRANCH = dict(zip(_SIGN_IDS, ("戌", "酉", "申", "未", "午", "巳", "辰", "卯", "寅", "丑", "子", "亥")))
_BRANCH_CI = {"戌": "降娄", "酉": "大梁", "申": "实沉", "未": "鹑首", "午": "鹑火", "巳": "鹑尾", "辰": "寿星", "卯": "大火",
              "寅": "析木", "丑": "星纪", "子": "玄枵", "亥": "娵訾"}
_GUOLAO_SIGN_LABELS = dict(zip(_SIGN_IDS, ("白羊", "金牛", "双子", "巨蟹", "狮子", "处女", "天秤", "天蝎", "射手", "摩羯", "水瓶",
                                           "双鱼")))
_GUOLAO_STARS = (
    ("Sun", "日"), ("Moon", "月"), ("Venus", "金"), ("Jupiter", "木"), ("Mercury", "水"), ("Mars", "火"), ("Saturn", "土"),
    ("South Node", "计"), ("North Node", "罗"), ("Purple Clouds", "炁"), ("Dark Moon", "孛"),
    ("Uranus", "天"), ("Neptune", "海"), ("Pluto", "冥"), ("Asc", "升"),
)
_CN_NUMBERS = ("一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一", "十二")


def _table_column(body: str | None, key_col: int, value_col: int) -> dict[str, str]:
    out = {}
    for line in (body or "").splitlines():
        cols = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cols) > max(key_col, value_col) and cols[key_col] and not set(cols[key_col]) <= {"-"}:
            out[cols[key_col]] = cols[value_col]
    return out


def _guolao(data: dict[str, Any], whole: dict[str, Any]) -> list[dict[str, Any]]:
    """七政四余十二宫（地支方盘）：星曜落宫取引擎 sign、宿取引擎 su28、宫次取引擎 house；与正文庙旺表的「曜 → 地支」逐颗对照。"""
    chart = data.get("chart")
    if not _is_wheel_chart(chart):
        return []
    objects = {str(o.get("id")): o for o in chart["objects"] if isinstance(o, dict)}
    house_of = {}
    for house in chart["houses"]:
        house_id = str((house or {}).get("id") or "")
        if house_id.startswith("House") and house_id[5:].isdigit() and house.get("sign") in _SIGN_BRANCH:
            house_of[_SIGN_BRANCH[house["sign"]]] = int(house_id[5:])
    if len(house_of) != 12:
        return []
    by_branch: dict[str, list[str]] = {b: [] for b in _BRANCH_CI}
    placed = {}
    for body_id, label in _GUOLAO_STARS:
        obj = objects.get(body_id)
        branch = _SIGN_BRANCH.get(str((obj or {}).get("sign")))
        if branch is None:
            if body_id in {"Sun", "Moon", "Venus", "Jupiter", "Mercury", "Mars", "Saturn"}:
                return []  # 七政缺一颗：整张不画
            continue
        speed = _num(obj.get("lonspeed"))
        text = label + (f"·{obj['su28']}" if obj.get("su28") else "") + ("(逆)" if speed is not None and speed < 0 else "")
        by_branch[branch].append(text)
        placed[label] = branch
    listed = _table_column(_section_body(whole, "星曜庙旺"), 0, 1)
    if any(label in listed and listed[label] != branch for label, branch in placed.items()):
        return []
    zodiac = {"tropical": "回归黄道", "sidereal": "恒星黄道"}.get(str(chart.get("zodiacal") or "").lower(), "")
    cells = []
    for branch, ci in _BRANCH_CI.items():
        sign = next(s for s, b in _SIGN_BRANCH.items() if b == branch)
        cells.append({"branch": branch, "title": f"{branch}　{ci}",
                      "label": f"{_GUOLAO_SIGN_LABELS[sign]} · 第{house_of[branch]}宫",
                      "lines": ["　".join(by_branch[branch]) or "—"],
                      "emphasis": "main" if placed.get("升") == branch else ""})
    return [{"kind": "grid12", "title": "七政四余十二宫", "cells": cells,
             "center": {"title": "七政四余", "lines": [line for line in (zodiac, "每宫：星曜·所在宿；升 = 上升") if line]}}]


def _qizheng_election(data: dict[str, Any], whole: dict[str, Any]) -> list[dict[str, Any]]:
    """七政择日动盘：星曜取引擎 pan.planets（黄经 → 宫），命度取 pan.lifeDeg；正文「择日动盘」每行的宫逐颗对照。"""
    pan = data.get("pan")
    if not isinstance(pan, dict) or not isinstance(pan.get("planets"), list) or "housesBySystem" not in pan:
        return []
    listed = {}
    for line in (_section_body(whole, "择日动盘") or "").splitlines():
        name, sep, rest = line.partition("：")
        if sep and len(rest) > 2 and rest[2] in _BRANCH_CI:
            listed[name.strip()] = rest[2]
    by_branch: dict[str, list[str]] = {b: [] for b in _BRANCH_CI}
    for planet in pan["planets"]:
        lon = _num((planet or {}).get("lonTropical"))
        label = str((planet or {}).get("label") or "")
        if lon is None or not label:
            return []
        branch = _SIGN_BRANCH[_SIGN_IDS[int(lon % 360 // 30)]]
        if label not in listed or listed[label] != branch:
            return []  # 正文没有这颗、或宫不一致：不画（图只画正文里写着的位置）
        by_branch[branch].append(f"{label} {int(lon % 30)}°" + ("(逆)" if planet.get("retrograde") else ""))
    life = _num(pan.get("lifeDeg"))
    life_branch = _SIGN_BRANCH[_SIGN_IDS[int(life % 360 // 30)]] if life is not None else ""
    life_text = next((line for line in (_section_body(whole, "天象要素") or "").splitlines() if line.startswith("命度：")), "")
    if life_branch and (len(life_text) < 6 or life_text[5] != life_branch):
        life_branch = ""  # 命度与正文（「命度：15戌07」）对不上就不标
    cells = [{"branch": b, "title": f"{b}　{ci}" + ("（命度）" if b == life_branch else ""), "label": "",
              "lines": ["　".join(by_branch[b]) or "—"], "emphasis": "main" if b == life_branch else ""}
             for b, ci in _BRANCH_CI.items()]
    center = [life_text] if life_branch else []
    return [{"kind": "grid12", "title": "七政择日动盘", "cells": cells, "center": {"title": "七政择日", "lines": center}}]


# 南印方盘：星座位置固定（上游 IndiaSouthChart 的 SOUTH_INDIAN_SIGN_GRID，双鱼在左上、顺时针）；上游缺省盘式就是南印。
INDIA_SOUTH_POS = {"Pisces": (0, 0), "Aries": (0, 1), "Taurus": (0, 2), "Gemini": (0, 3), "Aquarius": (1, 0), "Cancer": (1, 3),
                   "Capricorn": (2, 0), "Leo": (2, 3), "Sagittarius": (3, 0), "Scorpio": (3, 1), "Libra": (3, 2), "Virgo": (3, 3)}
_INDIA_BODIES = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "North Node", "South Node", "Uranus", "Neptune",
                 "Pluto")


def _india(data: dict[str, Any]) -> list[dict[str, Any]]:
    """南印方盘：星曜落座取引擎 sign（恒星黄道、所选分盘），宫次取引擎 House 对象；不画西洋轮。"""
    chart = data.get("chart")
    if not _is_wheel_chart(chart):
        return []
    objects = {str(o.get("id")): o for o in chart["objects"] if isinstance(o, dict)}
    house_of = {}
    for house in chart["houses"]:
        house_id = str((house or {}).get("id") or "")
        if house_id.startswith("House") and house_id[5:].isdigit() and house.get("sign") in INDIA_SOUTH_POS:
            house_of[house["sign"]] = int(house_id[5:])
    asc_sign = (objects.get("Asc") or {}).get("sign")
    if len(house_of) != 12 or asc_sign not in INDIA_SOUTH_POS:
        return []
    by_sign: dict[str, list[str]] = {s: [] for s in INDIA_SOUTH_POS}
    for body_id in _INDIA_BODIES:
        obj = objects.get(body_id)
        sign, degree = (obj or {}).get("sign"), _num((obj or {}).get("signlon"))
        if sign not in by_sign or degree is None:
            if body_id in _INDIA_BODIES[:9]:
                return []  # 九曜缺一：整张不画
            continue
        speed = _num(obj.get("lonspeed"))
        by_sign[sign].append(f"{_BODY_LABELS[body_id]} {int(degree)}°" + ("R" if speed is not None and speed < 0 else ""))
    params = data.get("params") if isinstance(data.get("params"), dict) else {}
    varga = params.get("varga") if isinstance(params.get("varga"), dict) else {}
    chart_name = str(varga.get("label") or "D1")
    cells = [{"branch": sign, "title": _SIGN_LABELS[_SIGN_IDS.index(sign)] + ("（上升）" if sign == asc_sign else ""),
              "label": f"第{_CN_NUMBERS[house_of[sign] - 1]}宫", "lines": ["　".join(by_sign[sign]) or "—"],
              "emphasis": "main" if sign == asc_sign else ""} for sign in INDIA_SOUTH_POS]
    center = [line for line in (str(params.get("ayanamsaLabel") or ""), str(params.get("hsysLabel") or "")) if line]
    return [{"kind": "grid12", "layout": "india_south", "title": f"南印方盘 · {chart_name}", "cells": cells,
             "center": {"title": chart_name, "lines": center}, "lines": ["R = 逆行；度数为星座内度数。"]}]


# 量化盘 90° 度盘：因子集与正文「90°中点盘」同一套（行星 / 交点 / 上升天顶 + 八虚星），折叠位 = 黄经对 90° 取余。
_DIAL_IDS = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", "North Node",
             "South Node", "Asc", "MC")
_DIAL_LABELS = {**_BODY_LABELS, "Asc": "上升", "MC": "天顶"}


def _dial90(data: dict[str, Any], whole: dict[str, Any]) -> list[dict[str, Any]]:
    chart = data.get("chart")
    raw = data.get("raw") if isinstance(data.get("raw"), dict) else {}
    tnp = raw.get("tnp") if isinstance(raw.get("tnp"), list) else data.get("tnp")
    if not _is_wheel_chart(chart) or not isinstance(tnp, list):
        return []
    points = []
    for obj in chart["objects"]:
        if isinstance(obj, dict) and obj.get("id") in _DIAL_IDS and _num(obj.get("lon")) is not None:
            points.append({"id": obj["id"], "label": _DIAL_LABELS[obj["id"]], "fold": _num(obj["lon"]) % 360 % 90})
    for item in tnp:
        if isinstance(item, dict) and item.get("id") and _num(item.get("lon")) is not None:
            points.append({"id": str(item["id"]), "label": str(item["id"]), "fold": _num(item["lon"]) % 360 % 90})
    if len(points) < 10:
        return []
    body = _section_body(whole, "90°中点盘")
    if body is not None:
        listed = sorted(round(float(m), 2) for m in (line.rsplit("=", 1)[-1].strip().rstrip("°") for line in body.splitlines()
                                                       if "=" in line) if _num(m) is not None)
        if listed != sorted(round(p["fold"], 2) for p in points):
            return []
    points.sort(key=lambda p: p["fold"])
    return [{"kind": "dial90", "title": "90° 中点盘", "points": points,
             "legend": ["因子折叠到 0–90°（0° 在上、逆时针）；同一指针位上的因子互成 0 / 90 / 180 / 270° 硬相位。"]}]


_ZERI_RETITLE = "（择时盘 {moment}）"

# 只有星阙 app 原版画法才画得出来的盘（skill 没有自绘版）：规格 kind="app"，reports/app_charts.py 配上 app 的 SVG；
# 配不上（旧 runtime 没带 bundle、Node 起不来、HOROSA_APP_CHARTS=0）就整张不出，不留空框。
# 技法 → (app 画法, 图名, 结果里必须在场的键)
_APP_ONLY = {
    "jinkou": ("jinkou", "金口诀盘", ("board_context", "jinkou")),
    "suzhan": ("suzhan", "宿盘", ("chart",)),
    "feigong": ("feigong", "飞宫同心盘", ("feigong",)),
    "michon": ("michon", "回归 / 恒星双黄道", ("raw",)),
    "qizhengkin": ("qizhengkin", "坚七政圆盘", ("raw",)),
    "cetian": ("cetian", "策天紫微盘", ("raw",)),
    "xianqin": ("xianqin", "演禽盘", ("raw",)),
    "bazi_birth": ("bazi", "八字命盘", ("bazi",)),
    "bazi_direct": ("bazi", "八字命盘", ("bazi",)),
    "bazizeri": ("bazi", "八字命盘", ("bazi",)),
    "geomancy": ("geomancy", "护盾方盘", ("reading",)),
    "xiaoliuren": ("xiaoliuren", "小六壬宫盘", ("xiaoliuren",)),
    "xiaochengtu": ("xiaochengtu", "洛书九宫", ("xiaochengtu",)),
    "guice": ("guice", "皇极轨策", ("guice",)),
    "lingqi": ("lingqi", "灵棋盘", ("counts",)),
    "wuzhao": ("wuzhao", "五兆兆图", ("raw",)),
    "yizhangjing": ("yizhangjing", "一掌经十二宫盘", ("yizhangjing",)),
    "tongshefa": ("tongshefa", "统摄法三象", ("tongshefa",)),
    "acg": ("acg", "天文地图（行星线）", ("acg",)),
    # 河洛：app 中栏的信息板（HeLuoMain.renderCenter）；盘上的纳音 / chartExtras 由 core-js 同一次调用放在 board_context
    "heluo": ("heluo", "河洛理数", (("heluo", "board_context"),)),
    "tarot": ("tarot", "塔罗牌阵", ("board_context",)),
}
# app 的一块长板按它自己的卡分成几张图（河洛中栏整块约 760 × 2400 px，一张图排进一页就小得没法读）：技法 → ((部分, 图名), …)
_APP_ONLY_PARTS = {
    "heluo": (("detail", "河洛起卦详情"), ("xian", "先天卦"), ("hou", "后天卦"), ("daxian", "河洛大限")),
}


def _has(data: dict[str, Any], key: str | tuple[str, ...]) -> bool:
    for part in (key,) if isinstance(key, str) else key:
        if not isinstance(data, dict):
            return False
        data = data.get(part)
    return bool(data)


def _app_only(tool_name: str, data: dict[str, Any]) -> list[dict[str, Any]]:
    entry = _APP_ONLY.get(tool_name)
    if data.get("pan_moment") and isinstance(data.get("base"), dict):
        data = data["base"]  # 择日：画选中时刻那一盘（与其他择日盘图同一来源）
    if not entry or not all(_has(data, key) for key in entry[2]):
        return []
    parts = _APP_ONLY_PARTS.get(tool_name)
    if parts:
        return [{"kind": "app", "app_kind": entry[0], "title": title, "app_options": {"part": part}} for part, title in parts]
    return [{"kind": "app", "app_kind": entry[0], "title": entry[1]}]


def _declination_ladder(data: dict[str, Any], figures: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """赤纬推运：app 页（ProgMethodPanel mode=declination）画的是赤纬图（AstroDeclinationLadder），不是星盘。数据全在结果里
    （raw.natalDeclinations + methods 里所选推运法——页面缺省 secondary——的 declinations / parallels）。只有 app 画法：
    画出来就换下原来的本命轮，画不出就留着它并说明（reports/aux_charts.settle，`aux` / `aux_superseded` 同补算盘一套）。"""
    natal = _dig(data, ("raw", "natalDeclinations"))
    methods = [m for m in data.get("methods") or [] if isinstance(m, dict)]
    method = next((m for m in methods if m.get("method") == "secondary"), methods[0] if methods else None)
    if not isinstance(natal, list) or not natal or not isinstance(method, dict) or not isinstance(method.get("declinations"), list):
        return figures
    ladder = {"kind": "app", "app_kind": "declination_ladder", "title": "赤纬图（本命 / 次限推运）", "aux": True}
    return [ladder, *({**figure, "aux_superseded": True} for figure in figures)]


def extract_figures(tool_name: str, data: Any, technique_label: str = "") -> list[dict[str, Any]]:
    """返回这次结果能画的盘图规格（可能为空）。任何一种取不全就整张不画——画一张缺宫的盘比不画更糟。

    择日结果（有 pan_moment）：data.base 是选中时刻那一盘的完整技法结果，正文也带着它的各段，于是照技法本身的盘式画，
    标题加「择时盘 时刻」。"""
    if not isinstance(data, dict):
        return []
    moment = str(data.get("pan_moment") or "")
    source = data["base"] if moment and isinstance(data.get("base"), dict) else data
    extractors: list[Any] = [_ziwei, _qimen, _liureng, _hexagram, lambda d: _taiyi(d, data),
                             lambda d: _qizheng_election(d, data)]
    if tool_name in {"guolao_chart", "qizhengzeri"}:
        extractors.append(lambda d: _guolao(d, data))
    if tool_name in {"india_chart", "indiazeri"}:
        extractors.append(_india)
    figures: list[dict[str, Any]] = []
    for extractor in extractors:
        try:
            figures.extend(extractor(source))
        except (TypeError, ValueError, KeyError, IndexError, StopIteration):
            continue
    if not figures:
        try:
            figures.extend(_wheels(tool_name, source, technique_label or "星"))
        except (TypeError, ValueError, KeyError, IndexError):
            pass
    if tool_name == "germany":
        try:
            figures.extend(_dial90(source, data))
        except (TypeError, ValueError, KeyError, IndexError):
            pass
    if not figures:
        figures.extend(_app_only(tool_name, source))
    if tool_name == "jaynesprog":
        figures = _declination_ladder(source, figures)
    if moment:
        for figure in figures:
            figure["title"] = f"{figure.get('title') or ''}{_ZERI_RETITLE.format(moment=moment)}"
    return figures


# ───────────────────────────── PDF 绘制 ─────────────────────────────

_ELEMENT_FILLS = ("#fbe9e1", "#eef3e2", "#eaf1f8", "#e6f1ef")  # 火 土 风 水（白羊起，四象循环）
_ASPECT_COLORS = {60: "#2b6cb0", 120: "#2f855a", 90: "#c53030", 180: "#c53030"}


def _spread(angles: list[float], min_gap: float) -> list[float]:
    """标签防重叠：输入按黄经升序，输出同序的显示角，相邻至少 min_gap 度、先后次序不变（只挪标签，刻度仍在真实黄经）。

    做法：从最大空档处把圆剪开拉直，相邻太近的并成一簇，簇以原位置均值为中心等距排开；并到不再相撞为止。
    """
    n = len(angles)
    if n < 2:
        return list(angles)
    min_gap = min(min_gap, 360 / n * 0.95)
    gaps = [((angles[(i + 1) % n] - angles[i]) % 360, i) for i in range(n)]
    cut = max(gaps)[1]  # 在 cut 与 cut+1 之间剪开
    order = [(cut + 1 + k) % n for k in range(n)]
    base = angles[order[0]]
    linear = [base + (angles[i] - base) % 360 for i in order]
    groups: list[list[int]] = [[k] for k in range(n)]

    def placed(group: list[int]) -> list[float]:
        center = sum(linear[k] for k in group) / len(group)
        return [center + (j - (len(group) - 1) / 2) * min_gap for j in range(len(group))]

    merged = True
    while merged:
        merged = False
        for g in range(len(groups) - 1):
            if placed(groups[g + 1])[0] - placed(groups[g])[-1] < min_gap - 1e-9:
                groups[g:g + 2] = [groups[g] + groups[g + 1]]
                merged = True
                break
    shown = [0.0] * n
    for group in groups:
        for k, value in zip(group, placed(group)):
            shown[order[k]] = value % 360
    return shown


def wheel_drawing(spec: dict[str, Any], size: float, font: str, bold_font: str, colors: Any) -> Any:
    """星盘轮（reportlab Drawing；PDF 直接嵌矢量，DOCX 经 drawing_to_png 转位图）。字号下限 7 pt，四周留轴标签的位置。"""
    from reportlab.graphics.shapes import Circle, Drawing, Line, String, Wedge

    drawing = Drawing(size, size)
    cx = cy = size / 2
    r_frame = size / 2 - 16  # 外圈留 16 pt 给「上升 / 天顶」标签，不出图框、不压到相邻元素
    outer_bodies = spec.get("outer_bodies") or []
    r_out = r_frame * 0.8 if outer_bodies else r_frame  # 双圈：星座环往里收，最外一圈留给乙方行星
    r_sign = r_out * 0.85
    r_house = r_out * 0.75
    r_body = r_out * 0.58
    r_core = r_out * 0.38
    small = max(7.0, size * 0.021)
    ink = colors.HexColor("#14211f")
    muted = colors.HexColor("#66706d")
    rule = colors.HexColor("#9fb0aa")
    teal = colors.HexColor("#0f766e")
    with_houses = spec.get("houses", True) is not False
    asc = spec["axes"][0]["lon"] if with_houses else 0.0  # 无宫体系：牡羊 0° 放左侧

    def angle(lon: float) -> float:
        return 180 + (lon - asc)

    def point(lon: float, radius: float) -> tuple[float, float]:
        a = math.radians(angle(lon))
        return cx + radius * math.cos(a), cy + radius * math.sin(a)

    for index, sign in enumerate(spec["signs"]):
        start = angle(index * 30)
        drawing.add(Wedge(cx, cy, r_out, start, start + 30, radius1=r_sign,
                          fillColor=colors.HexColor(_ELEMENT_FILLS[index % 4]), strokeColor=rule, strokeWidth=0.5))
        x, y = point(index * 30 + 15, (r_out + r_sign) / 2)
        drawing.add(String(x, y - small * 0.36, sign["label"], fontName=font, fontSize=max(small, size * 0.026), fillColor=ink,
                           textAnchor="middle"))
    drawing.add(Circle(cx, cy, r_sign, fillColor=colors.white, strokeColor=rule, strokeWidth=0.5))
    if with_houses:
        drawing.add(Circle(cx, cy, r_house, fillColor=None, strokeColor=rule, strokeWidth=0.4))
    drawing.add(Circle(cx, cy, r_core, fillColor=colors.HexColor("#fbfaf5"), strokeColor=rule, strokeWidth=0.5))
    if with_houses:
        cusps = spec["cusps"]
        for index, lon in enumerate(cusps):
            x1, y1 = point(lon, r_sign)
            x2, y2 = point(lon, r_house)
            drawing.add(Line(x1, y1, x2, y2, strokeColor=rule, strokeWidth=0.5))
            x1, y1 = point(lon, r_core)
            x2, y2 = point(lon, r_core * 0.92)
            drawing.add(Line(x1, y1, x2, y2, strokeColor=rule, strokeWidth=0.5))
            span = (cusps[(index + 1) % 12] - lon) % 360
            x, y = point(lon + span / 2, (r_sign + r_house) / 2)
            drawing.add(String(x, y - small * 0.36, str(index + 1), fontName=font, fontSize=small, fillColor=muted,
                               textAnchor="middle"))
        for axis in spec["axes"]:
            for lon, text in ((axis["lon"], axis["label"]), ((axis["lon"] + 180) % 360, None)):
                # 轴线只画在星座环与宫位环里（不穿过行星标签带），标签在圈外。
                # 双圈时轴线不穿过乙方行星圈（会压字）：圈内画到星座环外沿，圈外只留一小段指向标签。
                for start, end in (((r_out, r_house), (r_frame, r_frame + 2)) if outer_bodies else ((r_frame + 2, r_house),)):
                    x1, y1 = point(lon, start)
                    x2, y2 = point(lon, end)
                    drawing.add(Line(x1, y1, x2, y2, strokeColor=teal, strokeWidth=1.4))
                if text:
                    x, y = point(lon, r_frame + 9)
                    drawing.add(String(x, y - small * 0.36, text, fontName=bold_font, fontSize=small, fillColor=teal,
                                       textAnchor="middle"))
    bodies = sorted(spec["bodies"], key=lambda b: b["lon"])
    # 标签间隔按「星名 + 度数」两行的高度折成角度：盘侧边的标签是上下叠的，间隔小于这个高度就会压字（小图尤甚）。
    glyph = max(small + 1, size * 0.032)
    label_radius = r_body + r_out * 0.03
    shown = _spread([b["lon"] for b in bodies], max(10.0, math.degrees((glyph + small + 6) / label_radius)))
    inner_edge = r_house if with_houses else r_sign
    position = {}
    for body, display in zip(bodies, shown):
        tx1, ty1 = point(body["lon"], inner_edge)
        tx2, ty2 = point(body["lon"], inner_edge - 4)
        drawing.add(Line(tx1, ty1, tx2, ty2, strokeColor=ink, strokeWidth=0.9))
        if abs(((display - body["lon"] + 180) % 360) - 180) > 1.5:  # 标签被挪开了：细线连回真实位置
            lx, ly = point(display, r_body + r_out * 0.1)
            drawing.add(Line(tx2, ty2, lx, ly, strokeColor=colors.HexColor("#b8c4bf"), strokeWidth=0.4))
        x, y = point(display, label_radius)
        drawing.add(String(x, y, body["label"], fontName=bold_font, fontSize=glyph, fillColor=ink, textAnchor="middle"))
        # 度数（及逆行 R）紧贴在星名正下方：不管在盘的哪一侧，读者都知道它属于哪颗星（此前沿径线放在内侧，左下半盘看着像邻星的）。
        degree = f"{int(body['lon'] % 30)}°" + ("R" if body.get("retro") else "")
        drawing.add(String(x, y - small - 1, degree, fontName=font, fontSize=small,
                           fillColor=colors.HexColor("#c53030") if body.get("retro") else muted, textAnchor="middle"))
        position[body["id"]] = point(body["lon"], r_core)
    if outer_bodies:  # 乙方行星：星座环外的一圈，刻度从星座环外沿往外，标签与度数排在圈里
        drawing.add(Circle(cx, cy, r_frame, fillColor=None, strokeColor=rule, strokeWidth=0.5))
        ordered = sorted(outer_bodies, key=lambda b: b["lon"])
        band = (r_out + r_frame) / 2
        outer_glyph = min(glyph, (r_frame - r_out) * 0.42)
        spread = _spread([b["lon"] for b in ordered], max(9.0, math.degrees((outer_glyph + small + 6) / band)))
        for body, display in zip(ordered, spread):
            tx1, ty1 = point(body["lon"], r_out)
            tx2, ty2 = point(body["lon"], r_out + 3)
            drawing.add(Line(tx1, ty1, tx2, ty2, strokeColor=colors.HexColor("#7b341e"), strokeWidth=0.9))
            if abs(((display - body["lon"] + 180) % 360) - 180) > 1.5:
                lx, ly = point(display, band - small * 1.4)
                drawing.add(Line(tx2, ty2, lx, ly, strokeColor=colors.HexColor("#d9c2b5"), strokeWidth=0.4))
            x, y = point(display, band)  # 星名在上、度数在下，两行合起来以圈心线居中
            drawing.add(String(x, y + 1, body["label"], fontName=bold_font, fontSize=outer_glyph,
                               fillColor=colors.HexColor("#7b341e"), textAnchor="middle"))
            degree = f"{int(body['lon'] % 30)}°" + ("R" if body.get("retro") else "")
            drawing.add(String(x, y - small * 0.95, degree, fontName=font, fontSize=small * 0.9,
                               fillColor=colors.HexColor("#c53030") if body.get("retro") else muted, textAnchor="middle"))
    for aspect in spec.get("aspects") or []:
        a, b = position.get(aspect["a"]), position.get(aspect["b"])
        if a and b:
            drawing.add(Line(a[0], a[1], b[0], b[1], strokeColor=colors.HexColor(_ASPECT_COLORS.get(aspect["asp"], "#999999")),
                             strokeWidth=0.6, strokeOpacity=0.75))
    return drawing


def hexagram_drawing(spec: dict[str, Any], width: float, font: str, bold_font: str, colors: Any) -> Any:
    """本卦 / 变卦爻画：阳爻一整条、阴爻断开，动爻右侧标 ○，左侧六神。自上而下画上爻 → 初爻。"""
    from reportlab.graphics.shapes import Circle, Drawing, Rect, String

    columns = spec["columns"]
    bar_w, bar_h, gap = 92.0, 9.0, 9.0
    col_w = 200.0
    height = 6 * (bar_h + gap) + 26
    drawing = Drawing(min(width, col_w * len(columns)), height)
    ink = colors.HexColor("#14211f")
    for c, column in enumerate(columns):
        x0 = c * col_w + 52
        drawing.add(String(x0 + bar_w / 2, height - 12, column["title"], fontName=bold_font, fontSize=9.5, fillColor=ink,
                           textAnchor="middle"))
        for i in range(6):  # i = 0 是初爻（最下）
            y = (bar_h + gap) * i + 4
            if column["yao"][i]:
                drawing.add(Rect(x0, y, bar_w, bar_h, fillColor=ink, strokeColor=None))
            else:
                half = (bar_w - 14) / 2
                drawing.add(Rect(x0, y, half, bar_h, fillColor=ink, strokeColor=None))
                drawing.add(Rect(x0 + bar_w - half, y, half, bar_h, fillColor=ink, strokeColor=None))
            god = column["lines"][i]
            if god:
                drawing.add(String(x0 - 8, y + 1.5, god, fontName=font, fontSize=8, fillColor=colors.HexColor("#66706d"),
                                   textAnchor="end"))
            if column["moving"][i]:
                drawing.add(Circle(x0 + bar_w + 11, y + bar_h / 2, 3.6, fillColor=None,
                                   strokeColor=colors.HexColor("#c53030"), strokeWidth=1.2))
    return drawing


def taiyi_drawing(spec: dict[str, Any], size: float, font: str, bold_font: str, colors: Any) -> Any:
    """太乙十六宫盘，照上游 TaiyiBoardSvg 的五环：中宫 / 八宫数 / 十六宫名 / 十六神 / 各宫神煞；午在正上、顺时针。"""
    from reportlab.graphics.shapes import Circle, Drawing, Line, String, Wedge

    drawing = Drawing(size, size)
    cx = cy = size / 2
    r4 = size / 2 - 4
    r0, r1, r2, r3 = (r4 * k for k in (78 / 304, 124 / 304, 172 / 304, 222 / 304))  # 上游各环半径的比例
    ink = colors.HexColor("#14211f")
    rule = colors.HexColor("#9fb0aa")

    def point(angle: float, radius: float) -> tuple[float, float]:
        a = math.radians(angle)
        return cx + radius * math.cos(a), cy + radius * math.sin(a)

    def label(text: str, angle: float, radius: float, font_size: float, name: str = font) -> None:
        x, y = point(angle, radius)
        drawing.add(String(x, y - font_size * 0.36, text, fontName=name, fontSize=font_size, fillColor=ink, textAnchor="middle"))

    for index, palace in enumerate(spec["palaces"]):
        if palace.get("emphasis"):
            middle = 90 - index * 22.5
            drawing.add(Wedge(cx, cy, r4, middle - 11.25, middle + 11.25, radius1=r1, fillColor=colors.HexColor("#e6f1ef"),
                              strokeColor=None))
    for radius, width in ((r0, 1.4), (r1, 1.0), (r2, 1.0), (r3, 1.0), (r4, 1.4)):
        drawing.add(Circle(cx, cy, radius, fillColor=None, strokeColor=rule if width < 1.2 else ink, strokeWidth=width))
    for k in range(8):
        x1, y1 = point(112.5 - k * 45, r0)
        x2, y2 = point(112.5 - k * 45, r1)
        drawing.add(Line(x1, y1, x2, y2, strokeColor=rule, strokeWidth=0.8))
    for k in range(16):
        x1, y1 = point(101.25 - k * 22.5, r1)
        x2, y2 = point(101.25 - k * 22.5, r4)
        drawing.add(Line(x1, y1, x2, y2, strokeColor=rule, strokeWidth=0.8))
    center = spec.get("center") or {}
    label(str(center.get("title") or ""), 90, r0 * 0.18, r0 * 0.5, bold_font)
    for j, line in enumerate(center.get("lines") or []):
        label(str(line), -90, r0 * (0.42 + 0.3 * j), r0 * 0.24)
    for k, text in enumerate(spec.get("numbers") or []):
        label(str(text), 90 - k * 45, (r0 + r1) / 2, (r1 - r0) * 0.5, bold_font)
    names = spec.get("names") or []
    item_size = max(7.0, (r4 - r3) * 0.17)
    for index, palace in enumerate(spec["palaces"]):
        angle = 90 - index * 22.5
        label(str(palace.get("title") or palace["branch"]), angle, (r1 + r2) / 2, (r2 - r1) * 0.48, bold_font)
        if index < len(names):
            label(str(names[index]), angle, (r2 + r3) / 2, max(7.0, (r3 - r2) * 0.3))
        lines = [str(x) for x in palace.get("lines") or []]
        step = item_size * 1.18
        for j, text in enumerate(lines):
            offset = ((len(lines) - 1) / 2 - j) * step
            x, y = point(angle, (r3 + r4) / 2)
            drawing.add(String(x, y + offset - item_size * 0.36, text, fontName=bold_font if text == "太乙" else font,
                               fontSize=item_size, fillColor=colors.HexColor("#0f766e") if text == "太乙" else ink,
                               textAnchor="middle"))
    return drawing


def dial90_drawing(spec: dict[str, Any], size: float, font: str, bold_font: str, colors: Any) -> Any:
    """90° 度盘：0° 在正上、逆时针（上游 UranianDial 的方向），每 1° 一短刻、5° 一长刻；因子刻在外圈、标签往里排开。"""
    from reportlab.graphics.shapes import Circle, Drawing, Line, String

    drawing = Drawing(size, size)
    cx = cy = size / 2
    radius = size / 2 - 6
    ink = colors.HexColor("#14211f")
    muted = colors.HexColor("#66706d")
    rule = colors.HexColor("#9fb0aa")
    small = max(7.0, size * 0.02)

    def point(display: float, r: float) -> tuple[float, float]:
        a = math.radians(display)
        return cx - r * math.sin(a), cy + r * math.cos(a)

    drawing.add(Circle(cx, cy, radius, fillColor=colors.HexColor("#fbfaf5"), strokeColor=ink, strokeWidth=1.0))
    drawing.add(Circle(cx, cy, radius * 0.2, fillColor=None, strokeColor=rule, strokeWidth=0.5))
    for degree in range(90):
        long_tick = degree % 5 == 0
        x1, y1 = point(degree * 4, radius)
        x2, y2 = point(degree * 4, radius - (8 if long_tick else 4))
        drawing.add(Line(x1, y1, x2, y2, strokeColor=ink if long_tick else rule, strokeWidth=0.7 if long_tick else 0.4))
        if long_tick:
            x, y = point(degree * 4, radius - 15)
            drawing.add(String(x, y - small * 0.36, str(degree), fontName=font, fontSize=small, fillColor=muted, textAnchor="middle"))
    x1, y1 = point(0, radius * 0.2)
    x2, y2 = point(0, radius - 20)
    drawing.add(Line(x1, y1, x2, y2, strokeColor=colors.HexColor("#0f766e"), strokeWidth=1.0))
    points = sorted(spec["points"], key=lambda p: p["fold"])
    glyph = max(small + 0.5, size * 0.024)
    label_radius = radius * 0.66
    shown = _spread([p["fold"] * 4 for p in points], max(8.0, math.degrees((glyph + small + 4) / label_radius)))
    for item, display in zip(points, shown):
        actual = item["fold"] * 4
        tx1, ty1 = point(actual, radius - 20)
        tx2, ty2 = point(actual, radius - 26)
        drawing.add(Line(tx1, ty1, tx2, ty2, strokeColor=ink, strokeWidth=0.9))
        lx, ly = point(display, label_radius + glyph)
        drawing.add(Line(tx2, ty2, lx, ly, strokeColor=colors.HexColor("#b8c4bf"), strokeWidth=0.4))
        x, y = point(display, label_radius)
        tnp = item["id"] not in _DIAL_LABELS
        drawing.add(String(x, y, item["label"], fontName=font if tnp else bold_font, fontSize=glyph * (0.78 if tnp else 1),
                           fillColor=colors.HexColor("#7b341e") if tnp else ink, textAnchor="middle"))
        drawing.add(String(x, y - small - 1, f"{item['fold']:.1f}°", fontName=font, fontSize=small, fillColor=muted,
                           textAnchor="middle"))
    return drawing


# 画成矢量图（PDF 嵌矢量、DOCX 经 drawing_to_png 转位图）的盘图种类；其余（grid12 / grid9）画成表格——
# 除非这张配上了星阙 app 原版的图（`app_svg`，见 reports/app_charts.py），那就一律画 app 的图。
DRAWN_KINDS = frozenset({"wheel", "hexagram", "taiyi", "dial90"})


def is_drawn(spec: dict[str, Any]) -> bool:
    return bool(spec.get("app_svg")) or spec.get("kind") in DRAWN_KINDS


def figure_drawing(spec: dict[str, Any], width: float, font: str, bold_font: str, colors: Any) -> Any:
    if spec.get("app_svg"):
        from horosa_skill.reports.app_charts import svg_drawing

        problems: list[str] = []
        drawing = svg_drawing(str(spec["app_svg"]), width, text_font=font, bold_font=bold_font, problems=problems)
        if drawing is not None:
            return drawing
        spec["renderer"], spec["renderer_note"] = "builtin", f"app svg could not be converted: {'; '.join(problems)}"
        spec.pop("app_svg", None)
    kind = spec.get("kind")
    if kind not in DRAWN_KINDS:
        return None  # 格子盘：调用方画表格
    if kind == "hexagram":
        return hexagram_drawing(spec, width, font, bold_font, colors)
    if kind == "taiyi":
        return taiyi_drawing(spec, width, font, bold_font, colors)
    if kind == "dial90":
        return dial90_drawing(spec, width, font, bold_font, colors)
    return wheel_drawing(spec, width, font, bold_font, colors)


def figure_notes(spec: dict[str, Any], t: Any) -> list[str]:
    """图题下的说明行（PDF 与 DOCX 同一份）：图例 + 规格里的 text / lines。"""
    notes: list[str] = []
    if spec.get("kind") == "wheel" and spec.get("ring_note"):
        # 出报告时补算的推运双盘（reports/aux_charts.py）：圈层说明随技法，不是合盘的「甲方 / 乙方」
        notes.append(str(spec["ring_note"]) + ("" if spec.get("app_svg") else t("R = 逆行。")))
    elif spec.get("kind") == "wheel" and spec.get("app_svg"):
        # app 的图用 app 自己的配色与逆行符号（℞）：只留结构说明，不留自绘轮的配色图例
        if spec.get("outer_bodies"):
            notes.append(t("内圈为甲方宫位与行星，外圈为乙方行星；跨盘相位见正文「A对B相位」。"))
    elif spec.get("kind") == "wheel":
        if spec.get("outer_bodies"):
            notes.append(t("内圈为甲方宫位与行星，外圈为乙方行星；跨盘相位见正文「A对B相位」；R = 逆行。"))
        elif spec.get("aspects"):
            notes.append(t("内圈连线为引擎给出的相位：蓝 = 六合，绿 = 三分，红 = 刑 / 冲；R = 逆行。"))
        elif any(b.get("retro") for b in spec.get("bodies") or []):
            notes.append(t("R = 逆行。"))
    # legend = 自绘图的画法说明（哪个位置是什么、什么记号表示什么）；换成 app 的画法后不再成立，只在自绘图下印
    for line in [spec.get("text"), *(spec.get("lines") or []), *([] if spec.get("app_svg") else (spec.get("legend") or []))]:
        if line:
            notes.append(str(line))
    return notes


def grid_position(spec: dict[str, Any], cell: dict[str, Any]) -> tuple[int, int] | None:
    """格子盘每格的（行, 列）：十二宫按地支（南印方盘按星座）、九宫按卦。"""
    if spec.get("kind") == "grid9":
        return GRID9_POS.get(str(cell.get("gua")))
    table = INDIA_SOUTH_POS if spec.get("layout") == "india_south" else GRID12_POS
    return table.get(str(cell.get("branch")))



# 带标签 PDF 时由 pdf_flowables 设：盘图里的表一律走它（版式表：底色 / 框线标 Artifact）。ContextVar = 并发渲染互不串。
_TABLE_FACTORY: ContextVar[Any] = ContextVar("horosa_pdf_table_factory", default=None)


def _table(*args: Any, **kwargs: Any) -> Any:
    factory = _TABLE_FACTORY.get()
    if factory is None:
        from reportlab.platypus import Table as factory
    return factory(*args, **kwargs)


def _alt(spec: dict[str, Any], t: Any) -> str:
    """盘图的替代文字：图名 + 图例说明（只描述盘的结构，不做解读）。"""
    return "；".join(str(n) for n in [spec.get("title"), *figure_notes(spec, t)] if n)[:1000]


def pdf_flowables(figures: list[dict[str, Any]], *, content_width: float, font: str, bold_font: str,
                  styles: dict[str, Any], colors: Any, paragraph: Any, esc: Any, t: Any,
                  table: Any = None, figure: Any = None) -> list[Any]:
    """盘图 → flowable 列表（每张：图 + 图题）。styles 需含 cell / cell_muted / cell_strong / cell_title / cell_big / center* / caption。

    table / figure：带标签 PDF 的钩子（reports/pdf_tagging.py）——table 造版式表（底色与框线标 Artifact），
    figure(drawing, alt) 把矢量图包成带替代文字的 Figure。不给就是普通 reportlab 对象。"""
    token = _TABLE_FACTORY.set(table)
    try:
        return _pdf_flowables(figures, content_width=content_width, font=font, bold_font=bold_font, styles=styles,
                              colors=colors, paragraph=paragraph, esc=esc, t=t, figure=figure or (lambda d, alt: d))
    finally:
        _TABLE_FACTORY.reset(token)


_APP_FIGURE_MAX_HEIGHT = 600.0  # pt：高盘（三式 / 轨策 / 五兆）按宽排会超过一页剩余高度，标题孤零零留在上一页


def _app_figure_width(spec: dict[str, Any], width: float) -> float:
    """按 app SVG 的宽高比收窄，使图高不超过 _APP_FIGURE_MAX_HEIGHT（标题与图能落在同一页）。"""
    match = re.search(r'<svg\b[^>]*?\swidth="([\d.]+)"[^>]*?\sheight="([\d.]+)"', str(spec.get("app_svg") or "")[:600])
    if not match or float(match.group(1)) <= 0:
        return width
    aspect = float(match.group(2)) / float(match.group(1))
    return min(width, _APP_FIGURE_MAX_HEIGHT / aspect) if aspect > 0 else width


def _pdf_flowables(figures: list[dict[str, Any]], *, content_width: float, font: str, bold_font: str,
                   styles: dict[str, Any], colors: Any, paragraph: Any, esc: Any, t: Any, figure: Any) -> list[Any]:
    from reportlab.platypus import KeepTogether, Spacer, TableStyle

    out: list[Any] = []
    wheels = [f for f in figures if f.get("kind") == "wheel"]
    # 一张：大图独占一行。多张（返照 + 本命、四季节气盘）：两张一排——轴标签留在各自图框里（wheel_drawing 外圈留白）、字号有下限，
    # 不再一张一页留半页空白（v0.43 第三轮评审）。
    per_row = 1 if len(wheels) == 1 else 2
    size = min(content_width * 0.74, 400.0) if per_row == 1 else content_width / 2 - 6
    for i in range(0, len(wheels), per_row):
        chunk = wheels[i:i + per_row]
        cells = [[figure(figure_drawing(w, size, font, bold_font, colors), _alt(w, t)) for w in chunk] + [""] * (per_row - len(chunk)),
                 [paragraph(esc(w.get("title") or ""), styles["caption"]) for w in chunk] + [""] * (per_row - len(chunk))]
        block = [_table(cells, colWidths=[content_width / per_row] * per_row,
                       style=TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                         ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))]
        notes = list(dict.fromkeys(note for w in chunk for note in figure_notes(w, t)))  # 两张同图例只写一次
        block += [paragraph(esc(note), styles["caption"]) for note in notes]
        block.append(Spacer(1, 10))
        out.append(KeepTogether(block))
    for spec in figures:
        kind = spec.get("kind")
        app_drawing = None
        if kind != "wheel" and spec.get("app_svg"):
            app_drawing = figure_drawing(spec, _app_figure_width(spec, min(content_width, 470.0)), font, bold_font, colors)
        if app_drawing is not None:
            block = [_table([[figure(app_drawing, _alt(spec, t))]], colWidths=[content_width],
                            style=TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER")]))]
            for line in [*figure_notes(spec, t), spec.get("title")]:
                if line:
                    block.append(paragraph(esc(str(line)), styles["caption"]))
            block.append(Spacer(1, 10))
            out.append(KeepTogether(block))
        elif kind == "grid12":
            out.append(KeepTogether([_grid12(spec, content_width, styles, colors, paragraph, esc),
                                     *[paragraph(esc(line), styles["caption"]) for line in figure_notes(spec, t)],
                                     paragraph(esc(spec.get("title") or ""), styles["caption"]), Spacer(1, 10)]))
        elif kind == "grid9":
            block = [_grid9(spec, content_width, styles, colors, paragraph, esc)]
            for line in [*figure_notes(spec, t), spec.get("title")]:  # 含 legend（自绘九宫的画法说明）
                if line:
                    block.append(paragraph(esc(str(line)), styles["caption"]))
            block.append(Spacer(1, 10))
            out.append(KeepTogether(block))
        elif kind in DRAWN_KINDS - {"wheel"}:
            width = content_width if kind == "hexagram" else min(content_width * 0.8, 420.0)
            block = [_table([[figure(figure_drawing(spec, width, font, bold_font, colors), _alt(spec, t))]],
                            colWidths=[content_width], style=TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER")]))]
            for line in [*figure_notes(spec, t), spec.get("title")]:
                if line:
                    block.append(paragraph(esc(str(line)), styles["caption"]))
            block.append(Spacer(1, 10))
            out.append(KeepTogether(block))
    return out


def _cell_paragraphs(cell: dict[str, Any], styles: dict[str, Any], paragraph: Any, esc: Any, *, liureng: bool) -> list[Any]:
    if liureng:
        return [paragraph(esc(cell.get("title") or ""), styles["cell"]),
                paragraph(esc(cell.get("label") or ""), styles["cell_big"]),
                *[paragraph(esc(line), styles["cell_muted"]) for line in cell.get("lines") or [] if str(line).strip()]]
    head = esc(cell.get("title") or "")
    if cell.get("label"):
        head += f'　<font color="#66706d">{esc(cell["label"])}</font>'
    lines = [line for line in cell.get("lines") or [] if str(line).strip()]
    out = [paragraph(head, styles["cell_title"])]
    if lines:
        out.append(paragraph(esc(lines[0]), styles["cell_strong"]))
        out += [paragraph(esc(line), styles["cell"] if i < len(lines) - 2 else styles["cell_muted"])
                for i, line in enumerate(lines[1:])]
    return out


def _center_paragraphs(center: dict[str, Any], width: float, styles: dict[str, Any], colors: Any, paragraph: Any, esc: Any) -> list[Any]:
    from reportlab.platypus import Spacer, TableStyle

    out = [paragraph(esc(center.get("title") or ""), styles["center_title"])]
    columns = center.get("columns") or []
    if columns:  # 六壬四课竖格（右起一课）
        rows = [[paragraph(esc(col.get("title") or ""), styles["cell_muted"]) for col in columns]]
        for r in range(3):
            style = styles["cell_strong"] if r == 1 else styles["cell"]
            rows.append([paragraph(esc((col.get("lines") or ["", "", ""])[r]), style) for col in columns])
        out.append(_table(rows, colWidths=[width * 0.42 / len(columns)] * len(columns), style=TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("GRID", (0, 1), (-1, -1), 0.4, colors.HexColor("#c9d3ce")),
            ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ])))
        out.append(Spacer(1, 4))
    out += [paragraph(esc(line), styles["center"]) for line in center.get("lines") or []]
    return out


def _grid12(figure: dict[str, Any], width: float, styles: dict[str, Any], colors: Any, paragraph: Any, esc: Any) -> Any:
    from reportlab.platypus import TableStyle

    liureng = figure.get("cell_style") == "liureng"
    grid: list[list[Any]] = [["" for _ in range(4)] for _ in range(4)]
    style = [
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#c9d3ce")),
        ("SPAN", (1, 1), (2, 2)),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER" if liureng else "LEFT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("BACKGROUND", (1, 1), (2, 2), colors.HexColor("#f3f7f5")),
        ("VALIGN", (1, 1), (2, 2), "MIDDLE"),
    ]
    for cell in figure["cells"]:
        row, col = grid_position(figure, cell) or (1, 1)
        grid[row][col] = _cell_paragraphs(cell, styles, paragraph, esc, liureng=liureng)
        if cell.get("emphasis"):
            style += [("BACKGROUND", (col, row), (col, row), colors.HexColor("#eef6f2")),
                      ("BOX", (col, row), (col, row), 1.2, colors.HexColor("#0f766e"))]
    grid[1][1] = _center_paragraphs(figure.get("center") or {}, width, styles, colors, paragraph, esc)
    height = 26 * 2.835 if liureng else None
    return _table(grid, colWidths=[width / 4] * 4, rowHeights=[height] * 4 if height else None, style=TableStyle(style))


def _grid9(figure: dict[str, Any], width: float, styles: dict[str, Any], colors: Any, paragraph: Any, esc: Any) -> Any:
    from reportlab.platypus import TableStyle

    grid: list[list[Any]] = [["" for _ in range(3)] for _ in range(3)]
    style = [
        ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#c9d3ce")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("BACKGROUND", (1, 1), (1, 1), colors.HexColor("#f3f7f5")),
    ]
    for cell in figure["cells"]:
        row, col = GRID9_POS[cell["gua"]]
        parts = [paragraph(esc(cell.get("title") or ""), styles["cell_muted"])]
        lines = [line for line in cell.get("lines") or [] if str(line).strip()]
        if lines:
            parts.append(paragraph(esc(lines[0]), styles["cell"]))
            parts += [paragraph(esc(line), styles["cell_strong"]) for line in lines[1:]]
        if cell.get("label"):
            parts.append(paragraph(f'<font color="#b7791f">{esc(cell["label"])}</font>', styles["cell"]))
        grid[row][col] = parts
        if cell.get("emphasis"):
            style += [("BACKGROUND", (col, row), (col, row), colors.HexColor("#eef6f2")),
                      ("BOX", (col, row), (col, row), 1.2, colors.HexColor("#0f766e"))]
    # 与六壬 / 紫微盘同宽；每格同高（行高取三行里最高的那格），格内自上而下排，不再出现某行贴边。
    return _table(grid, colWidths=[width / 3] * 3, rowHeights=[33 * 2.835] * 3, style=TableStyle(style))


# ───────────────────────────── DOCX 位图（不依赖 renderPM） ─────────────────────────────


def drawing_to_png(drawing: Any, font_files: dict[str, tuple[str, int]], scale: float = 3.0, *, photo_jpeg: bool = False) -> bytes | None:
    """把 reportlab Drawing 用 Pillow 画成 PNG，给 DOCX / PNG 盘图用。

    reportlab 自带的位图后端 renderPM 要另装 rlPyCairo，干净安装里没有；Pillow 是 reportlab 的依赖，一定在。
    支持本模块自绘的五种图元，也支持 svglib 从星阙 app 原版 SVG 转出来的图（嵌套 Group + 仿射变换、Path / Polygon /
    PolyLine / Ellipse / 圆角 Rect、旋转文字、透明度）。先按 2 倍画再缩回，边缘不起锯齿。
    font_files：reportlab 字体名 → (TTF/TTC 路径, 子字体序号)；没登记的字体用第一款。拿不到 Pillow 就返回 None。
    photo_jpeg：图里有位图（塔罗牌面照片）时改出 JPEG（q88）——照片存 PNG 要大三四倍（31 张牌阵 2 MB → 0.6 MB）；没有位图照旧 PNG。
    """
    try:
        from PIL import Image, ImageDraw, ImageFont
        from reportlab.graphics.shapes import Circle, Ellipse, Group, Line, Path, PolyLine, Polygon, Rect, String, Wedge
        from reportlab.graphics.shapes import Image as BitmapShape
    except ImportError:
        return None
    supersample = 2
    k = scale * supersample
    out_w, out_h = max(1, int(drawing.width * scale)), max(1, int(drawing.height * scale))
    width, height = out_w * supersample, out_h * supersample
    # RGB 底 + RGBA 画笔 = 半透明填充按 alpha 混合（RGBA 底上 Pillow 只会覆盖像素的 alpha，转 RGB 时整块变实色）
    image = Image.new("RGB", (width, height), (255, 255, 255))
    pen = ImageDraw.Draw(image, "RGBA")
    fonts: dict[tuple[str, int], Any] = {}
    bitmaps: list[Any] = []

    def mul(m: tuple[float, ...], n: tuple[float, ...]) -> tuple[float, ...]:
        a, b, c, d, e, f = m
        a2, b2, c2, d2, e2, f2 = n
        return (a * a2 + c * b2, b * a2 + d * b2, a * c2 + c * d2, b * c2 + d * d2, a * e2 + c * f2 + e, b * e2 + d * f2 + f)

    def apply(m: tuple[float, ...], x: float, y: float) -> tuple[float, float]:
        a, b, c, d, e, f = m
        return (a * x + c * y + e) * k, height - (b * x + d * y + f) * k

    def unit(m: tuple[float, ...]) -> float:
        return math.sqrt(abs(m[0] * m[3] - m[1] * m[2])) or 1.0

    def rgba(color: Any, opacity: Any) -> tuple[int, int, int, int] | None:
        if color is None:
            return None
        # svglib 把 fill-opacity 同时并进颜色的 alpha 与 fillOpacity：有显式透明度就用它，没有才用颜色自带的 alpha（不相乘）
        alpha = float(opacity) if opacity is not None else float(getattr(color, "alpha", 1.0) or 1.0)
        if alpha <= 0:
            return None
        return (round(color.red * 255), round(color.green * 255), round(color.blue * 255), round(alpha * 255))

    def font_for(name: str, size_px: int) -> Any:
        key = (name, size_px)
        if key not in fonts:
            path, index = font_files.get(name) or next(iter(font_files.values()))
            fonts[key] = ImageFont.truetype(path, max(1, size_px), index=index)
        return fonts[key]

    def bezier(p0: tuple[float, float], p1: tuple[float, float], p2: tuple[float, float], p3: tuple[float, float]) -> list[tuple[float, float]]:
        pts = []
        for i in range(1, 17):
            t = i / 16
            u = 1 - t
            pts.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                        u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
        return pts

    def outline(points: list[tuple[float, float]], closed: bool, m: tuple[float, ...], shape: Any) -> None:
        if len(points) < 2:
            return
        xy = [apply(m, x, y) for x, y in points]
        fill = rgba(getattr(shape, "fillColor", None), getattr(shape, "fillOpacity", None)) if closed else None
        stroke = rgba(getattr(shape, "strokeColor", None), getattr(shape, "strokeOpacity", None))
        if fill and len(xy) >= 3:
            pen.polygon(xy, fill=fill)
        if stroke:
            stroke_width = max(1, round((getattr(shape, "strokeWidth", 1) or 0) * unit(m) * k)) if getattr(shape, "strokeWidth", 1) else 0
            if stroke_width:
                pen.line(xy + ([xy[0]] if closed else []), fill=stroke, width=stroke_width, joint="curve")

    def ellipse_points(cx: float, cy: float, rx: float, ry: float, n: int = 72) -> list[tuple[float, float]]:
        return [(cx + rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]

    def text(shape: Any, m: tuple[float, ...]) -> None:
        fill = rgba(getattr(shape, "fillColor", None), getattr(shape, "fillOpacity", None))
        if fill is None or not shape.text:
            return
        size_px = max(1, round(shape.fontSize * unit(m) * k))
        font = font_for(shape.fontName, size_px)
        anchor = {"middle": "ms", "end": "rs"}.get(getattr(shape, "textAnchor", "start"), "ls")
        x, y = apply(m, shape.x, shape.y)
        angle = math.degrees(math.atan2(m[1], m[0]))
        if abs(angle) < 0.05:
            pen.text((x, y), shape.text, font=font, fill=fill, anchor=anchor)
            return
        pad = size_px * (len(shape.text) + 2)
        layer = Image.new("RGBA", (2 * pad, 2 * pad), (0, 0, 0, 0))
        ImageDraw.Draw(layer).text((pad, pad), shape.text, font=font, fill=fill, anchor=anchor)
        layer = layer.rotate(angle, resample=Image.BICUBIC, center=(pad, pad))
        image.paste(layer, (round(x - pad), round(y - pad)), layer)

    def bitmap(shape: Any, m: tuple[float, ...]) -> None:
        """位图（app 塔罗牌面图）：图的 (u, v)（v 向下）→ 形状坐标（左下角 x, y、顶边在 y + 高）→ 当前矩阵 → 画布像素，一次仿射贴上
        （逆位牌的 180°、横置牌的 90° 都在矩阵里）。"""
        source = shape.path if hasattr(shape.path, "mode") else Image.open(shape.path)
        iw, ih = source.size
        if not (iw and ih and shape.width and shape.height):
            return
        a, b, c, d, e, f = m
        sx, sy = shape.width / iw, shape.height / ih
        x0, y0 = shape.x, shape.y + shape.height
        forward = (k * a * sx, -k * c * sy, k * (a * x0 + c * y0 + e), -k * b * sx, k * d * sy, height - k * (b * x0 + d * y0 + f))
        fa, fb, fc, fd, fe, ff = forward
        corners = [(fa * u + fb * v + fc, fd * u + fe * v + ff) for u, v in ((0, 0), (iw, 0), (0, ih), (iw, ih))]
        left, top = math.floor(min(p[0] for p in corners)), math.floor(min(p[1] for p in corners))
        right, bottom = math.ceil(max(p[0] for p in corners)), math.ceil(max(p[1] for p in corners))
        det = fa * fe - fb * fd
        if not det or right <= left or bottom <= top:
            return
        # Pillow 要「画布像素 → 原图像素」的逆变换；画在以 (left, top) 为原点的小图层上再贴
        ia, ib, id_, ie = fe / det, -fb / det, -fd / det, fa / det
        tx, ty = fc - left, ff - top
        inverse = (ia, ib, -(ia * tx + ib * ty), id_, ie, -(id_ * tx + ie * ty))
        layer = source.convert("RGBA").transform((right - left, bottom - top), Image.AFFINE, inverse, resample=Image.BICUBIC)
        image.paste(layer, (left, top), layer)
        bitmaps.append(shape)

    def walk(node: Any, m: tuple[float, ...]) -> None:
        for shape in getattr(node, "contents", None) or []:
            if isinstance(shape, Group):
                walk(shape, mul(m, tuple(shape.transform)))
            elif isinstance(shape, BitmapShape):
                bitmap(shape, m)
            elif isinstance(shape, String):
                text(shape, m)
            elif isinstance(shape, Wedge):
                r0, r1 = shape.radius, shape.radius1 or 0
                a0, a1 = shape.startangledegrees, shape.endangledegrees
                steps = max(8, int(abs(a1 - a0)))
                outer = [(shape.centerx + r0 * math.cos(math.radians(a0 + (a1 - a0) * i / steps)),
                          shape.centery + r0 * math.sin(math.radians(a0 + (a1 - a0) * i / steps))) for i in range(steps + 1)]
                inner = [(shape.centerx + r1 * math.cos(math.radians(a1 - (a1 - a0) * i / steps)),
                          shape.centery + r1 * math.sin(math.radians(a1 - (a1 - a0) * i / steps))) for i in range(steps + 1)]
                outline(outer + inner, True, m, shape)
            elif isinstance(shape, Circle):
                outline(ellipse_points(shape.cx, shape.cy, shape.r, shape.r), True, m, shape)
            elif isinstance(shape, Ellipse):
                outline(ellipse_points(shape.cx, shape.cy, shape.rx, shape.ry), True, m, shape)
            elif isinstance(shape, Rect):
                x0, y0, w, h = shape.x, shape.y, shape.width, shape.height
                rx = min(getattr(shape, "rx", 0) or 0, w / 2)
                ry = min(getattr(shape, "ry", 0) or rx, h / 2)
                if rx and ry:
                    pts: list[tuple[float, float]] = []
                    for cx, cy, start in ((x0 + w - rx, y0 + ry, 270), (x0 + w - rx, y0 + h - ry, 0), (x0 + rx, y0 + h - ry, 90), (x0 + rx, y0 + ry, 180)):
                        pts += [(cx + rx * math.cos(math.radians(start + 90 * i / 8)), cy + ry * math.sin(math.radians(start + 90 * i / 8))) for i in range(9)]
                else:
                    pts = [(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)]
                outline(pts, True, m, shape)
            elif isinstance(shape, Line):
                outline([(shape.x1, shape.y1), (shape.x2, shape.y2)], False, m, shape)
            elif isinstance(shape, (Polygon, PolyLine)):
                flat = list(shape.points)
                outline(list(zip(flat[0::2], flat[1::2])), isinstance(shape, Polygon), m, shape)
            elif isinstance(shape, Path):
                flat, ops = list(shape.points), list(shape.operators)
                cursor = 0
                current: list[tuple[float, float]] = []
                subpaths: list[tuple[list[tuple[float, float]], bool]] = []
                for op in ops:
                    if op == 0:  # moveTo
                        if current:
                            subpaths.append((current, False))
                        current = [(flat[cursor], flat[cursor + 1])]
                        cursor += 2
                    elif op == 1:  # lineTo
                        current.append((flat[cursor], flat[cursor + 1]))
                        cursor += 2
                    elif op == 2:  # curveTo
                        p1, p2, p3 = (flat[cursor], flat[cursor + 1]), (flat[cursor + 2], flat[cursor + 3]), (flat[cursor + 4], flat[cursor + 5])
                        current += bezier(current[-1] if current else p1, p1, p2, p3)
                        cursor += 6
                    elif op == 3:  # closePath
                        if current:
                            subpaths.append((current, True))
                        current = []
                if current:
                    subpaths.append((current, bool(getattr(shape, "isClipPath", False))))
                has_fill = getattr(shape, "fillColor", None) is not None
                for points, closed in subpaths:
                    outline(points, closed or has_fill, m, shape)

    walk(drawing, tuple(getattr(drawing, "transform", (1, 0, 0, 1, 0, 0))))
    image = image.resize((out_w, out_h), Image.LANCZOS)
    import io

    buffer = io.BytesIO()
    if photo_jpeg and bitmaps:
        image.save(buffer, format="JPEG", quality=88, optimize=True)
    else:
        image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()
