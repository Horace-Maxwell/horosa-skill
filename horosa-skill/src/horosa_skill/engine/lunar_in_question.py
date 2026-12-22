"""问句里的农历日子与传统节日 → 公历那一天：「今年中秋是几号」「农历八月十五适合搬家吗」「2027 年除夕」。

换算只用内置的农历月表（`lunar_calendar`，与 date 字段收农历同一张）；起盘用的农历仍由引擎按换算后的公历自己算，两边互相核对。
"""
from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import date
from typing import Any

from horosa_skill import lunar_calendar
from horosa_skill.input_fields import lunar_number

# 说法（已 normalize：简体小写）→ (月, 日)；日 0 = 腊月最后一天。
FESTIVALS: tuple[tuple[str, int, int], ...] = (
    (r"春节|大年初一|chinese new year|lunar new year|spring festival", 1, 1), (r"元宵|上元节|lantern festival", 1, 15), (r"龙抬头", 2, 2),
    (r"上巳", 3, 3), (r"端午|dragon boat", 5, 5), (r"七夕|qixi", 7, 7), (r"中元节?|鬼节|ghost festival", 7, 15),
    (r"中秋|mid-?\s?autumn(?: festival)?|moon festival", 8, 15), (r"重阳|double ninth", 9, 9), (r"寒衣节", 10, 1), (r"下元节", 10, 15),
    (r"腊八", 12, 8), (r"除夕|大年三十|年三十|chinese new year'?s eve|lunar new year'?s eve", 12, 0),
)
# 「春节前」「国庆到春节期间」说的是一段时间，不是那一天。
_AROUND = re.compile(r"^\s*(?:节)?\s*(?:之?前|之?后|以前|以后|期间|前后|左右|假期|档|这段|过后)")
_MARK = r"(?:农历|阴历|旧历|lunar)"
_YEAR = r"(?:1[6-9]|2[01])\d\d|[〇零一二三四五六七八九]{4}"
_LUNAR_DAY = re.compile(
    rf"(?:(?P<y1>{_YEAR})\s*年\s*)?(?P<mark>{_MARK})?\s*(?:的)?\s*(?:(?P<y2>{_YEAR})\s*年\s*)?(?P<leap>闰)?(?P<month>正|冬|腊|十[一二]?|[一二三四五六七八九]|\d{{1,2}})月"
    r"(?P<day>初[一二三四五六七八九十]|二?十[一二三四五六七八九]?|廿[一二三四五六七八九]?|三十|卅|\d{1,2})\s*[日号]?"
)
_LUNAR_DAY_EN = re.compile(r"(?P<day>\d{1,2})(?:st|nd|rd|th)?(?: day)? of the (?P<month>\d{1,2})(?:st|nd|rd|th)? lunar month")
_ASKS_DAY = re.compile(r"哪一?天|几号|几月|几日|什么时候|何时|公历|阳历|新历|星期几|周几|礼拜几|多少号|哪一日|\bwhen\b|\bdate\b|what day|gregorian|solar|还有(?:多久|几天|多少天)")
_YEAR_BEFORE = re.compile(rf"(?:{_YEAR})\s*年?\s*的?\s*(?:{_MARK})?\s*的?\s*$")
_BORN = re.compile(r"^[^，,。;；、\n]{0,14}?(?:出生|生人|生的|生(?![意活日肖效产病气]))")
_BORN_BEFORE = re.compile(r"(?:生于|出生于|出生在|出生日期|出生时间|出生|生日|生辰|born)\s*(?:是|为|:|：|on|in|is)?\s*$")


Found = tuple[re.Match[str], int, int, "bool | None", "int | None", bool]


def _named_days(text: str) -> Iterator[Found]:
    """逐个给出 (命中处, 月, 日, 闰?, 写明的农历年, 是不是节日名)。"""
    for pattern, month, day in reversed(FESTIVALS):   # 「除夕」的英文写法含「new year」，先认它
        match = re.search(pattern, text)
        if match and not _AROUND.match(text[match.end():]):
            yield match, month, day, False, None, True
    if match := _LUNAR_DAY_EN.search(text):
        yield match, int(match.group("month")), int(match.group("day")), None, None, False
    for match in _LUNAR_DAY.finditer(text):
        month_text, day_text = match.group("month"), match.group("day")
        plainly_lunar = match.group("mark") or match.group("leap") or month_text in "正冬腊" or day_text[0] in "初廿卅"
        asked = not month_text.isdigit() and not day_text.isdigit() and _ASKS_DAY.search(text[match.end():])   # 「八月十五是哪天」
        if not (plainly_lunar or asked) or _AROUND.match(text[match.end():]):
            continue
        month = {"正": 1, "冬": 11, "腊": 12}.get(month_text) or lunar_number(month_text)
        year_text = match.group("y1") or match.group("y2")
        year = None if not year_text else int("".join(ch if ch.isdigit() else str("〇一二三四五六七八九".index(ch.replace("零", "〇"))) for ch in year_text))
        yield match, month, lunar_number(day_text), True if match.group("leap") else None, year, False


