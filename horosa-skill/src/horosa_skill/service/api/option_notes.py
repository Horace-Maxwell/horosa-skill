"""options 里写了一个不存在的设置（多半是拼错）：说一声没有用上。"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any

from horosa_skill import input_fields as F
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
