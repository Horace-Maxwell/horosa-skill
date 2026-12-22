"""查资料的问句 → 检索条件：玄史（史书天象 / 玄学事件）与名人库。

这两个库按条件或短词检索，整句话直接塞进去恒为零命中：「唐朝日食」0 条，按朝代 + 天象类查有六百多条；「物理学家里谁和我一样
太阳金牛」0 条，按简介 + 太阳星座查有二十几位。这里只认明确的词（朝代、二十四史、天象类、星座、职业、出生年），认不出的原样当检索词。
"""
from __future__ import annotations

import re
from typing import Any

from horosa_skill.engine.query_text import normalize_query
from horosa_skill.standard_histories import HISTORIES
from horosa_skill.western_vocab import SIGN_CODES

# ───────────── 玄史 ─────────────
# 天象库按单个朝代存（西汉 / 东汉 / 北宋 …），事件库按大段存（先秦两汉 / 两晋 / 宋 …）；跨朝代的说法在天象库里换成史书或起止年。
# 说法 → (天象条件, 事件条件)。长的说法在前。
_DYNASTIES: tuple[tuple[str, dict[str, Any], dict[str, Any]], ...] = (
    *((name, {"dynasty": name}, {"dynasty": group}) for name, group in (
        ("西周", "先秦两汉"), ("春秋", "先秦两汉"), ("西汉", "先秦两汉"), ("东汉", "东汉"), ("三国", "三国"), ("西晋", "两晋"), ("东晋", "两晋"),
        ("十六国", "两晋"), ("北朝", "南北朝"), ("南朝", "南北朝"), ("五代", "五代"), ("北宋", "宋"), ("南宋", "宋"))),
    ("南北朝", {"year_from": 420, "year_to": 589}, {"dynasty": "南北朝"}),
    ("战国", {"year_from": -475, "year_to": -221}, {"dynasty": "先秦两汉"}), ("先秦", {"year_to": -221}, {"dynasty": "先秦两汉"}),
    ("两汉", {"year_from": -206, "year_to": 220}, {"dynasties": ["先秦两汉", "东汉"]}), ("两晋", {"year_from": 265, "year_to": 420}, {"dynasty": "两晋"}),
    *((f"{name}{tail}", sky, event) for name, sky, event in (
        ("秦", {"dynasty": "秦"}, {"dynasty": "先秦两汉"}), ("汉", {"year_from": -206, "year_to": 220}, {"dynasties": ["先秦两汉", "东汉"]}),
        ("晋", {"year_from": 265, "year_to": 420}, {"dynasty": "两晋"}), ("隋", {"dynasty": "隋"}, {"dynasty": "隋"}), ("唐", {"dynasty": "唐"}, {"dynasty": "唐"}),
        ("宋", {"history": "宋史"}, {"dynasty": "宋"}), ("辽", {"dynasty": "辽"}, {"dynasty": "辽金"}), ("金", {"dynasty": "金"}, {"dynasty": "辽金"}),
        ("元", {"dynasty": "元"}, {"dynasty": "元"}), ("明", {"dynasty": "明"}, {"dynasty": "明"}),
    ) for tail in ("朝", "代")),
)
DYNASTY_ALIASES = {phrase: (sky, event) for phrase, sky, event in _DYNASTIES}
# 天象类（库内十二类）← 说法；星名只到「五星」一类，另留星名作检索词。
_OMENS: tuple[tuple[str, str, bool], ...] = (
    (r"日食|日蚀|日有食之", "日食", False), (r"月食|月蚀", "月食", False), (r"彗星|彗孛|扫帚星|扫把星|哈雷", "彗孛", False), (r"流星雨?|陨石|星陨", "流星", False),
    (r"客星|超新星|新星", "客星", False), (r"老人星|寿星", "老人星", False), (r"云气|白虹|望气", "云气", False),
    (r"荧惑|岁星|太白|辰星|镇星|填星|五星(?:聚|连珠|会|合)?", "五星", True),
)
HISTORY_WORDS = ("玄史", "玄学史", "星占史", "史书", "史载", "史料", "正史", "二十四史", "天象记录", "天象记载", "占验", "古人怎么解释", "历史上", "historical omens", "chinese chronicles")
_HISTORY_SHELL = re.compile(
    r"玄学史|玄史|星占史|史书|史料|正史|二十四史|历史上|古代|古人|古时候?|古籍|历代|历朝|天象|有什么说法|说法|记录|记载|史载|有没有|有哪些|有多少|多少次|几次|哪几次|出现过|发生过|发生|出现|关于|有关|"
    r"请问|帮我|给我|我想|查一查|查一下|查查|查询|查找|查到|查|搜索|搜|找|看看|一下|是谁|是什么|什么时候|什么|怎么解释|怎么说|怎么|如何|哪些|哪位|哪里|的人|事件|故事|例子|"
    r"[里中的吗呢了和与在有是过都把被《》「」“”\"'：:，,。.？?！!、\s]+")
