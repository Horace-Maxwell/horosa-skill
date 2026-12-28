"""给了却没有东西读它的入参（options 里拼错的键、不推运的技法收到的推运目标 datetime）：说一声没有用上。"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any

from horosa_skill import input_fields as F
from horosa_skill.engine import time_roles
from horosa_skill.engine.registry import TOOL_DEFINITIONS
from horosa_skill.service.options_zeri import _ELECTIONSCAN_OPTION_KEYS

# 这几个技法的引擎对不认识的 options 键一声不吭；键表住指引的 options_keys。其余技法自己会说（报错或进 warnings）。
_QUIET_OPTIONS: dict[str, dict[str, tuple[str, ...]]] = {
    "qimen": {"options": ("qimen",)},
    "qimenzeri": {"options": ("qimen",)},
    "taiyi": {"options": ("taiyi",)},
    "jinkou": {"options": ("jinkou",)},
    "sanshiunited": {"qimen_options": ("qimen",), "taiyi_options": ("taiyi", "sanshiunited")},
    "horary": {"options": ("horary",)},
    "election": {"options": ("election", "horary")},
    "tianxing": {"options": ("tianxing", "chart")},
}


@lru_cache(maxsize=None)
def _documented_keys(tools: tuple[str, ...]) -> frozenset[str]:
    from horosa_skill.agent_guidance import build_agent_guidance

    text = " ".join(json.dumps(build_agent_guidance(tool_name=tool)["tools"], ensure_ascii=False) for tool in tools)
    fields = {name for tool in tools for name in TOOL_DEFINITIONS[tool].input_model.model_fields}
    return frozenset(re.findall(r"[A-Za-z][A-Za-z0-9_]*", text)) | fields | frozenset(_ELECTIONSCAN_OPTION_KEYS if "tianxing" in tools else ())


def note_unknown_options(tool_name: str, payload: dict[str, Any]) -> None:
    """给了一个不存在的设置（多半是拼错）：引擎按缺省算、结果看不出来，所以要说一声。"""
    for field, documented_by in _QUIET_OPTIONS.get(tool_name, {}).items():
        unknown = sorted(set(payload.get(field) or {}) - _documented_keys(documented_by))
        if unknown:
            F.add_input_note(
                f"{field} 里没有「{'」「'.join(unknown)}」这样的设置，没有用上；可用的键见 horosa_agent_guidance(tool_name=\"{documented_by[0]}\").options_keys。",
                f"`{field}` has no setting named {', '.join(unknown)}; it had no effect. Valid keys: horosa_agent_guidance(tool_name=\"{documented_by[0]}\").options_keys.",
            )


# 不算「出生 + 目标」、但确实读 datetime 的几门：主限盘 / 波斯向运 / 产前朔望的指定时刻，三门随机起课的起课时刻
_READS_DATETIME = frozenset({"pdchart", "persiandirected", "prenatalsyzygy", "geomancy", "lingqi", "tarot"})


def note_unread_target(tool_name: str, payload: dict[str, Any]) -> None:
    """datetime 是推运的目标时刻，各家共用一份入参模型都收得下；本命盘 / 卜卦 / 择日并不读它，以前一声不吭。"""
    target = payload.get("datetime")
    if not target or tool_name in _READS_DATETIME or "datetime" in time_roles.target_fields(tool_name):
        return
    own = time_roles.target_fields(tool_name)
    window = time_roles.time_role(tool_name) == time_roles.WINDOW
    zh = "搜索时段看 startDate / endDate" if window else f"结果仍按 date / time{f' 与 {own[0]}' if own else ''}"
    en = "the search window is startDate / endDate" if window else f"the result is for date / time{f' and {own[0]}' if own else ''}"
    F.add_input_note(
        f"`datetime`（{target}）是推运的目标时刻，本技法不读它，{zh}。",
        f"`datetime` ({target}) is the target moment of predictive techniques; this one does not read it — {en}.",
    )
