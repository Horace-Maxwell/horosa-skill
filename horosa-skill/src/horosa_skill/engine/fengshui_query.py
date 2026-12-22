"""风水问句：要不要走风水、问句里写明了哪些事实（坐向 / 度数 / 建成年 / 元运 / 流派）。

只认明确写法（坐北朝南、子山午向、朝南、向 175 度、2018 年建成、九运宅、built in 2018），读不准的不猜——缺的由技法自己
列出来问用户。取自问句的每一项都由载荷规划写进 warnings。
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any

from horosa_skill.schemas.tools.cn_fengshui import simplified

_SHAN = "壬子癸丑艮寅甲卯乙辰巽巳丙午丁未坤申庚酉辛戌乾亥"
_ZH_DIRECTION = "(?:东南|西南|东北|西北|正?[东南西北])"
# 路由用的归一文本把「乾」折成了「干」，两种都认
_POSITION = f"(?:{_ZH_DIRECTION}|[{_SHAN}干])"
_EN_DIRECTION = r"(?:north|south)[- ]?(?:east|west)|north|south|east|west"
_BUILDING = "房子|房屋|住宅|宅子|公寓|别墅|楼|门|阳台|店|铺|办公室|公司|工厂|坟|墓|屋|家"

_PAIR = re.compile(rf"坐\s*({_POSITION})\s*[,，]?\s*[向朝]\s*({_POSITION})")
_SHAN_PAIR = re.compile(rf"([{_SHAN}干])山([{_SHAN}干])向")
_FACING = re.compile(rf"[朝向]着?\s*({_ZH_DIRECTION})(?!方?[有是边面]|门)")
_FACING_EN = re.compile(rf"\bfac(?:ing|es|e)\s+(?:due\s+)?({_EN_DIRECTION})\b", re.IGNORECASE)
_FACING_DEGREE = re.compile(r"(?:[朝向]首?|facing|faces)\s*(?:是|为|约|大概|about|at)?\s*(\d{1,3}(?:\.\d+)?)\s*(?:°|度|degrees?\b)", re.IGNORECASE)
_BUILDING_FACING = re.compile(rf"(?:{_BUILDING})[^,，。.?？!！]{{0,6}}[朝向]着?\s*{_ZH_DIRECTION}")
_BUILDING_FACING_EN = re.compile(rf"\b(?:house|home|apartment|flat|office|shop|store|door|building)\b[^,.?!]{{0,20}}\bfac(?:ing|es)\s+(?:due\s+)?(?:{_EN_DIRECTION})\b", re.IGNORECASE)

_YEAR = r"((?:18|19|20)\d{2})"
_BUILT = (
    re.compile(rf"{_YEAR}\s*年?\s*(?:[一二三四五六七八九十\d]+\s*月)?\s*(?:初|底|末)?\s*(?:才|刚)?(?:建成|建好|建造|建的|盖的|盖好|落成|竣工|交房|交付|入住|搬进|搬入|住进|建)"),
    re.compile(rf"(?:建成于|建于|入住于|落成于|竣工于)\s*{_YEAR}"),
    re.compile(rf"\b(?:built|completed|moved in|constructed)(?: in| since)?\s+{_YEAR}\b", re.IGNORECASE),
    re.compile(rf"\b{_YEAR}[- ]built\b", re.IGNORECASE),
)
_PERIOD = re.compile(r"([1-9一二三四五六七八九])\s*运\s*(?:的)?\s*(?:房|宅|楼|屋|盘|墓)")
_PERIOD_EN = re.compile(r"\bperiod\s*([1-9])\b", re.IGNORECASE)
_CN_DIGIT = {word: index + 1 for index, word in enumerate("一二三四五六七八九")}

# 问句里点名的流派 → 引擎的派名。长的写在前面（玄空大卦 / 玄空六法 / 大玄空 都含「玄空」）。
_SCHOOLS: tuple[tuple[str, str], ...] = (
    (r"大玄空", "daxuankong"), (r"玄空大卦|xuan kong da gua", "dagua"), (r"玄空六法|六法", "liufa"),
    (r"紫白(?:飞星|九星)?|流年飞星|(?:今|明|\d)年(?:的)?飞星|annual (?:flying )?stars?", "zibai"),
    (r"玄空|飞星|flying stars?|xuan kong", "xuankong"), (r"八宅|大游年|eight mansions|ba zhai", "bazhai"),
    (r"三合水法|三合派|san he", "sanhe"), (r"金锁玉关", "jinsuo"), (r"乾坤国宝", "qiankun"), (r"辅星水法", "fuxing"), (r"净阴净阳", "jingyin"),
    (r"形势派|峦头|form school", "xingshi"), (r"水龙", "shuilong"), (r"化煞", "huasha"), (r"以命配宅|命理派", "mingli"),
    (r"罗盘|罗经|luopan", "luopan"), (r"动土|修造", "zeri"), (r"阳宅判断", "zhaiduan"),
)

_ROUTE = re.compile(
    r"风水|阳宅|阴宅|feng ?shui|玄空(?!大卦(?:择日|日课))|八宅|三合水法|金锁玉关|干坤国宝|乾坤国宝|辅星水法|净阴净阳|紫白飞星|"
    r"(?:流年|宅|房|年)飞星|flying stars?\b|eight mansions|luopan|罗盘|宅运|财位|文昌位|化煞|镇宅"
)
# 风水涣是卦名；黄历 / 通书里的紫白、玄空大卦日课是择日的事
_NOT_FENGSHUI = re.compile(r"风水涣|涣卦")


def is_fengshui_query(text: str) -> bool:
    """`text` 是归一后的问句（query_text.normalize_query）。"""
    if _NOT_FENGSHUI.search(text):
        return False
    return any(pattern.search(text) for pattern in (_ROUTE, _PAIR, _SHAN_PAIR, _BUILDING_FACING, _BUILDING_FACING_EN))


def read_query(query: str) -> tuple[dict[str, Any], str]:
    """问句里写明的风水事实 → ({字段: 值}, 去掉「建成年」之后的问句)。后者再拿去读流年 / 日期，免得把建成年当成流年。"""
    text = simplified(unicodedata.normalize("NFKC", query or ""))
    found: dict[str, Any] = {}
    pair = _PAIR.search(text) or _SHAN_PAIR.search(text)
    if pair:
        found["facing"] = f"坐{pair.group(1)}向{pair.group(2)}".replace("正", "").replace("干", "乾")
    else:
        single = _unique(_FACING.findall(text)) or _unique([item.replace(" ", "").replace("-", "") for item in _FACING_EN.findall(text)])
        if single:
            found["facing"] = single.replace("正", "")
    degree = _unique(_FACING_DEGREE.findall(text))
    if degree and 0 <= float(degree) <= 360:
        found["degree"] = float(degree)
    for pattern in _BUILT:
        match = pattern.search(text)
        if match:
            found["builtYear"] = int(match.group(1))
            text = text[:match.start()] + " " + text[match.end():]
            break
    period = _PERIOD.search(text) or _PERIOD_EN.search(text)
    if period and "builtYear" not in found:
        found["yun"] = _CN_DIGIT.get(period.group(1)) or int(period.group(1))
    schools: list[str] = []
    rest = text.lower()
    for words, key in _SCHOOLS:
        if re.search(words, rest):
            schools.append(key)
            rest = re.sub(words, " ", rest)
    if schools:
        found["school"] = schools
    return found, text


def _unique(items: list[str]) -> str | None:
    """问句里只提到一个取值才算数；提到两个（「朝南还是朝东好」）就不替用户挑。"""
    seen = {item.lower() for item in items}
    return seen.pop() if len(seen) == 1 else None
