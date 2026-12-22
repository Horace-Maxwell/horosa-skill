"""问句 → 灵签 / 姓名学的入参：签谱、签号、问类；姓名、候选名、性别。只认写明了的，读不出就不填（由技法去问）。"""
from __future__ import annotations

import re
from typing import Any

from horosa_skill.input_fields import _cn_number

_HAN = r"\u3400-\u4dbf\u4e00-\u9fff"
SETS: tuple[tuple[str, str], ...] = (
    (r"关帝|關帝|关圣|關聖|关公|關公|guan ?di|guan ?yu", "guandi"), (r"江东王|江東王", "jiangdong"), (r"洪恩", "hongen"), (r"注生", "zhusheng"),
)
# 目录里没有的签谱：说明白，不拿关帝签顶替
OTHER_SETS = re.compile(r"观音|觀音|黄大仙|黃大仙|妈祖|媽祖|吕祖|呂祖|月老|六十甲子签|六十甲子籤|诸葛|諸葛|财神|財神|佛祖|guan ?yin|wong tai sin")
LOTS = re.compile(r"灵签|靈籤|求(?:一?支|个|個)?[签籤]|抽(?:一?支|个|個)?[签籤](?!决定|決定|分组|分組|顺序|順序|仪式|儀式|结果公布)|摇[签籤]|搖[签籤]|签诗|籤詩|签文|籤文|解[签籤]|[签籤]筒|第\s*[\d〇零一二三四五六七八九十百]+\s*[签籤]"
                  r"|\bfortune sticks?\b|\bkau c[ih]m\b|\btemple lots?\b")
_NUMBER = re.compile(r"第?\s*(\d{1,3}|[〇零一二三四五六七八九十百]{1,6})\s*(?:号|號)?\s*[签籤]")
_CATEGORIES: tuple[tuple[str, str], ...] = (
    (r"怀孕|懷孕|生育|求子|生孩子|生男|生女|六甲", "child"), (r"结婚|結婚|婚姻|姻缘|姻緣|感情|恋爱|戀愛|桃花|复合|復合|对象|對象", "marriage"),
    (r"官司|诉讼|訴訟|打官司", "lawsuit"), (r"生病|疾病|健康|手术|手術|身体|身體", "health"), (r"丢了|丟了|失物|找回|遗失|遺失", "lost"),
    (r"出行|旅行|出差|出国|出國|搬去", "travel"), (r"财运|財運|求财|求財|投资|投資|生意|赚钱|賺錢", "wealth"),
    (r"工作|事业|事業|升职|升職|考试|考試|面试|面試|功名|学业|學業|offer", "career"), (r"家宅|搬家|房子|买房|買房", "home"),
)


def cn_int(text: str) -> int | None:
    """签号用的 1–199：23 / 二十三 / 一百 / 一百零一。"""
    head, hundred, rest = text.partition("百")
    if not hundred:
        return _cn_number(text.replace("〇", "零"))
    ones = _cn_number(rest.lstrip("零〇")) if rest.strip("零〇") else 0
    base = _cn_number(head) if head else 1
    return None if base is None or ones is None else base * 100 + ones


def sign_number(value: Any) -> int | None:
    """23 / "23" / 「第二十三签」 → 23。"""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    match = re.fullmatch(r"第?\s*(\d{1,3}|[〇零一二三四五六七八九十百]{1,6})\s*(?:号|號)?\s*[签籤]?", str(value).strip())
    return cn_int(match.group(1)) if match else None


def lots_in(query: str) -> dict[str, Any]:
    text = query or ""
    out: dict[str, Any] = {}
    if hit := next((key for pattern, key in SETS if re.search(pattern, text, re.I)), None):
        out["set"] = hit
    if (match := _NUMBER.search(text)) and re.search(r"第|抽到|抽中|求到|求得|得了|[签籤](?:什么|怎|的意思|解)", text):
        out["no"] = cn_int(match.group(1))
    if hit := next((key for pattern, key in _CATEGORIES if re.search(pattern, text)), None):
        out["category"] = hit
    return out


WUYUN = re.compile(r"五运六气|五運六氣|运气学说|運氣學說|司天在泉|司天|在泉|客主加临|客主加臨|主客气|wu ?yun ?liu ?qi|five movements and six qi", re.I)
WUYUN_PERSONAL = re.compile(r"我的|我是|出生|本命|命中|体质|體質|先天|\bmy\b|\bborn\b|\bnatal\b", re.I)


