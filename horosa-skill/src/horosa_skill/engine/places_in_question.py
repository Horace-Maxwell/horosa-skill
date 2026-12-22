"""问句里点名的目的地：「搬到纽约以后的重置盘」「占星地图看看东京适不适合我」「去伦敦发展合适吗」。

只认星阙地名库里有的城市：主要城市表里的直接认，其余地名要有「搬到 / 去 / 在 …」这类引导词才认（地名库五万条，很多是普通词）。
出生地（「生在上海」「上海人」「从上海搬走」）不算目的地。坐标不在这里定：名字原样交给技法入口的地名解析，有歧义由那里问用户。
"""
from __future__ import annotations

import functools
import json
import re

from horosa_skill.textscript import fold_to_simplified

_CITY_FILES = ("cities.json", "citiesFull.json")
_SUFFIX = re.compile(r"(?:特别行政区|自治区|地区|市)$")
# 紧挨在地名前面：要去的地方 / 出生或离开的地方。
_GOING = re.compile(r"(?:搬到|搬去|搬家到|搬往|移居到?|迁居到?|迁到|迁往|移民到?|定居到?在?|落户|去往|前往|去|到|住在?|住到|在|飞往|飞|调到|派到|重置到|\b(?:to|in|at|for))\s*$", re.IGNORECASE)
_LEAVING = re.compile(r"(?:出生[在于]|出生地[是在]?|生[在于]|老家[是在]?|从|离开|\bborn (?:in|at)|\bfrom|\bleaving)\s*$", re.IGNORECASE)
_BIRTH_AFTER = re.compile(r"^\s*(?:市|省)?\s*(?:出生|生人|人(?![生际事])|生的)")


@functools.lru_cache(maxsize=1)
def _names() -> tuple[frozenset[str], frozenset[str]]:
    """(全部城市名, 主要城市名)：库里已是简体，拉丁名转小写；只折问句、不折词库（逐条折五万个名字要好几秒）。"""
    from horosa_skill.decisions.redact import PLACE_TERM_EXEMPT, place_library_dir

    directory = place_library_dir()
    loaded: list[frozenset[str]] = []
    for file_name in _CITY_FILES:
        terms: set[str] = set()
        for row in json.loads((directory / file_name).read_text(encoding="utf-8")):
            for key in ("n", "e", "name", "en"):
                full = str(row.get(key) or "").strip().lower()
                if len(full) < 2 or (full.isascii() and (len(full) < 4 or full in PLACE_TERM_EXEMPT)):
                    continue
                terms.add(full)
                stem = _SUFFIX.sub("", full)
                if len(stem) >= 2:
                    terms.add(stem)
        loaded.append(frozenset(terms))
    major, every = loaded
    return every | major, major


_LATIN_WORD = re.compile(r"[a-z\u00c0-\u024f][a-z\u00c0-\u024f'.-]*")


def _longest_at(folded: str, index: int, names: frozenset[str]) -> int:
    """folded[index:] 开头最长的地名有多长（0 = 没有）；拉丁名按整词认，最多四个词。"""
    if folded[index].isascii() or folded[index].isalpha() and ord(folded[index]) < 0x2000:
        if index and _LATIN_WORD.match(folded[index - 1]):
            return 0
        best, end = 0, index
        for _ in range(4):
            word = _LATIN_WORD.match(folded, end)
            if not word:
                break
            if folded[index : word.end()] in names:
                best = word.end() - index
            end = word.end()
            if folded[end : end + 1] != " ":
                break
            end += 1
        return best
    return next((size for size in range(min(12, len(folded) - index), 1, -1) if folded[index : index + size] in names), 0)


def destinations_in(query: str) -> list[str]:
    """问句点名的目的地城市（原文写法，按出现先后，不重复）；没有地名库（精简安装）→ 空。"""
    text = query or ""
    if not text.strip():
        return []
    try:
        every, major = _names()
    except (OSError, RuntimeError, ValueError):   # 地名库不在：照「没点名」走，技法入口会问
        return []
    folded = fold_to_simplified(text).lower()
    if len(folded) != len(text):
        folded = text.lower()
    found: list[str] = []
    index = 0
    while index < len(text):
        length = _longest_at(folded, index, every)
        if not length:
            index += 1
            continue
        before, after, name = text[:index], text[index + length:], text[index : index + length]
        known = folded[index : index + length] in major or bool(_GOING.search(before))
        if known and not _LEAVING.search(before) and not _BIRTH_AFTER.search(after) and name not in found:
            found.append(name)
        index += length
    return found
