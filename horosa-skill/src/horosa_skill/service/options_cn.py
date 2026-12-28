"""中国术数族的载荷与选项归一化：日界开关、六壬 / 金口诀 / 三式 / 奇门 / 正传 / 神数 / 皇极经世。"""
from __future__ import annotations

import math
import re
from typing import Any

from horosa_skill.civil_calendar import _ad_of_date, _civil_ymd_exists, _format_signed_date, _parse_date_parts
from horosa_skill.errors import ToolValidationError, bilingual, tool_code
from horosa_skill.input_fields import DAY_SWITCH_DEFAULTS
from horosa_skill.schemas.tools import (
    BaZiBirthInput,
    BirthInput,
    LiuRengGodsInput,
    NongliTimeInput,
    ZiWeiBirthInput,
)
from horosa_skill.service._common import _GANZHI_BRANCHES, _only_payload_keys
from horosa_skill.service._context import _degrade


def _cast_at(payload: dict[str, Any]) -> dict[str, Any] | None:
    """起卦时刻（各卜类快照的「起卦时间 / 农历 / 四柱」三行由 core-js shared/castTime.js 按它写，同上游 castTimeOpts）。没给日期 → 不写。"""
    if not payload.get("date"):
        return None
    keys = ("date", "time", "zone", "lon", "lat", "timeAlg", "after23NewDay", "lateZiHourUseNextDay")
    return {key: payload[key] for key in keys if payload.get(key) is not None}


def _day_boundary_switches(payload: dict[str, Any], keys: tuple[str, ...] = ("after23NewDay", "lateZiHourUseNextDay")) -> dict[str, int]:
    """日界(after23NewDay)/晚子时时柱(lateZiHourUseNextDay)开关：仅显式给定时发送。

    None 不发送 → 后端按其默认(1/1)起算，与未传时字节级等价（零默认漂移）。
    """
    switches: dict[str, int] = {}
    for key in keys:
        value = payload.get(key)
        if value is not None:
            switches[key] = 1 if value in (1, True, "1", "true", "True") else 0
    return switches


def _resolved_day_switches(payload: dict[str, Any]) -> dict[str, int]:
    """日界两开关的**生效值**（缺省 = 上游全局出厂 1 / 1，dayBoundary.js）。入口已把 options 里的写法合到顶层
    （input_normalization._lift_day_switches），这里只补缺省：一份值同时喂农历前置、ken 请求与快照的「换日」行，三处不再各读各的。"""
    return {key: _day_boundary_switches(payload, (key,)).get(key, default) for key, default in DAY_SWITCH_DEFAULTS.items()}


def _warn_asc_ra_mode_inert(label: str, requested: Any, *, effective: Any, east_point: Any, applies: str, why: str) -> None:
    """上升取法 classic 的两种「给了但没起作用」都说出来（改这个参数结果必须变；不变就得有话）：
    ① 本盘口径不读上升赤经（宿占八字公式 / 七政黄仪 / 三式外圈黄道）→ 实际按 improved；
    ② 口径对、但后端没带东点黄经（老 runtime 的响应）→ vendored withAscRaMode 回落真赤经，快照行已照实写「实际按真赤经」。"""
    if requested != "classic":
        return
    if effective != "classic":
        _degrade(
            "%s ascRaMode=classic has no effect under this setting", label,
            note=f"{label} ascRaMode=classic 本次不起作用：上升取法只在 {applies} 时生效（{why}），本盘按 improved（真赤经）。",
        )
    elif east_point is False:
        _degrade(
            "%s ascRaMode=classic but the chart carries no eastPointLon", label,
            note=f"{label} ascRaMode=classic：本盘的上升点没有带东点黄经（eastPointLon，v3.14.0 起的 runtime 才下发），实际按真赤经。",
        )


def _liureng_remote_payload(tool_name: str, payload: dict[str, Any]) -> dict[str, Any]:
    if tool_name == "liureng_runyear":
        return _only_payload_keys(
            payload,
            (
                "date",
                "time",
                "zone",
                "lat",
                "lon",
                "after23NewDay",
                "lateZiHourUseNextDay",
                "ad",
                "gender",
                "guaYearGanZi",
                "guaDate",
                "guaTime",
                "guaZone",
                "guaLon",
                "guaLat",
                "guaAd",
                "guaAfter23NewDay",
            ),
        )
    return _only_payload_keys(
        payload,
        ("date", "time", "zone", "lat", "lon", "after23NewDay", "lateZiHourUseNextDay", "ad", "yue", "isDiurnal"),
    )


def _liureng_chart_payload(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in {
            "date": payload.get("guaDate") or payload.get("date"),
            "time": payload.get("guaTime") or payload.get("time"),
            "zone": payload.get("guaZone") or payload.get("zone"),
            "lat": payload.get("guaLat") or payload.get("lat"),
            "lon": payload.get("guaLon") or payload.get("lon"),
            "gpsLat": payload.get("gpsLat"),
            "gpsLon": payload.get("gpsLon"),
            # 起课盘的纪元随它自己的日期（guaAd=-1 已在入口折进 guaDate 的负号）；命主的 ad 不跟到起课时刻上（深审余项）。
            "ad": _ad_of_date(payload.get("guaDate") or payload.get("date")),
            "hsys": 0,
            "tradition": False,
            "predictive": False,
            "zodiacal": 0,
        }.items()
        if value is not None
    }


