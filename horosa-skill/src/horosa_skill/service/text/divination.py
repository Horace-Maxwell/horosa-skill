"""天文地占（geomancy）快照与选项表、玄史记录。"""
from __future__ import annotations

import re
from typing import Any

from horosa_skill.service._common import (
    _join_lines,
    _render_snapshot_text,
    _stringify_export_body,
)

# ── 天文地占：入参词表与时间种子（正文由上游自己的函数出，见 runners/cn_divination.py） ──
_GEOMANCY_PROFILES = ("european_classical", "european_planetary", "european_modern", "arabic_raml", "india_ramal", "sikidy", "hakata", "greek")
# 传本粒度覆盖 passthrough 白名单（未传即不发 → 内核回落 profile 默认，旧盘字节零变）。键名 = webgeomancysrv.reading
# 的 `_opt/_optb(...)` 读键（:443-465）；sync311 F12 补 housePlacement / 行星地占盘四键（castNumbers 另行处理）。
_GEOMANCY_OPTION_KEYS = (
    "markStyle", "direction", "houseProjection", "wrapHouses", "reconciler", "reconcilerMode", "haltEnabled",
    "compoundMode", "numberSystem", "chartMode", "houseSystem", "ascSource", "namesSystem", "parityScope",
    "housePlacement", "planetaryChart", "planetaryChartZodiac", "planetaryChartNodes", "planetaryChartExtras",
)
# 问类 = 后端 _QTYPES 十一类（webgeomancysrv.py:42-46）；其它值后端静默改回 custom（:379-381）→ 这里显式拒。
# 值 = 问类预设所问宫：上游 GeomancyMain.QUESTION_TYPE_HOUSE（:204-208，注「与引擎 question_house 表同源」，
# 即内核 data/house_meanings.json question_house）；两边逐值对拍见 tests/test_sync311_divination_w3.py。
_GEOMANCY_QUESTION_HOUSE = {
    "custom": 1, "life": 1, "health": 6, "wealth": 2, "marriage": 7, "career": 10, "children": 5, "journey": 9,
    "religion": 9, "enemy": 7, "death": 8,
}
_GEOMANCY_QUESTION_TYPES = tuple(_GEOMANCY_QUESTION_HOUSE)


def _geomancy_time_seed(parts: dict[str, int]) -> int:
    """上游 GeomancyMain.computeTimeSeed（:229-246）：(YY)MMDDHHmm 折进 int32 正区间（mod 2^31−1）。"""
    value = (parts["year"] % 100) * 100000000 + parts["month"] * 1000000 + parts["day"] * 10000 + parts["hour"] * 100 + parts["minute"]
    return value % 2147483647


_XUANSHI_FIELD_ORDER: tuple[tuple[str, str], ...] = (
    ("title", "标题"), ("name", "名称"), ("event_id", "编号"), ("slug", "slug"), ("id", "编号"),
    ("tradition", "传统"), ("dynasty", "朝代"), ("period", "时期"), ("year", "公历年"),
    ("history", "史书"), ("volume_no", "卷次"), ("citation", "引证"),
    ("region", "地域"), ("operators", "施术者"), ("targets", "对象"), ("techniques", "术数"),
    ("omen", "天象类"), ("source", "出处"), ("trigger", "起因"), ("procedure", "过程"),
    ("outcome", "结局"), ("evidence", "证据"), ("original_text", "原文"), ("modern_text", "白话"),
    ("reading", "解读"), ("reliability_note", "可信度"), ("cross_ref", "互见"),
    ("summary", "摘要"), ("text", "正文"), ("desc", "说明"), ("note", "注"),
)


def _xuanshi_near_same(a: Any, b: Any) -> bool:
    """上游 xuanshiDate.js:117 nearSame：白话与原文字符集重合度 >0.85 视为近乎相同 → 详情隐藏白话（Set 按码点，同 Python set(str)）。"""
    if not a or not b:
        return False
    sa, sb = set(f"{a}"), set(f"{b}")
    return len(sa & sb) / max(len(sa), len(sb), 1) > 0.85


_XUANSHI_YMD = re.compile(r"^(-?\d{1,5})-(\d{1,2})-(\d{1,2})")
# v3.17.0：微年表只下发显示串（「前139年3月」「1164年6月」「229年」）也要判；只给年月时按当月 / 当年 1 月 1 日起算。
_XUANSHI_CN_YMD = re.compile(r"^(前)?(\d{1,5})年(?:(\d{1,2})月)?(?:(\d{1,2})日)?")