_LONG_AGO = re.compile(r"古代|古人|古时|古籍|历代|历朝")
_ASKS_HISTORY = re.compile(r"(?:%s)" % "|".join(re.escape(word) for word in (*HISTORY_WORDS, *(name for name in HISTORIES if len(name) >= 3))))


def asks_history(text: str) -> bool:
    """问的是史书里的记载：点名玄史 / 史书，或「唐朝的日食」「《晋书》荧惑守心」这样朝代（史书）+ 天象。text 已 normalize。"""
    if _ASKS_HISTORY.search(text) and not re.search(r"什么意思|什么是|什么叫", text):   # 「占验是什么意思」要的是解释
        return True
    dated = _LONG_AGO.search(text) or any(phrase in text for phrase in DYNASTY_ALIASES) or any(name in text for name in HISTORIES)
    return bool(dated) and any(re.search(pattern, text) for pattern, _omen, _keep in _OMENS)


def history_lookup(query: str) -> dict[str, Any]:
    """玄史问句 → 载荷（action / q / dynasty / history / omen …）；什么条件都没认出 → {}。"""
    text = normalize_query(query)
    rest = text
    sky: dict[str, Any] = {}
    event: dict[str, Any] = {}
    for name in sorted(HISTORIES, key=len, reverse=True):
        if name in rest and (len(name) >= 3 or f"《{name}》" in rest or re.search(rf"{name}(?:里|中|的|记|载|天文|五行|\s|$)", rest)):
            sky["history"] = event["history"] = HISTORIES[name]
            rest = rest.replace(name, " ")
            break
    for phrase, sky_filter, event_filter in _DYNASTIES:
        if phrase in rest:
            sky = {**sky_filter, **sky}
            event = {**event_filter, **event}
            rest = rest.replace(phrase, " ")
            break
    omen = None
    for pattern, label, keep in _OMENS:
        if re.search(pattern, rest):
            omen = label
            rest = rest if keep and label not in rest else re.sub(pattern, " ", rest)
            break
    words = [word for word in _HISTORY_SHELL.sub(" ", rest).split() if len(word) >= 2]
    keyword = max(words, key=len) if words else None
    if omen:
        return {"action": "celestial", "omen": omen, **sky, **({"q": keyword} if keyword else {})}
    if event:
        return {"action": "events", **event, **({"q": keyword} if keyword else {})}
    return {"action": "search", "q": keyword} if keyword else {}


# ───────────── 名人库 ─────────────
_SIGN_OF = {name: code for code, names in SIGN_CODES.items() for name in names}
_SIGN = "|".join(_SIGN_OF)
_POINTS = {"sun": "太阳|日座|sun", "moon": "月亮|月座|moon", "asc": "上升|asc(?:endant)?|rising"}
_PROFESSIONS = (
    "物理学家", "数学家", "化学家", "天文学家", "生物学家", "科学家", "哲学家", "心理学家", "经济学家", "历史学家", "发明家", "工程师", "作曲家", "音乐家", "钢琴家", "指挥家",
    "歌手", "歌唱家", "演员", "导演", "编剧", "作家", "小说家", "诗人", "剧作家", "记者", "画家", "雕塑家", "建筑师", "摄影师", "设计师", "舞蹈家", "模特", "政治家", "总统", "首相",
    "国王", "女王", "将军", "革命家", "律师", "医生", "外科医生", "企业家", "银行家", "宇航员", "飞行员", "探险家", "运动员", "足球运动员", "网球运动员", "篮球运动员", "赛车手", "拳击手",
    "占星家", "占星师", "神学家", "教皇",
)
_CELEBRITY_SHELL = re.compile(
    r"名人星盘库|名人数据库|名人库|名人堂|名人|明星|出生资料|出生数据|出生时间|出生信息|出生日期|出生地|星盘|本命盘|出生盘|生日|生辰|资料|数据|信息|"
    r"请问|帮我|给我|我想知道|我想|想知道|查一查|查一下|查查|查询|查找|检索|搜索|查|搜|找|看看|看一下|一下|有没有|有哪些|哪些|哪位|哪个|谁|多少|几点|什么时候|什么|"
    r"和我|跟我|与我|一样|相同|同样|同一天|座的|座|出生|是|的|里面|里|中|在|吗|呢|有|也|都|"
    r"\b(?:celebrity|celebrities|famous|people|person|birth|data|chart|natal|time|date|of|the|for|in|with|who|which|find|show|me|same|share|and|is|was|born|astrodata|database|as)\b|"
    r"[《》「」“”\"'：:，,。.？?！!、\s]+")