def _liureng_time_alg(payload: dict[str, Any]) -> int | None:
    """大六壬起课时间算法（上游 v3.11 [Q-386/T-367]：LiuRengController 改读 timeAlg，缺省 RealSun=0）。

    `options.timeAlg` 优先、顶层 `timeAlg` 次之（三式合一子盘把共享 timeAlg 放顶层）；缺省返回 None =
    不发送（后端缺省真太阳时，与上游 LIURENG_PAGE_SETTINGS.timeAlg def 0 同值）。上游页面只给两档
    （LiuRengMain.js:3916 oneOf [0, 1]），认不出的值报错而不静默回落。
    """
    options = payload.get("options") if isinstance(payload.get("options"), dict) else {}
    raw = options.get("timeAlg")
    if raw is None:
        raw = payload.get("timeAlg")
    if raw is None or raw == "":
        return None
    if isinstance(raw, bool) or str(raw).strip() not in {"0", "1"}:
        raise ToolValidationError(
            bilingual(
                f"大六壬 timeAlg 取值无效：{raw!r}（可选：0=真太阳时 / 1=直接时间）。",
                f"liureng timeAlg is invalid: {raw!r} (allowed: 0=true solar time / 1=clock time).",
            ),
            code="tool.liureng_invalid_option",
            details={"field": "timeAlg", "value": raw, "allowed": [0, 1]},
        )
    return int(str(raw).strip())


def _liureng_gods_payload(tool_name: str, payload: dict[str, Any], time_alg: int | None) -> dict[str, Any]:
    """`/liureng/gods` 起课请求 —— 行年盘按**起课时刻**（gua*）起课，同上游 genGodsParams(calcFields)。

    此前 liureng_runyear 只打 `/liureng/runyear`，而该端点只回 {age, ageCycle, year}（LiuRengHelper.runYear），
    没有 liureng 盘 → 四课 / 三传 / 行年整段落空（live 实测）；上游页面是 gods（起课）+ runyear（行年）两请求。
    """
    base = _liureng_remote_payload("liureng_gods", payload)
    if tool_name == "liureng_runyear":
        for key, gua_key in (("date", "guaDate"), ("time", "guaTime"), ("zone", "guaZone"),
                             ("lat", "guaLat"), ("lon", "guaLon"),
                             ("after23NewDay", "guaAfter23NewDay")):
            if payload.get(gua_key) is not None and payload.get(gua_key) != "":
                base[key] = payload[gua_key]
        # 纪元随起课日期（guaAd 已折进 guaDate 的负号）；给了 guaDate 却没给 guaAd 时，旧写法沿用命主的 ad=-1。
        base["ad"] = _ad_of_date(base.get("date"))
    if time_alg is not None:
        base["timeAlg"] = time_alg
    return base


def _liureng_runyear_from(response: dict[str, Any]) -> dict[str, Any] | None:
    """`/liureng/runyear` 的回包是裸 {age, ageCycle, year}（LiuRengHelper.runYear；`_call_remote` 保证是 dict）。

    v0.41.1 去掉了「包了一层 runyear/runYear」的兼容分支：真后端从没回过那个形状，只有一个旧测试替身在回——那条测试
    因此「因为错误的原因通过」（tests/test_sync311_sanshi.py 对真后端的 live 断言是「该端点只回裸 …」）。
    """
    return response if response.get("year") else None


def _gua_year_ganzi(liureng: Any) -> str:
    """上游 resolveGuaYearGanZi（LiuRengMain.js:183）：起课盘年柱 → 行年所用的卦年干支。"""
    if not isinstance(liureng, dict):
        return ""
    four = liureng.get("fourColumns") if isinstance(liureng.get("fourColumns"), dict) else {}
    year = four.get("year")
    candidates = [year.get("ganzi") if isinstance(year, dict) else year]
    nongli = liureng.get("nongli") if isinstance(liureng.get("nongli"), dict) else {}
    candidates += [nongli.get("yearGanZi"), nongli.get("yearJieqi"), nongli.get("year")]
    for text in candidates:
        match = re.search(r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]", str(text or ""))
        if match:
            return match.group(0)
    return ""


# 金口诀排盘流派五键 + 时间基准的词表与缺省（上游 JinKouMain.js:837-844 JINKOU_PAGE_SETTINGS，首项 = 缺省）。
# 上游本地引擎对认不出的值静默归缺省（buildJinKouData `=== 'jiaojie' ? … : 'zhongqi'`），headless 改为报错。
_JINKOU_SCHOOL_VOCAB: dict[str, tuple[str, ...]] = {
    "schoolYueJiang": ("zhongqi", "jiaojie"),
    # 上游 359773e4：liuren 改取大六壬同一张「六壬法贵人」表；原来那套歌诀读法（前支为昼）改名 gejue。
    "schoolGuiTable": ("shiwu", "liuren", "gejue"),
    "schoolGuiPan": ("di", "tian"),
    "panShi": ("yang", "yin"),
    "soilChangSheng": ("shen", "yin"),
    "timeBasis": ("direct", "trueSolar"),
}


def _jinkou_option_error(field: str, value: Any, allowed: list[Any]) -> ToolValidationError:
    return ToolValidationError(
        bilingual(
            f"金口诀 {field} 取值无效：{value!r}（可选：{' / '.join(str(a) for a in allowed)}）。",
            f"jinkou {field} is invalid: {value!r} (allowed: {', '.join(str(a) for a in allowed)}).",
        ),
        code="tool.jinkou_invalid_option",
        details={"field": field, "value": value, "allowed": allowed},
    )


def _jinkou_validate_options(options: dict[str, Any]) -> None:
    for key, allowed in _JINKOU_SCHOOL_VOCAB.items():
        value = options.get(key)
        if value not in (None, "") and value not in allowed:
            raise _jinkou_option_error(key, value, list(allowed))
    for key in ("yueJiang", "zhanShi"):
        value = options.get(key)
        if value not in (None, "", "auto") and (len(str(value)) != 1 or str(value) not in _GANZHI_BRANCHES):
            raise _jinkou_option_error(key, value, ["auto", *_GANZHI_BRANCHES])
    wuxing = options.get("wuxing")
    if wuxing not in (None, "") and wuxing not in _ZHANGSHENG_CHOICES:
        raise _jinkou_option_error("wuxing", wuxing, list(_ZHANGSHENG_CHOICES))


