"""问句里点名、但不是技法名本身的东西：牌组（雷诺曼 / 扑克占卜）、六十四卦的卦名与卦序号、印度盘的格局名、逆行与行运。

用户常常只说这些词，不说工具名；以前「用雷诺曼看感情」「风水涣是什么意思」「我是不是 manglik」全部落到「没有匹配的技法」，
而引擎一直会算。只认明确的词，不猜。
"""
from __future__ import annotations

import functools
import json
import re
from importlib import resources

from horosa_skill.textscript import fold_to_simplified

# 牌组：(引擎 deckRegistry 的键, 用语)。第一组命中的写进 tarot.deck；同时点名两种不替用户挑。
DECK_WORDS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("lenormand", "雷诺曼", ("雷诺曼", "蕾诺曼", "勒诺曼", "lenormand")),
    ("kipper", "基帕牌", ("基帕牌", "基珀", "基普牌", "奇珀", "kipper")),
    ("sibilla", "西比拉", ("西比拉", "西碧拉", "希比拉", "sibilla")),
    ("cartomancy", "扑克牌占卜", ("扑克牌占", "扑克占", "扑克牌算", "扑克算", "用扑克牌", "cartomancy", "playing card reading", "playing cards reading")),
    ("tdm", "马赛塔罗", ("马赛塔罗", "马赛牌", "marseille")),
    ("thoth", "托特塔罗", ("托特", "透特", "thoth")),
    ("golden_dawn", "黄金黎明塔罗", ("黄金黎明塔罗", "金色黎明塔罗", "golden dawn tarot")),
    ("etteilla", "埃特拉塔罗", ("埃特拉", "伊特拉", "etteilla")),
    ("minchiate", "明奇亚特", ("明奇亚特", "minchiate")),
    ("visconti", "维斯康提塔罗", ("维斯康提", "维斯孔蒂", "visconti")),
    ("rws", "韦特塔罗", ("韦特", "伟特", "rider-waite", "rider waite", "waite tarot")),
)

# 印度盘直接给出结论的格局 / 行运名目：说到它们就是要起印度盘。
VEDIC_TERMS = re.compile(
    r"mang(?:al|lik)|manglik|kuja dosha|sade ?sati|ka+la? ?sarpa?|nakshatra|mahadasha|antardasha|vimshottari|\bdashas?\b|\blagna\b|"
    r"\brasi\b|navamsa|gochara|ayanamsa|火星婚配煞|土星七年半|吠陀"
)

# 行星回归（多重回归）：金星 / 土星回归一类，太阳、月亮返照另有技法。
PLANET_RETURN = re.compile(r"(?:水|金|火|木|土|天王|海王|冥王)星(?:的)?(?:回归|返照)|\b(?:mercury|venus|mars|jupiter|saturn|uranus|chiron) return\b|(?:凯龙|北交点)回归|nodal return")

# 星历：逆行 / 顺行 / 入座的日期，与某段时间的行运触发本命。
RETROGRADE = re.compile(r"逆行|水逆|retrograde|顺行|\bstations?\b direct|换座|入座")
# 日食 / 月食（全食、环食、偏食都算）：问的是哪天发生。
ECLIPSE = re.compile(r"日(?:月|全|环|偏)?食|月(?:全|偏|半影)?食|\beclipses?\b")
# 「哪些名人和我一样是太阳金牛」：查名人出生库。
SHARED_WITH_FAMOUS = re.compile(r"(?:名人|明星|科学家|物理学家|作家|画家|演员|歌手|政治家|总统|运动员|哲学家|音乐家|作曲家|数学家|导演|企业家).{0,14}(?:谁|哪些|哪位|有没有|一样|相同|同一天|同样)|"
                                r"(?:谁|哪些|哪位|有没有).{0,10}(?:名人|明星)|\b(?:famous people|which celebrit|who else)\b.{0,30}\b(?:share|same|born|with)\b")
TRANSIT = re.compile(r"行运|过运|\btransits?\b|transiting")


# 星名 → 引擎键。「新月 / 满月 / 月亮返照」里的月、「水瓶」「周日」都不算点名那颗星。
_BODIES: tuple[tuple[str, str], ...] = (
    ("Sun", r"太阳(?!返照|回归|弧|星座)|\bsun\b(?! sign)"), ("Moon", r"月亮(?!返照|星座)|(?<!new )(?<!full )(?<!the )\bmoon\b(?! sign)"),
    ("Mercury", r"水星|水逆|\bmercury\b"), ("Venus", r"金星|金逆|\bvenus\b"), ("Mars", r"火星|火逆|\bmars\b"),
    ("Jupiter", r"木星|木逆|\bjupiter\b"), ("Saturn", r"土星|土逆|\bsaturn\b"), ("Uranus", r"天王星?|\buranus\b"),
    ("Neptune", r"海王星?|\bneptune\b"), ("Pluto", r"冥王星?|\bpluto\b"),
)