def _find(text: str) -> Found | None:
    return next(_named_days(text), None)


def _birthday_span(text: str) -> tuple[int, int] | None:
    for match, *_rest in _named_days(text):
        start, end = match.span()
        if year := _YEAR_BEFORE.search(text[:start]):   # 「1990年中秋」的年份不在节日名里
            start = year.start()
        if _BORN.match(text[end:]) or _BORN_BEFORE.search(text[:start]):
            return start, end
    return None


def is_birthday(text: str) -> bool:
    """「我农历1990年四月廿一上午十点生」「我1990年中秋出生」：句子里有农历写的出生日期。"""
    return _birthday_span(text) is not None


def without_birthday(text: str) -> str:
    """把农历写的出生日期连年份抹成空格，剩下的才是要看的日子。"""
    span = _birthday_span(text)
    return text if span is None else text[:span[0]] + " " * (span[1] - span[0]) + text[span[1]:]


def names_lunar_day(text: str) -> bool:
    """出生日期以外，还点名了一个农历日子或节日。"""
    return _find(without_birthday(text)) is not None


def asks_which_day(text: str) -> bool:
    """问的是「那天是公历几号」（要换算；光说一个农历日子也算），不是拿那天去推别的。"""
    if is_birthday(text) or (found := _find(text)) is None:
        return False
    start, end = found[0].span()
    return bool(_ASKS_DAY.search(text[end:end + 12]) or _ASKS_DAY.search(text[max(0, start - 20):start])) or len(text.strip(" ？?。")) <= end - start + 1


def _on(year: int, month: int, day: int, leap: bool | None) -> date | None:
    try:
        return lunar_calendar.to_solar(year, month, day or lunar_calendar.last_day(year, month), leap)
    except lunar_calendar.LunarDateError as exc:
        if exc.kind == "leap_ambiguous" and leap is None:
            return _on(year, month, day, False)   # 节日与日常说的「八月十五」都指平月
        return None


def lunar_day_in(text: str, today: tuple[int, int, int] | None, year_word: int | None) -> dict[str, Any] | None:
    """问句里点名的农历日子 → {date, year, word, lunar, other?}；没有 → None；没年份又没给今天 → {needs_context}。

    year_word：问句里说的年（2027 年 / 今年 / 明年，由调用方按 context 换好）。节日按「公历那一年里的那次」算（2027 年除夕 = 2027-02-05），
    写明「农历某年」的月日按农历年算；都没说就取今天起最近的一次。`other` = 另一种理解的那天。
    """
    found = _find(text)
    if found is None:
        return None
    match, month, day, leap, own_year, festival = found
    word = match.group(0).strip()
    year = own_year if own_year is not None else year_word
    if year is None and today is None:
        return {"needs_context": word}
    other = None
    if year is not None and (festival or own_year is None):
        by_solar = next((d for y in (year - 1, year) if (d := _on(y, month, day, leap)) and d.year == year), None)
        by_lunar = _on(year, month, day, leap)
        picked = by_solar or by_lunar
        if picked and by_lunar and by_lunar != picked:
            other = by_lunar
        if picked and today and year == today[0] and month == 12 and picked < date(*today) and other:
            picked, other = other, picked   # 年底问「今年除夕」，说的是还没到的那个
    elif year is not None:
        picked = _on(year, month, day, leap)
    else:
        now = date(*today)
        picked = next((d for y in (now.year - 1, now.year, now.year + 1) if (d := _on(y, month, day, leap)) and d >= now), None)
    if picked is None:
        return None
    return {"date": picked.isoformat(), "year": picked.year, "word": word, "lunar_day": True, **({"other": other.isoformat()} if other else {}),
            "source": "query" if own_year is not None else "query+context"}