# 十二长生取法（上游 v3.16.0 LRZhangSheng.resolveZhangShengKey，六壬 / 金口诀同一张）：auto 随日干五行（缺省）/
# auto_gan 随日干本身（十干长生：阳干顺、阴干逆，《三命通会》卷二）/ 手选五行 / 手选天干。
_ZHANGSHENG_CHOICES = ("auto", "auto_gan", "木", "火", "土", "金", "水", "甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸")


def _jinkou_school_overrides(options: dict[str, Any]) -> list[str]:
    """上游 schoolsAllDefault（JinKouMain.js:1288-1294）的镜像：返回非缺省的流派/盘法键（空 = 全缺省 → ken 路径）。"""
    return [
        key for key, allowed in _JINKOU_SCHOOL_VOCAB.items()
        if key != "timeBasis" and (options.get(key) or allowed[0]) != allowed[0]
    ]


def _jinkou_resolve_difen(raw: Any, time_text: Any) -> str:
    """上游 resolveJinKouDiFen(diFen, diFenAuto, timeZi, hasExistingPan=false)（JinKouState.js:14）的首次起课口径：
    未指定 / 'auto' → 占时支（liureng.nongli.time 的地支），取不到才落「子」；显式给定须是单个地支。"""
    text = str(raw or "").strip()
    if text in ("", "auto"):
        match = re.search(f"[{_GANZHI_BRANCHES}]", str(time_text or ""))
        return match.group(0) if match else "子"
    if len(text) != 1 or text not in _GANZHI_BRANCHES:
        raise _jinkou_option_error("diFen", raw, ["auto", *_GANZHI_BRANCHES])
    return text


def _jinkou_manual_branch(value: Any) -> str:
    """月将/占时手选（上游 fetchJinKouPan：`opt.yueJiang && opt.yueJiang !== 'auto' ? … : ''`）。"""
    text = str(value or "").strip()
    return "" if text in ("", "auto") else text


def _sanshi_liureng_options(payload: dict[str, Any]) -> dict[str, Any]:
    """三式合一六壬层口径（liureng_options → JS 工具 sanshiunited 的 options.liureng）。

    上游三式合一只支持正时正将起课法（pickSanshiLiurengCastOpts 锁 castMethod:'zheng'，SanShiUnitedMain.js:957），
    其余六壬层口径（换将/分昼夜/涉害/阴阳系/年神序/土旺衰/贵人）的词表由 JS 按 vendored SANSHI_PAGE_SETTINGS 校验；
    时间算法是三盘共享的顶层 timeAlg。这里只挡「形状错 / 上游锁死的键」。
    """
    raw = payload.get("liureng_options")
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ToolValidationError(
            bilingual("liureng_options 须为对象。", "liureng_options must be an object."),
            code="tool.sanshiunited_invalid_option",
            details={"field": "liureng_options", "value": raw},
        )
    if raw.get("castMethod") not in (None, "", "zheng"):
        raise ToolValidationError(
            bilingual(
                f"三式合一只支持正时正将起课法（castMethod=zheng），收到 {raw.get('castMethod')!r}；其余起课法请单独调 liureng_gods。",
                f"sanshiunited only supports castMethod=zheng (got {raw.get('castMethod')!r}); use liureng_gods for other methods.",
            ),
            code="tool.sanshiunited_invalid_option",
            details={"field": "liureng_options.castMethod", "value": raw.get("castMethod"), "allowed": ["zheng"]},
        )
    if "timeAlg" in raw:
        raise ToolValidationError(
            bilingual(
                "三式合一的时间算法是三盘共享的顶层 timeAlg，liureng_options 里不接受 timeAlg。",
                "sanshiunited timeAlg is the shared top-level field; liureng_options.timeAlg is not accepted.",
            ),
            code="tool.sanshiunited_invalid_option",
            details={"field": "liureng_options.timeAlg", "value": raw.get("timeAlg")},
        )
    return dict(raw)


def _raise_js_option_error(tool: str, js_result: Any) -> None:
    """JS 工具按上游词表校验口径参数，认不出的值回 data.ok=false + error{field,value,allowed}（不静默回落缺省）。"""
    data = js_result.get("data") if isinstance(js_result, dict) else None
    if not isinstance(data, dict) or data.get("ok") is not False:
        return
    error = data.get("error") if isinstance(data.get("error"), dict) else {}
    raise ToolValidationError(
        bilingual(
            str(error.get("message") or f"{tool} 参数无效。"),
            f"{tool}: invalid option {error.get('field')!r}={error.get('value')!r} (allowed: {error.get('allowed')}).",
        ),
        code=tool_code(tool, "invalid_option"),
        details={k: error.get(k) for k in ("field", "value", "allowed") if k in error},
    )


# 神数正传·铁算心易查询层。表键即 vendored zhengchuanXinyiLocal.js 的 XINYI_* 常量（繁体）。
_ZC_XINYI_ITEMS = ("父母", "兄弟", "姻緣", "子孫", "官祿", "疾病")
_ZC_XINYI_SOUNDS = ("日", "月", "星", "辰", "水", "火", "土", "石", "平", "上", "去", "入", "開", "發", "收", "閉")
_ZC_XINYI_KE = ("一刻", "二刻", "三刻", "四刻", "五刻", "六刻", "七刻", "八刻")
_ZC_XINYI_GONG = ("乾", "兌", "離", "震", "巽", "坎", "艮", "坤")
_ZC_XINYI_ZHI = tuple("子丑寅卯辰巳午未申酉戌亥")
_ZC_SIMPLIFIED = {"姻缘": "姻緣", "子孙": "子孫", "官禄": "官祿", "开": "開", "发": "發", "闭": "閉", "兑": "兌", "离": "離"}
# 上游挂载缺省（aiAnalysisContext.js:3240-3243，挂载自检 F-53）：父母·日·一刻·乾·子（与页面缺省同）；
# 此前 skill 只透传显式键 → 缺省心易查询 [条文秘数查询]/[八刻分命] 整段不产。
_ZC_XINYI_DEFAULTS = {"item": "父母", "sound": "日", "ke": "一刻", "gong": "乾", "xqZhi": "子"}