# ── 姓名 ──
NAMING = re.compile(r"起名|取名|改名|起(?:个|個|一个|一個)?(?:大|小|单|單|双|雙|好)?名|哪个名字|哪個名字|名字(?:更|好|吉|凶)|姓名学|姓名學|测名|測名|测(?:一下|测)?(?:名字|姓名)|測(?:一下|測)?(?:名字|姓名)|(?:姓名|名字)(?:打分|测试|測試|分析|吉凶|好不好|怎么样|怎麼樣|好吗|好嗎|五格|笔画|筆畫)"
                    r"|三才五格|五格剖象|五格数理|五格數理|八十一数理|八十一數理|\bbaby name|\bname analysis")
OWN_NAME = re.compile(r"我叫|我的(?:名字|姓名)|本人|我(?:想|要)?改名|my (?:own )?name", re.I)
_FULL = rf"[{_HAN}]{{2,4}}"
_NAME_AT = (
    re.compile(rf"(?:我叫|名叫|名字叫|名字是|名字为|姓名(?:是|为|為)?|叫做|他叫|她叫|孩子叫|宝宝叫)\s*[:：]?\s*[「“\"']?({_FULL})[」”\"']?(?=$|[\s,，。.？?！!、；;]|这|這|的|好|怎|吉|，)"),
    re.compile(rf"[「“\"']({_FULL})[」”\"']"),
    re.compile(rf"({_FULL})(?=(?:这|這)个?個?(?:名字|姓名))"),
    re.compile(rf"(?:现在|現在|想|要|准备|準備)?叫\s*({_FULL})(?=$|[\s,，。.？?！!])"),
    re.compile(rf"(?:打分|测试|測試|分析|吉凶)\s*[:：]?\s*({_FULL})\s*$"),
    re.compile(rf"(?:测名|測名|测名字|测姓名|測名字|測姓名|姓名学|姓名學|姓名测试|姓名分析|名字分析)\s*[:：]?\s*({_FULL})(?=$|[\s,，。.？?！!])"),
)
_SURNAME = re.compile(rf"姓\s*[「“\"']?([{_HAN}]{{1,2}}?)[」”\"']?(?=$|[\s,，。.？?！!、；;的]|，|起|取|孩|宝|寶|女|男|名|两|兩|单|單|想)")
_VERSUS = re.compile(rf"({_FULL}(?:\s*(?:、|和|与|跟|还是|還是|或|vs|/)\s*[{_HAN}]{{2,4}}?)+)(?=哪|谁|誰|更|这|這|两|兩|三|的|好|选|選|里|裡|，|[\s,，。.？?！!]|$)")
_NOT_NAMES = re.compile(r"打分|评分|評分|测试|測試|分析|吉凶|好不好|五格|名字|姓名|起名|取名|改名|孩子|宝宝|寶寶|哪个|哪個|什么|什麼|怎么|怎麼|帮我|幫我|好听|好聽|这个|這個|一个|一個")


def name_in(query: str) -> dict[str, Any]:
    """「张伟这个名字好不好」「姓王，男宝宝，起两个字的名」「张子涵和张宇轩哪个好」。"""
    text = query or ""
    out: dict[str, Any] = {}
    if versus := _VERSUS.search(text):
        names = [part for part in re.split(r"\s*(?:、|和|与|跟|还是|還是|或|vs|/)\s*", versus.group(1)) if part]
        if len(names) >= 2 and not any(_NOT_NAMES.search(name) for name in names) and len({name[0] for name in names}) == 1:
            out["name"], out["candidates"] = names[0], names
    if "name" not in out:
        for pattern in _NAME_AT:
            match = pattern.search(text)
            if match and not _NOT_NAMES.search(match.group(1)):
                out["name"] = match.group(1)
                break
    if "name" not in out and (match := _SURNAME.search(text)):
        out["surname"] = match.group(1)
        if NAMING.search(text):
            out["pickLen"] = 1 if re.search(r"单名|單名|一个字|一個字|单字|單字", text) else 2
    if re.search(r"女(?:孩|宝|寶|儿|兒|生|士|性|命)|女$|\bgirl\b|\bdaughter\b", text):
        out["gender"] = "女"
    elif re.search(r"男(?:孩|宝|寶|生|士|性|命)|儿子|兒子|男$|\bboy\b|\bson\b", text):
        out["gender"] = "男"
    return out