_RELATED = r"我|你|您|他|她|它|咱|自己|本人|孩子|宝宝|儿子|女儿|爸|妈|父|母|老公|老婆|丈夫|妻子|对象|男友|女友|朋友|同事|老板|客户|爷爷|奶奶|哥|姐|弟|妹|案主|命主|双方|对方"
_BIRTH_RECORD = re.compile(r"^(?:请问|帮我|查一下|查查|查|搜一下|搜)?\s*([^，。？?！!,]{2,30}?)\s*的?(?:出生时间|出生资料|出生数据|出生日期|出生信息|生日|birth (?:data|time|date))(?:是)?(?:什么|多少|几点|哪天|什么时候)?[？?。]?$")
_BORN_IN = re.compile(r"(?:1[0-9]\d\d|20\d\d|\d{1,2}月\d{1,2}[日号])\s*年?代?(?:出?生)?的?.{0,4}(?:%s|名人|明星)" % "|".join(_PROFESSIONS))


def asks_celebrity(text: str) -> bool:
    """「爱因斯坦的出生时间」「1960 年代出生的女演员」：查的是名人出生库。说的是自己或身边人（我 / 孩子 / 对象…）就不是。text 已 normalize。"""
    if _BORN_IN.search(text):
        return True
    match = _BIRTH_RECORD.match(text)
    return bool(match) and not re.search(_RELATED, match.group(1)) and not re.search(r"\d|校正|推算|反推|时辰", match.group(1))


def celebrity_lookup(query: str, birth_date: Any = None) -> dict[str, Any]:
    """名人库问句 → 载荷（query + scope / sun · moon · asc / personGender / birthYear… / category）；什么都没认出 → {}。"""
    text = normalize_query(query)
    out: dict[str, Any] = {}
    rest = text
    for key, point in _POINTS.items():
        match = re.search(rf"(?:{point})(?:星座)?\s*(?:也|都)?[在是为落于]*\s*(?:in\s+)?({_SIGN})座?|({_SIGN})\s+(?:{point})\b", rest)
        if match:
            out[key] = _SIGN_OF[match.group(1) or match.group(2)]
            rest = rest.replace(match.group(0), " ", 1)
    if match := re.search(rf"({_SIGN})座?(?:的)?", rest):
        if "sun" not in out:   # 只说「金牛座的科学家」= 太阳星座
            out["sun"] = _SIGN_OF[match.group(1)]
            rest = rest.replace(match.group(0), " ", 1)
    if match := re.search(r"(1[0-9]\d0|20\d0)\s*(?:年代|s\b)", rest):
        out["birthYearFrom"], out["birthYearTo"] = int(match.group(1)), int(match.group(1)) + 9
        rest = rest.replace(match.group(0), " ", 1)
    elif match := re.search(r"(?<!\d)(1[0-9]\d\d|20\d\d)\s*年?(?:出生|生)?", rest):
        out["birthYear"] = int(match.group(1))
        rest = rest.replace(match.group(0), " ", 1)
    month_day = re.search(r"(\d{1,2})月(\d{1,2})[日号]", rest)
    if month_day:
        out["category"] = f"生日:{int(month_day.group(1))}月{int(month_day.group(2))}日"
        rest = rest.replace(month_day.group(0), " ", 1)
    elif re.search(r"同一天(?:生日|出生|生)|生日(?:一样|相同)|same birthday|share my birthday", rest):
        born = re.match(r"\s*-?\d{4,}-(\d{1,2})-(\d{1,2})", str(birth_date or ""))
        if born:
            out["category"] = f"生日:{int(born.group(1))}月{int(born.group(2))}日"
    if match := re.search(r"女性|女(?=演员|歌手|作家|科学家|政治家|运动员|画家|诗人|明星|名人)|\bfemale\b|\bwomen\b", rest):
        out["personGender"], rest = "female", rest.replace(match.group(0), " ", 1)
    elif match := re.search(r"男性|男(?=演员|歌手|作家|科学家|政治家|运动员|画家|诗人|明星|名人)|\bmale\b|\bmen\b", rest):
        out["personGender"], rest = "male", rest.replace(match.group(0), " ", 1)
    profession = next((word for word in sorted(_PROFESSIONS, key=len, reverse=True) if word in rest), None)
    if profession:
        out["query"], out["scope"] = profession, "bio"
        rest = rest.replace(profession, " ")
    leftover = " ".join(_CELEBRITY_SHELL.sub(" ", rest).split())
    if leftover and "query" not in out and len(leftover) >= 2:
        out["query"], out["scope"] = leftover, "name"
    return out


# ───────────── 名词解释 ─────────────
_ASKS_MEANING = re.compile(r"是什么意思|什么意思|什么是|什么叫|是什么|怎么理解|怎么解释|有什么(?:区别|不同)|区别|代表什么|的含义|\bwhat (?:is|are|does)\b|\bmeaning of\b|\bdefine\b|\bdifference between\b")
_PERSONAL = re.compile(r"我|咱|他|她|孩子|\bmy\b|\bi\b|\bme\b")


def asks_meaning(query: str) -> bool:
    """「什么是空亡」「伤官见官是什么意思」或光一个词（「海中金」）：要的是解释，不是起一张盘。"""
    text = normalize_query(query).strip(" ？?。.!！")
    if _PERSONAL.search(text):
        return False
    return bool(_ASKS_MEANING.search(text)) or (2 <= len(text) <= 6 and not text.isascii())