def _zhengchuan_xinyi_query(payload: dict[str, Any]) -> dict[str, Any]:
    query: dict[str, Any] = {}
    for key, default in _ZC_XINYI_DEFAULTS.items():
        value = payload.get(key)
        query[key] = default if value is None or f"{value}".strip() == "" else value
    ke = query["ke"]
    # 八刻分命表键是「一刻…八刻」：数字 1–8（含 "3"）按序映射；此前 ke 被 schema 限成 int 直送，查表恒空。
    ke_text = f"{ke}".strip()
    if ke_text.isdigit() and 1 <= int(ke_text) <= 8:
        ke_text = _ZC_XINYI_KE[int(ke_text) - 1]
    if ke_text not in _ZC_XINYI_KE:
        raise ToolValidationError(
            bilingual(
                f"铁算心易 ke={ke!r} 不合法：应为 1–8 或 {'/'.join(_ZC_XINYI_KE)}。",
                f"zhengchuan xinyi ke={ke!r} is invalid: use 1-8 or {'/'.join(_ZC_XINYI_KE)}.",
            ),
            code="tool.zhengchuan_invalid_xinyi_ke",
            details={"ke": ke, "allowed": list(_ZC_XINYI_KE)},
        )
    query["ke"] = ke_text
    unknown: list[str] = []
    for key, allowed in (("item", _ZC_XINYI_ITEMS), ("sound", _ZC_XINYI_SOUNDS), ("gong", _ZC_XINYI_GONG), ("xqZhi", _ZC_XINYI_ZHI)):
        text = f"{query[key]}".strip()
        text = _ZC_SIMPLIFIED.get(text, text)
        query[key] = text
        if text not in allowed:
            unknown.append(f"{key}={text}")
    if unknown:
        # 上游对表外值同样是「查不到 → 该段不出」；这里照走，但不静默（warnings 点名 + 列表内可选值）。
        _degrade(
            "铁算心易查询项不在古籍表内（%s）：对应查询段不出", "、".join(unknown),
            note=f"铁算心易：{'、'.join(unknown)} 不在表内（项目 {'/'.join(_ZC_XINYI_ITEMS)}；宫 {'/'.join(_ZC_XINYI_GONG)}），对应查询段不出。",
        )
    for key in ("xqYushu", "gender"):
        if payload.get(key) is not None:
            query[key] = payload[key]
    return query


def _ken_datetime_parts(payload: dict[str, Any]) -> dict[str, int]:
    """date/time → ken 的年月日时分秒。年走 parseDateParts（上游 fieldsDateTime.parseFieldsDateTime / DunJiaCalc
    parseDateTime 单源）：带符号显示年（公元前 '-0500-03-21' → -500）；旧 split('-') 把前导负号连同空段一起滤掉
    → 公元前读成公元 500 年。认不出的日期退回旧的逐段取数（缺段补 1），不在这里改报错口径。"""
    date_text = str(payload.get("date") or "")
    time_text = str(payload.get("time") or "")
    signed = _parse_date_parts(date_text)
    date_bits = list(signed) if signed else [int(p) for p in date_text.split("-") if p.strip().lstrip("-").isdigit()]
    time_bits = [int(p) for p in time_text.split(":") if p.strip().isdigit()]
    while len(date_bits) < 3:
        date_bits.append(1)
    while len(time_bits) < 3:
        time_bits.append(0)
    return {
        "year": date_bits[0],
        "month": date_bits[1],
        "day": date_bits[2],
        "hour": time_bits[0],
        "minute": time_bits[1],
        "second": time_bits[2],
    }


# 奇门起局法 / 盘式 / 排盘家词表（上游 DunJiaCalc.js QIJU_METHOD_OPTIONS / SCHOOL_OPTIONS / PAIPAN_OPTIONS；
# 5=综合 为引擎保留分支）。缺省起局法 = 上游 DunJiaMain.js:128 DEFAULT_OPTIONS.qijuMethod 'zhirun'（置闰）——
# 此前 skill 缺省发 chaibu（且把 maoshan/wurun 也压成 chaibu），而本地脚手架 calcDunJia 缺省 zhirun：
# ken 按拆补算盘、[盘型]「定局法」却标置闰，同一张盘两套口径（live 实测局数文本「阴遁一局中」vs「中元」）。
# 上游 v3.16.0：时家另有「阴盘·时间起局」yinpan_time（局 = 年支序 + 农历月 + 农历日 + 时支序，除九取余；原「阴盘」改名「阴盘·报数」）
_QIMEN_QIJU_METHODS = ("zhirun", "chaibu", "maoshan", "wurun", "shuzi", "yinpan_time")
# 选「阴盘·时间起局」时的连带（上游 calc/options.js YINPAN_PRESET / qijuMethodOptionPatch：设置编辑器里选中时一并设成阴盘排法）。
# skill 没有编辑器：调用方**没给**的键按这份连带补，给了的照用（与用户在界面上选中后再单独改同一结果）。
_QIMEN_YINPAN_PRESET = {"school": "转盘", "jiGongMode": "kun", "godsPreset": "baihu_xuanwu"}
_QIMEN_SCHOOLS = ("转盘", "飞盘", "混合")
_QIMEN_PAIPAN_TYPES = (0, 1, 2, 3, 4, 5, 6)


