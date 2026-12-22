"""合盘（relative）要哪几门：西洋合盘 / 八字合婚 / 紫微合盘（上游 AI 助手 cast_relative 的 modes）。

schema、快照、导出段表、路由都要认这三个词，放在不依赖别人的叶子模块里。
"""
from __future__ import annotations

import re
from typing import Any

from horosa_skill.input_fields import Vocabulary, parse_with

WESTERN = "western"
PAIR_SECTIONS: dict[str, str] = {"bazi": "八字合婚", "ziwei": "紫微合盘"}
# 只归中式合参读，不进西洋合盘的请求
PAIR_ONLY_KEYS = frozenset({"modes", "baziOptions", "ziweiOptions"})
PAIR_MODES = Vocabulary(
    "modes",
    {WESTERN: ("西洋", "西洋合盘", "西占", "占星", "星盘", "synastry"), "bazi": ("八字", "四柱", "八字合婚", "合婚", "bazi matching"),
     "ziwei": ("紫微", "紫微斗数", "斗数", "紫微合盘", "purple star"), "all": ("全部", "都要", "三门")},
    labels={WESTERN: "西洋合盘（缺省）", "bazi": "八字合婚对照", "ziwei": "紫微合盘对照", "all": "三门都要"},
)


def parse_modes(value: Any) -> list[str] | None:
    """`modes` 的各种写法（列表 / 逗号分隔 / 中文名 / 全部）→ 固定次序的规范值；没给 → None；认不出照词表报错。"""
    if value in (None, "", []):
        return None
    items = value if isinstance(value, (list, tuple)) else re.split(r"[,，、+]", f"{value}")
    picked = [parse_with(PAIR_MODES, "modes", item) for item in items if f"{item}".strip()]
    return [mode for mode in (WESTERN, *PAIR_SECTIONS) if mode in picked or "all" in picked] or None


def wants_western(payload: dict[str, Any]) -> bool:
    """闸门用（载荷还没校验）：这次要不要起西洋盘——只要八字 / 紫微时不问西洋盘型。认不出的写法留给校验层报错。"""
    try:
        return WESTERN in (parse_modes(payload.get("modes")) or [WESTERN])
    except ValueError:
        return True


def relative_modes(payload: dict[str, Any]) -> list[str]:
    """这次合盘要哪几门；没给 = 只要西洋（上游 cast_relative 的缺省）。"""
    return list(payload.get("modes") or [WESTERN])


def modes_in(text: str) -> list[str]:
    """问句点名的那几门（固定次序）。「合婚 / 配婚」单说就是八字合婚；没点名 → []。"""
    lowered = (text or "").lower()
    named = {
        WESTERN: r"西洋|西占|占星|星盘|synastry|composite|western|astrolog", "bazi": r"八字|四柱|生辰|\bba ?zi\b|four pillars",
        "ziwei": r"紫微|紫薇|斗数|\bzi ?wei\b|purple star",
    }
    picked = [mode for mode, pattern in named.items() if re.search(pattern, lowered)]
    return picked or (["bazi"] if re.search(r"合婚|配婚", lowered) else [])
