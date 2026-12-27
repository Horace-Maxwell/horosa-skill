"""七政四余 runner（GuolaoRunners）：希腊盘、七政四余盘（设置 / 农历 / 命主）、宿占。"""
from __future__ import annotations

import copy
import re
from datetime import datetime
from typing import Any

from horosa_skill.astro_rulers import SUNRISE_MODES
from horosa_skill.errors import (
    HorosaSkillError,
    ToolTransportError,
    ToolValidationError,
    bilingual,
)
from horosa_skill.schemas.tools.cn_divination import SUZHAN_DEAD_CLASSICAL_KEYS
from horosa_skill.service import _clock
from horosa_skill.service._common import _ad_of_date, _finite_number, _ganzhi_year
from horosa_skill.service._context import _capture_figure_data, _degrade, figure_capture, in_parallel
from horosa_skill.service.options_cn import _day_boundary_switches, _warn_asc_ra_mode_inert
from horosa_skill.service.text.chinese import (
    _apply_guolao_node_mode,
    _build_guolao_snapshot_text,
    _guolao_slash_date,
    _guolao_warn_missing_life_master,
    _moira_transit_moment,
)
from horosa_skill.western_vocab import ASC_RA_MODE_DEFAULT


def _guolao_year_from_date(date_text: Any) -> int:
    """上游 guolao/main/snapshot.js yearFromParams：日期串里第一个 `-?\\d{3,4}`（公元前前导负号保留；旧 [:4] 对
    '-0500-…' 取成 -50）；取不到 → 今年（上游 new Date().getFullYear()）。"""
    m = re.search(r"-?\d{3,4}", f"{date_text or ''}")
    return int(m.group(0)) if m else _clock.now().year