def _js_parse_int(value: Any) -> int | None:
    """JS `parseInt(v, 10)` 口径（DunJiaCalc normalizeNum）：前导整数前缀；bool/None/非数 → NaN(None)。"""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if math.isfinite(value) else None
    match = re.match(r"\s*([+-]?\d+)", str(value))
    return int(match.group(1)) if match else None


# 奇门盘面口径词表（= vendored 上游 dunjia/calc/options.js JIGONG_MODE_OPTIONS / ZHISHI_OPTIONS / ANGAN_MODE_OPTIONS 与
# dunjia/calc/overlay.js TUIYAN_VIEW_OPTIONS / TUIYAN_GONG_OPTIONS 的 value 列；tests/test_qimen_overlays.py 在 Node 里读 vendored 表逐项对拍）。
# 上游 calcDunJia 认不出就静默回落缺省；skill 照「认不出就报错」的口径在入口拦下。v3.15.0 新增：寄宫「阳遁寄坤·阴遁寄艮」、
# 值使「阳遁死门·阴遁生门」(3)、暗干第六法「时干加值使·按天盘干序转」与附加层五键（寄干 / 天禽 / 推演 ×2 / 十二建星，缺省关）。
_QIMEN_JIGONG_MODES = ("kun", "yang_gen_yin_kun", "yang_kun_yin_gen", "gen", "siwei", "bajie")
_QIMEN_ZHISHI_TYPES = (0, 1, 2, 3)
_QIMEN_ANGAN_MODES = (
    "off", "dipan", "zhishi_fei", "zhishi_zhuan", "manpan_fei",
    "manpan_fei_wu",   # 上游 359773e4：满盘旋转飞·地盘戊宫起甲（manpan_fei = 值符地盘宫起甲）
    "tianpan_zhuan",
    # 上游 v3.16.0 暗干新增四法：六仪三奇序飞布（伏吟入中三说）与阴盘隐干
    "zhishi_fei_yiqi", "zhishi_fei_yiqi_quan", "zhishi_fei_yiqi_tong", "yinpan_yingan",
)
_QIMEN_TUIYAN_VIEWS = ("off", "fan", "zhuan")
_QIMEN_TUIYAN_GONGS = ("shigan", "zhifu", "zhishi", "8", "3", "4", "1", "9", "6", "7", "2")
_QIMEN_OVERLAY_SWITCHES = ("showJiGan", "showTianQin", "showJianChu")


def _qimen_validate_vocab(options: dict[str, Any]) -> None:
    """盘面口径与附加层的值域闸（只校验给了的键；缺省照上游）。开关收 true/false/1/0 并归成布尔。"""
    for key, allowed in (("jiGongMode", _QIMEN_JIGONG_MODES), ("anGanMode", _QIMEN_ANGAN_MODES), ("tuiYanView", _QIMEN_TUIYAN_VIEWS)):
        value = options.get(key)
        if value not in (None, "") and value not in allowed:
            raise _qimen_option_error(key, value, list(allowed))
    if options.get("zhiShiType") not in (None, ""):
        zhi_shi = _js_parse_int(options.get("zhiShiType"))
        if zhi_shi not in _QIMEN_ZHISHI_TYPES:
            raise _qimen_option_error("zhiShiType", options.get("zhiShiType"), list(_QIMEN_ZHISHI_TYPES))
    if options.get("tuiYanGong") not in (None, ""):
        gong = f"{options['tuiYanGong']}".strip()
        if gong not in _QIMEN_TUIYAN_GONGS:
            raise _qimen_option_error("tuiYanGong", options.get("tuiYanGong"), list(_QIMEN_TUIYAN_GONGS))
        options["tuiYanGong"] = gong
    for key in _QIMEN_OVERLAY_SWITCHES:
        value = options.get(key)
        if value is None:
            continue
        if value in (True, 1, "1", "true", "True"):
            options[key] = True
        elif value in (False, 0, "0", "false", "False"):
            options[key] = False
        else:
            raise _qimen_option_error(key, value, [True, False])


def _qimen_option_error(field: str, value: Any, allowed: list[Any]) -> ToolValidationError:
    return ToolValidationError(
        bilingual(
            f"奇门 {field} 取值无效：{value!r}（可选：{' / '.join(str(a) for a in allowed)}）。",
            f"qimen {field} is invalid: {value!r} (allowed: {', '.join(str(a) for a in allowed)}).",
        ),
        code="tool.qimen_invalid_option",
        details={"field": field, "value": value, "allowed": allowed},
    )