def _xuanshi_celestial_calendar_label(rec: dict[str, Any]) -> str:
    """上游 xuanshiDate.js beforeGregorianReform + celestialCalendarKind/Label：modern_date（缺则 modern_date_disp）早于
    1582-10-15 标「儒略历」，否则「公历」；带 julian_date 的旧载荷一律「公历」。v3.17.0 起中文显示串（「前139年3月」
    「1050年4月4日」「229年」）也照年月日判（缺月 / 缺日按 1），此前这类串一律落「公历」；两种串形都认不出才落「公历」。"""
    md = rec.get("modern_date") or rec.get("modern_date_disp")
    if not md:
        return ""
    if rec.get("julian_date"):
        return "公历"
    text = f"{md}"
    cn = _XUANSHI_CN_YMD.match(text)
    if cn is not None:
        y = -int(cn.group(2)) if cn.group(1) else int(cn.group(2))
        mo, d = int(cn.group(3) or 1), int(cn.group(4) or 1)
    else:
        m = _XUANSHI_YMD.match(text)
        if m is None:
            return "公历"
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    return "儒略历" if y < 1582 or (y == 1582 and (mo < 10 or (mo == 10 and d < 15))) else "公历"


def _xuanshi_celestial_date(rec: dict[str, Any]) -> str:
    """上游 xuanshiDate.js:45-51 celestialDateWithCalendar：「前139年3月（儒略历）」；无日期返 ''。"""
    disp = rec.get("modern_date_disp") or rec.get("modern_date")
    if not disp:
        return ""
    label = _xuanshi_celestial_calendar_label(rec)
    return f"{disp}（{label}）" if label else f"{disp}"


def _xuanshi_is_celestial(rec: dict[str, Any]) -> bool:
    # 天象族（/celestial 列表、/celestial_event 详情、/microchronology 列表）的原文键是 `original`；玄学事件族是 `original_text`。
    return "original" in rec and "original_text" not in rec


def _xuanshi_brief_text(value: Any) -> str:
    # 列表行是一行一条：值里的换行收成空格，否则条目被拆行、「原文：」古籍区段也只罩到第一行。
    text = " ".join(part.strip() for part in f"{value}".splitlines() if part.strip())
    return text[:120] + "…" if len(text) > 120 else text


def _xuanshi_celestial_lines(rec: dict[str, Any], *, brief: bool) -> list[str]:
    """天象记录：照上游 XuanShiCelestial.js@06f25f21 renderDetail（:330-404）与列表卡（:475-487）的取字段与次序。

    详情 = 标题行（天象类 · 朝代 · 历法标注日期，:358）+ 史书卷次 / 有交叉 chip（:361-366）+ 正文三格「原文 / 白话（与原文
    nearSame 则不出）/ 解读」（:369-371）+「天象档案」侧栏（出处=citation / 原历日 / 纪年 / 主体 / 动作 / 对象 / 公历|儒略历 /
    主题，:389-399）。列表 = 天象类 / 朝代 / 历法标注日期 chip + `original || interpretation || date_phrase` 一格（:480-487）。
    编号（event_id）是本仓多出的一格：AI 拿它回调 celestial_event。"""
    def has(key: str) -> bool:
        value = rec.get(key)
        return value is not None and f"{value}".strip() != ""

    lines: list[str] = []
    if has("event_id"):
        lines.append(f"编号：{rec['event_id']}")
    if has("omen"):
        lines.append(f"天象类：{rec['omen']}")
    if has("dynasty"):
        lines.append(f"朝代：{rec['dynasty']}")
    date = _xuanshi_celestial_date(rec)
    if date:
        lines.append(f"日期：{date}")
    if has("history"):
        lines.append(f"史书：《{rec['history']}》" + (f"卷{rec['volume_no']}" if has("volume_no") else ""))
    if brief:
        for key, label in (("original", "原文"), ("interpretation", "解读"), ("date_phrase", "原历日")):
            if has(key):
                lines.append(f"{label}：{_xuanshi_brief_text(rec[key])}")
                break
        return lines
    if rec.get("has_crosswalk"):
        lines.append("交叉：有")
    if has("original"):
        lines.append(f"原文：{rec['original']}")
    if has("modern") and not _xuanshi_near_same(rec.get("modern"), rec.get("original")):
        lines.append(f"白话：{rec['modern']}")
    if has("interpretation"):
        lines.append(f"解读：{rec['interpretation']}")
    for key, label in (("citation", "出处"), ("date_phrase", "原历日"), ("era", "纪年"), ("subject", "主体"),
                       ("action", "动作"), ("target", "对象")):
        if has(key):
            lines.append(f"{label}：{rec[key]}")
    md = rec.get("modern_date_disp") or rec.get("modern_date")
    if md and f"{md}".strip():
        lines.append(f"{_xuanshi_celestial_calendar_label(rec) or '公历'}：{md}")
    if has("routing_theme"):
        lines.append(f"主题：{rec['routing_theme']}")
    return lines


def _xuanshi_record_lines(rec: dict[str, Any], *, brief: bool) -> list[str]:
    if _xuanshi_is_celestial(rec):
        return _xuanshi_celestial_lines(rec, brief=brief)
    lines: list[str] = []
    seen: set[str] = set()
    for key, label in _XUANSHI_FIELD_ORDER:
        if key in seen:
            continue
        value = rec.get(key)
        if value is None or value == "" or value == []:
            continue
        seen.add(key)
        if isinstance(value, list):
            value = "、".join(f"{v}" for v in value[:12])
        # 上游 XuanShiEvents.js:168 详情：白话与原文 nearSame 则不出白话。
        if key == "modern_text" and not brief and _xuanshi_near_same(value, rec.get("original_text")):
            continue
        text = _xuanshi_brief_text(value) if brief else f"{value}"
        lines.append(f"{label}：{text}")
        if brief and len(lines) >= 4:
            break
    return lines