class GuolaoRunners:
    def _run_hellen_chart_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        remote_payload = {**payload, "predictive": 0}
        response = self._call_remote("/chart13", remote_payload)
        return response

    # 七政显示层四键（上游 techniqueMountSettings.js:1159-1175 挂载齿轮；缺省 = GuoLaoChartStyle.GUOLAO_DEFAULT_DISPLAY）。
    # 值域逐字同上游 normLifeMasterMode / normMinorLimitType / normTongxianBase / normLimitChildBase。
    # 认不出的值**报错**（不静默归一成缺省）：改这个参数，结果必须变 —— 拼错的值悄悄当缺省用就违背了这一条。
    # 第五键「大限年界」（上游页面左栏 GuoLaoInput.js:850 显示偏好 horosaGuolaoDisplay.limitYearBoundary，值域
    # GuoLaoChartStyle.GUOLAO_LIMIT_YEAR_BOUNDARIES，缺省 gregorian 公历元旦 = Moira；lichun/dongzhi 走本地节气表精算年界）：
    # 不在挂载齿轮里，但上游无头复算读的就是同一份全局显示偏好（getStoredGuolaoDisplay），改它 [大限] 起讫年与首限起点即变。
    _GUOLAO_DISPLAY_KEYS: dict[str, tuple[str, tuple[Any, ...], Any]] = {
        "guolaoLifeMasterMode": ("lifeMasterMode", ("gong", "du", "dudegrade"), "gong"),
        # 'gudu' = 钉死古度限度法（挂载齿轮 techniqueMountSettings.js:1371-1374 的显式项），上游
        # guolaoSnapshotDisplayFromFields（main/snapshot.js:1104-1105）映射成 '' —— 与缺省同口径。
        "guolaoMinorLimitType": ("minorLimitType", ("", "gudu", "minor", "month", "tong", "dongwei"), ""),
        "guolaoTongxianBase": ("tongxianBase", ("tong10", "gu9", "xu11"), "tong10"),
        "guolaoLimitChildBase": ("limitChildBase", (9, 10), 9),
        "guolaoLimitYearBoundary": ("limitYearBoundary", ("gregorian", "lichun", "dongzhi"), "gregorian"),
    }

    def _guolao_display_settings(self, payload: dict[str, Any]) -> dict[str, Any]:
        display: dict[str, Any] = {}
        for key, (disp_key, allowed, default) in self._GUOLAO_DISPLAY_KEYS.items():
            raw = payload.get(key)
            if raw is None or (raw == "" and disp_key != "minorLimitType"):
                display[disp_key] = default
                continue
            value: Any = f"{raw}".strip()
            if disp_key == "limitChildBase":
                try:
                    value = int(raw)
                except (TypeError, ValueError):
                    value = raw
            if value not in allowed:
                raise ToolValidationError(
                    bilingual(
                        f"七政四余 {key} 取值无效：{raw!r}（可选：{'、'.join(repr(a) for a in allowed)}）。",
                        f"guolao_chart {key} is invalid: {raw!r} (allowed: {', '.join(repr(a) for a in allowed)}).",
                    ),
                    code="tool.guolao_invalid_display_setting",
                    details={"field": key, "value": raw, "allowed": list(allowed)},
                )
            display[disp_key] = "" if disp_key == "minorLimitType" and value == "gudu" else value
        display.update(self._guolao_aspect_display_prefs(payload))
        return display

    # 七政相位显示偏好（上游页面显示偏好 horosaGuolaoDisplay，GuoLaoChartStyle.js:355 GUOLAO_ALL_ASPECTS / :367-391
    # GUOLAO_DEFAULT_DISPLAY.aspects·hiddenPlanets·aspectOrbs / :392-407 normHiddenList·normAspectOrbs（0–30）；
    # GuoLaoMoiraWheel.js:124-144 PLANET_DEFS 标签 / :168-177 MOIRA_ASPECTS 内置容许度 · MOIRA_DEFAULT_ASPECTS）。
    # 上游无头复算以本机显示偏好为底（getStoredGuolaoDisplay）→ main/snapshot.js:1221 buildGuolaoAspectSection(result, _gDisp)
    # 只改 [相位]；挂载齿轮不收、快照不印设置行。skill：缺省（或与出厂等值）不进 display = vendored computeMoiraAspectPairs
    # 走出厂（`o.aspectSet || MOIRA_DEFAULT_ASPECTS`），零回归；上游静默滤掉的非法值这里报错（改参数结果必须变）。
    # 逐值看守：tests/test_sync3131_guolao_prefs.py。
    _GUOLAO_ALL_ASPECTS: tuple[str, ...] = ("會", "衝", "刑", "合", "半合", "半刑", "四合")
    _GUOLAO_DEFAULT_ASPECTS: tuple[str, ...] = ("會", "衝", "刑", "合", "半合")
    _GUOLAO_ASPECT_BUILTIN_ORBS: dict[str, float] = {"會": 12, "衝": 6, "刑": 3, "合": 4, "半合": 2, "半刑": 1.5, "四合": 1}
    _GUOLAO_ASPECT_ORB_MAX = 30
    # PLANET_DEFS（序 + 标签 + AstroConst id）。
    _GUOLAO_PLANET_DEFS: tuple[tuple[str, str], ...] = (
        ("Sun", "日"), ("Moon", "月"), ("Venus", "金"), ("Jupiter", "木"), ("Mercury", "水"), ("Mars", "火"), ("Saturn", "土"),
        ("South Node", "计"), ("North Node", "罗"), ("Purple Clouds", "炁"), ("Dark Moon", "孛"),
        ("Uranus", "天"), ("Neptune", "海"), ("Pluto", "冥"), ("Asc", "升"), ("MC", "顶"),
    )
    # 便利别名（简体相位名 / 繁体曜标签）：归一到上游键后再校验。
    _GUOLAO_ASPECT_ALIASES: dict[str, str] = {"会": "會", "冲": "衝"}
    _GUOLAO_PLANET_ALIASES: dict[str, str] = {"計": "计", "羅": "罗", "頂": "顶"}

    @staticmethod
    def _guolao_pref_list(key: str, raw: Any) -> list[str]:
        if isinstance(raw, str):
            return [part for part in re.split(r"[,，、\s]+", raw) if part]
        if isinstance(raw, (list, tuple)):
            return [f"{part}".strip() for part in raw]
        raise ToolValidationError(
            bilingual(f"七政四余 {key} 须为列表或逗号串：{raw!r}。", f"guolao_chart {key} must be a list or a comma string: {raw!r}."),
            code="tool.guolao_invalid_display_setting",
            details={"field": key, "value": raw},
        )

    @staticmethod
    def _guolao_pref_error(key: str, raw: Any, allowed: Any, zh: str = "取值无效", en: str = "is invalid") -> ToolValidationError:
        shown = "、".join(f"{a}" for a in allowed) if isinstance(allowed, (list, tuple)) else f"{allowed}"
        return ToolValidationError(
            bilingual(f"七政四余 {key} {zh}：{raw!r}（可选：{shown}）。", f"guolao_chart {key} {en}: {raw!r} (allowed: {shown})."),
            code="tool.guolao_invalid_display_setting",
            details={"field": key, "value": raw, "allowed": list(allowed) if isinstance(allowed, (list, tuple)) else allowed},
        )

    def _guolao_aspect_display_prefs(self, payload: dict[str, Any]) -> dict[str, Any]:
        prefs: dict[str, Any] = {}
        raw = payload.get("guolaoAspects")
        if raw is not None and raw != "":
            picked: set[str] = set()
            for item in self._guolao_pref_list("guolaoAspects", raw):
                name = self._GUOLAO_ASPECT_ALIASES.get(item, item)
                if name not in self._GUOLAO_ALL_ASPECTS:
                    raise self._guolao_pref_error("guolaoAspects", item, self._GUOLAO_ALL_ASPECTS)
                picked.add(name)
            if picked != set(self._GUOLAO_DEFAULT_ASPECTS):
                prefs["aspects"] = [name for name in self._GUOLAO_ALL_ASPECTS if name in picked]
        raw = payload.get("guolaoAspectOrbs")
        if raw is not None and raw != "":
            if not isinstance(raw, dict):
                raise self._guolao_pref_error("guolaoAspectOrbs", raw, "{相位: 0–30}", "须为对象", "must be an object")
            orbs: dict[str, float] = {}
            for item, value in raw.items():
                name = self._GUOLAO_ASPECT_ALIASES.get(f"{item}".strip(), f"{item}".strip())
                if name not in self._GUOLAO_ALL_ASPECTS:
                    raise self._guolao_pref_error("guolaoAspectOrbs", item, self._GUOLAO_ALL_ASPECTS)
                try:
                    num = float(value) if not isinstance(value, bool) else float("nan")
                except (TypeError, ValueError):
                    num = float("nan")
                if not (0 <= num <= self._GUOLAO_ASPECT_ORB_MAX):   # NaN / ±inf 也落这里（上游 Number.isFinite && 0–30）
                    raise self._guolao_pref_error(f"guolaoAspectOrbs.{name}", value, "0–30")
                if num != self._GUOLAO_ASPECT_BUILTIN_ORBS[name]:
                    orbs[name] = int(num) if num.is_integer() else num
            if orbs:
                prefs["aspectOrbs"] = orbs
        raw = payload.get("guolaoHiddenPlanets")
        if raw is not None and raw != "":
            labels = {label for _, label in self._GUOLAO_PLANET_DEFS}
            by_id = dict(self._GUOLAO_PLANET_DEFS)
            hidden: set[str] = set()
            for item in self._guolao_pref_list("guolaoHiddenPlanets", raw):
                label = by_id.get(item) or self._GUOLAO_PLANET_ALIASES.get(item, item)
                if label not in labels:
                    raise self._guolao_pref_error("guolaoHiddenPlanets", item, [lb for _, lb in self._GUOLAO_PLANET_DEFS])
                hidden.add(label)
            if hidden:
                prefs["hiddenPlanets"] = [label for _, label in self._GUOLAO_PLANET_DEFS if label in hidden]
        return prefs

    # 七政起盘口径（上游页面左栏 / 挂载齿轮 techniqueMountSettings.js:1123-1181；GuoLaoChartStyle.js 各 getStored* 缺省）。
    # 值域逐字同上游 normalize*/getStored*（认不出的值报错，不静默归一成缺省）。宿度制值域 = guolaoData.SU28_MODE_LABEL 的键
    # 0–8（2=回归今宿 缺省；黄仪 2/3/4/6，赤仪 0/1/5/7/8）。
    _GUOLAO_DIZHI = tuple("子丑寅卯辰巳午未申酉戌亥")
    _GUOLAO_CHART_SETTING_VALUES: dict[str, tuple[Any, ...]] = {
        "guolaoLifeMode": ("asc", "yumao", "cotrans", "gumao", *_GUOLAO_DIZHI),
        "guolaoBodyMode": ("taiyin", "youjin", *_GUOLAO_DIZHI),
        "guolaoNodeMode": ("northKetuSouthRahu", "northRahuSouthKetu"),
        "guolaoTrueSolarTime": ("true", "mean", "off"),
        "guolaoNodeType": ("mean", "true"),
        "guolaoLilithType": ("mean", "true"),
        "guolaoTuibianMethod": ("jiyuan", "jintui", "huiyuan"),
        "guolaoGufaPrecess": ("0", "1"),
        "guolaoEqTropicalAnchor": ("dongzhi", "chunfen"),
        # v3.13.0 行星时制式（星盘设置全局键；七政 main/params.js:20-27 guolaoPlanetaryHourMethod，缺省 sunrise）。
        "planetaryHourMethod": ("sunrise", "unequal", "equal24"),
        # v3.13.1 日出 / 日没口径（星盘设置全局键；七政 main/params.js:29-35 guolaoSunriseMode，缺省 center 日心·不计折射，
        # apparent = 日面上缘·含大气折射）。七政日出安命与报时星按此刻（后端 perchart_parts/timing.py _sunriseMode）。
        # 值域单源 astro_rulers.SUNRISE_MODES；字段声明 + 校验在 BirthInput（缺省 center 归一成 None = 不下发）。
        "sunriseMode": SUNRISE_MODES,
    }
    # 只在某些宿度制下生效的子选项（fieldsToParams GuoLaoChartMain.js:2360-2394 的门控）：别的制下上游不下发。
    _GUOLAO_MODE_GATED: dict[str, tuple[int, ...]] = {
        "guolaoAyanamsa": (4,),
        "guolaoTuibianMethod": (6,),
        "guolaoGufaPrecess": (6,),
        "guolaoEqTropicalAnchor": (7, 8),
    }
    # GuoLaoChartStyle.js:19 GUOLAO_DEFAULT_SU28_MODE。上游 v3.13.0 由 2（回归今宿）改为 0（荀爽距星）：
    # 「与新盘种子 / 后端缺省同值（全站统一）」。七政择日的扫描缺省仍是 2（QizhengZeriMain.js:38，另一个设置，未变）。
    _GUOLAO_DEFAULT_SU28_MODE = 0

    def _guolao_chart_settings(self, payload: dict[str, Any]) -> tuple[int, dict[str, str]]:
        """宿度制 + 起盘口径键（校验后的字符串值）。返回 (su28Mode, {键: 值})；缺省键不在结果里。"""
        raw_mode = payload.get("doubingSu28")
        if raw_mode is None or raw_mode == "":
            su28 = self._GUOLAO_DEFAULT_SU28_MODE
        elif isinstance(raw_mode, bool):
            # 旧布尔语义（perchart.parseSu28Mode：True→1 斗柄定房法 / False→0 荀爽距星）——照后端解释，不再当缺省。
            su28 = 1 if raw_mode else 0
        else:
            try:
                su28 = int(f"{raw_mode}".strip())
            except ValueError:
                su28 = -1
            if su28 not in range(0, 9):
                raise ToolValidationError(
                    bilingual(
                        f"七政四余 doubingSu28（宿度制）取值无效：{raw_mode!r}（可选 0–8：0 荀爽距星〔缺省〕/2 回归今宿/3 回归古制开禧/4 恒星制/"
                        "6 授时历古法 · 1 斗柄定房法/5 恒星制·现代天赤/7 赤道回归(元明)/8 赤道回归(实时)）。",
                        f"guolao_chart doubingSu28 (mansion system) is invalid: {raw_mode!r} (allowed 0–8, default 0).",
                    ),
                    code="tool.guolao_invalid_display_setting",
                    details={"field": "doubingSu28", "value": raw_mode, "allowed": list(range(0, 9))},
                )
        settings: dict[str, str] = {}
        for key, allowed in self._GUOLAO_CHART_SETTING_VALUES.items():
            raw = payload.get(key)
            if raw is None or raw == "":
                continue
            value = ("1" if raw else "0") if isinstance(raw, bool) else f"{raw}".strip()
            if value not in allowed:
                raise ToolValidationError(
                    bilingual(
                        f"七政四余 {key} 取值无效：{raw!r}（可选：{'、'.join(allowed)}）。",
                        f"guolao_chart {key} is invalid: {raw!r} (allowed: {', '.join(allowed)}).",
                    ),
                    code="tool.guolao_invalid_display_setting",
                    details={"field": key, "value": raw, "allowed": list(allowed)},
                )
            settings[key] = value
        if payload.get("guolaoAyanamsa") not in (None, ""):
            settings["guolaoAyanamsa"] = f"{payload.get('guolaoAyanamsa')}".strip()
        for key, modes in self._GUOLAO_MODE_GATED.items():
            if key in settings and su28 not in modes:
                _degrade(
                    "guolao: %s given but su28 mode %s does not use it", key, su28,
                    note=f"七政四余 {key} 只在宿度制 {'/'.join(str(m) for m in modes)} 下生效，本盘宿度制 {su28} 不下发它（上游同口径）。",
                )
                settings.pop(key)
        return su28, settings

    def _guolao_remote_payload(self, payload: dict[str, Any], su28: int, settings: dict[str, str]) -> dict[str, Any]:
        """/chart 请求体：上游 GuoLaoChartMain.fieldsToParams（:2339-2400）七政专属键的条件透传逐条对齐。"""
        # ascRaMode（v3.14.0 赤仪上升取法）是前端换法（vendored withAscRaMode），后端不认这个键 → 不下发。
        remote = {k: v for k, v in payload.items() if k not in self._GUOLAO_CHART_SETTING_VALUES and k not in ("guolaoAyanamsa", "ascRaMode")}
        remote.update({
            "tradition": True,
            "predictive": False,
            "hsys": payload.get("hsys", 0),
            "doubingSu28": su28,
            # 恒星制（4）走恒星黄道 + guolaoZhengSidereal；其余制回归黄道（:2351-2356）。
            "zodiacal": 1 if su28 == 4 else payload.get("zodiacal", 0),
            "guolaoZhengSidereal": 1 if su28 == 4 else 0,
            # 命度法恒下发（:2357）；身宫法仅非缺省（:2396-2399）。
            "guolaoLifeMode": settings.get("guolaoLifeMode", "asc"),
        })
        # G2 恒星制岁差：仅恒星宿度制 + 选了 ayanāṃśa 才透传（复用 siderealAyanamsa 键，:2362-2366）。
        if su28 == 4 and settings.get("guolaoAyanamsa"):
            remote["siderealAyanamsa"] = settings["guolaoAyanamsa"]
        # G6 报时星太阳时：仅非缺省（mean/off）才透传（:2369-2372）。
        if settings.get("guolaoTrueSolarTime") in ("mean", "off"):
            remote["trueSolarTime"] = settings["guolaoTrueSolarTime"]
        # 行星时制式：仅非缺省（不等时 / 廿四时）才透传（v3.13.0 main/params.js:158-162）—— 报时星按该制式取，
        # 太阳时三档在这两种制式下才真正分开；缺省不发 = 零回归。
        if settings.get("planetaryHourMethod") in ("unequal", "equal24"):
            remote["planetaryHourMethod"] = settings["planetaryHourMethod"]
        # 日出 / 日没口径：仅 apparent（上缘 + 折射）才透传（v3.13.1 main/params.js:174-177）→ 日出安命与报时星按视日出；
        # 缺省不发 = 零回归。Java /chart（命度点 LifeMasterDeg74 取点）同吃本请求体，ChartController.java:567-570 照转 Python。
        if settings.get("sunriseMode") == "apparent":
            remote["sunriseMode"] = "apparent"
        # G10-13 四余取法：仅真值才透传（:2375-2380）。
        if settings.get("guolaoNodeType") == "true":
            remote["guolaoNodeType"] = "true"
        if settings.get("guolaoLilithType") == "true":
            remote["guolaoLilithType"] = "true"
        # WP-D 授时历古法（用制 6）：推变黄道术法 + 古宿随岁差（:2382-2388）。
        if su28 == 6 and settings.get("guolaoTuibianMethod") in ("jintui", "huiyuan"):
            remote["guolaoTuibianMethod"] = settings["guolaoTuibianMethod"]
        if su28 == 6 and settings.get("guolaoGufaPrecess") == "1":
            remote["guolaoGufaPrecess"] = 1
        # 赤道回归制（用制 7/8）锚点：仅 chunfen 才透传（:2390-2394）。
        if su28 in (7, 8) and settings.get("guolaoEqTropicalAnchor") == "chunfen":
            remote["guolaoEqTropicalAnchor"] = "chunfen"
        if settings.get("guolaoBodyMode", "taiyin") != "taiyin":
            remote["guolaoBodyMode"] = settings["guolaoBodyMode"]
        return remote

    @staticmethod
    def _guolao_fields(su28: int, settings: dict[str, str]) -> dict[str, Any]:
        """JS 段 builder 的 fields（上游页面 fields 形：{键: {value}}）：宿度制 + 起盘口径键。"""
        fields: dict[str, Any] = {"doubingSu28": {"value": su28}}
        for key in ("guolaoLifeMode", "guolaoBodyMode", "guolaoNodeMode", "guolaoTrueSolarTime", "guolaoNodeType", "guolaoLilithType",
                    "planetaryHourMethod", "sunriseMode"):
            if key in settings:
                fields[key] = {"value": settings[key]}
        return fields

    def _guolao_fetch_nongli(self, payload: dict[str, Any], date: Any, time_text: Any, *, role: str) -> dict[str, Any] | None:
        """某时刻的四柱对象 = 上游 Java /chart 挂在 chart.nongli 的同一个 OnlyFourColumns.getNongli()（ChartController.java:78-99：
        缺省 nongliTimeAlg=0 真太阳时、日界两键缺省 1/1）。skill 的 /chart 走 Python 排盘服务、响应里没有 nongli →
        另取 Java /nongli/time（NongliController.java:26-60 同一构造）。取不到返回 None 并进 warnings（`role` = 本命/流年）。"""
        try:
            nongli = self._call_remote(
                "/nongli/time",
                {
                    "date": date,
                    "time": time_text,
                    "zone": payload.get("zone"),
                    "lon": payload.get("lon"),
                    "lat": payload.get("lat"),
                    "gpsLat": payload.get("gpsLat"),
                    "gpsLon": payload.get("gpsLon"),
                    **_day_boundary_switches(payload),
                    "timeAlg": 0,
                    # 纪元随这一次取四柱的时刻（本命 = 出生日期，流年 = 流年时刻）；命主的 ad=-1 曾把流年读成公元前（深审余项）。
                    "ad": _ad_of_date(date),
                },
            )
        except Exception as exc:  # noqa: BLE001 — 四柱只影响神煞/虚实/化曜/月限的取值来源，不许带崩整盘
            if role == "宿盘盘图":
                note = "宿占报告盘图：本盘没有四柱、另取（/nongli/time）也失败，报告里不画宿盘（宿占正文不受影响）。"
            elif role == "本命":
                note = (
                    "七政四余 本命四柱（/nongli/time）不可用：Moira 规则层按公历年干支单柱起（[神煞]/[虚实]/[本命化曜] 缺月日时三柱）、"
                    "[三主与化曜] 生年化曜/命宫配干按公历年干支回退、[限法实算] 月限行省略。"
                )
            else:
                note = f"七政四余 {role}盘四柱（/nongli/time）不可用：[流年流曜] 的流年年柱按公历年干支回退、缺月日时三柱。"
            _degrade("guolao %s nongli (/nongli/time) unavailable: %s", role, exc, note=note)
            return None
        return nongli if isinstance(nongli, dict) and nongli else None

    @staticmethod
    def _guolao_attach_nongli(chart_response: Any, nongli: dict[str, Any] | None) -> Any:
        """把四柱挂到 chart.nongli（上游 Java /chart 的响应形：ChartController.java:98 chart.put("nongli", map)）。浅拷贝，不改入参。"""
        if not isinstance(chart_response, dict) or not isinstance(nongli, dict) or not nongli:
            return chart_response
        chart_obj = chart_response.get("chart") if isinstance(chart_response.get("chart"), dict) else {}
        return {**chart_response, "chart": {**chart_obj, "nongli": nongli}}

    def _guolao_info_sections(
        self,
        payload: dict[str, Any],
        response: dict[str, Any],
        display: dict[str, Any],
        moira_rules: dict[str, Any] | None,
        guolao_fields: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """[起盘信息] 命度/身度/宿主行 + [大限] + [三主与化曜] + [限法实算] + [七政四余宫位与二十八宿星曜] / [神煞] / [相位]
        （vendored 上游 builder，JS `info_sections`）。

        `response` 已由 runner 挂好本命四柱（chart.nongli，见 _guolao_fetch_nongli）——上游 root 是 Java /chart，四柱本就在
        chart.nongli 上；取不到时事实层照上游回退（年柱按公历年干支、月限行省略、[神煞] 只剩 rules 源），说明已进 warnings。
        """
        date_text = f"{payload.get('date') or ''}"
        slash_date = _guolao_slash_date(date_text)
        root = response
        transit_date, transit_time = _moira_transit_moment(payload)
        guolao_params = {
            "date": slash_date,
            "time": payload.get("time"),
            "zone": payload.get("zone"),
            "lat": payload.get("lat"),
            "lon": payload.get("lon"),
            "gpsLat": payload.get("gpsLat"),
            "gpsLon": payload.get("gpsLon"),
            "ad": _ad_of_date(date_text),
        }
        transit_params = {
            **guolao_params,
            "date": f"{transit_date}".replace("-", "/", 2),
            "time": transit_time,
            "ad": _ad_of_date(transit_date),  # 流年时刻自己的纪元，不沿用命主的
            "predictive": 1,
        }
        fields = guolao_fields if guolao_fields is not None else {}
        try:
            js = self.js_client.run(
                "guolao_moira",
                {
                    "action": "info_sections",
                    "chart": root,
                    "params": guolao_params,
                    "transitParams": transit_params,
                    "display": display,
                    "fields": fields,
                    "moiraRules": moira_rules or {},
                },
            )
        except Exception as exc:  # noqa: BLE001 — 七段来自 JS；失败 → [大限]/宫位表回退 Python 旧行式、其余缺席，进 warnings
            _degrade(
                "guolao info sections build failed: %s", exc,
                note=(
                    "七政四余 [大限] 回退内置旧算法（首限四舍童限、元旦年界）、[七政四余宫位与二十八宿星曜] 回退旧行式、"
                    "[神煞]/[相位] 本次为「无」，[三主与化曜]/[限法实算] 与命度/身度行本次未产出（JS 段 builder 失败）。"
                ),
            )
            return {}
        js = js if isinstance(js, dict) else {}
        for err in js.get("errors") or []:
            if isinstance(err, dict):
                _degrade(
                    "guolao info section %s degraded: %s", err.get("section"), err.get("message"),
                    note=f"七政四余 [{err.get('section') or '?'}]：{err.get('message') or '未知错误'}",
                )
        return js

    def _guolao_attach_java_layer(
        self, response: dict[str, Any], remote_payload: dict[str, Any], settings: dict[str, Any]
    ) -> dict[str, Any]:
        """上游的 /chart 是 Java ChartController，在 Python 排盘之上再加两样；本仓 /chart 走 Python 排盘服务，缺了就向 Java 要同一张盘补上：

        - **命度点** LifeMasterDeg74（BaZi.genLifeMasterDeg）：命度法非「占星上升」才要。按 guolaoLifeMode 日出安命 / 赤黄转换 / 遇卯 /
          自定命宫各有专算法；下游（vendored lifeDegree / 宫位表宫序 / [大限] / [三主与化曜] / Moira 规则层）按上游同一回退序拿它。
        - **恒星制（doubingSu28=4）的二十八宿**（applyZhengSiderealSu28）：宿界换成郑式恒星制的固定距星，各星按赤经重新归宿。
          只用 Python 盘 = 拿到的是另一套宿界，表头却写着恒星制。

        守卫：两边必须是同一张盘（太阳 / 上升黄经逐值相等）；不一致不采用（说出来）。Java 不可用 → 命度由
        _guolao_warn_missing_life_master 说明并落回上升，宿界在这里说明。"""
        mode = f"{settings.get('guolaoLifeMode') or 'asc'}".strip() or "asc"
        chart = response.get("chart") if isinstance(response, dict) else None
        objects = chart.get("objects") if isinstance(chart, dict) else None
        if not isinstance(objects, list):
            return response
        needs_life = mode != "asc" and not any(isinstance(obj, dict) and obj.get("id") == "LifeMasterDeg74" for obj in objects)
        needs_su28 = remote_payload.get("doubingSu28") == 4 and chart.get("su28Mode") != 4
        if not (needs_life or needs_su28):
            return response
        no_su28 = "恒星制二十八宿要 Java 服务按郑式距星重算，本次没取到 → 宿位按排盘服务的距星给，和星阙桌面版不同。"
        try:
            java = _apply_guolao_node_mode(self._call_remote("/chart", remote_payload, backend="java"), settings)   # 罗计对调两边都做
        except Exception as exc:  # noqa: BLE001 — Java 不可用：命度回落上升，由 _guolao_warn_missing_life_master 说出来
            _degrade("guolao: Java /chart failed: %s", exc, note=no_su28 if needs_su28 else None)
            return response
        java_chart = java.get("chart") if isinstance(java, dict) else None
        java_objects = java_chart.get("objects") if isinstance(java_chart, dict) else None
        by_id_java = {obj.get("id"): obj for obj in (java_objects or []) if isinstance(obj, dict)}
        by_id = {obj.get("id"): obj for obj in objects if isinstance(obj, dict)}
        for anchor in ("Sun", "Asc"):
            mine, theirs = by_id.get(anchor), by_id_java.get(anchor)
            try:
                same = abs(float(mine.get("lon")) - float(theirs.get("lon"))) < 1e-6
            except (AttributeError, TypeError, ValueError):
                same = False
            if not same:
                _degrade(
                    "guolao: Java /chart %s lon differs from python chart; not adopted", anchor,
                    note=f"七政：Java /chart 与本盘的 {anchor} 黄经不一致（两端盘面不是同一张），命度点与恒星制宿界都不采用。",
                )
                return response
        enriched, enriched_chart = dict(response), dict(chart)
        if needs_su28:
            if isinstance(java_chart.get("fixedStarSu28"), list) and java_chart.get("su28Mode") == 4:
                enriched_chart.update({k: java_chart[k] for k in ("fixedStarSu28", "su28Mode", "su28ModeName", "su28Ayanamsha") if k in java_chart})
                objects = [
                    {**obj, **{k: by_id_java[obj["id"]][k] for k in ("su28", "su28Mode") if k in by_id_java[obj["id"]]}}
                    if isinstance(obj, dict) and obj.get("id") in by_id_java else obj
                    for obj in objects
                ]
            else:
                _degrade("guolao: Java /chart returned no zheng-sidereal su28", note=no_su28)
        life = by_id_java.get("LifeMasterDeg74")
        if needs_life and isinstance(life, dict):
            objects = [*objects, copy.deepcopy(life)]
            enriched["lifeMasterPoint"] = {
                "source": "java:/chart", "lifeMode": mode, "lon": life.get("lon"), "sign": life.get("sign"),
                "signlon": life.get("signlon"), "house": life.get("house"),
            }
        elif needs_life:
            _degrade("guolao: Java /chart returned no LifeMasterDeg74 for lifeMode=%s", mode)
        enriched_chart["objects"] = objects
        enriched["chart"] = enriched_chart
        return enriched

    def _run_guolao_chart_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 显示层四键 + 起盘口径先校验（非法值在任何后端往返之前就报错）。
        display = self._guolao_display_settings(payload)
        # 🔴 宿度制缺省 = 上游 GUOLAO_DEFAULT_SU28_MODE（v3.13.0 起 0 荀爽距星）。更早发 doubingSu28=True，后端
        # parseSu28Mode 把 True 解释成 1（斗柄定房法，赤仪）—— 宿位、显示坐标（displayCoord）、格局判据全随之偏。
        su28, guolao_settings = self._guolao_chart_settings(payload)
        remote_payload = self._guolao_remote_payload(payload, su28, guolao_settings)
        guolao_fields = self._guolao_fields(su28, guolao_settings)
        # 赤仪上升取法（上游 v3.14.0 utils/ascRaMode.js；main/snapshot.js:1129-1133）：给了才进 fields.ascRaMode（上游
        # guolaoAscRaModeOf 读 fields.ascRaMode.value，缺省 improved）。换法在 JS 各段 builder 入口（vendored withAscRaMode）；
        # 回给调用方的 data.chart 是后端原盘（上升点 ra = 真赤经、eastPointLon = 东点黄经，两值都在）。
        asc_ra_mode = payload.get("ascRaMode")
        if asc_ra_mode:
            guolao_fields["ascRaMode"] = {"value": asc_ra_mode}
        response = _apply_guolao_node_mode(self._call_remote("/chart", remote_payload), guolao_settings)
        # 本命四柱挂到 chart.nongli —— 上游的盘是 Java /chart（四柱本就在 chart.nongli），下游一切都吃它：政余格局的神煞行
        # （buildGodRowsFromChart 读 chart.nongli.bazi.guolaoGods）、Moira 规则层四柱（MoiraPropRuleEngine.readPoles 读
        # chartObj.chart.nongli.bazi，缺则只剩公历年干支单柱 → [神煞]/[虚实]/[本命化曜] 全按一柱算）、[三主与化曜]/[限法实算]。
        # 此前只在 [三主与化曜] 一处现挂，规则层与格局拿的都是无四柱盘。
        response = self._guolao_attach_nongli(
            response, self._guolao_fetch_nongli(payload, payload.get("date"), payload.get("time"), role="本命")
        )
        # 命度法非「占星上升」→ 命度点 LifeMasterDeg74 由 Java /chart（上游 ChartController → BaZi.genLifeMasterDeg）算，Python
        # 排盘服务不出；向 Java 取同一张盘的该点挂进 objects（盘面一致性有守卫），取不到才落回上升并告警。
        response = self._guolao_attach_java_layer(response, remote_payload, guolao_settings)
        _guolao_warn_missing_life_master(response, guolao_settings.get("guolaoLifeMode", "asc"))
        # 政余格局 (星阙 v2.6.x Moira DSL)：vendored JS buildLocalMoiraPatterns 评估盘面物象格局。
        # 失败不阻塞既有段（→ '无'），与 星阙 buildGuolaoPatternSection 的 try/catch 一致。
        def _patterns() -> tuple[str | None, Any]:
            try:
                # 🔴 params 必须是**起盘时刻**，不是 /chart 信封。引擎读 `params.time`（判昼夜，
                # guolaoMoira.js:390）与 `params.date`（判冬令，:397），而信封顶层与其 `params` 子对象
                # 都没有 date/time（只有 `birth`）——此前传 `response` 等于两者恒缺省：
                # isDay 恒真（夜生盘拿天贵而非玉贵、孤月独明永不触发），isWinter 恒假（冬令排除永不生效）。
                # 段照出、格局照列，只有判据是错的。
                js = self.js_client.run("guolao_moira", {
                    "chart": response,
                    # 命度法/宿度制随 fields（上游 buildGuolaoPatternSection(result, fields, params) 同参）；恒星制判据读
                    # params.doubingSu28 / guolaoZhengSidereal（guolaoMoira.js:610）。
                    "fields": guolao_fields,
                    "params": {
                        "date": payload.get("date"), "time": payload.get("time"),
                        "doubingSu28": su28, "guolaoZhengSidereal": remote_payload.get("guolaoZhengSidereal"),
                    },
                })
                data = js.get("data")
                return js.get("snapshot_text"), data.get("patterns") if isinstance(data, dict) else None
            except Exception as exc:  # noqa: BLE001 - degrade to '无', never break the guolao chart
                _degrade("guolao_moira pattern eval failed: %s", exc)
                return None, None

        # [星曜庙旺与星点动态]：上游导出的纯函数，只吃 /chart 响应（不需要 Moira 规则服务）。
        # 同批的 [虚实]/[本命化曜]/[流年流曜] 读 moiraRules.weakSolid / .yearStars，来自 **Java** 聚合层的
        # /qizheng/moira（v0.36.0 接活；此前误记为「开源 astropy 无该路由」而永久排除，见 LESSONS）。
        def _dignity() -> str | None:
            try:
                js = self.js_client.run("guolao_star_dignity", {"chart": response, "fields": guolao_fields})
                return f"{js.get('text') or ''}".strip() or None
            except Exception as exc:  # noqa: BLE001 - 富化失败只是该段不出
                _degrade("guolao star dignity build failed: %s", exc)
                return None

        (pattern_text, patterns), dignity_text = in_parallel([_patterns, _dignity])
        # [虚实]/[本命化曜]/[流年流曜]：Java /qizheng/moira 规则层 + 流年盘二次铸盘。
        # Java 不可用（A5 冷却快速失败 / 降级）→ 三段缺席并进 envelope.warnings，其余段不受影响（optional 段）。
        moira_sections: dict[str, str] = {}
        # 上游 v3.16.0 [天星择日双轮]：择时时刻 = 流年时刻，借流年盘与 Moira 规则（双轮「态」列 = 规则层殿旺喜庙）
        wheel_on, wheel_election, wheel_life = self._guolao_election_settings(payload)
        wheel_text = ""
        moira_rules_slim: dict[str, Any] | None = None
        moira_rules_full: dict[str, Any] | None = None
        if payload.get("moiraRules", True) is not False:
            try:
                transit_date, transit_time = _moira_transit_moment(payload)
                moira_params = {
                    **remote_payload,
                    "guolaoLifeMode": guolao_settings.get("guolaoLifeMode", "asc"),
                    "guolaoBodyMode": guolao_settings.get("guolaoBodyMode", "taiyin"),
                }
                transit_params = {**moira_params, "date": transit_date, "time": transit_time, "predictive": True}
                # 流年盘同本命盘一样经罗计换位（上游 applyGuolaoNodeMode(tRaw, steppedFields)，GuoLaoChartMain.js:229）。
                transit_chart = _apply_guolao_node_mode(
                    self._call_remote("/chart", {k: v for k, v in transit_params.items() if v is not None}), guolao_settings
                )
                # 流年盘同样挂流年时刻的四柱（上游流年盘也是 Java /chart；规则层 transitPoles 读 transitChartObj.chart.nongli）。
                transit_chart = self._guolao_attach_nongli(
                    transit_chart, self._guolao_fetch_nongli(payload, transit_date, transit_time, role="流年")
                )
                rules = self._call_remote(
                    "/qizheng/moira",
                    {"params": moira_params, "chartObj": response, "transitParams": transit_params, "transitChartObj": transit_chart},
                )
                js3 = self.js_client.run(
                    "guolao_moira",
                    {"action": "rules_sections", "moiraRules": rules, "transitYearGz": _ganzhi_year(_guolao_year_from_date(transit_date))},
                )
                sections = js3.get("sections") if isinstance(js3, dict) else None
                if isinstance(sections, dict):
                    moira_sections = {k: f"{v or ''}".strip() for k, v in sections.items()}
                if wheel_on:
                    try:
                        ele_pan = self._guolao_election_pan(payload, transit_params, transit_chart, guolao_settings, life_mode=wheel_life)
                        ele_js = self.js_client.run("guolao_election", {
                            "electionData": ele_pan, "transitChartObj": transit_chart, "moiraRules": rules if isinstance(rules, dict) else {},
                            "election": wheel_election, "transitDate": transit_date,
                            "gpsLat": transit_params.get("gpsLat"), "gpsLon": transit_params.get("gpsLon"),
                            "at": f"{_guolao_slash_date(transit_date)} {transit_time}".strip(), "lifeMode": wheel_life,
                        })
                        wheel_text = f"{(ele_js or {}).get('text') or ''}".strip() if isinstance(ele_js, dict) else ""
                    except Exception as exc:  # noqa: BLE001 — 双轮段缺席并说明，其余段不受影响
                        _degrade("guolao election wheel failed: %s", exc,
                                 note="七政 [天星择日双轮] 本次未产出（择日动盘 /qizhengelection/pan 不可用），其余段不受影响。")
                if isinstance(rules, dict):
                    moira_rules_full = rules
                    # 报告的 Moira 盘（GuoLaoMoiraWheel）要规则全集 + 流年盘；只在出报告的补算作用域里交出去，结果不带
                    _capture_figure_data("guolao_moira", {"rules": rules, "transitChartObj": transit_chart, "transitParams": transit_params})
                    moira_rules_slim = {
                        k: rules.get(k) for k in ("weakSolid", "yearStars", "transitYearStars", "natalYearStars", "godHits") if k in rules
                    }
            except Exception as exc:  # noqa: BLE001 — 三段为 optional；说明进 warnings
                _degrade(
                    "guolao moira rules (/qizheng/moira) unavailable: %s", exc,
                    note=(
                        "七政四余 [虚实]/[本命化曜]/[流年流曜] 本次未产出（Java /qizheng/moira 不可用或流年盘失败），"
                        "[神煞] 回退历法四柱神煞（上游 buildHouseGodsSection 同一回退），其余段不受影响。"
                    ),
                )
        info_sections = self._guolao_info_sections(payload, response, display, moira_rules_full, guolao_fields)
        if info_sections:
            _warn_asc_ra_mode_inert(
                "七政四余", asc_ra_mode, effective=info_sections.get("ascRaMode"), east_point=info_sections.get("eastPointAvailable"),
                applies="赤仪宿度制（doubingSu28 = 0/1/5/7/8）", why="黄仪各环取黄经、不读上升赤经（上游 guolaoAscRaModeOf 同）",
            )
        snapshot_text = _build_guolao_snapshot_text(
            remote_payload, response, pattern_text=pattern_text, info_sections=info_sections
        )
        if dignity_text:
            # 段序对齐上游：紧跟 [七政四余宫位与二十八宿星曜]、在 [神煞] 之前。
            marker = "[神煞]"
            at = snapshot_text.find(marker)
            snapshot_text = (
                f"{snapshot_text[:at]}{dignity_text}\n\n{snapshot_text[at:]}" if at >= 0
                else f"{snapshot_text}\n\n{dignity_text}"
            )
        moira_blocks = [
            f"[{title}]\n{moira_sections.get(key)}"
            for title, key in (("虚实", "weakSolid"), ("本命化曜", "birthStars"), ("流年流曜", "transitStars"))
            if moira_sections.get(key)
        ]
        if moira_blocks:
            # 段序对齐上游 aiExport preset：[大限] 之后、[政余格局] 之前。
            marker = "[政余格局]"
            at = snapshot_text.find(marker)
            joined = "\n\n".join(moira_blocks)
            snapshot_text = f"{snapshot_text[:at]}{joined}\n\n{snapshot_text[at:]}" if at >= 0 else f"{snapshot_text}\n\n{joined}"
        if wheel_on and not wheel_text and payload.get("moiraRules", True) is False:
            _degrade("guolao election wheel needs moiraRules", note="七政 [天星择日双轮] 要流年盘与 Moira 规则（moiraRules 不能是 false），本次未产出。")
        if wheel_text:
            # 上游 main/snapshot.js：`${base}\n\n${ele}`——双轮段缀在七政正文最后
            snapshot_text = f"{snapshot_text}\n\n{wheel_text}" if snapshot_text else wheel_text
        response = dict(response)
        response["snapshot_text"] = snapshot_text
        response["guolaoPatterns"] = patterns
        # 实际生效的上升取法（黄仪恒 improved）；JS 段 builder 整体失败时不知道 → 不带。
        if info_sections.get("ascRaMode"):
            response["ascRaMode"] = info_sections["ascRaMode"]
        if moira_rules_slim is not None:
            response["guolaoMoiraRules"] = moira_rules_slim
        response["export_snapshot"] = self._augment_export_payload(technique="guolao", snapshot_text=snapshot_text)
        return response

    # ── 出报告时补算的 Moira 圆盘（reports/aux_charts.py；七政页与七政择日页共用）──────────────────────────
    def _aux_guolao_chart_moira(self, payload: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
        """七政页（GuoLaoChartMain，引擎缺省星阙七政、盘式缺省 Moira）画的 GuoLaoMoiraWheel：存档入参 + 存档的盘。"""
        if not isinstance(data.get("chart"), dict):
            raise ValueError(bilingual("存档结果里没有七政盘", "stored result has no 七政 chart"))
        return {**self._aux_guolao_moira(payload, data), "moment": ""}

    def _aux_guolao_moira(self, payload: dict[str, Any], stored: dict[str, Any]) -> dict[str, Any]:
        """GuoLaoMoiraWheel 要整张七政盘 + 流年盘 + Moira 规则全集 + 择日端点的静盘宫位（页面 requestElectionData）；结果只留正文
        用的那几键。在补算作用域里按同一载荷重起一次 guolao_chart（不存档），runner 交出规则全集与流年盘；流年时刻钉回原结果
        起盘那一刻（缺省「此刻」，否则过后出报告流年就变了）。重起的盘与规则须与存档逐键一致，否则不画。"""
        payload = dict(payload)
        generated = f"{(stored.get('technique_card') or {}).get('generated_at') or ''}"
        if not payload.get("moiraTransitDate") and generated:
            payload["moiraTransitDate"], payload["moiraTransitTime"] = _moira_transit_moment(payload, now=datetime.fromisoformat(generated))
        with figure_capture() as captured:
            env = self.run_tool("guolao_chart", payload, save_result=False, gate="checked")
        moira = captured.get("guolao_moira")
        if not env.ok or not isinstance(env.data, dict):
            raise ValueError(bilingual(f"重起七政盘失败：{env.error.code if env.error else 'unknown'}",
                                       f"re-casting guolao_chart failed: {env.error.code if env.error else 'unknown'}"))
        if not isinstance(moira, dict):
            raise ValueError(bilingual("Moira 规则（/qizheng/moira）或流年盘不可用", "Moira rules (/qizheng/moira) or the transit chart were not available"))
        root = env.data
        slim = stored.get("guolaoMoiraRules") if isinstance(stored.get("guolaoMoiraRules"), dict) else {}
        if root.get("chart") != stored.get("chart") or any(moira["rules"].get(key) != value for key, value in slim.items()):
            raise ValueError(bilingual("重起的七政盘或 Moira 规则与存档不一致", "the re-cast chart or its Moira rules differ from the stored result"))
        transit = moira["transitChartObj"] if isinstance(moira.get("transitChartObj"), dict) else {}
        tp = moira.get("transitParams") if isinstance(moira.get("transitParams"), dict) else {}
        # 静盘西占宫位格 = 页面 requestElectionData 的 /qizhengelection/pan（同键同缺省：eleLifeMode sunrise、ayanamsaDeg 0、
        # 紫炁与天海冥黄经透传自流年盘）
        su28, settings = self._guolao_chart_settings(payload)
        election = self._guolao_election_pan(payload, tp, transit, settings, life_mode="sunrise")
        # 盘面四角注记读页面 fields：宿度制 / 命度法 / 罗计月孛取法按 runner 实际起盘用的值（缺省各页不同，不交给 adapter 猜）
        params = {**payload, "doubingSu28": su28,
                  **{key: settings[key] for key in ("guolaoLifeMode", "guolaoNodeType", "guolaoLilithType") if settings.get(key)}}
        return {"root": root, "moira": moira, "election": election, "params": params}

    def _guolao_election_pan(self, payload: dict[str, Any], tp: dict[str, Any], transit: dict[str, Any],
                             settings: dict[str, str], *, life_mode: str) -> dict[str, Any]:
        """七政「天星择日」动盘数据 = 页面 requestElectionData 的 /qizhengelection/pan（上游 guolao/main/election.js 与
        main/snapshot.js buildGuolaoElectionSectionHeadless 同一份请求）：择时时刻 = 流年时刻，静盘时刻 = 本命时刻；
        炁与天海冥黄经透传自流年盘；罗计取法 / 月孛 / 罗计南北与主盘同档（v3.16.0：后端按 nodeMode 标升交点为计或罗）。"""
        transit_objects = {o.get("id"): o for o in ((transit.get("chart") or {}).get("objects") or []) if isinstance(o, dict)}
        extra = []
        ziqi = transit_objects.get("Purple Clouds")
        if ziqi is not None and _finite_number(ziqi.get("lon")) is not None:
            extra.append({"id": "PurpleClouds", "label": "炁", "lon": float(ziqi["lon"]), "lat": 0, "speed": 0})
        for body_id, label in (("Uranus", "天"), ("Neptune", "海"), ("Pluto", "冥")):
            body = transit_objects.get(body_id)
            if body is not None and _finite_number(body.get("lon")) is not None:
                extra.append({"id": body_id, "label": label, "lon": float(body["lon"]),
                              "lat": float(body["lat"]) if _finite_number(body.get("lat")) is not None else 0,
                              "speed": float(body["lonspeed"]) if _finite_number(body.get("lonspeed")) is not None else 0})
        node_mode = "northRahuSouthKetu" if settings.get("guolaoNodeMode") == "northRahuSouthKetu" else "northKetuSouthRahu"
        return self._require_qizhengelection_ok(self._call_remote("/qizhengelection/pan", {
            "date": tp.get("date"), "time": tp.get("time") or "12:00:00",
            "staticDate": payload.get("date"), "staticTime": payload.get("time"),
            "zone": tp.get("zone") or "8:00", "gpsLat": tp.get("gpsLat"), "gpsLon": tp.get("gpsLon"),
            "eleLifeMode": life_mode,
            "nodeType": "true" if tp.get("guolaoNodeType") == "true" else "mean",
            "lilithType": "true" if tp.get("guolaoLilithType") == "true" else "mean",
            "nodeMode": node_mode,
            "ayanamsaDeg": 0, "extraBodies": extra,
        }), endpoint="/qizhengelection/pan", expect="dict")

    # 七政「天星择日双轮」（上游 v3.16.0 挂载齿轮 astroFields.js:490-505；缺省 = 上游 GuoLaoChartStyle.GUOLAO_ELECTION_DEFAULT /
    # getStoredGuolaoEleLifeMode 出厂值）。headless 没有「七政页停在双轮盘式」这个页面状态 → 只在 guolaoElectionWheel=1 时出。
    _GUOLAO_ELECTION_DEFAULT: dict[str, Any] = {
        "dynMode": "horizon", "hsys": "P", "ziZheng": "true", "plate": "di", "adjNorth": True, "magShiftManual": 0, "zuoShanDeg": 0,
    }
    _GUOLAO_ELECTION_CHOICES: dict[str, tuple[str, str, tuple[str, ...]]] = {
        "guolaoEleDynMode": ("dynMode", "动盘", ("horizon", "quick")),
        "guolaoEleZiZheng": ("ziZheng", "子正", ("true", "magnetic")),
        "guolaoElePlate": ("plate", "二十四山盘", ("tian", "di", "ren")),
    }
    _GUOLAO_ELE_LIFE_MODES = ("sunrise", "noon", "sunset")

    def _guolao_election_settings(self, payload: dict[str, Any]) -> tuple[bool, dict[str, Any], str]:
        """(出不出, election 口径, 立命时刻)；认不出的值结构化报错（上游齿轮下拉不会给出表外值）。"""
        raw = payload.get("guolaoElectionWheel")
        on = raw in (True, 1, "1", "true", "on")
        if raw not in (None, "", True, False, 0, 1, "0", "1", "true", "false", "on", "off"):
            raise ToolValidationError(bilingual(f"guolaoElectionWheel 只收 1（出）/ 0（不出），收到 {raw!r}。", f"guolaoElectionWheel takes 1 (show) / 0 (hide), got {raw!r}."),
                                      code="tool.guolao_invalid_setting", details={"field": "guolaoElectionWheel", "value": raw})
        election = dict(self._GUOLAO_ELECTION_DEFAULT)
        for key, (target, label, allowed) in self._GUOLAO_ELECTION_CHOICES.items():
            value = payload.get(key)
            if value in (None, ""):
                continue
            if f"{value}" not in allowed:
                raise ToolValidationError(bilingual(f"{key}（{label}）只收 {' / '.join(allowed)}，收到 {value!r}。", f"{key} takes {' / '.join(allowed)}, got {value!r}."),
                                          code="tool.guolao_invalid_setting", details={"field": key, "value": value, "allowed": list(allowed)})
            election[target] = f"{value}"
        zuo = payload.get("guolaoEleZuoShan")
        if zuo not in (None, ""):
            try:
                deg = float(zuo)
            except (TypeError, ValueError):
                deg = float("nan")
            if not (0 <= deg < 360):
                raise ToolValidationError(bilingual(f"guolaoEleZuoShan（座山度数）要 0–359.99，收到 {zuo!r}。", f"guolaoEleZuoShan (sitting-mountain bearing) must be 0-359.99, got {zuo!r}."),
                                          code="tool.guolao_invalid_setting", details={"field": "guolaoEleZuoShan", "value": zuo})
            election["zuoShanDeg"] = deg
        life = payload.get("guolaoEleLifeMode")
        if life not in (None, "") and f"{life}" not in self._GUOLAO_ELE_LIFE_MODES:
            raise ToolValidationError(bilingual(f"guolaoEleLifeMode（立命时刻）只收 {' / '.join(self._GUOLAO_ELE_LIFE_MODES)}，收到 {life!r}。", f"guolaoEleLifeMode takes {' / '.join(self._GUOLAO_ELE_LIFE_MODES)}, got {life!r}."),
                                      code="tool.guolao_invalid_setting", details={"field": "guolaoEleLifeMode", "value": life})
        return on, election, f"{life}" if life not in (None, "") else "sunrise"

    # 宿度制九档（perchart.py:54-62 SU28_MODE_* / parseSu28Mode :731-748；上游 newChartSeeds.js:48 check 0–8）。
    _SU28_MODES = frozenset(range(9))

    def _run_suzhan_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        """宿占（F11）：与上游页面同源 —— 盘 = Java /chart（ChartController 附农历四柱 chart.nongli），
        快照 = vendored buildSuzhanSnapshotText（SuZhanMain.js:316-348）。

        v0.40 前：doubingSu28 当 bool（缺省 True=斗柄定房，上游缺省 0 且有九档）、houseStartMode 缺省 1（上游 0=八字公式）
        且快照是手写 port 根本不读它、hsys 缺省 0（上游页面 1）、宫位只印 House1…。人事十二宫「八字公式起盘」要
        农历时支 → 只有 Java /chart 带 nongli（Python chart 服务不带），所以缺省档走 Java；ASC 档不需要农历，照走 chart 服务。
        """
        raw_su28 = payload.get("doubingSu28", 0)
        su28 = int(raw_su28) if isinstance(raw_su28, (bool, int)) or f"{raw_su28}".lstrip("-").isdigit() else raw_su28
        if su28 not in self._SU28_MODES:
            raise ToolValidationError(
                f"宿度制 doubingSu28={raw_su28!r} 不在 0–8 / doubingSu28 must be one of 0-8",
                code="tool.suzhan_su28_invalid",
                details={"field": "doubingSu28", "value": raw_su28, "valid": sorted(self._SU28_MODES)},
            )
        house_start = 1 if payload.get("houseStartMode") in (1, True, "1") else 0
        # 上游 techniqueMountSettings.js:1722 SUZHAN_DEAD_CLASSICAL_KEYS 41 个西占古典键（含 v3.13.1 sunriseMode）对宿占是死键：
        # 宿占挂载齿轮隐去、recordPayloadKeys（:1774）不带；宿占快照只读星曜宿度 / 宫位 / 农历时支（vendored v3.13.1 实例实测
        # 带非缺省死键与缺省快照逐字同，八字公式 / ASC 两档）→ 照收不下发（技法卡同不回显，reports/technique_card._FIELD_DEAD_FOR_TOOLS）。
        dead = frozenset(SUZHAN_DEAD_CLASSICAL_KEYS)
        # ascRaMode 是前端换法（vendored withAscRaModeRoot），后端不认这个键 → 不下发。
        remote_payload = {**{k: v for k, v in payload.items() if k not in dead and k != "ascRaMode"}, "predictive": False, "doubingSu28": su28}
        asc_ra_mode = payload.get("ascRaMode")
        nongli_alg = payload.get("nongliTimeAlg")
        if nongli_alg is not None:
            # ChartController.java:84-88 [Q-419/T-383]：农历四柱时间算法 0 真太阳时（缺省）/1 直接时间/3 平太阳时。
            if f"{nongli_alg}" not in ("0", "1", "3"):
                raise ToolValidationError(
                    f"nongliTimeAlg={nongli_alg!r} 只收 0/1/3 / nongliTimeAlg must be 0, 1 or 3",
                    code="tool.suzhan_nongli_timealg_invalid",
                    details={"field": "nongliTimeAlg", "value": nongli_alg, "valid": [0, 1, 3]},
                )
            remote_payload["nongliTimeAlg"] = int(nongli_alg)
        java_failed = False
        if house_start == 0 or su28 == 4:   # 四柱（八字公式起盘）与恒星制宿界（applyZhengSiderealSu28）都只有 Java 层给
            try:
                response = self._call_remote("/chart", remote_payload, backend="java")
            except HorosaSkillError as exc:
                java_failed = True
                _degrade(
                    "suzhan Java /chart unavailable, falling back to chart service: %s", exc,
                    note="宿占「八字公式起盘」的农历四柱与恒星制的二十八宿都要 Java /chart，本次 Java 不可用 → 改由 chart 服务起盘，"
                         f"人事十二宫按 ASC 起（上游缺农历时同）、宿位按排盘服务的距星给。原因：{exc}",
                )
                response = self._call_remote("/chart", remote_payload)
        else:
            response = self._call_remote("/chart", remote_payload)
        js = self.js_client.run(
            "suzhan",
            {
                "chart": response,
                "params": {
                    "date": payload.get("date"),
                    "time": payload.get("time"),
                    "zone": payload.get("zone"),
                    "lon": payload.get("lon"),
                    "lat": payload.get("lat"),
                    "szchart": payload.get("szchart"),
                    "szshape": payload.get("szshape"),
                    "doubingSu28": su28,
                    "houseStartMode": house_start,
                    # 上升取法（上游 v3.14.0）：给了才进 fields.ascRaMode（上游无头重算 suzhanFieldsForRecord 同形），缺省 = improved。
                    **({"ascRaMode": asc_ra_mode} if asc_ra_mode else {}),
                },
            },
        ) or {}
        data = js.get("data") if isinstance(js.get("data"), dict) else {}
        snapshot_text = f"{js.get('text') or ''}".strip()
        if not snapshot_text:
            raise ToolTransportError(
                "宿占快照未产出 / suzhan snapshot was not produced.",
                code="tool.suzhan_snapshot_failed",
                details={"data": data},
            )
        if house_start == 0 and not java_failed and not data.get("nongliHour"):
            _degrade(
                "suzhan chart carries no nongli hour; house start fell back to ASC",
                note="宿占人事十二宫缺省按八字公式起盘，但本盘没有农历时支（Java /chart 未附 nongli）→ 已按 ASC 起（上游同）。",
            )
        _warn_asc_ra_mode_inert(
            "宿占", asc_ra_mode, effective=data.get("ascRaMode"), east_point=data.get("eastPointAvailable"),
            applies="houseStartMode=1（ASC 起盘）", why="八字公式起盘不读上升赤经定命宫（上游 suzhanAscRaModeOf 同）",
        )
        # 报告盘图（app 原版 SZChart）的中宫要四柱：app 的盘恒来自 Java /chart（带 chart.nongli）。本盘走 chart 服务（ASC 档 / Java
        # 不可用）时没有，另取同一时刻的四柱留给盘图——不并进 chart（宿占正文照旧按本盘口径），取不到只是报告里不画这张。
        chart_part = response.get("chart") if isinstance(response.get("chart"), dict) else {}
        board_nongli = chart_part.get("nongli") or self._guolao_fetch_nongli(payload, payload.get("date"), payload.get("time"), role="宿盘盘图")
        return {
            **response,
            "board_context": {"nongli": board_nongli} if board_nongli else None,
            "compute_sources": {"chart": "java" if house_start == 0 and not java_failed else "chart_service"},
            # 实际生效的上升取法（八字公式起盘恒 improved；经典档但本盘没带东点黄经 = 实际按真赤经，见 warnings）。
            "ascRaMode": data.get("ascRaMode") or ASC_RA_MODE_DEFAULT,
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="suzhan", snapshot_text=snapshot_text),
        }