def _qimen_effective_options(payload: dict[str, Any]) -> dict[str, Any]:
    """奇门盘面口径单源：顶层起局三开关（QimenInput 声明的 timeAlg/after23NewDay/lateZiHourUseNextDay）∪
    `options`，options 优先（与 qimenzeri 扫描同一合并）。本地脚手架、路由判据、ken 请求、择日扫描全吃这一份。

    此前本地脚手架只看 `options`（顶层 after23NewDay/timeAlg 在 JS 侧被丢，[盘型]「换日/时间算法」标签与 ken 不一），
    且起局法缺省与上游不同（见 _QIMEN_QIJU_METHODS 注）。认不出的起局法/盘式/排盘家/时间算法报错，不静默归一。
    """
    # 顶层 qijuMethod/paiPanType/school 也认：澄清闸 elicitation 表单按 `values` 把答案落在顶层同名键。
    options: dict[str, Any] = {
        key: payload[key]
        for key in ("timeAlg", "after23NewDay", "lateZiHourUseNextDay", "qijuMethod", "paiPanType", "school")
        if payload.get(key) is not None
    }
    raw = payload.get("options")
    if isinstance(raw, dict):
        options.update(raw)
    # 日界两开关落成生效值（0 / 1 整数，缺省上游出厂 1 / 1）：JS 的标签按 `${value}` 查表（DAY_SWITCH_OPTIONS），
    # 布尔 True 印成「true」、缺省印成空——奇门择日的「参数」行曾因此与同一张盘的「换日」行对不上。
    options.update(_resolved_day_switches(options))
    # 排盘家缺省落成上游页面的出厂值 3（时家）：vendored snapshot 的首行「奇门遁甲方盘（${paiPanLabel}）」按严格相等查
    # PAIPAN_OPTIONS，不传就印成「奇门遁甲方盘（）」。
    if options.get("paiPanType") in (None, ""):
        options["paiPanType"] = 3
    # [盘型]「命式」行随性别（上游 regenDivination：options.sex ← record.gender）；没给性别就不印这一行。
    if options.get("sex") in (None, "") and payload.get("gender") is not None:
        options["sex"] = 0 if payload["gender"] in (0, "0", False, "女", "female", "f") else 1
    method = options.get("qijuMethod")
    if method in (None, ""):
        options["qijuMethod"] = "zhirun"
    elif method not in _QIMEN_QIJU_METHODS:
        raise _qimen_option_error("qijuMethod", method, list(_QIMEN_QIJU_METHODS))
    if options["qijuMethod"] == "yinpan_time":
        for key, value in _QIMEN_YINPAN_PRESET.items():
            options.setdefault(key, value)
        if options.get("anGanMode") in (None, ""):
            options["anGanMode"] = "yinpan_yingan"   # 上游：原来没开暗干时换成阴盘隐干；调用方自选的暗干（含显式 off）不动
    if options["qijuMethod"] == "shuzi" and not re.sub(r"[^0-9]", "", str(options.get("shuziReportNumber") or "")):
        # 上游 calcDunJia：报数空 → 静默退节气拆补（「占位不崩」，页面上有输入框可见）；headless 没有那个框，直接报错。
        raise ToolValidationError(
            bilingual(
                "阴盘报数起局（qijuMethod=shuzi）需要 options.shuziReportNumber（报数，如 258）。",
                "qijuMethod=shuzi needs options.shuziReportNumber (the reported number, e.g. 258).",
            ),
            code="tool.qimen_invalid_option",
            details={"field": "shuziReportNumber", "value": options.get("shuziReportNumber")},
        )
    school = options.get("school")
    if school not in (None, "") and school not in _QIMEN_SCHOOLS:
        raise _qimen_option_error("school", school, list(_QIMEN_SCHOOLS))
    if options.get("paiPanType") not in (None, ""):
        pai_pan = _js_parse_int(options.get("paiPanType"))
        if pai_pan not in _QIMEN_PAIPAN_TYPES:
            raise _qimen_option_error("paiPanType", options.get("paiPanType"), list(_QIMEN_PAIPAN_TYPES))
        options["paiPanType"] = pai_pan
    _qimen_validate_vocab(options)
    if options.get("timeAlg") not in (None, ""):
        # 上游奇门只两档（DunJiaCalc.js TIME_ALG_OPTIONS）；JS normalizeTimeAlg 只认数字 1（`=== 1`），
        # 字符串 "1" 会被当真太阳时 —— 故此处统一收成 int，不让两层对同一个值各读一套。
        time_alg = options.get("timeAlg")
        if isinstance(time_alg, bool) or str(time_alg).strip() not in {"0", "1"}:
            raise _qimen_option_error("timeAlg", time_alg, [0, 1])
        options["timeAlg"] = int(str(time_alg).strip())
    return options


def _qimen_local_route_reasons(options: dict[str, Any]) -> list[str]:
    """上游路由单源 isQimenLocalRoute / qimenLocalOnlyOverrides（DunJiaCalc.js:1224-1255）的 Python 镜像。

    非空 = 走本地 calcDunJia（年/月/日/刻/金函家、飞盘/混合、阴盘报数、七组本地口径任一非缺省）——ken `/qimen/pan`
    只收排盘家/起局法/盘式，这些口径后端不认、合并阶段也不施加，照打 ken 会得到「按缺省出盘、[盘型]却标所选」。
    Python 先判（决定打不打 ken），JS 用 vendored isQimenLocalRoute 再判一次并回报 `route`，两边不一致即报错
    （tool.qimen_route_check_failed）——上游改了判据，这里当场红，而不是静默分叉。
    """
    reasons: list[str] = []
    pai_pan = _js_parse_int(options.get("paiPanType"))
    if (3 if pai_pan is None else pai_pan) not in (3, 5):
        reasons.append("paiPanType")
    if options.get("school") in ("飞盘", "混合"):
        reasons.append("school")
    if options.get("qijuMethod") in ("shuzi", "yinpan_time"):   # 上游 v3.16.0 isQimenLocalRoute：阴盘·时间起局同走本地
        reasons.append("qijuMethod")
    zhi_shi = _js_parse_int(options.get("zhiShiType"))
    if (0 if zhi_shi is None else zhi_shi) != 0:
        reasons.append("zhiShiType")
    leap_days = _js_parse_int(options.get("zhirunLeapDays"))
    if options.get("qijuMethod") == "zhirun" and (9 if leap_days is None else leap_days) != 9:
        reasons.append("zhirunLeapDays")
    for key, default in (("godsPreset", "baihu_xuanwu"), ("jiGongMode", "kun"), ("anGanMode", "off")):
        if options.get(key) and options.get(key) != default:
            reasons.append(key)
    if options.get("kongMarkBoth"):
        reasons.append("kongMarkBoth")
    shift = _js_parse_int(options.get("shiftPalace")) or 0
    shift = 0 if shift < 0 else (shift % 8 if shift > 7 else shift)
    if shift and options.get("shiftZhiFuMode") == "recalc":
        reasons.append("shiftZhiFuMode")
    return reasons