# [检索条件] 以前印「action：search / q：武则天 / limit：5」。
_XUANSHI_ACTION_LABELS = {
    "search": "全文检索", "events": "事件列表", "event": "事件详情", "celestial": "天象列表", "celestial_event": "天象详情",
    "figures": "人物列表", "figure": "人物详情", "dynasties": "朝代列表", "dynasty": "朝代详情", "techniques": "术数门类列表",
    "technique": "术数门类详情", "terms": "天象术语表", "term": "天象术语详情", "term_profile": "天象类概览", "timeline": "时间线",
    "map": "地图", "graph": "人物关系图", "stories": "故事列表", "story": "故事详情", "channels": "频道", "daily": "每日一则",
    "summary": "总览", "microchronology": "微观编年", "decade_omens": "十年天象", "facets": "分面统计", "events_meta": "事件元数据",
}
_XUANSHI_COND_LABELS = {
    "q": "检索词", "limit": "条数上限", "offset": "跳过条数", "tradition": "传统", "dynasty": "朝代", "technique": "术数门类",
    "history": "史书", "evidence": "证据等级", "page": "页码", "page_size": "每页条数", "id": "条目编号", "slug": "条目键",
    "omen": "天象类", "source": "天象出处", "year_from": "起始年", "year_to": "结束年", "has_crosswalk": "有交叉对照",
    "in_chapter": "见于天文志", "macro": "宏观段", "period": "时期", "top_n": "节点上限", "min_weight": "边最小权重",
    "date_key": "日期", "decade": "十年期",
}


def _xuanshi_cond_value(value: Any) -> str:
    return ("是" if value else "否") if isinstance(value, bool) else f"{value}"


def _build_xuanshi_snapshot_text(action: str, body: dict[str, Any], response: Any) -> str:
    action_text = _XUANSHI_ACTION_LABELS.get(action)
    cond = [f"检索类型：{action_text}（{action}）" if action_text else f"检索类型：{action}"]
    cond += [f"{_XUANSHI_COND_LABELS.get(k, k)}：{_xuanshi_cond_value(v)}" for k, v in body.items()]
    sections: list[tuple[str, str]] = [("检索条件", _join_lines(cond))]
    # 列表族：裸数组，或 {items|list|events|figures…: [...], total: n} 包装；详情族：单 dict 条目。
    items: list[Any] | None = None
    total: Any = None
    detail: dict[str, Any] | None = None
    if isinstance(response, list):
        items = response
    elif isinstance(response, dict):
        for key in ("items", "list", "events", "figures", "records", "results", "rows", "points", "nodes", "stories"):
            if isinstance(response.get(key), list):
                items = response[key]
                total = response.get("total")
                break
        if items is None:
            # summary/timeline/facets 一类结构响应：作总览渲染；带 title/event_id 的当详情。
            if any(k in response for k in ("title", "event_id", "original_text", "name")):
                detail = response
            else:
                overview = _stringify_export_body(response)
                if overview.strip():
                    sections.append(("结果总览", overview.strip()[:4000]))
    if items is not None:
        head = f"命中 {total if total is not None else len(items)} 条（列出 {min(len(items), 20)} 条）"
        sections.append(("结果总览", head))
        rows: list[str] = []
        for i, rec in enumerate(items[:20], 1):
            if isinstance(rec, dict):
                brief = "；".join(_xuanshi_record_lines(rec, brief=True)) or _stringify_export_body(rec)[:120]
            else:
                brief = f"{rec}"
            rows.append(f"{i}. {brief}")
        if rows:
            sections.append(("条目列表", _join_lines(rows)))
    if detail is not None:
        lines = _xuanshi_record_lines(detail, brief=False)
        if lines:
            sections.append(("条目详情", _join_lines(lines)))
        related = detail.get("related") or detail.get("same_dyn") or detail.get("same_hist")
        if isinstance(related, list) and related:
            rel = ["、".join(f"{(r.get('title') or r.get('event_id') or r)}" if isinstance(r, dict) else f"{r}" for r in related[:8])]
            sections.append(("相关条目", _join_lines(rel)))
    # 出处引证聚合（列表与详情通吃）
    cites: list[str] = []
    pool = (items or [])[:20] + ([detail] if detail else [])
    for rec in pool:
        if isinstance(rec, dict) and rec.get("citation"):
            c = f"{rec['citation']}"
            if c not in cites:
                cites.append(c)
    if cites:
        sections.append(("出处引证", _join_lines(cites[:20])))
    return _render_snapshot_text(sections)
