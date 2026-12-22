"""dispatch / hecan 的逐技法载荷规划（v0.50.0-dev）：按时间角色拼载荷，缺什么事实就明说缺什么。

v0.49 之前 dispatch 把同一份出生数据原样发给每个被选中的技法（`payload_for_tool = dict(base_birth)`）：
奇门起的是出生时刻的局、塔罗拿出生时刻当种子、「今天黄历」查出生那天、太阳返照不知道推哪一年；
`preferences`（如 zodiacal=1）与用户的问题根本到不了技法。

这里是纯函数（不碰服务、不联网），dispatch 与闸门共用同一份规划：
- 每个技法按 `engine/time_roles.py` 的角色取时刻：`natal` 用出生数据；`moment` 只用 `context`（AI 客户端
  知道「此刻」，服务端不拿自己的钟当用户的此刻）；`natal+target` 的目标来自问句里的明确日期 / 年份、或
  「今年 / 明年」+ `context.date`、或 `context` 的时刻；出生数据**永不**顶替起课时刻。
- 偏好（`preferences` 与请求顶层的额外键）只交给声明了该字段的技法；没有任何选中技法接受的键 → 警告点名。
- 技法声明了 `question` / `askEvent` 就把用户原话带过去（没显式给的话）。
- 缺的是只有用户知道的事实（起课时刻、第二个人、要推的年份、卦名……）→ `missing`，由 dispatch 结构化拒绝。

每个技法的规划带 `time_basis`：用了哪个时刻、来自哪里（context / birth / query / query+context）。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from horosa_skill.cn_vocab import CN_VOCABULARIES
from horosa_skill.engine.fengshui_query import read_query
from horosa_skill.engine.folk_query import OWN_NAME, WUYUN, lots_in, name_in
from horosa_skill.engine.intents import SOLAR_TERM_NAMES
from horosa_skill.engine.lookup_question import celebrity_lookup, history_lookup
from horosa_skill.engine.lunar_in_question import asks_which_day, is_birthday, lunar_day_in, without_birthday
from horosa_skill.engine.named_in_question import DECK_WORDS, RETROGRADE, bodies_in, hexagrams_in
from horosa_skill.engine.pair_modes import PAIR_MODES, PAIR_SECTIONS, WESTERN, modes_in
from horosa_skill.engine.places_in_question import destinations_in
from horosa_skill.engine.query_text import normalize_query
from horosa_skill.engine.registry import TOOL_DEFINITIONS
from horosa_skill.engine.synonyms import display_name
from horosa_skill.engine.time_roles import (
    CALENDAR_LOOKUPS,
    LOOKUP,
    MOMENT,
    NATAL,
    NATAL_MOMENT,
    NATAL_TARGET,
    TARGET_STYLE,
    TWO_PARTY,
    WINDOW,
    YEAR,
    time_role,
)
from horosa_skill.errors import bilingual
from horosa_skill.textscript import fold_to_simplified
from horosa_skill.western_vocab import SIGN_CODE_LABELS

MOMENT_FIELDS = ("date", "time", "zone", "lat", "lon")
# 只是确认标记 / 存档开关，不是技法设置：照常透传，不算「没人接受的偏好」。
_CONFIRMATION_KEYS = ("agent_confirmed_settings", "defaults_accepted", "clarification_notes", "knowledge")
# dispatch 自己的键（不转发给技法）。
_DISPATCH_KEYS = frozenset({
    "query", "subject", "birth", "context", "preferences", "save_result", "tools", "max_tools", "profile",
    "request", "place", "response_view", *_CONFIRMATION_KEYS,
})

_ISO_DATE = re.compile(r"(?<!\d)((?:1[6-9]|2\d)\d{2})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)")
_CN_DATE = re.compile(r"((?:1[6-9]|2\d)\d{2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*[日号]")
_CN_YEAR = re.compile(r"((?:1[6-9]|2\d)\d{2})\s*年")
_EN_YEAR = re.compile(r"\b(?:in|for|of|during|year)\s+((?:1[6-9]|2\d)\d{2})\b|\b((?:19|20)\d{2})\b")
_RELATIVE_YEAR = (("前年", -2), ("去年", -1), ("今年", 0), ("明年", 1), ("后年", 2), ("後年", 2),
                  ("last year", -1), ("this year", 0), ("next year", 1))
_RELATIVE_DAY = (("大后天", 3), ("前天", -2), ("昨天", -1), ("今天", 0), ("今日", 0), ("今晚", 0), ("明天", 1), ("后天", 2), ("後天", 2),
                 ("yesterday", -1), ("today", 0), ("tonight", 0), ("daily", 0), ("tomorrow", 1))


@dataclass
class PlanInputs:
    query: str = ""
    birth: dict[str, Any] = field(default_factory=dict)          # 给本命类技法的出生载荷（可带 profile 引用）
    birth_fields: dict[str, Any] = field(default_factory=dict)   # 展开后的出生字段（判断缺什么用）
    context: dict[str, Any] = field(default_factory=dict)
    preferences: dict[str, Any] = field(default_factory=dict)
    inner: dict[str, Any] | None = None
    outer: dict[str, Any] | None = None
    subject_year: int | None = None
    gua_names: list[str] = field(default_factory=list)
    confirmation: dict[str, Any] = field(default_factory=dict)


@dataclass
class ToolPlan:
    tool: str
    payload: dict[str, Any]
    role: str
    time_basis: dict[str, Any] | None = None
    missing: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    used_keys: set[str] = field(default_factory=set)


def _fields(tool: str) -> set[str]:
    definition = TOOL_DEFINITIONS.get(tool)
    return set(definition.input_model.model_fields) if definition else set()


def _required(tool: str) -> set[str]:
    definition = TOOL_DEFINITIONS.get(tool)
    if definition is None:
        return set()
    return {name for name, info in definition.input_model.model_fields.items() if info.is_required()}


def _present(value: Any) -> bool:
    return value is not None and value != "" and value != []


def _date_parts(value: Any) -> tuple[int, int, int] | None:
    """「YYYY-MM-DD」（年可带负号、可超过四位：dateStrSafe.leadingYearOf 口径）→ (年, 月, 日)。"""
    match = re.match(r"\s*(-?\d{4,})[-/](\d{1,2})[-/](\d{1,2})", str(value or ""))
    return (int(match.group(1)), int(match.group(2)), int(match.group(3))) if match else None


def _fmt_date(year: int, month: int, day: int) -> str:
    sign = "-" if year < 0 else ""
    return f"{sign}{abs(year):04d}-{month:02d}-{day:02d}"


def _shift_day(date_text: str, days: int) -> str | None:
    from datetime import date, timedelta

    parts = _date_parts(date_text)
    if parts is None:
        return None
    try:
        return (date(*parts) + timedelta(days=days)).isoformat()
    except ValueError:
        return None


_BIRTH_YEAR_AFTER = re.compile(r"^\s*(?:年)?\s*(?:\d{1,2}\s*月[^，,。]{0,8})?(?:出生|生人|生的|生)")
_BIRTH_YEAR_BEFORE = re.compile(r"(?:born|birth)\s*(?:in|on|year)?\s*$", re.IGNORECASE)


def _target_year_in(text: str) -> int | None:
    """问句里的目标年份；「1990年出生」「born in 1990」这种出生年份不算。"""
    for pattern in (_CN_YEAR, _EN_YEAR):
        for match in pattern.finditer(text):
            group = next((g for g in match.groups() if g), None)
            if group is None:
                continue
            start, end = match.span()
            if _BIRTH_YEAR_AFTER.match(text[end:]) or _BIRTH_YEAR_BEFORE.search(text[:start]):
                continue
            return int(group)
    return None


# 出生日期不是要推的日期：「1990年5月15日生」「生于 1990-05-15」「born 1990-05-15」。
_BIRTH_AFTER = re.compile(r"^[^，,。;；、\n]{0,14}?(?:出生|生人|生的|生(?![意活日肖效产病气]))")
_BIRTH_BEFORE = re.compile(r"(?:生于|出生于|出生在|出生日期|出生时间|出生|生日|生辰|born|birth ?date|birthday|\bdob)\s*(?:是|为|:|：|on|in|is)?\s*$", re.IGNORECASE)


def _is_birth(text: str, match: re.Match[str]) -> bool:
    return bool(_BIRTH_AFTER.match(text[match.end():]) or _BIRTH_BEFORE.search(text[:match.start()]))


def _without_birth(text: str, birth_date: Any) -> str:
    """把问句里的出生日期抹成空格：它不是要推的日子（以前「我1990年5月15日生，看明年八字」推的是 1990 年）。"""
    folded = normalize_query(text)
    if is_birthday(folded):
        text = without_birthday(folded)
    known = _date_parts(birth_date)
    for pattern in (_ISO_DATE, _CN_DATE):
        for match in list(pattern.finditer(text)):
            if _is_birth(text, match) or tuple(int(group) for group in match.groups()) == known:
                text = text[:match.start()] + " " * (match.end() - match.start()) + text[match.end():]
    return text


# 只有月日没有年的写法：「3月15日」「三月十五号」。农历的不算（「农历三月十五」另说）。
_DAY_NUMBER = r"(\d{1,2}|[二三]?十[一二三四五六七八九]?|[一二三四五六七八九])"
_MONTH_DAY = re.compile(rf"(?<![\d十第历曆])\s*(\d{{1,2}}|十[一二]?|[一二三四五六七八九])\s*月\s*{_DAY_NUMBER}\s*[日号號]")


def _cn_number(text: str) -> int | None:
    """1–39 的阿拉伯数字或中文数字。"""
    if text.isdigit():
        return int(text)
    digits = {word: index + 1 for index, word in enumerate("一二三四五六七八九")}
    tens, ten, ones = text.partition("十")
    if not ten:
        return digits.get(text)
    return (digits.get(tens, 1)) * 10 + digits.get(ones, 0)


# 「周三」「下周三」「next Friday」：没有「这 / 下 / 上」就取今天起最近的那个；「周日小限」是技法名，「每周三」不是某一天。
_WEEKDAY = re.compile(r"(?<!每)(上|这|本|下)?个?(?:周|星期|礼拜)([一二三四五六日天])(?!小限)")
_WEEKDAY_EN = re.compile(r"\b(?:(this|next|last|on|for)\s+)?(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", re.IGNORECASE)
_EN_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def _weekday_in(text: str, context: dict[str, Any]) -> dict[str, Any] | None:
    from datetime import date

    zh, en = _WEEKDAY.search(text), _WEEKDAY_EN.search(text)
    if zh:
        word, which, index = zh.group(0), zh.group(1), "一二三四五六日".index(zh.group(2).replace("天", "日"))
    elif en:
        word, which, index = en.group(0), {"next": "下", "last": "上"}.get((en.group(1) or "").lower()), _EN_WEEKDAYS.index(en.group(2).lower())
    else:
        return None
    today = _date_parts(context.get("date"))
    if today is None:
        return {"needs_context": word}
    offset = index - date(*today).weekday()
    offset += {"上": -7, "下": 7}.get(which or "", 0) if which else (7 if offset < 0 else 0)
    shifted = _shift_day(_fmt_date(*today), offset)
    return {"date": shifted, "year": int(shifted[:4]), "source": "query+context", "word": word, "resolved_weekday": True} if shifted else None


def _month_day_in(text: str, today: tuple[int, int, int] | None, year: int | None) -> dict[str, Any] | None:
    """「3月15日」：句子里另说了年（明年 / 2027 年）就配那一年，否则取今天起最近的一个，并写明是推断的。"""
    match = _MONTH_DAY.search(text)
    if match is None or _is_birth(text, match):
        return None
    month, day = _cn_number(match.group(1)), _cn_number(match.group(2))
    if not (month and day and 1 <= month <= 12 and 1 <= day <= 31):
        return None
    word = match.group(0).strip()
    if year is not None:
        return {"date": _fmt_date(year, month, day), "year": year, "word": word}
    if today is None:
        return {"needs_context": word}
    year = today[0] if (month, day) >= today[1:] else today[0] + 1
    return {"date": _fmt_date(year, month, day), "year": year, "source": "query+context", "word": word, "assumed_year": year}


def _lunar_target(text: str, today: tuple[int, int, int] | None) -> dict[str, Any] | None:
    """「今年中秋」「农历八月十五」「2027年除夕」→ 公历那一天（出生日期已由 `_without_birth` 抹掉）。"""
    folded = normalize_query(text)
    year = _target_year_in(folded)
    if year is None and today:
        year = next((today[0] + offset for word, offset in _RELATIVE_YEAR if word in folded), None)
    return lunar_day_in(folded, today, year)


def query_target(query: str, context: dict[str, Any], birth_date: Any = None) -> dict[str, Any] | None:
    """问句里明说的目标：完整日期 > 年份 > 「今年 / 明年」+ context.date。都没有 → None。

    只认这几种明确写法，不做自由文本的日期理解（那是留给维护者决定的事）。"""
    text = _without_birth(query or "", birth_date)
    if lunar := _lunar_target(text, _date_parts(context.get("date"))):
        return lunar
    for pattern in (_ISO_DATE, _CN_DATE):
        match = pattern.search(text)
        if match:
            year, month, day = (int(group) for group in match.groups())
            return {"date": f"{year:04d}-{month:02d}-{day:02d}", "year": year, "source": "query"}
    today = _date_parts(context.get("date"))
    year = _target_year_in(text)
    if year is not None:
        return {"year": year, "source": "query", **(_month_day_in(text, today, year) or {})}
    lowered = text.lower()
    for word, offset in _RELATIVE_DAY:
        if word in lowered:
            base = context.get("date")
            if not _date_parts(base):
                return {"needs_context": word}
            shifted = _shift_day(str(base), offset)
            if shifted:
                return {"date": shifted, "year": int(shifted[:4]), "source": "query+context", "word": word}
    if weekday := _weekday_in(text, context):
        return weekday
    for word, offset in _RELATIVE_YEAR:
        if word in lowered:
            base = _date_parts(context.get("date"))
            if base is None:
                return {"needs_context": word}
            year = base[0] + offset
            return {"year": year, "source": "query+context", "word": word, **(_month_day_in(text, today, year) or {})}
    return _month_day_in(text, today, None)


# 「这周 / 下个月 / 3 月」这类时段。周按周一到周日算；都要 context.date 作今天。
_RELATIVE_WEEK = (("下下周", 2), ("下周", 1), ("下星期", 1), ("下个星期", 1), ("上周", -1), ("上星期", -1), ("本周", 0), ("这周", 0), ("这一周", 0),
                  ("这星期", 0), ("这个星期", 0), ("本星期", 0), ("next week", 1), ("last week", -1), ("this week", 0), ("weekly", 0))
_RELATIVE_MONTH = (("下下个月", 2), ("下个月", 1), ("下月", 1), ("上个月", -1), ("上月", -1), ("本月", 0), ("这个月", 0), ("这月", 0),
                   ("next month", 1), ("last month", -1), ("this month", 0), ("monthly", 0))
_MONTH_NUMBER = r"(\d{1,2}|十[一二]?|[一二三四五六七八九])"
_YEAR_MONTH = re.compile(rf"((?:1[6-9]|2\d)\d{{2}})\s*(?:年\s*{_MONTH_NUMBER}\s*月(?!\s*\d)|[-/](\d{{1,2}})(?![-/\d]))")
_BARE_MONTH = re.compile(rf"(?<![\d十第历曆])\s*{_MONTH_NUMBER}\s*月(?!\s*\d)")
_CN_MONTHS = {word: index + 1 for index, word in enumerate(("一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一", "十二"))}


def _month_number(text: str) -> int | None:
    month = int(text) if text.isdigit() else _CN_MONTHS.get(text)
    return month if month and 1 <= month <= 12 else None


def _month_span(year: int, month: int) -> tuple[str, str]:
    from calendar import monthrange

    return _fmt_date(year, month, 1), _fmt_date(year, month, monthrange(year, month)[1])


def query_window(query: str, context: dict[str, Any], birth_date: Any = None) -> dict[str, Any] | None:
    """问句里的时段 → {grain: day|week|month|year, from, to, year, source}；没有 → None；说了相对时段而没给今天 → {needs_context}。

    比 `query_target` 多认周和月，并给出起止两端——八字 / 紫微的流月流日、星历的区间都要两端。"""
    text = _without_birth(query or "", birth_date).lower()
    target = query_target(query, context, birth_date)
    if target and target.get("date"):
        return {**{key: target[key] for key in ("word", "assumed_year") if key in target}, "grain": "day", "from": target["date"],
                "to": target["date"], "year": target["year"], "source": target["source"]}
    for match in _YEAR_MONTH.finditer(text):
        year, month = int(match.group(1)), _month_number(match.group(2) or match.group(3))
        if month and not _is_birth(text, match):
            start, end = _month_span(year, month)
            return {"grain": "month", "from": start, "to": end, "year": year, "source": "query"}
    today = _date_parts(context.get("date"))
    if target and target.get("needs_context") and target["needs_context"] not in {word for word, _ in _RELATIVE_YEAR}:
        return target
    for words, grain in ((_RELATIVE_WEEK, "week"), (_RELATIVE_MONTH, "month")):
        for word, offset in words:
            if word not in text:
                continue
            if today is None:
                return {"needs_context": word}
            if grain == "month":
                index = today[0] * 12 + today[1] - 1 + offset
                start, end = _month_span(index // 12, index % 12 + 1)
            else:
                from datetime import date

                start = _shift_day(_fmt_date(*today), offset * 7 - date(*today).weekday())
                end = _shift_day(start, 6)
            return {"grain": grain, "from": start, "to": end, "year": int(start[:4]), "source": "query+context", "word": word}
    if target and target.get("needs_context"):
        return target
    if target and target.get("year"):
        # 「明年 3 月」「明年三月」：年 + 光说月份（农历月份不算公历月，不换）
        month = next((value for match in _BARE_MONTH.finditer(text)
                      if not _is_birth(text, match) and (value := _month_number(match.group(1)))), None)
        if month:
            start, end = _month_span(target["year"], month)
            return {"grain": "month", "from": start, "to": end, "year": target["year"], "source": target["source"]}
        return {"grain": "year", "from": _fmt_date(target["year"], 1, 1), "to": _fmt_date(target["year"], 12, 31),
                "year": target["year"], "source": target["source"]}
    return None


def _fact(fact: str, fields: list[str], zh: str, en: str, *, agent_note: str = "") -> dict[str, Any]:
    """`question` 是问用户的话（审计 S-04(e)：不夹「放进 context」这类给 AI 的话）；给 AI 的放 `agent_note`。
    地点问城市名即可：place 一个键补齐坐标与当日时区（审计 S-06），不让用户报时区。"""
    return {"fact": fact, "fields": fields, "question": bilingual(zh, en), **({"agent_note": agent_note} if agent_note else {})}


def _moment_fact(tool: str, missing: list[str], *, candidate: bool = False) -> dict[str, Any]:
    name = display_name(tool)
    if candidate:
        zh = f"{name}评估的是一个候选时刻：要评估的是哪一天、几点，在哪个城市？"
        en = f"{name} evaluates one candidate moment: which date and time, and in which city?"
        note = "Put the moment in `context` (date, time, place)."
    else:
        zh = f"{name}按提问的那一刻起盘：现在（或你想问的那一刻）是几月几日几点，你在哪个城市？"
        en = f"{name} is cast for the moment of the question: what are the date and time of that moment, and which city are you in?"
        note = ("Put the moment in `context` (date, time, place). The server never takes its own clock as the user's 'now'; "
                "you know the current time and the user's location, so fill them in. Birth data cannot stand in for it.")
    return _fact("question_moment", [f"context.{key}" for key in missing], zh, en, agent_note=note)


def _birth_fact(tool: str, missing: list[str]) -> dict[str, Any]:
    name = display_name(tool)
    return _fact(
        "birth_data", [f"birth.{key}" for key in missing],
        f"{name}需要出生数据：请告诉我出生日期、时间和出生城市（缺：{', '.join(missing)}）。",
        f"{name} needs birth data: the birth date, time and city (missing: {', '.join(missing)}).",
    )


def _plan_which_day(plan: ToolPlan, inputs: PlanInputs) -> None:
    """「今年中秋是几号」：问的是历法，不是某地某刻。农历按东八区定（calendar_month 同一口径），取那天正午——不问用户在哪、几点。"""
    day = query_target(inputs.query, inputs.context) or {}
    if not day.get("date"):
        plan.missing.append(_fact(
            "target_year", ["context.date"], f"「{day.get('needs_context') or inputs.query}」要看哪一年的？",
            f"Which year's '{day.get('needs_context') or inputs.query}' is meant?",
            agent_note="Give today's date in context.date, or name the year in the question. No place or time is needed.",
        ))
        return
    plan.payload = {"date": day["date"], "time": "12:00", "zone": "+08:00", "lon": "120e00"}
    plan.time_basis = {"role": MOMENT, "moment": _moment_view(plan.payload), "source": day["source"],
                       "rule": "a calendar question: the Chinese calendar is defined at UTC+8, read at noon of that day"}


def _context_moment(context: dict[str, Any], wanted: tuple[str, ...]) -> tuple[dict[str, Any], list[str]]:
    payload: dict[str, Any] = {}
    missing: list[str] = []
    for key in wanted:
        if _present(context.get(key)):
            payload[key] = context[key]
        elif key in ("lat", "lon") and _present(context.get("gps" + key.capitalize())):
            payload["gps" + key.capitalize()] = context["gps" + key.capitalize()]
        else:
            missing.append(key)
    return payload, missing


def _apply_preferences(plan: ToolPlan, inputs: PlanInputs, fields: set[str]) -> None:
    for key, value in inputs.preferences.items():
        if key in fields and key not in plan.payload:
            plan.payload[key] = value
            plan.used_keys.add(key)
        elif key in fields:
            plan.used_keys.add(key)


# 用户在问句里点名的设置：「凯尔特十字」以前拿到三张牌且无披露——dispatch 只从原话取年份。词表确定性匹配（不靠模型），
# 唯一命中且调用方没另给才采用，warnings 写明「取自问句」；同时提到两种不替用户挑。值必须是引擎词表里的键（tool_table options_keys）。
QUERY_SETTINGS: dict[str, dict[str, tuple[tuple[tuple[str, ...], str, str], ...]]] = {
    "tarot": {"spread": (
        (("凯尔特十字", "凯尔特", "celtic cross", "celtic"), "celtic", "凯尔特十字"),
        (("马蹄阵", "马蹄", "horseshoe"), "horseshoe", "马蹄阵"),
        (("单张", "一张牌", "single card"), "single", "单张"),
        (("关系牌阵", "relationship spread"), "relation", "关系牌阵"),
        (("生命之树", "tree of life"), "tree_of_life", "生命之树"),
        (("十二宫牌阵", "星座牌阵", "zodiac spread"), "zodiac", "十二宫牌阵"),
        (("grand tableau", "大牌阵", "三十六张"), "grand_tableau", "雷诺曼 Grand Tableau"),
    ), "deck": tuple((words, key, label) for key, label, words in DECK_WORDS)},
}


def _apply_query_settings(plan: ToolPlan, inputs: PlanInputs, fields: set[str]) -> None:
    text = (inputs.query or "").lower()
    if not text:
        return
    for field_name, options in QUERY_SETTINGS.get(plan.tool, {}).items():
        if field_name not in fields or _present(plan.payload.get(field_name)):
            continue
        hits = {value: label for words, value, label in options if any(word.lower() in text for word in words)}
        name = display_name(plan.tool)
        if len(hits) == 1:
            value, label = next(iter(hits.items()))
            plan.payload[field_name] = value
            plan.warnings.append(bilingual(
                f"{name}的 {field_name} 取自问句：{label}（{field_name}={value}）；要别的请显式给 {field_name}。",
                f"{plan.tool} {field_name} taken from the question: {label} ({field_name}={value}); pass {field_name} to choose another.",
            ))
        elif len(hits) > 1:
            plan.warnings.append(bilingual(
                f"问句里同时提到 {' / '.join(hits.values())}，{name}的 {field_name} 没有替你选，按缺省起；要哪种请显式给 {field_name}。",
                f"The question names several {field_name} values ({', '.join(hits)}); {plan.tool} used its default — pass {field_name}.",
            ))


def _apply_pair_modes(plan: ToolPlan, inputs: PlanInputs) -> None:
    """合盘：问句点名了哪几门（八字合婚 / 紫微合盘 / 西洋合盘）就排哪几门；没点名 → 三门都排（后两门纯本地、各一小段）。"""
    if _present(plan.payload.get("modes")):
        return
    named = modes_in(inputs.query)
    if named == [WESTERN]:
        return   # 技法缺省
    plan.payload["modes"] = named or [WESTERN, *PAIR_SECTIONS]
    shown = [PAIR_MODES.labels[mode].removesuffix("（缺省）") for mode in plan.payload["modes"]]
    if named:
        plan.warnings.append(bilingual(
            f"问的是{'、'.join(shown)}，只排{'这一门' if len(shown) == 1 else '这几门'}（modes）；另外几门请说明或传 modes。",
            f"Only the comparison{'s' if len(named) > 1 else ''} asked for: {', '.join(named)} (modes); pass modes for the others.",
        ))
    else:
        plan.warnings.append(bilingual(
            f"没有点名哪一门合盘，{'、'.join(shown)}都排了（modes）；它们各自独立，结论不一致时要分开说。",
            "No system was named, so Western synastry, BaZi matching and Zi Wei comparison were all run (modes). They are independent: report disagreements separately.",
        ))


def _disclose_assumed_year(plan: ToolPlan, inputs: PlanInputs) -> None:
    """「3月15日」没写年份：按今天起最近的一个取；「下周三」换成了哪一天——用上了就说明白。"""
    target = query_target(inputs.query, inputs.context, inputs.birth_fields.get("date")) or {}
    if not (target.get("assumed_year") or target.get("resolved_weekday") or target.get("lunar_day")):
        return
    period = plan.payload.get("period")
    used = [*plan.payload.values(), *(period.values() if isinstance(period, dict) else ())]
    if target.get("lunar_day") and any(str(value).startswith(target["date"]) for value in used):
        other = target.get("other")
        plan.warnings.append(bilingual(
            f"「{target['word']}」按农历月表换成公历 {target['date']}" + (f"；按另一种年份算法是 {other}。" if other else "。"),
            f"'{target['word']}' is {target['date']} in the Gregorian calendar (from the lunar month table)" + (f"; counted by the other year convention it is {other}." if other else "."),
        ))
        return
    if target.get("resolved_weekday") and any(str(value).startswith(target["date"]) for value in used):
        plan.warnings.append(bilingual(
            f"「{target['word']}」按 {target['date']} 算；不是这一天请写明日期。",
            f"'{target['word']}' was read as {target['date']}; state the date to change it.",
        ))
    elif any(str(value).startswith(target["date"]) for value in used):
        plan.warnings.append(bilingual(
            f"「{target['word']}」没写年份，按今天起最近的一个取 {target['date']}；不是这一年请写明年份。",
            f"'{target['word']}' names no year, so the next one from today was used: {target['date']}. State the year to change it.",
        ))


def _apply_question(plan: ToolPlan, inputs: PlanInputs, fields: set[str]) -> None:
    question = (inputs.query or "").strip()
    if not question:
        return
    for key in ("question", "askEvent"):
        if key in fields and not _present(plan.payload.get(key)):
            plan.payload[key] = question


def _target_for(tool: str, inputs: PlanInputs) -> tuple[dict[str, Any], dict[str, Any] | None, list[dict[str, Any]]]:
    """natal+target：返回 (写进载荷的目标键, time_basis 片段, missing)。"""
    style = TARGET_STYLE[tool]
    if style == "startDate":
        # 只给起始日的话技法只列 90 天：问「2027 年」「下周」要的是那一整段；单说某一天仍从那天起列 90 天。
        window = query_window(inputs.query, inputs.context, inputs.birth_fields.get("date"))
        if window and window.get("grain") in ("week", "month", "year"):
            span = {"startDate": window["from"], "endDate": window["to"]}
            return dict(span), {"target": span, "target_source": window["source"], "target_rule": f"{window['grain']} → first to last day"}, []
    birth_parts = _date_parts(inputs.birth_fields.get("date"))
    birth_time = str(inputs.birth_fields.get("time") or "").strip() or None
    explicit = query_target(inputs.query, inputs.context, inputs.birth_fields.get("date"))
    if explicit and explicit.get("needs_context"):
        word = explicit["needs_context"]
        return {}, None, [_fact(
            "target_year", ["context.date"],
            f"问句说的是「{word}」：请在 context.date 里给出今天的日期（服务端不拿自己的时钟当用户的今天），或直接写明年份 / 日期。",
            f"The query says '{word}': give today's date in context.date (the server does not assume its own clock is "
            "the user's today), or state the year / date explicitly.",
        )]
    date = year = None
    time_text = None
    source = None
    if explicit:
        date, year, source = explicit.get("date"), explicit.get("year"), explicit["source"]
    elif _date_parts(inputs.context.get("date")):
        year, month, day = _date_parts(inputs.context["date"])
        date = _fmt_date(year, month, day)
        time_text = inputs.context.get("time")
        source = "context"
    if year is None:
        return {}, None, [_fact(
            "target", ["context.date (或问句里的年份 / 日期)"],
            f"{display_name(tool)}要推到哪一年 / 哪一天？请在问句里写明，或在 context.date 给出当前日期。",
            f"Which year / date should {display_name(tool)} be cast for? State it in the query, or give the current "
            "date in context.date.",
        )]

    def birthday_in(target_year: int) -> str | None:
        if birth_parts is None:
            return None
        month, day = birth_parts[1], birth_parts[2]
        if month == 2 and day == 29:
            day = 28
        return _fmt_date(target_year, month, day)

    note = None
    if date is None:
        # 只有年份：落到那一年的生日（与 _RETURN_DEFAULTS 写明的「当年 + 出生月日 + 出生时分」同一规则）。
        if style in ("startYear", "timelineStartYear"):
            pass
        elif style == "startDate":
            date = _fmt_date(year, 1, 1)
            note = "year → Jan 1"
        elif tool in ("lunarreturn", "liureng_runyear"):
            return {}, None, [_fact(
                "target", ["context.date"],
                f"{display_name(tool)}需要具体日期，不只是年份：请写明哪一天，或在 context.date 给出当前日期。",
                f"{display_name(tool)} needs a specific date, not just a year: name the day, or give the current date in context.date.",
            )]
        else:
            date = birthday_in(year)
            time_text = birth_time
            note = "year → birthday in that year"
    payload: dict[str, Any] = {}
    if style == "datetime":
        payload["datetime"] = f"{date} {time_text or birth_time or '12:00:00'}"
    elif style == "targetDate":
        payload["targetDate"] = date
        if time_text:
            payload["targetTime"] = time_text
    elif style == "asOf":
        payload["asOf"] = date
    elif style == "startDate":
        payload["startDate"] = date
    elif style == "startYear":
        payload["startYear"] = year
    elif style == "timelineStartYear":
        payload["timelineStartYear"] = year
    elif style == "guaDate":
        payload["guaDate"] = date
        if time_text:
            payload["guaTime"] = time_text
        if _present(inputs.context.get("zone")):
            payload["guaZone"] = inputs.context["zone"]
    # 目标时刻取自 context（用户「此刻」的日期 + 钟点）：钟点是用户所在地的钟面，时区必须跟着 context 走——以前只透 datetime，
    # 时区落回本命（人在纽约 10:00 问，按上海 1990 年的 +09:00 起，差 14 小时）。地点不动（返照 / 流年按出生地还是现居地是流派选择）。
    if source == "context" and time_text and style in ("datetime", "targetDate") and "dirZone" in _fields(tool) \
            and _present(inputs.context.get("zone")):
        payload["dirZone"] = inputs.context["zone"]
    basis = {"target": {k: v for k, v in payload.items()}, "target_source": source}
    if note:
        basis["target_rule"] = note
    return payload, basis, []


def plan_tool(tool: str, inputs: PlanInputs) -> ToolPlan:
    role = time_role(tool) or LOOKUP
    fields = _fields(tool)
    required = _required(tool)
    plan = ToolPlan(tool=tool, payload={}, role=role)

    def need_birth() -> None:
        wanted = [key for key in MOMENT_FIELDS if key in required]
        missing = [key for key in wanted if not _present(inputs.birth_fields.get(key))
                   and not (key in ("lat", "lon") and _present(inputs.birth_fields.get("gps" + key.capitalize())))]
        if missing:
            plan.missing.append(_birth_fact(tool, missing))

    if tool == "ephemeris" and not _present(inputs.birth_fields.get("date")) and RETROGRADE.search((inputs.query or "").lower()):
        _plan_sky_events(plan, inputs)
    elif role in (NATAL, NATAL_TARGET, NATAL_MOMENT):
        # 性别是给要它的技法的（八字 / 紫微…）：西占推运不收，以前照样下发，换来一句「gender 不是本技法的参数」。
        plan.payload = {key: value for key, value in inputs.birth.items() if key not in ("gender", "sex") or key in fields}
        need_birth()
        plan.time_basis = {"role": role, "birth": _moment_view(inputs.birth_fields), "source": "birth"}
        if role in (NATAL_TARGET, NATAL_MOMENT):
            target, basis, missing = _target_for(tool, inputs)
            plan.payload.update(target)
            plan.missing.extend(missing)
            if basis:
                plan.time_basis.update(basis)
    elif tool == "nongli_time" and asks_which_day(normalize_query(inputs.query or "")):
        _plan_which_day(plan, inputs)
    elif role == MOMENT:
        wanted = tuple(key for key in MOMENT_FIELDS if key in fields)
        if tool in CALENDAR_LOOKUPS:
            wanted = tuple(key for key in MOMENT_FIELDS if key in required) or ("date",)
            explicit = query_target(inputs.query, inputs.context)
            context = dict(inputs.context)
            source = "context"
            if explicit and explicit.get("date"):
                context["date"] = explicit["date"]
                source = explicit["source"]
            elif explicit and explicit.get("needs_context"):
                pass
            moment, missing = _context_moment(context, wanted)
            for key in ("zone", "lat", "lon"):
                if key in fields and key not in moment and _present(inputs.context.get(key)):
                    moment[key] = inputs.context[key]
        else:
            moment, missing = _context_moment(inputs.context, wanted)
            source = "context"
        plan.payload = moment
        if missing:
            plan.missing.append(_moment_fact(tool, missing, candidate=(tool in ("election", "qizhengelection"))))
        plan.time_basis = {"role": role, "moment": _moment_view(moment), "source": source}
        # 求测人的性别（六爻 / 金口诀 / 太乙 …）是问事人的属性，不是时刻：出生数据里有就带上。
        for key in ("gender", "sex"):
            if key in fields and _present(inputs.birth_fields.get(key)):
                plan.payload.setdefault(key, inputs.birth_fields[key])
    elif role == WINDOW:
        moment, missing = _context_moment(inputs.context, tuple(key for key in MOMENT_FIELDS if key in required))
        plan.payload = moment
        for key in ("startDate", "endDate", "startTime", "endTime", "conditions", "pos"):
            if _present(inputs.context.get(key)):
                plan.payload[key] = inputs.context[key]
        if missing:
            plan.missing.append(_moment_fact(tool, missing))
        if not (_present(plan.payload.get("startDate")) and _present(plan.payload.get("endDate"))):
            plan.missing.append(_fact(
                "search_window", ["context.startDate", "context.endDate"],
                f"{display_name(tool)}要在哪段时间里找？请给出起止日期（context.startDate / context.endDate）和要满足的条件。",
                f"Which date range should {display_name(tool)} search? Give context.startDate / context.endDate and the conditions.",
            ))
        plan.time_basis = {"role": role, "window": {k: plan.payload.get(k) for k in ("startDate", "endDate") if k in plan.payload}, "source": "context"}
    elif role == YEAR:
        explicit = query_target(inputs.query, inputs.context)
        year = None
        source = None
        if explicit and explicit.get("year"):
            year, source = explicit["year"], explicit["source"]
        elif inputs.subject_year:
            year, source = inputs.subject_year, "subject.year"
        elif _date_parts(inputs.context.get("date")):
            year, source = _date_parts(inputs.context["date"])[0], "context"
        if year is None:
            plan.missing.append(_fact(
                "target_year", ["subject.year", "context.date"],
                f"{display_name(tool)}看哪一年？请写明年份（或在 context.date 给出当前日期）。",
                f"Which year should {display_name(tool)} cover? State the year (or give the current date in context.date).",
            ))
        else:
            plan.payload["year"] = year
        place, missing = _context_moment(inputs.context, tuple(key for key in ("zone", "lat", "lon") if key in fields))
        plan.payload.update(place)
        if any(key in required for key in missing):
            plan.missing.append(_fact(
                "place", [f"context.{key}" for key in missing],
                f"{display_name(tool)}的时刻按地点的时区算：请在 context 给出地点（place，或 zone + lat/lon）。不默认东八区。",
                f"{display_name(tool)} times depend on the place's time zone: give the place in `context` (place, or zone + "
                "lat/lon). No +08:00 default is assumed.",
            ))
        if "time" in fields and _present(inputs.context.get("time")):
            plan.payload["time"] = inputs.context["time"]
        plan.time_basis = {"role": role, "year": year, "source": source}
    elif role == TWO_PARTY:
        inner = inputs.inner or (inputs.birth or None)
        outer = inputs.outer
        if inner:
            plan.payload["inner"] = dict(inner)
        if outer:
            plan.payload["outer"] = dict(outer)
        if not outer:
            plan.missing.append(_fact(
                "second_person", ["subject.outer"],
                "合盘需要两个人的出生数据：请告诉我对方的出生日期、时间和出生城市。",
                "A relationship chart needs both people's birth data: the other person's birth date, time and city.",
                agent_note="subject.inner = the user, subject.outer = the other person.",
            ))
        if not inner:
            plan.missing.append(_birth_fact(tool, ["date", "time", "zone", "lat", "lon"]))
        plan.time_basis = {"role": role, "source": "subject.inner/outer" if inputs.inner else "birth + subject.outer"}
    else:  # LOOKUP
        if tool in ("gua_desc", "gua_meiyi"):
            names = [str(name) for name in inputs.gua_names if str(name).strip()]
            if not names and (names := hexagrams_in(inputs.query)):
                plan.warnings.append(bilingual(
                    f"卦名取自问句：{'、'.join(names)}；不对请用 subject.gua_names 指定。",
                    f"Hexagrams taken from the question: {', '.join(names)}; pass subject.gua_names to change them.",
                ))
            if names:
                plan.payload["name"] = names
            else:
                extra_zh = "；想起一卦请改用六爻（sixyao）。" if tool == "gua_meiyi" else "。"
                extra_en = "; to cast a hexagram use Liu Yao (sixyao) instead." if tool == "gua_meiyi" else "."
                plan.missing.append(_fact(
                    "gua_name", ["subject.gua_names"],
                    f"{display_name(tool)}是按卦名查断语：请给出卦名（subject.gua_names，如 [\"乾\", \"坤\"]）{extra_zh}",
                    f"{display_name(tool)} looks text up by hexagram name: give the names in subject.gua_names (e.g. "
                    f"[\"乾\", \"坤\"]){extra_en}",
                ))
        elif tool == "fengshui":
            _plan_fengshui(plan, inputs)
        elif tool in ("lingqian", "xingming"):
            _plan_folk(plan, inputs)
        else:
            for key in fields & set(inputs.context):
                plan.payload[key] = inputs.context[key]
            for key in ("q", "query"):
                if key in fields and tool not in LOOKUP_READERS and not _present(plan.payload.get(key)) and inputs.query:
                    plan.payload[key] = inputs.query
        plan.time_basis = None
    _apply_preferences(plan, inputs, fields)
    if tool in LOOKUP_READERS:
        _plan_library_lookup(plan, inputs)
    if tool in LUCK_PERIOD_TOOLS:
        _apply_luck_period(plan, inputs)
    if tool in ("ephemeris", "extrareturns"):
        _apply_named_bodies(plan, inputs)
    if tool == "relative":
        _apply_pair_modes(plan, inputs)
    if tool in DESTINATION_FIELDS:
        _apply_destination(plan, inputs)
    if tool == "qizhengelection":
        _apply_eclipse_search(plan, inputs)
    if tool == "jieqi_year":
        _apply_solar_terms(plan, inputs)
    if tool == "tarot":
        _apply_birth_cards(plan, inputs)
    _apply_query_settings(plan, inputs, fields)
    _apply_question(plan, inputs, fields)
    _disclose_assumed_year(plan, inputs)
    plan.payload.update(inputs.confirmation)
    return plan


LOOKUP_READERS = ("xuanshi", "astrodata")
_LOOKUP_CONDITIONS = {
    "action": "查法", "omen": "天象类", "dynasty": "朝代", "dynasties": "朝代", "history": "史书", "year_from": "起年", "year_to": "止年", "q": "检索词", "query": "检索词",
    "scope": "查哪里", "sun": "太阳", "moon": "月亮", "asc": "上升", "personGender": "性别", "birthYear": "出生年", "birthYearFrom": "出生年起", "birthYearTo": "出生年止", "category": "分类",
}


def _plan_library_lookup(plan: ToolPlan, inputs: PlanInputs) -> None:
    """玄史 / 名人库按条件或短词检索，整句话塞进去恒为零命中：先把问句读成条件；读不出条件的照旧用整句。"""
    if any(_present(value) for value in plan.payload.values()):
        return   # 调用方自己给了条件（preferences / context）：不再从问句里猜
    if plan.tool == "xuanshi":
        found = history_lookup(inputs.query or "")
    else:
        found = celebrity_lookup(inputs.query or "", inputs.birth_fields.get("date"))
        if re.search(r"和我|跟我|与我|same as me|\bmy\b", inputs.query or "", re.I) and not found.keys() & {"sun", "moon", "asc", "category"}:
            plan.missing.append(_fact(
                "shared_point", ["birth.date"],
                "要找和你哪一点相同的名人？说出星座（例如「太阳金牛」）；要找同一天生日的，请告诉我你的出生日期。",
                "Which point should the celebrities share with you? Name the sign (for example Sun in Taurus), or give your birth date to match the birthday.",
            ))
            return
    if not found:
        if inputs.query:
            plan.payload["q" if plan.tool == "xuanshi" else "query"] = inputs.query
        return
    plan.payload.update(found)
    shown = "、".join(f"{_LOOKUP_CONDITIONS[key]}={SIGN_CODE_LABELS.get(value, value) if key in ('sun', 'moon', 'asc') else value}" for key, value in found.items())
    plan.warnings.append(bilingual(
        f"检索条件取自问句：{shown}；不对请在 preferences 里直接给这些参数。",
        f"Search conditions taken from the question: {', '.join(f'{key}={value}' for key, value in found.items())}; give the same fields in preferences to change them.",
    ))


# 另有一处「目的地」的技法：入参名 → 坐标两键（技法入口按地名解析，service/api/tools.py）。
DESTINATION_FIELDS: dict[str, tuple[str, str, str]] = {
    "relocation": ("relocPlace", "relocLat", "relocLon"), "acg": ("clickPlace", "clickLat", "clickLon"),
}


def _apply_destination(plan: ToolPlan, inputs: PlanInputs) -> None:
    """重置盘 / 占星地图：问句点名的城市就是要看的地方。以前「搬到纽约以后的重置盘」给的是出生地的盘，「东京适不适合我」只有世界地图。"""
    place_key, lat_key, lon_key = DESTINATION_FIELDS[plan.tool]
    for key in (place_key, lat_key, lon_key):
        if _present(inputs.context.get(key)) and not _present(plan.payload.get(key)):
            plan.payload[key] = inputs.context[key]
    if _present(plan.payload.get(place_key)) or (_present(plan.payload.get(lat_key)) and _present(plan.payload.get(lon_key))):
        return
    if plan.tool == "acg" and not _present(plan.payload.get("eclipse")) and re.search(r"日食|eclipse", inputs.query or "", re.I):
        plan.payload["eclipse"] = "prenatal"
        plan.warnings.append(bilingual(
            "画的是出生前最近一次日食的路径（eclipse=prenatal）；要出生后那一次传 preferences.eclipse=postnatal。",
            "The path shown is the last solar eclipse before birth (eclipse=prenatal); pass preferences.eclipse=postnatal for the first one after it.",
        ))
    named = destinations_in(inputs.query)
    if not named:
        if plan.tool == "relocation":
            plan.missing.append(_fact(
                "destination", [f"preferences.{place_key}"],
                "重置到哪个城市？（出生时刻不变，按那个地方重算宫位与四轴；说城市名就行，不要只说国家）",
                "Which city should the chart be relocated to? (The birth moment stays; houses and angles are recomputed for that place. A city, not just a country.)",
            ))
        return
    plan.payload[place_key] = named[0]
    name = display_name(plan.tool)
    rest = "、".join(named[1:])
    plan.warnings.append(bilingual(
        f"{name}看的地方取自问句：{named[0]}（{place_key}）" + (f"；还提到了{rest}，一次只看一处，请另外各调一次。" if rest else "。"),
        f"{plan.tool} was cast for {named[0]}, named in the question ({place_key})" + (f"; it also names {', '.join(named[1:])}: run one call per place." if rest else "."),
    ))


_LUNAR_ECLIPSE = re.compile(r"月(?:全|偏|半影)?食|lunar eclipse|eclipse of the moon")
_SOLAR_ECLIPSE = re.compile(r"日(?:全|环|偏)?食|solar eclipse|eclipse of the sun")
_BOTH_ECLIPSES = re.compile(r"日月食|日食和?月食|\beclipses\b(?! of)")


def _apply_eclipse_search(plan: ToolPlan, inputs: PlanInputs) -> None:
    """「下一次日食是什么时候」要的是日月食搜索，不是此刻的择日动盘（以前正文写「未返回「日月食搜索」」）。"""
    text = (inputs.query or "").lower()
    lunar, solar, both = (bool(rule.search(text)) for rule in (_LUNAR_ECLIPSE, _SOLAR_ECLIPSE, _BOTH_ECLIPSES))
    if _present(plan.payload.get("action")) or not (lunar or solar or "eclipse" in text):
        return
    window = query_window(inputs.query, inputs.context) or {}
    if window.get("from"):
        plan.payload["date"] = window["from"]   # 「2027 年的日食」「今年有几次月食」从那一段的第一天搜起
    plan.payload["action"] = "eclipses"
    plan.payload["kind"] = "lunar" if lunar and not (solar or both) else "solar"
    warn_other = both or (lunar and solar) or not (lunar or solar)
    shown = "月食" if plan.payload["kind"] == "lunar" else "日食"
    plan.warnings.append(bilingual(
        f"问的是{shown}，从 {plan.payload.get('date')} 往后搜（action=eclipses，kind={plan.payload['kind']}）；时刻是全球食甚，不代表当地看得见"
        + ("。月食请另调一次（kind=lunar）。" if warn_other else "。"),
        f"{plan.payload['kind'].capitalize()} eclipses were searched from {plan.payload.get('date')} on (action=eclipses). Times are the global maximum, not local visibility"
        + ("; call again with kind=lunar for lunar eclipses." if warn_other else "."),
    ))


_WANTS_TERM_CHART = re.compile(r"盘|运势|年运|国运|世运|怎么样|吉凶|chart|forecast|outlook")


def _apply_solar_terms(plan: ToolPlan, inputs: PlanInputs) -> None:
    """「2027年立春是几点」问的是交节时刻：只列二十四节气表；「春分盘」只起那一张，不把四张分至盘都摆出来。"""
    if WUYUN.search(inputs.query or ""):   # 问某年的五运六气：只要节气表 + 运气表
        plan.payload.setdefault("wuyun", True)
        plan.payload.setdefault("seedOnly", True)
        return
    if _present(plan.payload.get("jieqis")) or plan.payload.get("seedOnly"):
        return
    text = (inputs.query or "").lower()
    named = [term for term in SOLAR_TERM_NAMES if term in fold_to_simplified(text)]
    if not _WANTS_TERM_CHART.search(text):
        plan.payload["seedOnly"] = True
    elif named:
        plan.payload["jieqis"] = named


_BIRTH_CARDS = re.compile(r"生命牌|人格牌|灵魂牌|靈魂牌|流年牌|birth cards?|soul card|personality card|year card")


def _apply_birth_cards(plan: ToolPlan, inputs: PlanInputs) -> None:
    """塔罗生命牌由出生日期算出来：问了就带上出生日期；说了哪一年（或问流年牌）另给那一年。"""
    text = (inputs.query or "").lower()
    if _present(plan.payload.get("birth")) or not _BIRTH_CARDS.search(text):
        return
    born = _date_parts(inputs.birth_fields.get("date"))
    if born is None:
        plan.missing.append(_fact("birth_date", ["birth.date"], "生命牌由出生日期算出来：你的出生年月日是哪天？",
                                  "The birth cards are computed from the birth date: what is it?"))
        return
    plan.payload["birth"] = dict(zip(("year", "month", "day"), born, strict=True))
    target = query_target(inputs.query, inputs.context, inputs.birth_fields.get("date")) or {}
    today = _date_parts(inputs.context.get("date"))
    year = target.get("year") or (today[0] if today and re.search(r"流年牌|year card", text) else None)
    if year:
        plan.payload["birth"]["refYear"] = year


# 命盘技法里能按时段列流年 / 流月 / 流日的两种（period 入参）。
LUCK_PERIOD_TOOLS = ("bazi_birth", "ziwei_birth")


def _apply_luck_period(plan: ToolPlan, inputs: PlanInputs) -> None:
    """八字 / 紫微：问句说了哪一天 / 周 / 月 / 年，就把那一段的流年流月流日排出来——以前「我下周八字运势」只回本命与大运。"""
    if _present(plan.payload.get("period")):
        return
    window = query_window(inputs.query, inputs.context, inputs.birth_fields.get("date"))
    if window is None:
        return
    name = display_name(plan.tool)
    if window.get("needs_context"):
        # 命盘本身不缺什么：照排，另说明没列那一段的原因。
        plan.warnings.append(bilingual(
            f"问句说的是「{window['needs_context']}」，但没给今天的日期（context.date），{name}没有列那一段的流年流月流日。",
            f"The question says '{window['needs_context']}' but gives no today's date (context.date), so {plan.tool} did not list the luck pillars for it.",
        ))
        return
    if window["grain"] == "year":
        plan.payload["period"] = {"liunian": [window["year"]], "liuyue": list(range(1, 13))}
        shown = f"{window['year']}"
    else:
        plan.payload["period"] = {"from": window["from"], "to": window["to"]}
        shown = window["from"] if window["from"] == window["to"] else f"{window['from']} – {window['to']}"
    if plan.time_basis is not None:
        plan.time_basis["luck_period"] = {"grain": window["grain"], **plan.payload["period"], "source": window["source"]}
    plan.warnings.append(bilingual(
        f"{name}的运限时段取自问句：{shown}（period）；要看别的时段请显式给 period。",
        f"{plan.tool} luck period taken from the question: {shown} (period); pass period to change it.",
    ))


_NO_MOON = ["Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"]
_SLOW_BODIES = _NO_MOON[3:]


def _apply_named_bodies(plan: ToolPlan, inputs: PlanInputs) -> None:
    """星历 / 多重回归：问句点名的星只列它们；没点名而区间长，略去快星（每张表 60 行，月亮一个月就占满，慢星一条也看不到）。"""
    named = bodies_in(inputs.query)
    if plan.tool == "extrareturns":
        if named and not _present(plan.payload.get("erBodies")):
            plan.payload["erBodies"] = named
            plan.warnings.append(bilingual(
                f"多重回归的星体取自问句：{'、'.join(_BODY_ZH[name] for name in named)}（erBodies）。",
                f"extrareturns bodies taken from the question: {', '.join(named)} (erBodies).",
            ))
        window = query_window(inputs.query, inputs.context, inputs.birth_fields.get("date")) or {}
        after = window.get("from") or inputs.context.get("date")
        if _present(after) and not _present(plan.payload.get("erAfter")):
            plan.payload["erAfter"] = str(after)
        return
    if _present(plan.payload.get("planets")) or _present(plan.payload.get("transitPlanets")):
        return
    if named:
        plan.payload["planets"] = named
        plan.warnings.append(bilingual(
            f"星历的入座、留逆与行运只列问句点名的 {'、'.join(_BODY_ZH[name] for name in named)}（planets）；要全部星体请显式给 planets。",
            f"The ephemeris lists ingresses, stations and transits only for {', '.join(named)}, named in the question (planets); pass planets for others.",
        ))
        return
    start, end = _date_parts(plan.payload.get("startDate")), _date_parts(plan.payload.get("endDate"))
    from datetime import date

    try:
        days = (date(*end) - date(*start)).days if start and end else 90   # 没给止日时技法列 90 天
    except ValueError:
        return
    if days < 28:
        return
    plan.payload["planets"] = list(_NO_MOON)
    if days > 75 and plan.payload.get("includeTransits") is not False:
        plan.payload["transitPlanets"] = list(_SLOW_BODIES)
    plan.warnings.append(bilingual(
        "区间较长，星历没有列月亮的入座" + ("，行运触发只列火星到冥王星" if "transitPlanets" in plan.payload else "与行运")
        + "（每张表最多 60 行，快星会把慢星挤掉）；要看它们请缩短区间，或显式给 planets / transitPlanets。",
        "Long window: the ephemeris leaves out Moon ingresses" + (" and lists transits from Mars to Pluto only" if "transitPlanets" in plan.payload else " and Moon transits")
        + " (each table holds 60 rows and fast bodies crowd out slow ones). Shorten the window or pass planets / transitPlanets to see them.",
    ))


_BODY_ZH = {"Sun": "太阳", "Moon": "月亮", "Mercury": "水星", "Venus": "金星", "Mars": "火星", "Jupiter": "木星", "Saturn": "土星",
            "Uranus": "天王星", "Neptune": "海王星", "Pluto": "冥王星"}


def _plan_sky_events(plan: ToolPlan, inputs: PlanInputs) -> None:
    """「水星什么时候逆行」问的是天象，不是谁的命盘：没有出生数据也能答，用提问的时刻与地点定时区，不列行运触发本命。"""
    moment, missing = _context_moment(inputs.context, MOMENT_FIELDS)
    if missing:
        plan.missing.append(_moment_fact("ephemeris", missing))
        return
    target, basis, more = _target_for("ephemeris", inputs)
    plan.payload = {**moment, **target, "includeTransits": False}
    plan.missing.extend(more)
    _apply_named_bodies(plan, inputs)
    plan.time_basis = {"role": plan.role, "moment": _moment_view(moment), "source": "context", **(basis or {})}
    plan.warnings.append(bilingual(
        "没有出生数据：星历只列天象（入座、留逆、朔望、食相），不列行运触发本命；盘头写的是提问的时刻与地点，不是谁的生辰。",
        "No birth data: the ephemeris lists sky events only (ingresses, stations, lunations, eclipses), not transits to a natal chart; "
        "the header shows the moment and place of the question, not a birth.",
    ))


_FENGSHUI_LABELS = {
    "facing": ("坐向", "facing"), "degree": ("向首度数", "facing degree"), "builtYear": ("建成 / 入住年", "year built"),
    "yun": ("元运", "period"), "school": ("流派", "schools"), "year": ("流年", "year"), "targetDate": ("拟用日期", "date"),
}


_FOLK_LABELS = {
    "set": ("签谱", "set"), "no": ("签号", "lot number"), "category": ("问类", "topic"), "name": ("姓名", "name"), "candidates": ("候选名", "candidates"),
    "surname": ("姓", "surname"), "pickLen": ("名的字数", "given-name length"), "gender": ("性别", "gender"),
}


def _folk_text(tool: str, key: str, value: Any) -> str:
    if isinstance(value, list):
        return "、".join(value)
    vocabulary = CN_VOCABULARIES.get(tool, {}).get(key)
    return vocabulary.labels.get(value, f"{value}").removesuffix("（缺省）") if vocabulary else f"{value}"


def _own_name(plan: ToolPlan, inputs: PlanInputs, found: dict[str, Any], explicit: dict[str, Any]) -> None:
    """出生数据里的姓名 / 性别是用户自己的：只有问的就是自己的名字才带上——给宝宝起名、比两个名字时套上去就错了人。"""
    known = {"name": inputs.birth.get("name"), "gender": inputs.birth.get("gender", inputs.birth.get("sex"))}
    own = OWN_NAME.search(inputs.query or "") or (known["name"] and known["name"] == found.get("name"))
    if not own or "surname" in found:
        return
    taken = {key: value for key, value in known.items() if _present(value) and key not in found and not _present(explicit.get(key))}
    if taken:
        plan.payload.update(taken)
        plan.warnings.append(bilingual(
            f"{'、'.join(_FOLK_LABELS[key][0] for key in taken)}取自出生资料；看的是别人的名字请显式给 name / gender。",
            f"{', '.join(_FOLK_LABELS[key][1] for key in taken)} taken from the birth data; pass name / gender if the name is someone else's.",
        ))


def _plan_folk(plan: ToolPlan, inputs: PlanInputs) -> None:
    """灵签 / 姓名学：签谱、签号、问类，姓名、候选名、性别取自问句；显式给的优先。缺姓名由技法来问。"""
    fields = _fields(plan.tool)
    explicit = {key: value for key, value in {**inputs.context, **inputs.preferences}.items() if key in fields}
    plan.payload.update({key: value for key, value in inputs.context.items() if key in fields - {"date", "time", "zone"} and _present(value)})
    if plan.tool == "lingqian":
        found = lots_in(inputs.query)
    else:
        found = name_in(inputs.query)
        _own_name(plan, inputs, found, explicit)
    taken = {key: value for key, value in found.items() if not _present(explicit.get(key))}
    plan.payload.update(taken)
    if taken:
        plan.warnings.append(bilingual(
            "取自问句：" + "，".join(f"{_FOLK_LABELS[key][0]} {_folk_text(plan.tool, key, value)}" for key, value in taken.items()) + "；不对请显式给。",
            "Taken from the question: " + ", ".join(f"{_FOLK_LABELS[key][1]}={value}" for key, value in taken.items()) + "; pass the fields to change them.",
        ))


def _plan_fengshui(plan: ToolPlan, inputs: PlanInputs) -> None:
    """风水要的是房子的事实，不是时刻：坐向 / 建成年 / 流派取自问句，命主取自出生数据；缺的由技法列出来问。"""
    explicit = {**inputs.context, **inputs.preferences}
    plan.payload.update({key: value for key, value in inputs.context.items() if key in _fields("fengshui") - {"date", "year"}})
    found, rest = read_query(inputs.query)
    target = query_target(rest, inputs.context) or {}
    if target.get("needs_context") and target["needs_context"] not in ("今年", "今天", "今日", "this year", "today"):
        plan.missing.append(_fact(
            "target_year", ["context.date"],
            f"问句说的是「{target['needs_context']}」：请在 context.date 里给出今天的日期，或直接写明年份 / 日期。",
            f"The query says '{target['needs_context']}': give today's date in context.date, or state the year / date explicitly.",
        ))
    if target.get("date") and "zeri" in found.get("school", []):
        found["targetDate"] = target["date"]
    elif target.get("year"):
        found["year"] = target["year"]
    for key, value in found.items():
        if _present(explicit.get(key)) or (key in ("facing", "degree") and any(_present(explicit.get(k)) for k in ("facing", "sitting", "degree"))):
            continue
        plan.payload[key] = value
        zh, en = _FENGSHUI_LABELS[key]
        shown = "、".join(value) if isinstance(value, list) else value
        plan.warnings.append(bilingual(
            f"风水的{zh}取自问句：{shown}（{key}）；不对请显式给 {key}。", f"fengshui {en} taken from the question: {shown} ({key}); pass {key} to change it.",
        ))
    birth_date, gender = inputs.birth_fields.get("date"), inputs.birth.get("gender", inputs.birth.get("sex"))
    if _present(birth_date) and _present(gender) and not _present(explicit.get("ownerBirth")):
        plan.payload.update(ownerBirth=str(birth_date), ownerGender=gender)
        plan.warnings.append(bilingual(
            "风水的命主取自出生数据（生日 + 性别）；宅主另有其人请给 ownerBirth / ownerGender。",
            "The fengshui owner is taken from the birth data (date + gender); pass ownerBirth / ownerGender if the owner is someone else.",
        ))


def _moment_view(payload: dict[str, Any]) -> dict[str, Any]:
    return {key: payload[key] for key in (*MOMENT_FIELDS, "gpsLat", "gpsLon", "place") if _present(payload.get(key))}


def plan_all(tools: list[str], inputs: PlanInputs) -> tuple[list[ToolPlan], list[str]]:
    """全部技法的规划 + 「没有任何选中技法接受的偏好键」警告。"""
    plans = [plan_tool(tool, inputs) for tool in tools]
    used = set().union(*(plan.used_keys for plan in plans)) if plans else set()
    unused = sorted(key for key in inputs.preferences if key not in used)
    warnings: list[str] = [warning for plan in plans for warning in plan.warnings]
    if unused:
        names = "、".join(display_name(tool) for tool in tools)
        warnings.append(bilingual(
            f"这些设置没有被任何选中的技法（{names}）接受，已忽略：{', '.join(unused)}。",
            f"These settings are not accepted by any selected technique ({', '.join(tools)}) and were ignored: {', '.join(unused)}.",
        ))
    return plans, warnings


def missing_facts_recovery(plans: list[ToolPlan], *, operation: str = "horosa_dispatch") -> dict[str, Any] | None:
    """所有规划里缺的事实 → 一份 agent_recovery（双语，逐条点名缺什么、放在哪个键）。没缺 → None。"""
    items: list[dict[str, Any]] = []
    seen: dict[tuple[str, tuple[str, ...]], dict[str, Any]] = {}
    for plan in plans:
        for fact in plan.missing:
            # 同一件事实、同一组键（几个本命技法都缺出生数据）只问一次，记上都有哪些技法要它。
            key = (fact["fact"], tuple(fact["fields"]))
            if key in seen:
                if plan.tool not in seen[key]["tools"]:
                    seen[key]["tools"].append(plan.tool)
                continue
            item = {**fact, "field": " / ".join(fact["fields"]), "tools": [plan.tool]}
            seen[key] = item
            items.append(item)
    if not items:
        return None
    lines_zh = ["还缺这些只有用户知道的信息（确认默认设置代替不了它们）："]
    lines_en = ["These facts only the user knows are missing (accepting defaults cannot stand in for them):"]
    for index, item in enumerate(items, start=1):
        zh, _, en = item["question"].partition(" / ")
        lines_zh.append(f"{index}. {zh}")
        lines_en.append(f"{index}. {en or zh}")
    return {
        "must_ask_user": True,
        "kind": "input",
        "reason": "missing_required_facts",
        "prompt_to_user": "\n".join(lines_zh + lines_en),
        "missing_facts": [{"fact": item["fact"], "fields": item["fields"], "tools": item["tools"],
                           **({"agent_note": item["agent_note"]} if item.get("agent_note") else {})} for item in items],
        "ask_if_missing": [{"field": item["field"], "question": item["question"], "fact": True} for item in items],
        "safe_defaults": [],
        "do_not_assume": [
            "Do not substitute birth data for the question's moment, or the server clock for the user's 'now'.",
            "agent_confirmed_settings / defaults_accepted do not answer these: they are facts, not settings.",
        ],
        "example_payload": _example_payload(items),
        "next_action": "ask_user_then_retry",
        "operation": operation,
    }


def _example_payload(items: list[dict[str, Any]]) -> dict[str, Any]:
    facts = {item["fact"] for item in items}
    example: dict[str, Any] = {"query": "…"}
    if facts & {"question_moment", "target", "target_year", "search_window", "place"}:
        context: dict[str, Any] = {"date": "YYYY-MM-DD", "time": "HH:MM:SS", "zone": "+08:00", "place": "城市名 / city"}
        if "search_window" in facts:
            context.update({"startDate": "YYYY-MM-DD", "endDate": "YYYY-MM-DD"})
        example["context"] = context
    if "birth_data" in facts:
        example["birth"] = {"date": "YYYY-MM-DD", "time": "HH:MM:SS", "zone": "+08:00", "place": "出生地 / birthplace"}
    if "second_person" in facts:
        example["subject"] = {"inner": {"date": "…", "time": "…", "zone": "…", "place": "…"},
                              "outer": {"date": "…", "time": "…", "zone": "…", "place": "…"}}
    if "gua_name" in facts:
        example.setdefault("subject", {})["gua_names"] = ["乾"]
    return example


def inputs_from_request(
    request: Any,
    *,
    birth_for_run: dict[str, Any] | None = None,
    inner: dict[str, Any] | None = None,
    outer: dict[str, Any] | None = None,
) -> PlanInputs:
    """DispatchInput / HecanInput → PlanInputs。服务层传 `birth_for_run`（带档案引用的出生载荷）；闸门不传，用展开后的。"""
    subject = getattr(request, "subject", None)
    birth_model = request.birth or (subject.birth if subject is not None else None)
    # 只带调用方给了的字段（exclude_unset）：`birth` 是几种出生模型的联合，选中分支的缺省值（hsys / tradition / timeAlg / ad …）
    # 曾一并下发，子技法挨个报「这些参数不是本技法的参数」——子技法自己的缺省与直调时一样由它的模型给。
    birth_fields = birth_model.model_dump(exclude_none=True, exclude_unset=True) if birth_model is not None else {}

    def dump(model: Any) -> dict[str, Any] | None:
        return model.model_dump(exclude_none=True, exclude_unset=True) if model is not None else None

    preferences = dict(request.preferences or {})
    for key, value in (getattr(request, "model_extra", None) or {}).items():
        if key not in _DISPATCH_KEYS and value is not None:
            preferences.setdefault(key, value)
    gua_names: list[str] = []
    if subject is not None and subject.gua_names:
        gua_names = list(subject.gua_names)
    elif isinstance(request.context.get("gua_names"), list):
        gua_names = list(request.context["gua_names"])
    confirmation = {
        key: value
        for key, value in {
            "agent_confirmed_settings": request.agent_confirmed_settings,
            "defaults_accepted": request.defaults_accepted,
            "clarification_notes": request.clarification_notes,
            "knowledge": getattr(request, "knowledge", None),
        }.items()
        if value is not None
    }
    return PlanInputs(
        query=request.query or "",
        birth=dict(birth_for_run if birth_for_run is not None else birth_fields),
        birth_fields=birth_fields,
        context=dict(request.context or {}),
        preferences=preferences,
        inner=inner if inner is not None else dump(getattr(subject, "inner", None) if subject is not None else None),
        outer=outer if outer is not None else dump(getattr(subject, "outer", None) if subject is not None else None),
        subject_year=_int_or_none(getattr(subject, "year", None) if subject is not None else None),
        gua_names=gua_names,
        confirmation=confirmation,
    )


def _int_or_none(value: Any) -> int | None:
    try:
        return int(str(value).strip()) if value is not None and str(value).strip() else None
    except ValueError:
        return None


def basis_line(plan: ToolPlan) -> str | None:
    """给 summary 的一行：这个技法用了哪个时刻、从哪来。"""
    basis = plan.time_basis or {}
    if not basis:
        return None
    name = display_name(plan.tool)
    source = basis.get("target_source") or basis.get("source")
    if plan.role == MOMENT:
        moment = basis.get("moment") or {}
        when = " ".join(str(moment[key]) for key in ("date", "time", "zone") if key in moment)
        return f"{name}：时刻取自 {source}（{when}）"
    if plan.role in (NATAL_TARGET, NATAL_MOMENT):
        target = basis.get("target") or {}
        return f"{name}：出生数据 + 目标 {', '.join(f'{k}={v}' for k, v in target.items())}（目标来自 {source}）"
    if plan.role == YEAR:
        return f"{name}：年份 {basis.get('year')}（来自 {source}）"
    return None