def _parse_solar_datetime_text(text: Any) -> dict[str, int] | None:
    """上游 DunJiaCalc.js parseDateTimeText：从 nongli.birth（真太阳时串）取年月日时分秒。"""
    normalized = str(text or "").strip().replace("T", " ", 1).replace("Z", " ", 1).strip()
    match = re.search(r"([-+]?\d{1,6})[/-](\d{1,2})[/-](\d{1,2})\s+(\d{1,2}):(\d{2})(?::(\d{2}))?", normalized)
    if not match:
        return None
    year, month, day, hour, minute, second = match.groups()
    return {
        "year": int(year), "month": int(month), "day": int(day),
        "hour": int(hour), "minute": int(minute), "second": int(second or 0),
    }


def _parse_taiyi_datetime_text(text: Any) -> dict[str, int] | None:
    """上游 parseDateTimeText（v3.12.0 起单源 utils/fieldsDateTime.js:61，TaiYiCalc / JinKouCalc 均 import 它；行首锚定、
    年可带负号 1–6 位、分可单位数）：nongli.birth → 年月日时分秒。"""
    match = re.match(r"^(-?\d{1,6})-(\d{1,2})-(\d{1,2})\s+(\d{1,2}):(\d{1,2})(?::(\d{1,2}))?", str(text or "").strip())
    if not match:
        return None
    year, month, day, hour, minute, second = match.groups()
    return {
        "year": int(year), "month": int(month), "day": int(day),
        "hour": int(hour), "minute": int(minute), "second": int(second or 0),
    }


def _ken_moment(payload: dict[str, Any], solar_text: Any = None) -> dict[str, Any]:
    """起局用的那一刻（上游 fieldsDateTime 的返回形）：年月日时分秒分量 + 同一刻的 date / time 两串——后端拿两串写「日期」行。
    `solar_text`：真太阳时起局时 = nongli.birth；认不出就按钟表时。"""
    solar = _parse_taiyi_datetime_text(solar_text) if solar_text else None
    if not solar:
        return {**_ken_datetime_parts(payload), "date": payload.get("date"), "time": payload.get("time")}
    return {**solar, "date": _format_signed_date(solar["year"], solar["month"], solar["day"]),
            "time": f"{solar['hour']:02d}:{solar['minute']:02d}:{solar['second']:02d}"}


def _qimen_ken_payload(payload: dict[str, Any], options: dict[str, Any], nongli: Any) -> dict[str, Any]:
    """`/qimen/pan` 请求体，逐键对齐上游 fetchQimenPan（DunJiaCalc.js:1502-1522）。

    时间：timeAlg=0（缺省）用 nongli.birth 校正后的真太阳时分量（上游 resolveCalcDateTime）——此前 skill 恒发钟表时，
    ken 只把 realSunTime 当回显，于是九宫按钟表时起、时柱按真太阳时标，两套时辰。
    """
    nongli = nongli if isinstance(nongli, dict) else {}
    context = payload.get("context") if isinstance(payload.get("context"), dict) else {}
    display_solar = context.get("displaySolarTime") or nongli.get("birth", "")
    parts: dict[str, int] = _ken_datetime_parts(payload)
    if options.get("timeAlg") != 1:
        solar = _parse_solar_datetime_text(nongli.get("birth") or context.get("displaySolarTime"))
        if solar:
            parts = {**parts, **solar}
    method = options.get("qijuMethod") or "zhirun"
    return {
        **parts,
        "zone": payload.get("zone"),
        "qimenMode": _ken_qimen_mode(options),
        "qijuMethod": method,
        "option": 2 if method == "zhirun" else 1,
        "school": options.get("school") or "转盘",
        "date": payload.get("date"),
        "time": payload.get("time"),
        "realSunTime": display_solar,
        "jiedelta": nongli.get("jiedelta", ""),
        # 显式日界/晚子时开关直达权威引擎（缺省不发→引擎默认 1/1；显式值在顶层，见 _run_qimen_tool）。
        **_day_boundary_switches(payload),
    }


def _ken_qimen_mode(options: dict[str, Any]) -> str:
    explicit = options.get("qimenMode")
    if isinstance(explicit, str) and explicit:
        return explicit
    mode_by_paipan = {0: "year", 2: "golden", 4: "minute", 5: "overall"}
    pai_pan = options.get("paiPanType")
    try:
        return mode_by_paipan.get(int(pai_pan), "hour")
    except (TypeError, ValueError):
        return "hour"


# 跨技法通用的已知顶层键：dispatch/hecan 把整份出生资料（BirthInput 族全字段）原样灌给每个技法，
# 它们不是「写错的神数旋钮」→ 不回执 params_ignored（否则每次合参都刷一屏噪声警告）。
_SHENSHU_GENERIC_KEYS: frozenset[str] = frozenset(
    set(BirthInput.model_fields)
    | set(ZiWeiBirthInput.model_fields)
    | set(BaZiBirthInput.model_fields)
    | set(LiuRengGodsInput.model_fields)
    | set(NongliTimeInput.model_fields)
    | {"request", "save_result", "response_view", "question", "name", "pos", "ad"}
)


# 写在 options 里也照收的核心键（它们是请求体的一级字段，不是技法旋钮；见 _run_shenshu_tool）。
_SHENSHU_PROMOTABLE_OPTION_KEYS = frozenset(
    {"gender", "zone", "lat", "lon", "gpsLat", "gpsLon", "pos", "after23NewDay", "lateZiHourUseNextDay"}
)


