"""闸门问题的判定：哪些键回答了它、什么情况下才该问、是不是「事实」（v0.50.0-dev）。

v0.49 之前闸门只按「field 里斜杠分开的键都在载荷里」过滤，而 field 很多是伪名（location / birth data / natal data /
date-time / cast-input …），于是：给了坐标还问地点、给了 seed 还问塔罗的起卦时刻、上海出生也问南半球月令、
`huangli {"date": …}` 什么都不缺照样被拦（追问文本为空）；问题只有中文；一旦带上确认标记，连性别这种只有用户
知道的事实也一并放行。

这里把每个问题解析成：
- `answered(question, payload)`：备选组（任一组的键全在 → 已答）。伪名在 `_ALIASES` 展开；纯确认类（「技法设置是否
  沿用默认」）没有键能回答，只能由确认标记回答。
- `applies(tool, question, payload)`：谓词（南半球月令只在南纬时问）。
- `is_fact(tool, question)`：只有用户知道的事实（结果依赖的性别）——确认标记代替不了。
- `english(question)`：英文版（data/gate_questions_en.json，守卫要求全覆盖）。
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from horosa_skill.engine.pair_modes import wants_western
from horosa_skill.errors import bilingual

_EN_PATH = Path(__file__).parents[1] / "data" / "gate_questions_en.json"

_LOCATION = (("lat", "lon"), ("gpsLat", "gpsLon"), ("place",), ("location",))
# 伪字段 → 备选组（每组内全部要有）。组里的 "@location" 展开成上面的地点备选。
_ALIASES: dict[str, tuple[tuple[str, ...], ...]] = {
    "location": _LOCATION,
    "place": _LOCATION,
    # 给了地名就不缺时区（地名按出生当日补时区）——以前给了 date + time + place 仍问「请提供出生日期、时间、时区和地点」。
    "birth data": (("date", "time", "zone", "@location"), ("date", "time", "place")),
    "natal data": (("date", "time", "zone", "@location"), ("date", "time", "place")),
    "date-time": (("date", "time"),),
    "target time": (("datetime",),),
    "four symbols": (("taiyin", "taiyang", "shaoyang", "shaoyin"),),
    "dice values": (("sign", "house", "planet"),),
    "cast-input": (("up", "lo"), ("upNum", "loNum"), ("open", "close"), ("seed",), ("manualCounts",), ("qiguaShu",),
                   ("date", "time")),
    "cast-input + date/time": (("date", "time"), ("nums",), ("pillars",), ("shu",), ("text",)),
    "options": (("options",),),
}
# 只能由确认标记回答的问题（问的是「这一揽子设置是否沿用默认」，载荷里没有一个键能代表它）。
CONFIRM_ONLY_PARTS = frozenset({"technique settings", "submethod settings", "timeline settings", "school-params", "传本"})
# 逐技法覆盖：同一个 field 在这个技法里由别的键回答。
_TOOL_OVERRIDES: dict[tuple[str, str], tuple[tuple[str, ...], ...]] = {
    ("tarot", "date/time"): (("date", "time"), ("seed",)),
    ("lingqi", "date/time"): (("date", "time"), ("counts",)),
    ("feigong", "dayGan/dayZhi"): (("dayGan", "dayZhi"), ("date", "time")),
    ("canping", "date/time/place"): (("date", "time"),),
    ("heluo", "date/time/place"): (("date", "time"),),
    ("zhengchuan", "date/time/gender"): (("date", "time"),),
    ("yizhangjing", "date/time"): (("date", "time"),),
    ("fengshui", "facing"): (("facing",), ("sitting",), ("degree",)),
    ("fengshui", "builtYear"): (("builtYear",), ("yun",)),
    ("mundane", "year"): (("year",), ("date",), ("vedicYear",), ("regionTargetYear",)),
}
# 不改结果的问题：留在 guidance 里作说明，但从不拦（「节气全要还是挑几个」只筛输出；灵棋问类只是标注）。
NON_BLOCKING: frozenset[tuple[str, str]] = frozenset({("jieqi_year", "jieqis"), ("lingqi", "category")})
# 结果依赖性别、且只有用户知道的技法：性别是事实，确认标记代替不了（v0.50 实测 1 / 0 两种性别逐行对比，见 LESSONS）。
GENDER_FACT_TOOLS: frozenset[str] = frozenset({
    "bazi_birth", "bazi_direct", "ziwei_birth", "ziweizeri", "liureng_runyear", "canping", "heluo", "yizhangjing",
    "zhengchuan", "shaozi", "tieban", "beiji", "nanji", "chunzi", "xianqin", "cetian", "qizhengkin",
    # 东亚诸术（上游 v3.14.0）：藏占流年八卦男命起离顺行、女命起坎逆行（tests/test_sync314_mingother_live.py 逐行 A/B）
    "dongya",
})


def gender_required(tool: str, payload: dict[str, Any]) -> bool:
    """这次调用的结果是否依赖性别（技法入口 tool.missing_gender 与闸门共用）。神数正传的铁算心易是查询层：不排生辰、不分男女。"""
    if tool not in GENDER_FACT_TOOLS:
        return False
    if tool == "zhengchuan" and str(payload.get("school") or "").strip().lower() == "xinyi":
        return False
    return True


# ───────────── 时区 / 时地：入参模型里不是必填、结果却随它变的技法（v0.50.0 深审余项）─────────────
# 模型把 zone 列为必填的 80 多个技法由 pydantic 拦（缺 → tool.missing_field，提示「或传 place」）。下面这些技法模型里 zone 可选
# （有免起课路径，或沿用了神数基类），以前缺 zone 时：占时起课把 `zone: null` 发给 /nongli/time → HTTP 500 / KeyError；本地八字链与
# 神数后端则悄悄按 +08:00 算（beijingTimeShift.parseZoneHours / timezone_to_float(…, 8.0)，上游页面总有 zone、从不走到这一步）。
# 现在缺什么报什么（每个字段一条恢复条目、可改传 place），绝不替用户选 +08:00。
ZONE_FACT_TOOLS: frozenset[str] = frozenset({
    # 本地八字链（baziLunarLocal：真太阳时与节气交接按时区换算）
    "canping", "heluo", "yizhangjing",
    # 神数后端读 zone 定农历 / 节气（webxianqinsrv / webcetiansrv / webqizhengkinsrv / webtaixuansrv / webfendjingsrv /
    # webbeijisrv / webnanjisrv / webchunzisrv：timezone_to_float(zone, 8.0)）
    "xianqin", "cetian", "qizhengkin", "taixuan", "fendjing", "beiji", "nanji", "chunzi",
})
# 神数十四支：出生时刻是事实。模型里 time 可选只因沿用基类；以前缺省 00:00:00、闸门把它问成「可选设置」，
# 带 defaults_accepted 就按子初起时柱。现在缺了报 tool.missing_field（ask_user），与 zhengchuan 一致。
SHENSHU_TIME_TOOLS: frozenset[str] = frozenset({
    "wangji", "wuzhao", "taixuan", "jingjue", "shenyishu", "shaozi", "tieban", "fendjing", "beiji", "nanji", "chunzi",
    "xianqin", "cetian", "qizhengkin",
})
CAST_PLACE_FIELDS = ("date", "time", "zone", "lat", "lon")
# zone 可选、且结果与时区无关的技法（守卫 tests/test_zone_requirement.py 要求每个技法都有归属；live 用例逐个证明换时区结果不变）。
ZONE_FREE_TOOLS: dict[str, str] = {
    "wangji": "后端按日期 / 钟点直接取干支，不读时区（webwangjisrv 无 zone）",
    "wuzhao": "同上（webwuzhaosrv 无 zone）",
    "jingjue": "同上（webjingjuesrv 无 zone）",
    "shenyishu": "同上（webshenyishusrv 无 zone）",
    "shaozi": "同上（webshaozisrv 无 zone）",
    "tieban": "同上（webtiebansrv 无 zone）",
    "lingqian": "签按随机记录 / 种子 / 签号落，占时种子只取钟面数字；时区只随 [起盘信息] 的占时行抄录",
}
# zone 可选、上游有成文缺省、用了就在 warnings 里说明的技法：技法 → (缺省说明 中, 英)。
ZONE_DOCUMENTED_DEFAULTS: dict[str, tuple[str, str]] = {
    "mundane": (
        ("没给 {missing}：世运盘按上游世运页缺省起盘（MundaneMain：时区 +08:00、入宫盘地点 116e23 / 23n26）——入宫时刻全球同一，"
         "宫位随地点变；要某地的盘请给 place 或 zone + lat + lon。"),
        ("{missing} not given: the mundane chart uses the upstream page default (MundaneMain: zone +08:00, ingress chart at "
         "116e23 / 23n26). The ingress moment is global but the houses depend on the place; give place, or zone + lat + lon, for a specific place."),
    ),
    # 万年历是查历，不起盘；农历按东八区定（与历算经度缺省 120e00 同一口径）。
    "calendar_month": (
        "没给 {missing}：万年历按东八区（+08:00）排农历与节气；要按别处的钟看节气交接时刻请给 zone。",
        "{missing} not given: the calendar uses UTC+8 for the Chinese calendar and solar terms; give zone to see term times on another clock.",
    ),
}


def place_fields_required(tool: str, payload: dict[str, Any]) -> tuple[str, ...]:
    """这次调用起盘要的时地字段（只管入参模型里不必填的那几个；空 = 不要）。技法入口按它逐字段报缺（tool.missing_field）。

    占时起课的五个技法只在「按时刻起课」那条路上要 date / time / zone / lat / lon：显式 nums / 干支 / 股价 / 卦等免起课输入不要。"""
    needed = (("time",) if tool in SHENSHU_TIME_TOOLS else ()) + (("zone",) if tool in ZONE_FACT_TOOLS else ())
    if needed:
        return needed
    def text(key: str) -> str:
        return str(payload.get(key) or "").strip()

    if tool == "mundane":
        if text("mundaneType") == "mundanehorary":
            return CAST_PLACE_FIELDS   # 世运卜卦 = 问事那一刻的盘（同卜卦）：时刻和地点只有用户知道
        return () if text("date") or text("vedicYear") or text("regionTargetYear") else ("year",)
    if tool == "xiaoliuren":
        return CAST_PLACE_FIELDS if not payload.get("nums") else ()
    if tool == "feigong":
        need_hour = text("qiMode") in ("", "hour") and not text("qiZhi") and not text("hourZhi")
        return CAST_PLACE_FIELDS if (not text("dayGan") or not text("dayZhi") or need_hour) else ()
    if tool == "xiaochengtu":
        return CAST_PLACE_FIELDS if text("qiguaFa") == "time" else ()
    if tool == "guice":
        # 给了 date 就按占时四柱起（缺 date 时走 yearZhi / pillars 等免起课路径，JS 自己报「所需之输入未足」）。
        return CAST_PLACE_FIELDS if text("date") else ()
    if tool == "zhengchuan":
        return () if text("school").lower() == "xinyi" else CAST_PLACE_FIELDS
    return ()


# 选项超过这么多就不在追问里逐条列出（除非请求本身碰了这个设置）：说缺省值和怎么改。
MAX_SPELLED_OPTIONS = 8


@lru_cache(maxsize=1)
def _english_table() -> dict[str, str]:
    return dict(json.loads(_EN_PATH.read_text(encoding="utf-8"))["questions"])


def english(question: str) -> str | None:
    return _english_table().get(question)


def _has(payload: dict[str, Any], key: str) -> bool:
    if key == "@location":
        return any(all(_has(payload, part) for part in group) for group in _LOCATION)
    node: Any = payload
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]
    return node is not None and node != "" and node != []


def answer_groups(tool: str, field: str) -> tuple[tuple[str, ...], ...] | None:
    """field → 备选组；None = 只能由确认标记回答。

    写法：「a / b」（带空格）是二选一，「a/b」「a + b」是都要。"""
    field = field.strip()
    if (tool, field) in _TOOL_OVERRIDES:
        return _TOOL_OVERRIDES[(tool, field)]
    if field in _ALIASES:
        return _ALIASES[field]
    groups: list[tuple[str, ...]] = []
    for alternative in field.split(" / "):
        parts = [part.strip() for part in re.split(r"/|\+", alternative) if part.strip()]
        expanded: list[tuple[str, ...]] = [()]
        for part in parts:
            if part in CONFIRM_ONLY_PARTS:
                return None
            options = _ALIASES.get(part, ((part,),))
            expanded = [base + option for base in expanded for option in options]
        groups.extend(expanded)
    return tuple(groups) if groups else None


def answered(tool: str, question: dict[str, Any], payload: dict[str, Any]) -> bool:
    groups = answer_groups(tool, str(question.get("field") or ""))
    if groups is None:
        return False
    return any(all(_has(payload, key) for key in group) for group in groups)


def _southern(payload: dict[str, Any]) -> bool:
    for key in ("lat", "gpsLat"):
        value = payload.get(key)
        if value is None:
            continue
        text = str(value).strip().lower()
        if re.search(r"\d\s*s", text):
            return True
        try:
            return float(text) < 0
        except ValueError:
            continue
    return False


def _sidereal(payload: dict[str, Any]) -> bool:
    value = payload.get("zodiacal")
    return str(value).strip().lower() in {"1", "sidereal", "恒星", "恒星黄道"} if value is not None else False


# 只看现场、不看坐向的派；要按建成年定元运的派（与 tools/fengshui.js 的 ADAPTERS.needs 同步，tests/test_fengshui.py 逐派对账）。
FENGSHUI_NO_FACING = ("zibai", "紫白", "jinsuo", "金锁", "xingshi", "形势", "峦头", "shuilong", "水龙", "sanhe", "三合", "dagua", "大卦")
FENGSHUI_PERIOD = ("xuankong", "玄空", "飞星", "flying star", "liufa", "六法", "dagua", "大卦", "huasha", "化煞", "zhaiduan", "阳宅")


def _fengshui_schools(payload: dict[str, Any]) -> list[str]:
    value = payload.get("school")
    items = value if isinstance(value, (list, tuple)) else re.split(r"[,，、+]", str(value or ""))
    return [str(item).strip().lower() for item in items if str(item).strip()]


def _fengshui_facing(payload: dict[str, Any]) -> bool:
    schools = _fengshui_schools(payload)
    return not schools or not all(any(word in school for word in FENGSHUI_NO_FACING) for school in schools)


def _fengshui_period(payload: dict[str, Any]) -> bool:
    schools = [school for school in _fengshui_schools(payload) if "紫白" not in school]
    return not _fengshui_schools(payload) or any(word in school for school in schools for word in FENGSHUI_PERIOD)


def _mundane_reads_term(payload: dict[str, Any]) -> bool:
    return str(payload.get("mundaneType") or "ingress").strip() == "ingress"


_PREDICATES = {
    "mundane_ingress": _mundane_reads_term,
    "southern_latitude": _southern, "sidereal": _sidereal, "western_pair": wants_western, "fengshui_facing": _fengshui_facing, "fengshui_period": _fengshui_period,
}
# 谓词登记（数据在这里，不靠问题里的说明文字）。
_APPLIES_IF: dict[tuple[str, str], str] = {
    ("bazi_birth", "southMonth"): "southern_latitude",
    ("mundane", "ingressTerm"): "mundane_ingress",
    ("fengshui", "facing"): "fengshui_facing", ("fengshui", "builtYear"): "fengshui_period",
    ("relative", "relative"): "western_pair",   # 只要八字合婚 / 紫微合盘时不问西洋盘型
}


# 岁差制只在选了恒星黄道时才相关（任何技法）；没选就不问。
_FIELD_APPLIES_IF: dict[str, str] = {"siderealAyanamsa": "sidereal"}
_ZI_SWITCHES = ("after23NewDay", "lateZiHourUseNextDay")
TRUE_SOLAR_QUESTION_ZH = "出生 / 起盘时刻按真太阳时还是直接时间（钟表时）算？"
TRUE_SOLAR_OPTIONS = ["真太阳时（星阙默认）", "直接时间（钟表时）"]


def _clock_minutes(value: Any) -> int | None:
    match = re.match(r"^\s*(\d{1,2}):(\d{2})", str(value or ""))
    return int(match.group(1)) * 60 + int(match.group(2)) if match else None


def near_zi_hour(payload: dict[str, Any]) -> bool:
    """钟表时刻或（能算时）地方平太阳时落在 23:00–01:00 附近 → 子时换日 / 晚子时两开关会起作用（late-zi.md）。
    读不出钟点 → 当作相关（照问）。没经度时按钟点 20:00–04:00 放宽（真太阳时最多可比钟表早约 3 小时：喀什按北京时间）。"""
    clock = _clock_minutes(payload.get("time"))
    if clock is None:
        return True
    def within(minutes: int, low: int, high: int) -> bool:
        minutes %= 1440
        return minutes >= low or minutes <= high
    try:
        from horosa_skill.input_fields import parse_coordinate, parse_zone

        lon = float(parse_coordinate(payload.get("lon"), axis="lon").value) if payload.get("lon") not in (None, "") else None
        zone = parse_zone(payload.get("zone")).value if payload.get("zone") not in (None, "") else None
    except Exception:  # noqa: BLE001 — 读不懂就退回只看钟点的宽窗口
        lon, zone = None, None
    if lon is None or not isinstance(zone, str) or not re.match(r"^[+-]\d{2}:\d{2}$", zone):
        return within(clock, 20 * 60, 4 * 60 - 1)
    zone_minutes = (1 if zone[0] == "+" else -1) * (int(zone[1:3]) * 60 + int(zone[4:6]))
    solar = clock + round(lon * 4) - zone_minutes
    # ±20 分钟给均时差留余量
    return within(clock, 22 * 60 + 40, 80) or within(solar, 22 * 60 + 40, 80)


def narrow(tool: str, question: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any] | None:
    """按载荷收窄问题（审计 F26）：「真太阳时、子时换日、晚子时」在钟点离 23–01 很远时只剩真太阳时一问；只问两开关的题直接不问。"""
    field = str(question.get("field") or "")
    parts = [part.strip() for part in field.split("/")]
    if not any(switch in parts for switch in _ZI_SWITCHES) or near_zi_hour(payload):
        return question
    if "timeAlg" not in parts:
        return None
    return {**question, "field": "timeAlg", "question": TRUE_SOLAR_QUESTION_ZH, "options": list(TRUE_SOLAR_OPTIONS), "values": [0, 1]}


def applies(tool: str, question: dict[str, Any], payload: dict[str, Any]) -> bool:
    field = str(question.get("field") or "")
    if (tool, field) in NON_BLOCKING:
        return False
    if field in _FIELD_APPLIES_IF:
        return _PREDICATES[_FIELD_APPLIES_IF[field]](payload)
    predicate = _APPLIES_IF.get((tool, field))
    return True if predicate is None else _PREDICATES[predicate](payload)


def is_fact(tool: str, question: dict[str, Any]) -> bool:
    return tool in GENDER_FACT_TOOLS and str(question.get("field") or "").strip() in {"gender", "sex"}


def touches(question: dict[str, Any], payload: dict[str, Any]) -> bool:
    """请求本身提到了这个设置（载荷里有这个键）→ 选项值得逐条列出。"""
    return any(part in payload for part in re.split(r"/| / |\+", str(question.get("field") or "")) if part.strip())


def present(tool: str, question: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """给客户端的问题：双语 question；长选项表只在请求碰到这个设置时才逐条列出；事实问题带 fact=true。"""
    item = dict(question)
    zh = str(question.get("question") or question.get("field") or "")
    en = english(zh)
    item["question"] = bilingual(zh, en) if en else zh
    options = question.get("options")
    if isinstance(options, list) and len(options) > MAX_SPELLED_OPTIONS and not touches(question, payload):
        item.pop("options", None)
        item.pop("values", None)
        item["options_count"] = len(options)
        item["how_to_change"] = bilingual(
            f"共 {len(options)} 种，不改就用星阙缺省；要改请直接传 `{question.get('field')}`（可选值见 horosa_agent_guidance(tool_name=…)）。",
            f"{len(options)} choices; the Xingque default applies unless you pass `{question.get('field')}` (values in "
            "horosa_agent_guidance(tool_name=…)).",
        )
    if is_fact(tool, question):
        item["fact"] = True
    return item
