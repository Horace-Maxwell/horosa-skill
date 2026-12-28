"""玄史的筛选值按库里的原文精确比（史书名是繁体「舊唐書」、朝代是「唐」）：写成「唐朝」「占夢」一条也不命中，
看着像「史书没有记载」。照上游 search_xuanshi：先把给的值认成库里的写法（繁简、「朝 / 代」都认），认不出的报出来并列出可用值。

可用值取自后端自己的分面，不另抄。只有门类（technique）的分面是前 24 名而非全表：不在表里又没命中时只说明，不报错。
"""
from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from horosa_skill.errors import ToolValidationError, bilingual
from horosa_skill.input_normalization import field_issues_error
from horosa_skill.textscript import fold_to_simplified

_MANY = {"dynasties": "dynasty", "techniques": "technique", "histories": "history"}
_PARTIAL = frozenset({"technique"})
_READS = {"events": ("dynasty", "technique", "history", "evidence"), "celestial": ("dynasty", "history", "omen"),
          "figures": ("dynasty",), "stories": ("dynasty",), "map": ("period",)}
Call = Callable[[str, dict[str, Any]], Any]


def _names(rows: Any) -> list[str]:
    return [f"{row['name'] if isinstance(row, dict) else row[0] if isinstance(row, (list, tuple)) else row}" for row in rows or []]


def _vocabulary(action: str, body: dict[str, Any], response: dict[str, Any], call: Call) -> dict[str, list[str]]:
    if action == "events":
        first = call("/xuanshi/facets", {"tradition": body["tradition"]} if body.get("tradition") else {})
        tables = [first]
        if not body.get("tradition"):   # 没指明正史 / 野载：两套都算
            tables += [call("/xuanshi/facets", {"tradition": row["key"]}) for row in first.get("traditions") or [] if row["key"] != first.get("tradition")]
        return {dim: list(dict.fromkeys(name for table in tables for name in _names((table.get("options") or {}).get(dim)))) for dim in _READS[action]}
    if action == "celestial":
        summary = response.get("global_summary") or {}
        return {dim: _names(summary.get(f"by_{dim}")) for dim in _READS[action]}
    if action == "stories":
        rows = call("/xuanshi/stories", {"limit": 200}).get("items") or []
        return {"dynasty": sorted({f"{row['dynasty']}" for row in rows if row.get("dynasty")})}
    return {dim: _names(call("/xuanshi/dynasties", {}).get("items")) for dim in _READS[action]}


def _spelt(value: str, names: list[str]) -> str | None:
    if value in names:
        return value
    folded = {fold_to_simplified(name): name for name in names}
    plain = fold_to_simplified(value.strip()).replace("蚀", "食")
    return folded.get(plain) or folded.get(re.sub(r"(朝|代|时期)$", "", plain))


def settle_filters(action: str, body: dict[str, Any], response: Any, call: Call) -> tuple[dict[str, Any], Any, list[str]]:
    """→ (实际用的筛选, 回包, 说明)。没命中（或多选：漏掉一项看不出来）时才去对分面表。"""
    dims = _READS.get(action, ())
    given = {key: body[key] for key in (*dims, *_MANY) if body.get(key)}
    empty = isinstance(response, dict) and not (response.get("total") or response.get("items") or response.get("events") or response.get("points"))
    if not given or not isinstance(response, dict) or not (empty or any(key in _MANY for key in given)):
        return body, response, []
    vocabulary = _vocabulary(action, body, response, call)
    fixed, unknown = dict(body), []
    for key, value in given.items():
        names = vocabulary.get(_MANY.get(key, key)) or []
        if not names:
            continue
        out = []
        for item in value if isinstance(value, list) else [value]:
            hit = _spelt(f"{item}", names)
            if hit is None:
                unknown.append((key, item, names))
            out.append(hit or item)
        fixed[key] = out if isinstance(value, list) else out[0]
    if fixed != body:
        response = call(f"/xuanshi/{action}", fixed)
        empty = not (response.get("total") or response.get("items") or response.get("events") or response.get("points"))
    if empty and any(_MANY.get(key, key) not in _PARTIAL for key, _, _ in unknown):
        raise _unknown_filter([row for row in unknown if _MANY.get(row[0], row[0]) not in _PARTIAL])
    notes = [f"{key} 没有「{item}」这一项{'，没有用上' if isinstance(body[key], list) else ''}；常见的有：{'、'.join(names[:30])}。" for key, item, names in unknown]
    return fixed, response, notes


def _unknown_filter(rows: list[tuple[str, Any, list[str]]]) -> ToolValidationError:
    return field_issues_error([{
        "field": key, "code": "tool.invalid_option", "got": item, "expected": bilingual("库里有的写法，见 options", "a value the library uses, see options"),
        "example": names[0], "options": names,
        "message": bilingual(f"玄史库的 {key} 没有「{item}」，可用：{'、'.join(names[:30])}{' …' if len(names) > 30 else ''}",
                             f"the library has no {key} named '{item}'; valid values are in options"),
    } for key, item, names in rows], tool_name="xuanshi")