def _upstream_cast_time_seed(parts: dict[str, int]) -> int:
    """上游无头起课种子（TaiXuanMain.js:141-152 / JingJueMain.js:105-117 同式）：

    (年·月·日)·时·分 拼成 yyyyMMddHHmm 再 mod 1e9；BC 年把年位平移 |年|+5（同数 BC/AD 必异种子，
    AD 逐位不变）。同一起课时刻反复挂载得同一卦——「以时起卦」语义。
    """
    year = int(parts["year"])
    year_part = year if year >= 0 else abs(year) + 5
    stamp = ((year_part * 10000 + parts["month"] * 100 + parts["day"]) * 10000) + parts["hour"] * 100 + parts["minute"]
    return stamp % 1_000_000_000


# 五兆计算键缺省（上游 WuZhaoMain DEFAULT_OPTIONS :109-121 + DEFAULT_SPLITS/QIAN_THROWS/ZHAO_NUMS :87-89）。
# 上游页面与挂载都**全量**下发这 11 键（buildPanPayload / normalizeCalcOptions），缺哪键后端就回落
# 它自己的缺省——以钱代筮关自动掷而不带六掷时后端会逐掷走 RNG（webwuzhaosrv._qian_shifa），所以必须全发。
_WUZHAO_CALC_DEFAULTS: dict[str, Any] = {
    "mode": "ganzhi", "number": 0, "manual": False, "manualSplits": [18, 8, 5, 2, 1, 1],
    "shifaVariant": "guayi", "qianThrows": [2, 2, 2, 2, 2, 2], "qianAuto": True,
    "zhaoNums": [3, 3, 3, 3, 3, 3], "xingshenMonth": "lunar", "mingZhi": "", "gender": "",
}


def _append_replay_note(text: str, section_title: str, note: str) -> str:
    """上游 WuZhaoMain.appendReplayNote（:360-366）逐字移植：复现说明并入既有段，不新增段头。"""
    blocks = f"{text or ''}".split("\n\n")
    for index, block in enumerate(blocks):
        if block.startswith(f"[{section_title}]"):
            blocks[index] = f"{block}\n复现说明：{note}"
            return "\n\n".join(blocks)
    return f"{text}\n复现说明：{note}"


# 皇极经世·心易发微（kinwangji/xinyi.py:42-72 只收**繁体**卦名/方位，简体直送即 ValueError → 500）。
_WANGJI_XINYI_METHODS = ("none", "datetime", "number", "character", "direction")
_WANGJI_TRIGRAMS = ("乾", "兌", "離", "震", "巽", "坎", "艮", "坤")
_WANGJI_TRIGRAM_ALIASES = {"兑": "兌", "离": "離"}
_WANGJI_DIRECTIONS = ("北", "西南", "東", "東南", "南", "中", "西北", "西", "東北")
_WANGJI_DIRECTION_ALIASES = {"东": "東", "东南": "東南", "东北": "東北"}


_SPLIT_TIME_RE = re.compile(r"^(\d{1,2}):(\d{1,2})(?::(\d{1,2}))?$")


def _split_birth_ymdhm(payload: dict[str, Any]) -> dict[str, int]:
    # 神数 engines take split year/month/day/hour/minute (ganzhi-based). Derive from date "YYYY-MM-DD"/
    # "YYYY/MM/DD" (+ optional time "HH:MM[:SS]"). Raises ToolValidationError on an unparseable date
    # rather than silently substituting a default (which would compute a chart for the wrong moment).
    # 上游 kinAstroFieldsSync / fieldsDateTime.parseFieldsDateTime：年走 parseDateParts（带符号显示年，公元前 -500、
    # 五位年原样）。旧 strptime 只认 1–9999 年外推格里历：公元前 / 五位年整盘拒收，1582 年前的儒略历闰日（如 1500-02-29）
    # 也被拒。日期须是民用历上存在的日子（2 月 30 日、改历缺口 1582-10-05…14 仍报错）。时刻缺省 = 00:00（模型缺省
    # '00:00:00'，留给维护者定）；**给了却认不出 / 越界的时刻报错**：旧代码把「20点48」「abc」读成 00:00 而盘头照印
    # 用户原文，与 AGENTS §5.3「解析失败不许换成默认值」相反——入口的逐字段校验现在先把 20点48 读成 20:48:00，这里是第二道闸。
    date_raw = f"{payload.get('date', '')}".strip()
    time_raw = f"{payload.get('time') or ''}".strip()
    parts = _parse_date_parts(date_raw) if date_raw and not any(ch.isspace() for ch in date_raw) else None
    if parts is not None and _civil_ymd_exists(*parts):
        time_match = _SPLIT_TIME_RE.match(time_raw)
        if time_raw and not time_match:
            raise ToolValidationError(
                bilingual(f"认不出神数起盘时刻：time={payload.get('time')!r}（HH:MM[:SS]）。", f"Unrecognized shenshu time: time={payload.get('time')!r} (HH:MM[:SS])."),
                code="tool.invalid_time",
                details={"field": "time", "got": payload.get("time"), "expected": "HH:MM[:SS]", "example": "08:30:00"},
            )
        hour, minute, second = (int(g or 0) for g in time_match.groups()) if time_match else (0, 0, 0)
        if hour > 23 or minute > 59 or second > 59:
            raise ToolValidationError(
                bilingual(f"神数起盘时刻越界：time={payload.get('time')!r}。", f"Shenshu time out of range: time={payload.get('time')!r}."),
                code="tool.invalid_time",
                details={"field": "time", "got": payload.get("time"), "expected": "00:00:00–23:59:59", "example": "08:30:00"},
            )
        return {"year": parts[0], "month": parts[1], "day": parts[2], "hour": hour, "minute": minute}
    raise ToolValidationError(
        f"无法解析神数起盘日期/时间：date={payload.get('date')!r} time={payload.get('time')!r}。"
        "请提供公历日期（YYYY-MM-DD，可含 HH:MM[:SS] 时间）。",
        code="tool.shenshu_bad_date",
        details={"date": payload.get("date"), "time": payload.get("time")},
    )