def bodies_in(text: str) -> list[str]:
    """问句点名的行星（引擎键，固定次序）。"""
    lowered = (text or "").lower()
    return [key for key, pattern in _BODIES if re.search(pattern, lowered)]


def decks_in(text: str) -> list[tuple[str, str]]:
    """[(引擎牌组键, 中文名)]，按出现先后不重要——命中多个时由调用方决定不选。"""
    lowered = (text or "").lower()
    return [(key, label) for key, label, words in DECK_WORDS if any(word in lowered for word in words)]


@functools.cache
def _hexagram_tables() -> tuple[dict[str, str], dict[str, str], dict[int, str]]:
    """(折叠后的全名 → 全名, 折叠后的简名 → 全名, 文王卦序号 → 全名)。"""
    data = json.loads(resources.files("horosa_skill").joinpath("data/gua64_names.json").read_text(encoding="utf-8"))
    full = {fold_to_simplified(name).replace("乾", "干"): name for _code, name, _short in data["rows"]}
    short = {fold_to_simplified(name).replace("乾", "干"): whole for _code, whole, name in data["rows"]}
    by_code = {code: name for code, name, _short in data["rows"]}
    return full, short, {int(number): by_code[code] for number, code in data["king_wen"].items()}


_CN_DIGITS = {word: index for index, word in enumerate("零一二三四五六七八九")}
_NUMBERED = re.compile(r"第\s*([零一二三四五六七八九十百\d]{1,4})\s*卦|\bhexagram\s*(?:no\.?\s*|number\s*|#\s*)?(\d{1,2})\b", re.IGNORECASE)
_ASKS_MEANING = re.compile(r"意思|含义|卦义|卦辞|爻辞|象辞|彖辞|解读|解释|详解|怎么解|怎么样|好不好|吉凶|代表|说明|是什么|讲什么|meaning|what does|mean\b|explain|interpret")


def _number(text: str) -> int | None:
    if text.isdigit():
        return int(text)
    match = re.fullmatch(r"([二三四五六七八九])?(十)?([一二三四五六七八九])?", text)
    if not match or not text:
        return None
    tens, ten, ones = match.groups()
    if not ten:
        return _CN_DIGITS[tens or ones] if (tens or ones) and not (tens and ones) else None
    return (_CN_DIGITS[tens] if tens else 1) * 10 + (_CN_DIGITS[ones] if ones else 0)


def hexagrams_in(query: str) -> list[str]:
    """问句里点名的六十四卦（全名，按出现先后）：「风水涣」「涣卦」「第五十九卦」「hexagram 59」。

    简名只认带「卦」字的写法（「晋卦」），并跳过「解卦」（多半是「帮我解卦」）与「比卦象」「是否卦」这类词中字。"""
    text = fold_to_simplified(query or "").replace("乾", "干")
    full, short, numbered = _hexagram_tables()
    found: list[tuple[int, str]] = []
    for name, whole in full.items():
        found += [(match.start(), whole) for match in re.finditer(re.escape(name), text)]
    taken = [(at, at + 4) for at, _ in found]
    names = "|".join(sorted((re.escape(name) for name in short if name != "解"), key=len, reverse=True))
    for match in re.finditer(rf"(?<![对是能可会])({names})卦(?!象|师|盘)", text):
        if not any(start <= match.start() < end for start, end in taken):
            found.append((match.start(), short[match.group(1)]))
    for match in _NUMBERED.finditer(text):
        number = _number(match.group(1) or match.group(2))
        if number in numbered:
            found.append((match.start(), numbered[number]))
    return list(dict.fromkeys(name for _, name in sorted(found)))


def asks_hexagram_meaning(query: str) -> bool:
    """问的是卦的意思，而不是要起卦：点名了卦，且问句在问意思，或除了卦名没说别的。"""
    names = hexagrams_in(query)
    if not names:
        return False
    text = fold_to_simplified(query or "").replace("乾", "干").lower()
    if _ASKS_MEANING.search(text):
        return True
    bare = _NUMBERED.sub("", text)
    for name in names:
        folded = name.replace("乾", "干")
        bare = bare.replace(folded, "")
    return len(re.sub(r"[\s卦，,。.?？!！]|之|变|到", "", bare)) <= 2
