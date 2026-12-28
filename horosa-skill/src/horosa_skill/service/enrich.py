"""跑完技法后的富化（EnrichMixin）：推运缺省、本命附加段、古典分析、技法依据卡等 _attach_*。"""
from __future__ import annotations

import os
import re
from typing import Any

from horosa_skill import __version__
from horosa_skill import predictive_text as _ptext
from horosa_skill.civil_calendar import (
    LUNAR_JS_MAX_YEAR,
    LUNAR_JS_MIN_YEAR,
    _parse_date_parts,
)
from horosa_skill.decisions.layer import current_decision_records
from horosa_skill.engine.astro_snapshot import classical_backend_overrides_from_fields
from horosa_skill.engine.registry import (
    ASTRO_CHART_FAMILY_TOOLS,
    CHART_DETAILS_TOOLS,
    CLASSICAL_ANALYSIS_TOOLS,
    EGYPT_AXIS_KEYS,
    TOOL_DEFINITIONS,
)
from horosa_skill.errors import HorosaSkillError, ToolTransportError, ToolValidationError, bilingual
from horosa_skill.reports.technique_card import CARDLESS_DOMAINS, build_technique_card
from horosa_skill.schemas.common import TOOL_ENVELOPE_SCHEMA_VERSION
from horosa_skill.service._common import (
    _civil_shift_moment,
    _finite_number,
    _is_astro_chart_payload,
    _require_option,
)
from horosa_skill.service._context import _degrade, attach_together, in_parallel, logger
from horosa_skill.service.export import TOOL_EXPORT_TECHNIQUE_MAP
from horosa_skill.service.text.astro_core import (
    _build_house_cusp_lines,
    _build_natal_extra_sections,
    _build_planet_section,
    _build_star_and_lot_position_lines,
    _get_chart_object,
)
from horosa_skill.service.text.chart_family import (
    _INDIA_MOUNT_EXTRA_VARGA_MAX,
    _INDIA_MOUNT_VARGA_OPTIONS,
    _chart_orb_overrides,
    _fixed_star_orb_params,
    _india_chart_remote_payload,
    _india_mount_varga_label,
    _normalize_india_extra_vargas,
)
from horosa_skill.service.text.chinese import _compact_jieqi_seed_row
from horosa_skill.service.text.pd_zr import (
    _ZR_AI_MODES,
    _ZR_BASE_POINTS,
    _pd_display_method,
    _pd_validate_options,
)
from horosa_skill.service.text.predictive import (
    _PD_DISPLAY_ZONE,
    _PERIOD_PREDICTIVE_TOOLS,
    _RETURN_PREDICTIVE_TOOLS,
    _now_for_chart,
    _pd_display_rows,
    _return_picker_seed,
)
from horosa_skill.service.text.western import _RELATIVE_TAB_BY_CODE

_YEAR_TARGET_RE = re.compile(r"^\d{4}$")
_DATE_ONLY_RE = re.compile(r"^-?\d{4,5}-\d{2}-\d{2}$")


def _apply_yearly_target(tool_name: str, effective: dict[str, Any]) -> None:
    """IN-13（v0.50.0）：推运目标只给年份（datetime='2026'，或 year=2026 已由入口改写成 datetime）。

    返照 / 流年 / 小限 / 太阳弧都有「那一年」的意思：= 那一年的生日时刻（上游 returnPickerSeed 同式：那年 + 出生月日 + 出生时分），
    进 warnings。givenyear 后端不收只有日期的目标 → 补出生时分。"""
    from datetime import datetime as _datetime

    from horosa_skill.input_fields import add_input_note

    target = f"{effective.get('datetime') or ''}".strip()
    birth = f"{effective.get('date') or ''}".strip()
    if _YEAR_TARGET_RE.match(target) and birth:
        seeded = _return_picker_seed(f"{birth} {effective.get('time') or '12:00:00'}", _datetime(int(target), 1, 1))  # noqa: DTZ001 - 只取年份
        effective["datetime"] = seeded
        add_input_note(f"推运目标「{target}」按那一年的生日时刻 {seeded} 起算。", f"Target '{target}' was read as that year's birthday moment {seeded}.")
    elif tool_name == "givenyear" and _DATE_ONLY_RE.match(target):
        clock = f"{effective.get('time') or '12:00:00'}"[:5]
        effective["datetime"] = f"{target} {clock}"
        add_input_note(f"流年目标「{target}」只有日期，按出生时分补成 {effective['datetime']}。",
                       f"Target '{target}' has no time; the birth time was used: {effective['datetime']}.")



# l1_all 也要算到 L2：缺省正文的 [当前时点]「当前所处：L1 … / L2 …」读 L2（stopLevelIdx 0 时那半句没了，live 实测）。
_ZR_STOP_LEVEL = {"l1_all": 1, "l2_in_l1": 1, "l3_in_l2": 2, "l4_in_l3": 3}
_ZR_BASE_ALIASES = {
    "spirit": "Pars Spirit", "pars spirit": "Pars Spirit", "lot of spirit": "Pars Spirit", "精神点": "Pars Spirit", "灵点": "Pars Spirit",
    "fortune": "Pars Fortuna", "pars fortuna": "Pars Fortuna", "lot of fortune": "Pars Fortuna", "pars fortune": "Pars Fortuna", "福点": "Pars Fortuna",
    "asc": "Asc", "ascendant": "Asc", "上升": "Asc", "mc": "MC", "天顶": "MC",
}

def _civil_ymd(value: Any) -> tuple[int, int, int] | None:
    """「2026-02-17」/「2026/2/17」/「-500-03-01 …」→ (年, 月, 日)；认不出 → None。"""
    match = re.match(r"^\s*(-?\d{1,6})[-/](\d{1,2})[-/](\d{1,2})", str(value or ""))
    return (int(match.group(1)), int(match.group(2)), int(match.group(3))) if match else None


class EnrichMixin:
    def _apply_upstream_predictive_defaults(self, tool_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        """F19：远端星运工具缺目标时刻/返照地时按上游缺省补齐（写回 input_normalized，回显即实算口径）。

        上游 utils/aiAnalysisContext.js:2673-2760 buildPredictivePeriodSnapshot：
        - solarreturn/lunarreturn/givenyear：datetime 缺省 = 「今年生日时刻」（当年 + 出生月日 + 出生时分，
          [挂载自检 F-17]）；dirLat/dirLon 缺省本命经纬（lunarreturn/givenyear 后端**必读** dirLat/dirLon，
          缺了直接 param error）；
        - profection/solararc：datetime 缺省 = 此刻（v3.12.0 起按本盘时区钟面 `DateTime.nowForChart(zone)`；
          时区不合法才回落 `new DateTime()` 的 +08:00）；
        - 五法 dirZone 缺省本命时区。
        pdchart（aiAnalysisContext.js:2515-2531 pdCurrentDateTime）：缺省 = 主限表首条应期日期（UTC 墙钟 +
        dirZone '+00:00'），无行则出生次日。旧实现一概不补：solarreturn/profection/solararc 无 datetime 时后端回
        90 年**列表**（skill 当 invalid_result_shape 报错），lunarreturn/givenyear/pdchart 直接 param error。
        """
        if tool_name == "zr":
            return self._apply_zr_base_point(payload)
        if tool_name in ("pd", "pdchart"):
            # 主限键值域闸——词表 = 上游 v3.13.0 primaryDirectionSync（13 法 / 38 度数换算 / 14 弧算法 / 12 宫制 /
            # 方向类型 0·1·4 / 设置项登记表十键）。后端对白名单外静默回退——认不出就报错（逐项理由见 pd_zr._pd_validate_options）。
            _pd_validate_options(payload, tool_name)
            if tool_name == "pd":
                return payload
        if tool_name not in _PERIOD_PREDICTIVE_TOOLS and tool_name != "pdchart":
            return payload
        if tool_name == "profection":
            # [Q-105] profGrain/profStart 只喂 [小限摘要] 文本（纯前端派生），值域 = profectionSummary.js:13-24。
            if payload.get("profGrain") is not None:
                _require_option(payload["profGrain"], tuple(_ptext.PROFECTION_GRAIN_CN), field="profGrain", tool="profection")
            if payload.get("profStart") is not None:
                _require_option(payload["profStart"], tuple(_ptext.PROFECTION_START_CN), field="profStart", tool="profection")
        effective = dict(payload)
        _apply_yearly_target(tool_name, effective)
        if tool_name in _PERIOD_PREDICTIVE_TOOLS:
            if not effective.get("datetime"):
                # 上游 v3.12.0 regenPredictive.js:27-33：「此刻」按本盘时区（DateTime.nowForChart(np.zone)），
                # 三返照 / 流年 = returnPickerSeed(np.birth, 此刻)（民用历日期串解析，2/29 平年落 3/1）。
                now = _now_for_chart(payload.get("zone"))
                date_text = f"{payload.get('date') or ''}".strip()
                if tool_name in _RETURN_PREDICTIVE_TOOLS and date_text:
                    birth = f"{date_text} {payload.get('time') or '12:00:00'}"
                    effective["datetime"] = _return_picker_seed(birth, now)
                else:
                    effective["datetime"] = now.strftime("%Y-%m-%d %H:%M")
            if not effective.get("dirZone"):
                effective["dirZone"] = payload.get("zone")
            if tool_name in _RETURN_PREDICTIVE_TOOLS:
                if not effective.get("dirLat"):
                    effective["dirLat"] = payload.get("lat")
                if not effective.get("dirLon"):
                    effective["dirLon"] = payload.get("lon")
        elif not effective.get("datetime"):
            effective["datetime"], effective["dirZone"] = self._pdchart_default_datetime(payload)
        return effective

    def _apply_zr_base_point(self, payload: dict[str, Any]) -> dict[str, Any]:
        """F8：黄道星释基点 → startSign（上游 AstroZR.js:354-385 buildZodialReleaseSnapshotText）。

        福点 = 不传 startSign（后端按福点所在座起）；基点本身是星座 → 直接用；其余（六希腊点/四轴）取本命盘上
        该点所在座。显式 startSign 优先（本仓旧参数，语义 = 以星座为基点）。认不出的 basePoint/aiMode 报结构化错误，
        取不到基点位置也报错（上游此时静默回落福点而段头仍写所选基点 = 标签与算法不符）。
        """
        base_point = payload.get("basePoint")
        ai_mode = payload.get("aiMode")
        if base_point is not None:
            # 常见写法（basePoint:"Spirit" 以前先撞一次错）→ 规范值；认不出的照旧按词表报错。
            alias = _ZR_BASE_ALIASES.get(str(base_point).strip().lower())
            if alias and alias != base_point:
                base_point = alias
                payload = {**payload, "basePoint": alias}
            _require_option(base_point, _ZR_BASE_POINTS, field="basePoint", tool="zr")
        if ai_mode is not None:
            _require_option(ai_mode, tuple(_ZR_AI_MODES), field="aiMode", tool="zr")
        # 停层跟着输出层级走（审计待决项 4，偏离上游缺省、AGENTS §10 登记）：缺省四层全算，1 MB 的信封里正文只读到 aiMode 要的那层
        # 与「当前所处」的 L2（l1_all 算到 L2 与缺省正文逐字相同，产物约 136 KB 对 1,063 KB）。显式停层比要的层浅 → 拒（S-24：
        # 以前 aiMode l2_in_l1 + stopLevelIdx 0 → 正文「无L2数据」、ok:true 无告警）。
        needed = _ZR_STOP_LEVEL[str(ai_mode or "l1_all")]
        stop = payload.get("stopLevelIdx")
        if stop is None:
            payload = {**payload, "stopLevelIdx": needed}
        elif _finite_number(stop) is None or int(_finite_number(stop)) < needed:
            raise ToolValidationError(
                bilingual(f"zr 的 stopLevelIdx={stop!r} 比 aiMode={ai_mode or 'l1_all'} 要的层浅（至少 {needed}）：那一层没算，正文会是「无数据」。",
                          f"zr stopLevelIdx={stop!r} is shallower than aiMode={ai_mode or 'l1_all'} needs (at least {needed})."),
                code="tool.predictive_invalid_option",
                details={"tool": "zr", "field": "stopLevelIdx", "value": stop, "options": list(range(needed, 4))},
            )
        for field in ("aiL1Idx", "aiL2Idx", "aiL3Idx"):
            value = payload.get(field)
            if value is not None and (_finite_number(value) is None or _finite_number(value) < 0):
                raise ToolValidationError(
                    f"zr 的 {field}={value!r} 须为 ≥0 的整数 / {field} must be a non-negative integer.",
                    code="tool.predictive_invalid_option",
                    details={"tool": "zr", "field": field, "value": value},
                )
        if not base_point or base_point == "Pars Fortuna" or payload.get("startSign"):
            return payload
        effective = dict(payload)
        if base_point in _ptext.LIST_SIGNS:
            effective["startSign"] = base_point
            return effective
        natal_payload = {**payload, "predictive": 0}
        for key in ("datetime", "dirZone", "dirLat", "dirLon", "startSign", "stopLevelIdx"):
            natal_payload.pop(key, None)
        natal = self._call_remote("/chart", natal_payload)
        obj = _get_chart_object(natal, base_point) if isinstance(natal, dict) else None
        sign = obj.get("sign") if isinstance(obj, dict) else None
        if sign not in _ptext.LIST_SIGNS:
            raise ToolValidationError(
                f"zr 基点 {base_point} 在本命盘上取不到所在星座 / base point {base_point} not found on the natal chart.",
                code="tool.zr_invalid_base_point",
                details={"basePoint": base_point},
            )
        effective["startSign"] = sign
        return effective

    def _pdchart_default_datetime(self, payload: dict[str, Any]) -> tuple[str, str]:
        """上游 AstroPrimaryDirectionChart.js:485 defaultPdChartDateTime：首条（过滤后）主限行的「日期」列，
        按 UTC 墙钟解释（dirZone='+00:00'）；取不到行 → 出生次日同一墙钟挂 +00:00。"""
        chart_payload = {**payload, "predictive": 1, "includePrimaryDirection": 1}
        for key in ("datetime", "dirZone", "dirLat", "dirLon"):
            chart_payload.pop(key, None)
        rows: Any = []
        params: dict[str, Any] = {}
        try:
            chart = self._call_remote("/chart", chart_payload)
            predictives = chart.get("predictives") if isinstance(chart.get("predictives"), dict) else {}
            rows = predictives.get("primaryDirection") or []
            params = chart.get("params") if isinstance(chart.get("params"), dict) else {}
        except HorosaSkillError as exc:
            _degrade("pdchart default datetime: primary-direction table fetch failed, using birth+1d: %s", exc)
        # v3.13.0 defaultPdChartDateTime 按 pdDisplayMethod 过滤（弧算法选 Horosa原方法 → 不按 core 白名单滤行）。
        pd_method = _pd_display_method(
            payload.get("pdMethod") or params.get("pdMethod"), payload.get("pdProjection") or params.get("pdProjection")
        )
        show_bounds = payload.get("showPdBounds") if payload.get("showPdBounds") is not None else params.get("showPdBounds")
        for row in _pd_display_rows(rows, pd_method, show_bounds):
            date_text = f"{row[4] if len(row) > 4 and row[4] else ''}".strip()
            if date_text:
                return date_text, _PD_DISPLAY_ZONE
        # 出生次日：上游 buildBirthDateTime → DateTime.addDate(1)（DateTime 按民用历拆日：1582 以前儒略历、公元前历史纪年）。
        nxt = _civil_shift_moment(f"{payload.get('date') or ''} {payload.get('time') or ''}".strip(), 86400000)
        if not nxt:
            raise ToolValidationError(
                "pdchart 缺目标时刻且无法解析出生时刻 / pdchart needs a datetime (birth date/time unparseable).",
                code="tool.pdchart_invalid_datetime",
                details={"date": payload.get("date"), "time": payload.get("time")},
            )
        return nxt, _PD_DISPLAY_ZONE

    def _attach_predictive_chart_context(self, tool_name: str, payload: dict[str, Any], response: dict[str, Any]) -> dict[str, Any]:
        # planetaryarc 同属「本命 ↔ 时段两盘对照」形态（上游 preset 也列 [本命盘配置]/[时段盘配置]/[相位]），
        # 但 /predict/planetaryarc 只回时段盘 → 同样需要补拉本命盘。
        if tool_name not in {"solarreturn", "lunarreturn", "solararc", "givenyear", "profection", "pd", "pdchart", "zr", "planetaryarc", "vedicprog", "jaynesprog"}:
            return response
        enriched = dict(response)
        if "params" not in enriched:
            enriched["params"] = {
                **payload,
                "birth": f"{payload.get('date', '—')} {payload.get('time', '—')}",
            }
        # 太阳弧后端自带的 natalChart 里阿拉伯点已被推过，也没有昼夜；上游的 [本命盘配置] 一律用本命 /chart。
        if tool_name == "solararc" or not any(key in enriched for key in ("natalChart", "birthChart", "baseChart")):
            natal_payload = {**payload, "predictive": 0}
            # 上游取本命盘恒带 strongRecption，缺省 0；不带则后端按严格算，[本命盘配置]「信息」里的接纳 / 互融会少几条。
            if natal_payload.get("strongRecption") is None:
                natal_payload["strongRecption"] = 0
            natal_payload.pop("datetime", None)
            natal_payload.pop("dirZone", None)
            natal_payload.pop("dirLat", None)
            natal_payload.pop("dirLon", None)
            # 辅助本命盘 fetch 失败不得清空已算好的推运结果 → 与其余 _attach_* 一致的优雅降级。
            try:
                enriched["natalChart"] = self._call_remote("/chart", natal_payload)
            except HorosaSkillError as exc:
                _degrade("predictive natal chart fetch failed (tool=%s): %s", tool_name, exc)
        return enriched

    # [寿命格局] 取主法（上游 AstroLifespan.js:14-18 METHODS）。
    _LIFESPAN_METHODS = ("ptolemy", "alcabitius", "dorotheus")

    def _attach_natal_extras(
        self, tool_name: str, response_data: dict[str, Any], payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        # v2.4.0 西占: enrich the astrochart (and mundane) export with 12分度 / 主宰星链 / 寿命格局.
        # These are computed by the vendored JS astroextra formatter (Ptolemy hyleg engine) from the
        # chart object. Only `chart` (astrochart) and `mundane` carry them in 星阙; never fail the
        # chart if the enrichment errors.
        # 上游 v50 给整个 chart 家族（含 13 宫/希腊化/衍生盘）都出 12分度/主宰星链/寿命格局，
        # 不只本命与世俗盘——门控放开到 astrochart_like 家族，段随之进导出。
        if tool_name not in {"chart", "mundane", "chart13", "chart12", "hellen_chart", "harmonic", "draconic", "relocation", "transformchart"}:
            return response_data
        if not isinstance(response_data, dict) or not _is_astro_chart_payload(response_data):
            return response_data
        sections: dict[str, str] = {}
        # 取主法随调用方（上游读 localStorage horosa.lifespan.method，缺省 ptolemy）；太阳三态阈值由 JS 侧从
        # 本盘 params 回显读取（cazimiOrb/combustOrb/underBeamsOrb，上游 astroAiSnapshot.js:1127-1132 同源）。
        lifespan_method = (payload or {}).get("lifespanMethod")
        if lifespan_method is not None:
            _require_option(lifespan_method, self._LIFESPAN_METHODS, field="lifespanMethod", tool=tool_name)
        options = {"lifespanMethod": lifespan_method} if lifespan_method else {}
        try:
            js = self.js_client.run("astroextra", {"chart": response_data, "options": options})
            extras_data = js.get("data") if isinstance(js, dict) else None
            if isinstance(extras_data, dict):
                sections = _build_natal_extra_sections(extras_data)
        except Exception as exc:  # noqa: BLE001 — 富化失败不许影响主盘；此前裸 pass 连日志都没有
            _degrade("astro natal extras (12分度/主宰星链/寿命格局) build failed: %s", exc)
        # 恒挂（JS 失败时为空 dict）：它同时是「本盘属西占 chart 家族」的标记——[主宰星链] 尾部的整宫制宫主表与
        # [分宫制宫神星表]（v57，astro_rulers.py 纯 Python 单源）在快照构建时据此照出，不随 JS 富化成败丢失。
        enriched = dict(response_data)
        enriched["_natalExtras"] = sections
        return enriched

    # [古典·显赫计分] 主宰光体判定项（上游 astroAiSnapshot.js:1716-1726 predOpts）：四键读全局仓（headless = 请求顶层），
    # 界系/双子界序/自定义界表随盘 fields。
    _EMINENCE_KEYS = (
        "busyPlaces", "dynamicalDivisions", "domicileMasterMethod", "rayWeighting",
        "termsVariant", "geminiBoundEmended", "customTermsDay", "customTermsNight",
    )

    def _attach_classical_derived(
        self, tool_name: str, response_data: dict[str, Any], payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """古典衍化四段（上游 v3.9.2）：仅本命 astrochart 挂载。

        上游 opt-in 语义（astroAiSnapshot.js:1550）：只有本命 astro 快照路径传 classicalDerived，
        germany/mundane/indiachart 等嵌套消费方缺省 falsy = 零输出——skill 同口径，只 gate `chart`。
        计算走 vendored `astroClassicalDerived.js`（与上游四组件同引），JS 失败优雅降级不产段
        （条件段双登记，缺席不算漏）。
        """
        if tool_name != "chart":
            return response_data
        if not isinstance(response_data, dict) or not _is_astro_chart_payload(response_data):
            return response_data
        eminence = {k: (payload or {})[k] for k in self._EMINENCE_KEYS if (payload or {}).get(k) not in (None, "")}
        try:
            js = self.js_client.run("classical_derived", {"chart": response_data, "eminence": eminence})
            invalid = js.get("invalid") if isinstance(js, dict) else None
            if invalid:
                parts = [f"{i.get('key')}={i.get('value')!r}（可选：{'/'.join(str(a) for a in (i.get('allowed') or []))}）" for i in invalid if isinstance(i, dict)]
                raise ToolValidationError(
                    bilingual(f"显赫计分口径取值无效：{'；'.join(parts)}。", f"eminence setting(s) invalid: {'; '.join(parts)}."),
                    code="tool.chart_invalid_setting",
                    details={"invalid": invalid},
                )
            text = js.get("snapshot_text") if isinstance(js, dict) else ""
            if isinstance(text, str) and text.strip():
                sections: dict[str, str] = {}
                for block in text.split("\n\n"):
                    lines = block.strip().splitlines()
                    if lines and lines[0].startswith("[") and lines[0].endswith("]"):
                        sections[lines[0][1:-1]] = "\n".join(lines[1:]).strip()
                if sections:
                    enriched = dict(response_data)
                    enriched["_classicalDerived"] = sections
                    return enriched
        except ToolValidationError:
            raise
        except Exception as exc:  # noqa: BLE001 - enrichment must never fail the chart, but say so
            _degrade("classical derived sections failed: %s", exc)
        return response_data

    def _attach_jyotish_sections(
        self, tool_name: str, response_data: dict[str, Any], payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """印占 Jyotish 派生段 (星阙 v3.6.0 印占大扩容)。

        后端 `/india/chart` 本就返回整棵 `jyotish` 树（panchanga / jaimini / kp / shadbala / dasha /
        ashtakavarga … 30 个子树），星阙前端用一个纯格式化函数把它铺成 50+ 个具名段——skill 此前只登记
        了 11 段，其余全被丢弃。这里复用逐字 vendor 的同一个 builder（`horosa-core-js` 的
        `india_jyotish` 工具），保持与桌面端逐字同源。与其他 `_attach_*` 同款：gated + 优雅降级，
        任何失败都只是这些段不出，绝不带崩排盘本身。
        """
        if tool_name != "india_chart":
            return response_data
        if not isinstance(response_data, dict) or not response_data.get("jyotish"):
            return response_data
        src = payload or {}
        # [起盘信息] 口径行（上游 indiaCalibreLine(fields)，IndiaChart.js:1230-1241）的分宫制/岁差：取后端**实际用的**口径
        # （响应 params.hsys / params.ayanamsa = webindiasrv 按 indiaHsys→hsys、indiaAyanamsa→ayanamsa→siderealMode 解析后的值），
        # 与上游页面「请求即已归一」同一结果；缺回显时按同一取值序落请求值。
        echo = response_data.get("params") if isinstance(response_data.get("params"), dict) else {}
        req_hsys = src.get("indiaHsys") if src.get("indiaHsys") not in (None, "") else src.get("hsys", 0)
        req_ayan = src.get("indiaAyanamsa") or src.get("ayanamsa") or src.get("siderealMode") or "lahiri"
        calibre_overrides = {
            "indiaHsys": echo.get("hsys") if echo.get("hsys") not in (None, "") else req_hsys,
            "indiaAyanamsa": echo.get("ayanamsa") or req_ayan,
        }
        # [大运Dasha] 体系 + [起盘信息] 流派头行的页面口径（上游 fields：indiaDashaSystem / indiaSchool /
        # indiaDashaVariants + 出生时刻供扩展大运推日期）。chartnum = 所绘分盘：上游 buildIndiaSnapshotText(result, fields,
        # params.chartnum, hook)（IndiaChart.js:1348）据它印「当前分盘 / 分盘」两行；不传则恒为「命盘 / D1」。
        params = {
            "dashaSystem": src.get("dashaSystem"),
            "indiaSchool": src.get("indiaSchool"),
            "dashaVariants": src.get("dashaVariants"),
            "date": src.get("date"),
            "time": src.get("time"),
            "ad": src.get("ad", 1),
            "chartnum": src.get("chartnum"),
            "calibreOverrides": calibre_overrides,
        }
        # [穿界时刻]（v3.14.0）：先取 /astroextra/transitevents，响应连同所选三项交给同一次 JS 调用排版；取不到 = 这段不出（已降级可见）。
        transit = self._india_transit_entry(src, calibre_overrides["indiaAyanamsa"])
        if transit is not None:
            params["transit"] = transit
        try:
            # js_client 已解包 envelope 的 data，返回的就是 runner 的结果对象。
            js = self.js_client.run("india_jyotish", {"chart": response_data, "params": params})
            invalid = js.get("invalid") if isinstance(js, dict) else None
            if invalid:
                parts = [f"{i.get('key')}={i.get('value')!r}（可选：{'/'.join(i.get('allowed') or [])}）" for i in invalid if isinstance(i, dict)]
                raise ToolValidationError(
                    bilingual(f"印度律盘设置取值无效：{'；'.join(parts)}。", f"india_chart setting(s) invalid: {'; '.join(parts)}."),
                    code="tool.india_chart_invalid_setting",
                    details={"invalid": invalid},
                )
            if isinstance(js, dict):
                enriched = dict(response_data)
                sections = js.get("sections")
                if isinstance(sections, dict) and sections:
                    enriched["_jyotishSections"] = sections
                if isinstance(js.get("dashaLines"), list):
                    enriched["_indiaDashaLines"] = js.get("dashaLines")
                data_sections = js.get("dataSections")
                if isinstance(data_sections, dict) and data_sections:
                    enriched["_indiaDataSections"] = data_sections
                if isinstance(js.get("schoolLines"), list):
                    enriched["_indiaSchoolLines"] = js.get("schoolLines")
                if transit is not None:
                    transit_lines = js.get("transitLines")
                    if isinstance(transit_lines, list) and transit_lines:
                        enriched["_indiaTransitLines"] = transit_lines
                    else:
                        # 请求成功、排版却没出行（上游 buildTransitEventLines 对没有 rows 的回包返回 []）：说出来，不让这段静默缺席。
                        _degrade(
                            "india transit events: builder returned no lines for %s", {k: v for k, v in transit.items() if k != "result"},
                            note="印度律盘 [穿界时刻] 本次未产出（穿界表回包排不出行），其余段不受影响。",
                        )
                calibre_line = f"{js.get('calibreLine') or ''}".strip()
                if calibre_line:
                    enriched["_indiaCalibreLine"] = calibre_line
                    used = js.get("calibre") if isinstance(js.get("calibre"), dict) else {}
                    if f"{used.get('indiaHsys')}" != f"{calibre_overrides['indiaHsys']}" or f"{used.get('indiaAyanamsa')}" != f"{calibre_overrides['indiaAyanamsa']}":
                        # 上游 normalize* 认不出 → 口径行按缺省（整宫 / Lahiri）写，而后端按原值算：说出来，不让标注与实算静默分叉。
                        _degrade(
                            "india calibre line normalized %s -> %s", calibre_overrides, used,
                            note=(
                                f"印度律盘 [起盘信息] 口径行按上游词表归一为 分宫制 {used.get('indiaHsys')} / 岁差 {used.get('indiaAyanamsa')}，"
                                f"与后端实算口径 分宫制 {calibre_overrides['indiaHsys']} / 岁差 {calibre_overrides['indiaAyanamsa']} 不一致（该值不在上游可选表内）。"
                            ),
                        )
                return enriched
        except ToolValidationError:
            raise
        except Exception as exc:  # noqa: BLE001 — 富化失败不许影响主盘
            _degrade(
                "jyotish section build failed: %s", exc,
                note="印度律盘 Jyotish 派生段、[大运Dasha] 与 [起盘信息] 流派行 / 口径行本次未产出（JS 段 builder 失败），其余段不受影响。",
            )
        return response_data

    def _india_transit_entry(self, payload: dict[str, Any], ayanamsa: Any) -> dict[str, Any] | None:
        """[穿界时刻] 的取数（上游 v3.14.0 IndiaChart.js:1344-1396 indiaTransitEventParams + fetchIndiaTransitLinesHeadless）。

        请求体 = 本盘的 date / time / ad / zone / lat / lon / hsys（穿界表只用时区与岁差，时刻由起始日定）+ zodiacal 1 +
        siderealAyanamsa（本盘实际岁差）+ transitStart（过运日，缺省本盘时区的今天——与主盘请求的 transitDate 同一取法）+
        所选三项（缺省 = 上游 TRANSIT_DEFAULT_SELECTION：七星 · 入星座 · 90 天）。返回上游 buildTransitEventLines 要的 entry
        （{start, transitPlanet, transitKind, transitDays, ayanamsa, result}）；取不到 → None（降级可见，不静默）。
        """
        from horosa_skill.india_vocab import INDIA_TRANSIT_DEFAULTS, INDIA_TRANSIT_REQUEST_KEYS

        remote = _india_chart_remote_payload(payload)
        selection = {
            request_key: payload.get(field) if payload.get(field) not in (None, "") else INDIA_TRANSIT_DEFAULTS[field]
            for field, request_key in INDIA_TRANSIT_REQUEST_KEYS.items()
        }
        start = remote.get("transitDate")
        body = {
            **{k: remote.get(k) for k in ("date", "time", "ad", "zone", "lat", "lon") if remote.get(k) is not None},
            "hsys": remote.get("indiaHsys") if remote.get("indiaHsys") not in (None, "") else remote.get("hsys", 0),
            "zodiacal": 1,
            "siderealAyanamsa": ayanamsa,
            "transitStart": start,
            **selection,
        }
        try:
            result = self._call_remote("/astroextra/transitevents", body)
        except Exception as exc:  # noqa: BLE001 — 富化失败不许影响主盘，但要说出来
            _degrade(
                "india transit events fetch failed: %s", exc,
                note="印度律盘 [穿界时刻] 本次未产出（/astroextra/transitevents 取数失败），其余段不受影响。",
            )
            return None
        if not isinstance(result, dict) or not isinstance(result.get("rows"), list):
            # 上游页面同判（IndiaChart.js:1391 `!result || result.err || !Array.isArray(result.rows)` → 不出段）；这里多一句告警。
            _degrade(
                "india transit events returned an unexpected shape: %s", type(result).__name__,
                note="印度律盘 [穿界时刻] 本次未产出（/astroextra/transitevents 回包没有 rows），其余段不受影响。",
            )
            return None
        return {"start": start, **selection, "ayanamsa": ayanamsa, "result": result}

    def _attach_india_extra_vargas(
        self, tool_name: str, payload: dict[str, Any], response_data: dict[str, Any]
    ) -> dict[str, Any]:
        """[附加分盘]（上游 v3.11.0 #80，IndiaChart.js:1357-1476 buildIndiaSnapshotForFields 的 extraVargas 分支）。

        主盘之外再挂几张分盘（如婚姻 D9 + 子女 D7），每张只出「宫位宫头 + 星与虚点 + 行星」简表（整张分盘快照约
        2.6 万字，N 张全出会把预算吃穿）。归一（值域/去重/上限 4）后剔掉主盘自身（planIndiaExtraVargas），逐张另取
        /india/chart?chartnum=N（上游 fetchIndiaVargaBriefLines 同路），段内小标题 `── D9 合作 ──`。缺省不选 = 不发请求、不加段。
        """
        if tool_name != "india_chart" or not isinstance(response_data, dict):
            return response_data
        raw = payload.get("indiaExtraVargas")
        if raw in (None, "", [], ()):
            return response_data
        wanted, dropped = _normalize_india_extra_vargas(raw)
        if dropped:
            _degrade(
                "india extra vargas dropped invalid entries: %s", dropped,
                note=(
                    f"印度盘 [附加分盘]：已忽略无效/重复/超上限的分盘 {dropped}"
                    f"（可选 {'/'.join(str(n) for n, _ in _INDIA_MOUNT_VARGA_OPTIONS if n > 1)}，最多 {_INDIA_MOUNT_EXTRA_VARGA_MAX} 张）。"
                ),
            )
        try:
            main = int(payload.get("chartnum") or 1)
        except (TypeError, ValueError):
            main = 1
        main = main if main > 0 else 1
        extras = [n for n in wanted if n != main]
        if not extras:
            return response_data
        base_remote = {
            k: v for k, v in _india_chart_remote_payload(payload).items() if k not in ("chartnum", "tripataki")
        }
        extra_lines: list[str] = []
        for chartnum in extras:
            try:
                varga = self._call_remote("/india/chart", {**base_remote, "chartnum": chartnum})
            except Exception as exc:  # noqa: BLE001 — 单张附加分盘失败不许带崩主盘
                _degrade(
                    "india extra varga D%s fetch failed: %s", chartnum, exc,
                    note=f"印度盘 [附加分盘] D{chartnum} 本次未能取到（其余分盘与主盘不受影响）。",
                )
                continue
            if not isinstance(varga, dict) or not _is_astro_chart_payload(varga):
                _degrade(
                    "india extra varga D%s returned no chart", chartnum,
                    note=f"印度盘 [附加分盘] D{chartnum} 后端未返回盘面，已跳过。",
                )
                continue
            # 上游 pickIndiaVargaBriefLines：只挑该分盘自己的 宫位宫头 + 星与虚点 + 行星 三段正文（trimEnd + 去空行）。
            body = [
                line.rstrip()
                for block in (
                    _build_house_cusp_lines(varga),
                    _build_star_and_lot_position_lines(varga),
                    _build_planet_section(varga),
                )
                for line in "\n".join(f"{item}" for item in (block or [])).split("\n")
                if line.strip()
            ]
            if body:
                extra_lines.append(f"── {_india_mount_varga_label(chartnum)} ──")
                extra_lines.extend(body)
        if not extra_lines:
            return response_data
        enriched = dict(response_data)
        # 上游 ensureSection：首行说明 + 各张简表（ensureSection 会滤掉空行，故各张之间无空行）。
        enriched["_indiaExtraVargas"] = "\n".join(
            ["以下为主盘之外另挂的分盘,只列该分盘的宫头与星曜落宫(大运/瑜伽/相位等仍以主盘段为准)。", *extra_lines]
        )
        return enriched

    # 哪些工具挂 [埃及历] / 吃古典派生分析，见 engine.registry.ASTRO_CHART_FAMILY_TOOLS / CLASSICAL_ANALYSIS_TOOLS。
    _CLASSICAL_ANALYSIS_TOOLS = CLASSICAL_ANALYSIS_TOOLS

    def _attach_classical_analysis(self, tool_name: str, payload: dict[str, Any], response_data: dict[str, Any]) -> dict[str, Any]:
        if tool_name not in ASTRO_CHART_FAMILY_TOOLS:
            return response_data
        if not isinstance(response_data, dict) or not _is_astro_chart_payload(response_data):
            return response_data
        # [埃及历] 只吃本盘（上游 astroAiSnapshot.js:1731 buildEgyptSectionLines(chartObj, …)，与 /astroextra/analysis 无关）：
        # 先于、且独立于 analysis 拉取挂上——analysis 缺参 / 失败只少 [古典格局]，不再连带 [埃及历]。
        response_data = self._attach_egypt(response_data, payload)
        if tool_name not in self._CLASSICAL_ANALYSIS_TOOLS:
            return response_data
        # 重置盘：[古典格局] 按重置后的地点算（上游 v3.14.0 AstroRelocationLab.relocClassicalBody = { _v, ...relocParams, 恒星轨 }）。
        payload = self._derived_section_params(tool_name, payload, response_data)
        for key in ("date", "zone", "lat", "lon"):
            if not payload.get(key):
                return response_data
        try:
            analysis = self._call_remote(
                "/astroextra/analysis",
                {
                    # 缓存代次盐，与上游 aiExport.js / AstroHelper.java 同值：后端 paramhash 磁盘缓存不区分
                    # 「古典口径进入临界区之前/之后」算出的结果，不带盐的请求会命中旧代次的缓存条目。
                    "_v": "cls1",
                    "date": payload.get("date"),
                    "time": payload.get("time"),
                    "zone": payload.get("zone"),
                    "lat": payload.get("lat"),
                    "lon": payload.get("lon"),
                    "gpsLat": payload.get("gpsLat"),
                    "gpsLon": payload.get("gpsLon"),
                    "ad": payload.get("ad", 1),
                    "hsys": payload.get("hsys"),
                    "zodiacal": payload.get("zodiacal"),
                    "siderealAyanamsa": payload.get("siderealAyanamsa"),
                    # 上游请求体是 `{...chartObj.params}`：/chart 回显的整套盘参数，含这张盘的非缺省古典口径（界系 / 三分 /
                    # 交点 / 容许度体系 / 点度计数…，后端 analyze_chart 按它们算）。此前只转发上面十来个键，用户改了口径
                    # 主盘照改、[古典格局] 却仍按缺省口径算（审计 C-01 附注；westNodeType / termsVariant / orbSystem 等实测改结果）。
                    **classical_backend_overrides_from_fields(payload),
                    **_chart_orb_overrides(payload),
                    # [M-1][Q-340/T-321]（上游 aiExport.js:6742 fixedStarOrbParamsFor）：恒星轨随盘（此前硬编 1°，
                    # 用户给了 starOrb/starOrbMode 时 [古典格局] 的恒星命中与主盘口径分叉）。
                    **_fixed_star_orb_params(payload),
                },
            )
            if isinstance(analysis, dict) and analysis:
                enriched = dict(response_data)
                enriched["_classicalAnalysis"] = analysis
                return enriched
        except ToolValidationError:
            raise
        except Exception as exc:
            _degrade("classical /astroextra/analysis failed (tool=%s): %s", tool_name, exc)
        return response_data

    @staticmethod
    def _derived_section_params(tool_name: str, payload: dict[str, Any], response_data: dict[str, Any]) -> dict[str, Any]:
        """[古典格局] / [盘面细节] 的请求按哪个地点算。

        重置盘 = 重置后的地点（上游 v3.14.0 AstroRelocationLab.js relocParams：`{ ...chartParams(本命盘), lat: 重置纬, lon: 重置经 }`——
        出生时刻不变，只换经纬；宫位、地平高度、世俗位置、角宫 / 地平上下都随地点变）。重置经纬取后端 /astroextra/relocation 的
        回显（`relocLat` / `relocLon`：它就是这张重置盘实际用的地点，缺省回退出生地），与重置盘本体同一地点。chartParams 不带
        gpsLat / gpsLon（那是出生地的十进制坐标），一并剔掉。其余工具原样返回。"""
        if tool_name != "relocation":
            return payload
        out = {k: v for k, v in payload.items() if k not in ("relocLat", "relocLon", "gpsLat", "gpsLon")}
        for key, echo in (("lat", "relocLat"), ("lon", "relocLon")):
            place = response_data.get(echo) if isinstance(response_data, dict) else None
            if place in (None, ""):
                place = payload.get(echo)
            if place not in (None, ""):
                out[key] = place
        return out

    # [盘面细节] 请求体不带的键：五项口径在请求体里另有键名（chartDetailRequestFields），「当前表」不进请求体；闸门 / 备注 / 知识库点名
    # 是 skill 自己的键。其余照 /chart 的请求体原样带（上游导出 = `{ ...chartObj.params, …口径 }`、挂载 = `{ ...fieldParams(fields), …口径 }`）。
    _CHART_DETAILS_DROP_KEYS = frozenset({
        "detailFaces", "detailVariant", "detailLunar", "detailMundo", "detailMidpoint", "detailTable", "detailFullTables",
        "agent_confirmed_settings", "defaults_accepted", "clarification_notes", "knowledge", "profile",
        "includePrimaryDirection",
    })

    def _attach_chart_details(self, tool_name: str, payload: dict[str, Any], response_data: dict[str, Any]) -> dict[str, Any]:
        """[盘面细节]（上游 v3.14.0 / 导出 v61）：占星右栏「细节」页签 30 张表的结论摘要。

        后端 `/astroextra/chartdetails` 一次算全 30 张（astrostudy/chart_details.py，按本命参数、回归黄道），vendored 上游
        `utils/chartDetails.js::buildChartDetailsText` 排成一段正文（JS 工具 chart_details）。上游的两条无头路径同形：导出
        pipeline.js fetchChartDetailsSectionForExport、挂载 sourceContext.js fetchChartDetailsSection——「失败不影响主体快照」，
        本仓同（段不出 + warnings），但口径不许静默走样：
          · 五项口径在 schema 层已读成规范值；请求体键由 `chart_detail_request_fields` 给，JS 用 vendored 原函数重算一份，
            两边不一致 → tool.chart_details_request_mismatch（手抄的映射漂了，后端照样算出一张「合理」的表）；
          · 后端对认不出的口径值静默回缺省、并在结果里回显实际用的那一档 → 回显与所求不符 → tool.chart_details_setting_mismatch。
        `data.chart_details` = 实际口径 + 调用方点名的表的后端原值（`detailTable`，缺省上游「当前表」缺省 topics）。
        """
        if tool_name not in CHART_DETAILS_TOOLS:
            return response_data
        if not isinstance(response_data, dict) or not _is_astro_chart_payload(response_data):
            return response_data
        params = self._derived_section_params(tool_name, payload, response_data)
        # 上游两条路径的同一道门（pipeline.js:483 / sourceContext.js:222）：缺 date / zone / lat / lon 不发请求。
        if not params.get("date") or not params.get("zone") or params.get("lat") in (None, "") or params.get("lon") in (None, ""):
            return response_data
        from horosa_skill.western_vocab import (
            CHART_DETAIL_DEFAULTS,
            CHART_DETAIL_ECHO_PATHS,
            chart_detail_request_fields,
        )

        settings = {name: payload.get(name) for name in CHART_DETAIL_ECHO_PATHS if payload.get(name) not in (None, "")}
        tables = payload.get("detailTable") or [CHART_DETAIL_DEFAULTS["detailTable"]]
        tables = [tables] if isinstance(tables, str) else list(tables)
        request_fields = chart_detail_request_fields(settings)
        body = {k: v for k, v in params.items() if v is not None and k not in self._CHART_DETAILS_DROP_KEYS}
        body["predictive"] = 0   # 细节各表不读推运数据；后端 base_params 缺省同为 False
        body.update(request_fields)
        # 「受孕期」从**今天**起算一年（chart_details.fertility_dates(frame['jd'], frame['targetJd'])）：上游请求不带目标时刻，
        # 后端自取 time.time()。本仓把同一个「此刻」显式下发（盘时区钟面；后端 `Datetime(targetDate, targetTime, zone)`，
        # 上游自己的全表金标也是这样钉的：astropy/tests/test_chart_details.py `targetDate='2026/01/01'`）——语义不变，
        # 好处是这张表按哪一刻起算可回显（data.chart_details.fertility_from + 技法卡），冻结时钟即可逐值复现。
        if body.get("targetDate") in (None, ""):
            now = _now_for_chart(body.get("zone"))
            body["targetDate"], body["targetTime"] = now.strftime("%Y/%m/%d"), now.strftime("%H:%M:%S")
        fertility_from = f"{body['targetDate']} {body.get('targetTime') or '12:00:00'}".replace("/", "-")
        try:
            result = self._call_remote("/astroextra/chartdetails", body)
            js = self.js_client.run("chart_details", {"result": result, "settings": settings, "tables": tables})
        except ToolValidationError:
            raise
        except Exception as exc:  # noqa: BLE001 — 上游同：盘面细节段失败不影响主体快照（段不出，说出来）
            _degrade(
                "chart details (/astroextra/chartdetails) failed (tool=%s): %s", tool_name, exc,
                note=f"[盘面细节] 本次未产出（{type(exc).__name__}: {exc}）；盘面其余段不受影响。",
            )
            return response_data
        js = js if isinstance(js, dict) else {}
        if js.get("invalid"):
            parts = [f"{i.get('key')}={i.get('value')!r}（可选：{'/'.join(str(a) for a in (i.get('allowed') or []))}）" for i in js["invalid"] if isinstance(i, dict)]
            raise ToolValidationError(
                bilingual(f"盘面细节口径取值无效：{'；'.join(parts)}。", f"chart-details setting(s) invalid: {'; '.join(parts)}."),
                code="tool.chart_details_invalid_setting",
                details={"invalid": js["invalid"]},
            )
        if js.get("request_fields") != request_fields:
            raise ToolTransportError(
                bilingual(
                    "盘面细节：发给后端的口径键与上游 chartDetailRequestFields 算出的不一致（本仓的映射落后于上游）。",
                    "chart details: the request fields sent differ from upstream chartDetailRequestFields (the skill's mapping is stale).",
                ),
                code="tool.chart_details_request_mismatch",
                details={"sent": request_fields, "upstream": js.get("request_fields"), "settings": settings},
            )
        text = f"{js.get('text') or ''}".strip()
        if not text:
            _degrade(
                "chart details returned no usable result (tool=%s): %s", tool_name, js.get("error"),
                note="[盘面细节] 本次未产出（后端 /astroextra/chartdetails 没有回细节表）；盘面其余段不受影响。",
            )
            return response_data
        effective = js.get("settings") if isinstance(js.get("settings"), dict) else {}
        applied: dict[str, Any] = {}
        not_applied: list[dict[str, Any]] = []
        for name, path in CHART_DETAIL_ECHO_PATHS.items():
            node: Any = result
            for part in path:
                node = node.get(part) if isinstance(node, dict) else None
            applied[name] = node
            wanted = effective.get(name)
            if node is not None and wanted is not None and node != wanted:
                not_applied.append({"key": name, "asked": wanted, "applied": node})
        if not_applied:
            parts = [f"{i['key']}：要的是 {i['asked']!r}，后端按 {i['applied']!r} 算" for i in not_applied]
            raise ToolTransportError(
                bilingual(f"盘面细节：后端没有按所给口径算（{'；'.join(parts)}）。", f"chart details: the backend did not apply the requested setting(s): {not_applied}."),
                code="tool.chart_details_setting_mismatch",
                details={"not_applied": not_applied, "endpoint": "/astroextra/chartdetails"},
            )
        # 按表取全表（v3.15.0 挂载 detailFullTables）：点名的表跑上游 chartDetailTablesText.buildChartDetailFullTables（细节页 tableOf
        # 同一份列定义，React 树 → Markdown；同报告盘图 bundle 的 app-text 通道），接在摘要后空一行（上游 [summary, full].join('\n\n')）。
        full_keys = payload.get("detailFullTables") or []
        full_keys = [full_keys] if isinstance(full_keys, str) else list(full_keys)
        if full_keys:
            runs = self.js_client.run_app_texts(
                [{"name": "chart_detail_full", "args": {"result": result, "tables": full_keys, "settings": settings}}]
            )
            full = runs[0] if isinstance(runs, list) and runs else None
            if isinstance(full, dict) and full.get("ok") and f"{full.get('value') or ''}".strip():
                full_text = f"{full.get('value')}".strip()
                text = f"{text}\n\n{full_text}"
            else:
                _degrade(
                    "chart details full tables unavailable (tool=%s): %s", tool_name, (full or {}).get("error") if isinstance(full, dict) else "no bundle",
                    note=f"[盘面细节] 点名的全表（{'、'.join(full_keys)}）本次未产出（上游表格代码不可用）；摘要照常。",
                )
        enriched = dict(response_data)
        enriched["_chartDetails"] = text
        enriched["chart_details"] = {
            "settings": applied,
            "computed_at": {"lat": params.get("lat"), "lon": params.get("lon")},
            "fertility_from": fertility_from,
            "tables": js.get("tables") if isinstance(js.get("tables"), dict) else {},
        }
        # 随调用时刻变化的口径要回显（AGENTS §9：不回显就无从解释「同样输入过几天结果为何变」）。
        enriched["settings_applied"] = {
            **(response_data.get("settings_applied") if isinstance(response_data.get("settings_applied"), dict) else {}),
            "detailFertilityFrom": {"label": "盘面细节·受孕期起算时刻（此刻：随调用时刻变化）", "value": fertility_from},
        }
        return enriched

    _EGYPT_AXIS_KEYS = EGYPT_AXIS_KEYS

    def _build_egypt_section(self, chart: dict[str, Any], payload: dict[str, Any] | None = None) -> str:
        """[埃及历] 独立段：各点落旬 / 上升旬详情 / 埃及民用历 + Sothic。

        上游把埃及历**同时**写在两处：`古典格局` 段里一行摘要（天狼偕日升/岁年/上升旬，来自 /astroextra/analysis），以及
        这个逐点铺开的独立段（`aiExport.js` 的 preset 里 astrochart 与 5 个衍生盘键都列了它）。两处并存是上游原样。

        🔴 本段**只吃本盘**：上游唯一调用点 astroAiSnapshot.js:1731 `buildEgyptSectionLines(chartObj, …)` 传的是 /chart 结果，
        其中没有 `egyptianCalendar`（该字段只在 /astroextra/analysis）——页面 AstroEgypt 组件另拉 extra 浅合并只供 UI 渲染，
        不进快照。故上游 [埃及历] 恒无「天狼偕日升」行（那一行在 [古典格局] 的「埃及历：」摘要里）。本仓此前把 analysis 的
        egyptianCalendar 并进盘对象，多出一行上游没有的正文；wave 3b 起与上游同形。失败只是本段不出（进 warnings）。
        """
        try:
            chart_obj = {k: v for k, v in chart.items() if k != "egyptianCalendar"}
            # 流派口径：随盘键 egypt_* → egyptSchoolFromFields（上游 astroAiSnapshot.js:1733 优先读 fields，缺键回全局=默认档）。
            egypt_fields = {k: {"value": (payload or {})[k]} for k in self._EGYPT_AXIS_KEYS if (payload or {}).get(k) not in (None, "")}
            js = self.js_client.run("egypt_section", {"chart": chart_obj, "fields": egypt_fields})
            invalid = js.get("invalid") if isinstance(js, dict) else None
            if invalid:
                parts = [f"{i.get('key')}={i.get('value')!r}（可选：{'/'.join(str(a) for a in (i.get('allowed') or []))}）" for i in invalid if isinstance(i, dict)]
                raise ToolValidationError(
                    bilingual(f"埃及历流派口径取值无效：{'；'.join(parts)}。", f"egypt school setting(s) invalid: {'; '.join(parts)}."),
                    code="tool.egypt_invalid_setting",
                    details={"invalid": invalid},
                )
            text = js.get("text") if isinstance(js, dict) else None
            return f"{text}".strip() if text else ""
        except ToolValidationError:
            raise
        except Exception as exc:  # noqa: BLE001 — 富化失败不许影响主盘
            _degrade("egypt section build failed: %s", exc)
            return ""

    def _attach_relative_score(
        self, tool_name: str, input_normalized: dict[str, Any], response_data: dict[str, Any]
    ) -> dict[str, Any]:
        # 合盘关系量化：/modern/relative 出比较盘后，另调 /astroextra/relative 取契合分数 +
        # 顺畅/张力连接（同 inner/outer），挂到 _relativeScore 供 [关系量化]/[顺畅连接]/[张力连接] 段。
        # 打分失败不阻塞既有比较盘段（优雅降级）。
        if tool_name != "relative" or not isinstance(response_data, dict):
            return response_data
        inner = input_normalized.get("inner")
        outer = input_normalized.get("outer")
        if not isinstance(inner, dict) or not isinstance(outer, dict):
            return response_data
        try:
            score = self._call_remote(
                "/astroextra/relative",
                {
                    "inner": inner,
                    "outer": outer,
                    "hsys": input_normalized.get("hsys", 1),  # 缺省随 RelativeInput（无头 aiAnalysisContext.js:1228 ?? 1）
                    "zodiacal": input_normalized.get("zodiacal", 0),
                    "siderealAyanamsa": input_normalized.get("siderealAyanamsa") or "",
                    # 上游 v3.14.0（pair.js fetchScore `...chartOrbOverridesFromPlain(cal.classical)`；后端 build_relative_score 把
                    # orbs / orbScale 灌进两盘）：关系量化与比较盘用同一把尺——此前只有比较盘随倍率变，分数与连接表恒按 1°。
                    **_chart_orb_overrides(input_normalized),
                },
            )
        except Exception as exc:  # noqa: BLE001 - degrade to no-score, keep comparison chart
            _degrade("relative score failed: %s", exc)
            return response_data
        if isinstance(score, dict) and score.get("score") is not None:
            enriched = dict(response_data)
            # 只留渲染三段所需字段，剥离 raw（整份 ChartComp）避免臃肿 envelope.data。
            enriched["_relativeScore"] = {
                "score": score.get("score"),
                "highlights": score.get("highlights"),
                "challenges": score.get("challenges"),
            }
            return enriched
        return response_data

    def _attach_relative_ashtakoota(
        self, tool_name: str, input_normalized: dict[str, Any], response_data: dict[str, Any]
    ) -> dict[str, Any]:
        """合盘 [八重合]（Ashtakoota，上游 v3.14.0 utils/aiAnalysisContext/pair.js:186-195 fetchAshtakoota 无头路径）。

        两人的恒星黄道月亮宿 / 月亮座配八项分（满分 36）。请求 = {inner, outer, siderealAyanamsa, maleSide}；男方：显式
        `ashtakootaMaleSide`（= 上游合盘页的「男方」下拉）优先，否则按两人的 gender 交上游 maleSideOf（都不明或同性 → 星盘 A）。
        正文由上游 buildAshtakootaLines 排。取不到 / 排不出 = 这段不出（降级可见），既有比较盘段照出。
        """
        if tool_name != "relative" or not isinstance(response_data, dict):
            return response_data
        inner = input_normalized.get("inner")
        outer = input_normalized.get("outer")
        if not isinstance(inner, dict) or not isinstance(outer, dict):
            return response_data
        note = "合盘 [八重合] 本次未产出（{why}），其余段不受影响。"
        try:
            male_side = input_normalized.get("ashtakootaMaleSide")
            if male_side not in ("inner", "outer"):
                side = self.js_client.run(
                    "india_tables",
                    {"action": "ashtakoota_side", "genderInner": inner.get("gender"), "genderOuter": outer.get("gender")},
                )
                male_side = side.get("maleSide") if isinstance(side, dict) else None
                if male_side not in ("inner", "outer"):
                    _degrade("relative ashtakoota: maleSideOf returned %r", male_side, note=note.format(why="定不出男方"))
                    return response_data
            result = self._call_remote(
                "/astroextra/ashtakoota",
                {"inner": inner, "outer": outer, "siderealAyanamsa": input_normalized.get("siderealAyanamsa") or "", "maleSide": male_side},
            )
            if not isinstance(result, dict) or not isinstance(result.get("rows"), list):
                _degrade("relative ashtakoota returned an unexpected shape: %s", type(result).__name__,
                         note=note.format(why="/astroextra/ashtakoota 回包没有 rows"))
                return response_data
            js = self.js_client.run("india_tables", {"action": "ashtakoota", "result": result})
            lines = js.get("lines") if isinstance(js, dict) else None
            if not isinstance(lines, list) or not lines:
                _degrade("relative ashtakoota: builder returned no lines", note=note.format(why="八重合回包排不出行"))
                return response_data
        except Exception as exc:  # noqa: BLE001 - degrade to no-ashtakoota, keep comparison chart
            _degrade("relative ashtakoota failed: %s", exc, note=note.format(why="/astroextra/ashtakoota 取数或排版失败"))
            return response_data
        enriched = dict(response_data)
        enriched["_relativeAshtakootaLines"] = [f"{line}" for line in lines]
        # 结构化结果（八项分 / 合计 / Dosha / 男方）原样留给调用方；正文只用上面的行。
        enriched["_relativeAshtakoota"] = result
        return enriched

    def _attach_egypt(self, chart: dict[str, Any], payload: dict[str, Any] | None = None) -> dict[str, Any]:
        egypt = self._build_egypt_section(chart, payload)
        return {**chart, "_egyptSection": egypt} if egypt else chart

    def _enrich_embedded_astro_charts(self, charts: dict[str, Any]) -> dict[str, Any]:
        """嵌入整盘（relative 比较盘 A/B、jieqi 分至盘）的富化 = 上游 buildAstroSnapshotContent 对任意盘本地算的几段：
        12分度 / 主宰星链链行 / 寿命格局（JS astroextra）+ 埃及历（JS egypt_section，只吃本盘，与主盘同口径）。
        失败只是对应段不出（`_degrade` 进 warnings），
        [主宰星链] 尾部整宫制宫主表与 [分宫制宫神星表] 是纯 Python，照出。不是星盘的项原样留着。
        """
        steps = [lambda chart: self._attach_natal_extras("chart", chart), self._attach_egypt]
        names = [name for name, chart in charts.items() if isinstance(chart, dict) and _is_astro_chart_payload(chart)]
        enriched = in_parallel([lambda chart=charts[name]: attach_together(chart, steps) for name in names])
        return {**charts, **dict(zip(names, enriched))}

    def _attach_relative_comp_charts(self, tool_name: str, input_normalized: dict[str, Any], response_data: dict[str, Any]) -> dict[str, Any]:
        """合盘各页签嵌入的无头整盘富化（12分度/主宰星链链行/寿命格局/埃及历，见 `_enrich_embedded_astro_charts`）：
        比较盘/影响盘/马克斯盘 = inner/outer 两盘（[比较盘-星盘A/B]、[影响图盘-星盘A/B]）；组合盘/时空中点盘 = 响应盘本身
        （[合成图盘]/[时空中点·合成图盘]）。上游这几段都是 buildAstroSnapshotContent 全口径（AstroRelative.js:168-206）。"""
        if tool_name != "relative" or not isinstance(response_data, dict):
            return response_data
        tab = _RELATIVE_TAB_BY_CODE.get(f"{input_normalized.get('relative', 0)}", "Comp")
        if tab in ("Composite", "TimeSpace"):
            return self._enrich_embedded_astro_charts({"chart": response_data})["chart"]
        return {**response_data, **self._enrich_embedded_astro_charts({key: response_data[key] for key in ("inner", "outer") if key in response_data})}

    # 上游页面种子请求的参数面（JieQiChartsMain.genParams(false) → Java JieQiController.getYearParams 白名单）：
    # 不带 jieqis（= 全年 24 节气）、不带 seedOnly（= 走 setupBazi 逐节气补四柱）。
    # v3.14.0：[X宿盘] 的人事十二宫起法 / 上升取法是前端设置（宿盘段 builder 读），上游两条 /jieqi/year 请求都不带 → 不下发。
    _JIEQI_SNAPSHOT_ONLY_KEYS = frozenset({"houseStartMode", "ascRaMode", "wuyun"})
    _JIEQI_SEED_DROP_KEYS = frozenset({"jieqis", "seedOnly"}) | _JIEQI_SNAPSHOT_ONLY_KEYS

    def _attach_jieqi_year_extras(self, tool_name: str, input_normalized: dict[str, Any], response_data: dict[str, Any]) -> dict[str, Any]:
        """jieqi_year 的两项富化（上游 v3.11 整年快照）：

        ① [二十四节气]：全年 24 节气交节时刻 + 四柱。上游页面的种子请求打的是 **Java** `/jieqi/year`（无 jieqis），
           Java 层 `JieQiController.setupBazi` 给每个节气补 `bazi.fourColumns`；本仓工具主调用走 Python 同名路由
           （只回所请求的分至四项、无四柱），故另发一次 Java 种子请求。Java 不可用 → 本段不出 + warnings（条件段双登记）。
        ② 分至盘嵌入整盘的 JS 富化（12分度/主宰星链链行/寿命格局/埃及历，见 `_enrich_embedded_astro_charts`）。
        """
        if tool_name != "jieqi_year" or not isinstance(response_data, dict):
            return response_data
        enriched = dict(response_data)
        seed_payload = {key: value for key, value in input_normalized.items() if key not in self._JIEQI_SEED_DROP_KEYS and value is not None}
        seed_payload.setdefault("timeAlg", 0)   # preciseCalcBridge.normalizeJieqiParams：timeAlg 缺省 0（真太阳时）
        try:
            seed = self._call_remote("/jieqi/year", seed_payload, backend="java")
            rows = seed.get("jieqi24") if isinstance(seed, dict) else None
            if isinstance(rows, list) and rows:
                enriched["_jieqi24Seed"] = [_compact_jieqi_seed_row(row) for row in rows if isinstance(row, dict)]
            else:
                _degrade("jieqi_year [二十四节气] seed (Java /jieqi/year) returned no jieqi24 rows")
        except Exception as exc:  # noqa: BLE001 — 种子段失败不许带崩分至四盘
            _degrade("jieqi_year [二十四节气] seed (Java /jieqi/year) failed: %s", exc)
        if input_normalized.get("wuyun"):
            enriched["_wuyun"] = self._wuyun_year(input_normalized)
        charts = response_data.get("charts")
        if isinstance(charts, dict):
            charts = self._jieqi_term_charts(input_normalized, charts)
            enriched["charts"] = self._enrich_embedded_astro_charts(charts)
        return enriched

    def _wuyun_year(self, payload: dict[str, Any]) -> str:
        """[五运六气]（给 wuyun=true 才出）：那一公历年的运气表，本机 JS 算（上游 utils/wuyunLiuqi.js，大寒换年）。"""
        from horosa_skill.service import _clock

        try:
            result = self.js_client.run("wuyun_year", {"year": int(payload["year"]), "zone": payload.get("zone"), "now_ms": int(_clock.now().timestamp() * 1000)})
        except Exception as exc:  # noqa: BLE001 — 附加段失败不带崩节气表
            _degrade("jieqi_year [五运六气] failed: %s", exc, note=bilingual("[五运六气] 这次没有算出来（本地 JS 引擎失败），节气表不受影响。",
                                                                       "[五运六气] was not computed (local JS engine failure); the solar-term table is unaffected."))
            return ""
        text = f"{result.get('snapshot_text') or ''}"
        if not text:
            _degrade("jieqi_year [五运六气] out of range: %s", payload.get("year"), note=bilingual(
                "[五运六气] 只能排公元 1 年大寒到 9999 年大寒之间。", "[五运六气] covers the years 1 to 9999 only."))
        return text

    def _jieqi_term_charts(self, input_normalized: dict[str, Any], charts: dict[str, Any]) -> dict[str, Any]:
        """每个节气按交节时刻各起一张 `/chart`，请求体 = 上游 components/jieqi/main/charts.js buildChartRequestParams。

        `/jieqi/year` 自带的分至盘少东西：不收岁差与接纳口径（接纳表按「严格」算、少几行），没有农历四柱（[X宿盘] 的人事
        十二宫要按八字公式起）。上游页面与挂载用的都是逐节气的 Java `/chart`；Java 不可用退 Python `/chart`；再不行才用
        `/jieqi/year` 自带的盘——给了岁差时那张盘是缺省岁差，不能冒充，宁可不出。
        """
        ayan = f"{input_normalized.get('siderealAyanamsa') or ''}".strip()
        custom_ayan = bool(ayan) and f"{input_normalized.get('zodiacal', 0)}" in ("1", "Sidereal")

        def _one(title: str, own: Any) -> Any:
            params = own.get("params") if isinstance(own, dict) else None
            date_text, _, time_text = f"{(params or {}).get('birth') or ''}".strip().partition(" ")
            if date_text and time_text:
                request = {
                    "ad": input_normalized.get("ad", 1),
                    "date": date_text, "time": time_text,
                    **{k: input_normalized.get(k) for k in ("zone", "lat", "lon", "gpsLat", "gpsLon")},
                    "hsys": input_normalized.get("hsys", 0), "southchart": False,
                    "zodiacal": input_normalized.get("zodiacal", 0), "siderealAyanamsa": ayan, "tradition": 0,
                    "doubingSu28": input_normalized.get("doubingSu28", 0),
                    "strongRecption": 0, "simpleAsp": 0, "virtualPointReceiveAsp": 0, "predictive": 0,
                    "pdaspects": [0, 60, 90, 120, 180],
                    **{k: input_normalized.get(k) for k in ("userAyanT0", "userAyanDeg", "after23NewDay", "lateZiHourUseNextDay")},
                }
                for route in ({"backend": "java"}, {}):
                    try:
                        chart = self._call_remote("/chart", {k: v for k, v in request.items() if v is not None}, **route)
                    except Exception as exc:  # noqa: BLE001 — 换下一条路；都不行时下面说明
                        logger.info("jieqi_year %s chart via %s failed: %s", title, route or "python", exc)
                        continue
                    if isinstance(chart, dict) and _is_astro_chart_payload(chart):
                        return {**chart, "params": {**(chart.get("params") or {}), **(params or {}), "birth": f"{date_text} {time_text}"}}
            if custom_ayan:
                _degrade("jieqi_year chart %s not cast with ayanamsa %s", title, ayan, note=f"{title}盘没能按所选岁差 {ayan} 起出来，该盘不出，其余段不受影响。")
                return None
            _degrade("jieqi_year chart %s fell back to /jieqi/year", title,
                     note=f"{title}盘没能单独起出来，用节气表自带的盘：接纳按严格算、宿盘的人事十二宫按上升起。")
            return own

        cast = in_parallel([lambda title=title, own=own: _one(title, own) for title, own in charts.items()])
        return {title: chart for title, chart in zip(charts, cast) if chart is not None}

    @staticmethod
    def _split_ymd(value: Any, *, tool: str) -> tuple[int, int, int]:
        """老黄历 / 通书：纯前端 lunar-javascript 推演，可靠域只有公元 1–9999 年（上游 lunarDomainGuard：域外不报错但节气错位、
        干支静默算错）。带符号年按 parseDateParts 读；域外明确拒绝——以前公元前写法报「Invalid date」，ad=-1 写法被悄悄当公元算。"""
        parts = _parse_date_parts(value)
        if parts is None:
            raise ToolValidationError(f"Invalid date for tool `{tool}`: {value!r}")
        if not LUNAR_JS_MIN_YEAR <= parts[0] <= LUNAR_JS_MAX_YEAR:
            raise ToolValidationError(
                bilingual(
                    f"`{tool}` 只能算公元 {LUNAR_JS_MIN_YEAR}–{LUNAR_JS_MAX_YEAR} 年（本地历法引擎 lunar-javascript 的可靠域；域外节气错位、干支会静默算错）：收到 {value!r}。",
                    f"`{tool}` only covers AD {LUNAR_JS_MIN_YEAR}–{LUNAR_JS_MAX_YEAR} (the reliable range of its lunar-javascript calendar engine; "
                    f"outside it solar terms shift and the stems and branches come out silently wrong): got {value!r}.",
                ),
                code="tool.date_range_unsupported",
                details={"tool": tool, "date": value, "accepted": {"min_year": LUNAR_JS_MIN_YEAR, "max_year": LUNAR_JS_MAX_YEAR},
                         "engine": "lunar-javascript"},
            )
        return parts

    def _attach_nongli_civil_date(self, payload: dict[str, Any], remote_input: dict[str, Any], response_data: Any) -> Any:
        """农历日期按用户给的钟表日期（v0.57.1）。

        带地点按真太阳时（timeAlg=0）时，/nongli/time 的农历字段（year / month / day / leap）跟着真太阳时走：乌鲁木齐
        2026-02-17 01:00 的真太阳时是前一天 22:36，引擎给的是「腊月廿九」，而用户那天是正月初一。真太阳时落到别的日期时，
        按直接时间（timeAlg=1）再取一次，只取农历日期放进 `civil_lunar`；年月日时干支仍按真太阳时（不动原字段）。
        再取失败或日期仍对不上：`civil_lunar` 为 None，正文不写农历行（不拿真太阳时那天的农历冒充）。"""
        if not isinstance(response_data, dict):
            return response_data
        asked, got = _civil_ymd(payload.get("date")), _civil_ymd(response_data.get("date"))
        if asked is None or got is None or asked == got:
            return response_data
        civil: dict[str, Any] | None = None
        try:
            again = self._call_remote("/nongli/time", {**remote_input, "timeAlg": 1})
            if isinstance(again, dict) and _civil_ymd(again.get("date")) == asked:
                civil = {key: again.get(key) for key in ("year", "month", "day", "leap", "ad", "date")}
        except Exception as exc:  # noqa: BLE001 — 只影响农历行，盘本身照出
            _degrade("nongli civil-date lookup failed: %s", exc)
        return {**response_data, "civil_lunar": civil}

    def _attach_calendar_extras(self, tool_name: str, payload: dict[str, Any], response_data: dict[str, Any]) -> dict[str, Any]:
        """黄历页四个子页的正文（农历 + 老黄历 8 段 + 通书择日 + 日子馆），全由 vendored 上游函数排。

        农历那一份拿 /calendar/month 的回包排；后三子纯前端推演。日子馆两段只在传了 `rizi.persons` 时产出。
        """
        if tool_name != "calendar_month" or not isinstance(response_data, dict):
            return response_data
        def civil(value: Any) -> tuple[int, int, int] | None:
            """民用日期串 → (年, 月, 日)。后端回的年份不补零（-44-03-01 / 618-06-01），按数值比。"""
            found = re.match(r"\s*(-?\d+)[-/](\d{1,2})[-/](\d{1,2})", f"{value or ''}")
            return (int(found[1]), int(found[2]), int(found[3])) if found else None

        queried, wanted = civil(payload.get("date")), civil(payload.get("day"))
        if queried is None:
            return response_data
        rows = [d for key in ("days", "prevDays") for d in (response_data.get(key) or []) if isinstance(d, dict)]
        picked = next((d for d in rows if wanted and civil(d.get("birth")) == wanted), None)
        gua_name = f"{(picked or {}).get('qimengYearGua') or ''}"
        year_gua = None
        if gua_name:   # 页面点选一天就去取那一年的卦释（NongLiMain.requestYearGua）
            try:
                year_gua = {**self._call_remote("/gua/desc", {"name": [gua_name]})[gua_name], "guaName": gua_name}
            except Exception as exc:  # noqa: BLE001 — 上游同：释文没取到就只出卦名
                _degrade("calendar year hexagram failed: %s", exc, note=f"[选中日详情] 的奇门年卦 {gua_name} 只出卦名：释文没取到（{exc}）。")
        tongshu = dict(payload["tongshu"]) if isinstance(payload.get("tongshu"), dict) else None
        if tongshu and tongshu.get("school"):
            tongshu["school"] = self._tongshu_school(tongshu.get("school"))
        year, month, day = wanted or queried
        js = self.js_client.run(
            "calendar_extras",
            {
                "calendar": {
                    "days": response_data.get("days"), "prevDays": response_data.get("prevDays"), "zone": payload.get("zone"), "lon": payload.get("lon"),
                    "queryMonth": f"{'-' if queried[0] < 0 else ''}{abs(queried[0]):04d}-{queried[1]:02d}",
                    "dateSelected": picked, "yearGua": year_gua,
                },
                "year": year,
                "month": month,
                "day": day,
                "hour": payload.get("hour"),
                "tongshu": tongshu,
                "rizi": payload.get("rizi") if isinstance(payload.get("rizi"), dict) else None,
            },
        )
        js = js if isinstance(js, dict) else {}
        # 显式给了认不出的通书流派键：结构化报错（此前照印「（该流派待实现）」冒充一段结论）。
        for err in js.get("errors") or []:
            if isinstance(err, dict) and err.get("reason") == "unknown_school":
                self._raise_tongshu_unknown_school(err, field="tongshu.school")
        text = f"{js.get('text') or ''}".strip()
        rizi = payload.get("rizi") if isinstance(payload.get("rizi"), dict) else None
        if rizi is not None and not rizi.get("persons") and "[年度黄道吉日榜]" in text:
            # 上游 v3.16.0 search_rizi 不给当事人时的 assumptions 原句
            from horosa_skill.input_fields import add_input_note

            add_input_note("没有结合当事人八字；要看对某个人合不合，给 persons",
                           "No person's bazi was used; give rizi.persons to score the dates for someone.")
        return {**response_data, "_calendarExtras": {"nongli": js.get("nongli"), "text": text, "methods": js.get("methods") or [], "selected": picked is not None}}

    def _attach_technique_card(
        self, tool_name: str, input_normalized: dict[str, Any], response_data: dict[str, Any]
    ) -> dict[str, Any]:
        """给技法响应挂上技法依据卡（`data.technique_card`）。

        best-effort：卡片是元数据，任何构造失败都不许影响技法结果本身——宁可没有卡，
        也不能因为一份说明性数据让一次真实起盘失败（与 tracing 同款纪律，§9）。
        `HOROSA_TECHNIQUE_CARD=0` 关闭。
        """
        if not isinstance(response_data, dict):
            return response_data
        if os.environ.get("HOROSA_TECHNIQUE_CARD", "1").strip() in {"0", "false", "no"}:
            return response_data
        if tool_name in TOOL_DEFINITIONS and TOOL_DEFINITIONS[tool_name].domain in CARDLESS_DOMAINS:
            # 知识库 / 导出注册表与解析：没有起任何盘，卡上没有一项是真的（v0.49 一份注册表回答里 2.9 KB 是它）。
            return response_data
        try:
            card = build_technique_card(
                tool_name=tool_name,
                technique_key=TOOL_EXPORT_TECHNIQUE_MAP.get(tool_name),
                domain=TOOL_DEFINITIONS[tool_name].domain if tool_name in TOOL_DEFINITIONS else None,
                input_normalized=input_normalized,
                response_data=response_data,
                skill_version=__version__,
                envelope_schema=TOOL_ENVELOPE_SCHEMA_VERSION,
                runtime_version=self._installed_runtime_version(),
            )
        except Exception:  # noqa: BLE001 - 元数据失败绝不拖垮技法调用
            logger.debug("technique card build failed for %s", tool_name, exc_info=True)
            return response_data
        # 决策层自陈：本次调用里每一条 Jev 决策（面 / 模型 / 选项 / 置信 / 是否采纳）。
        # 只在有记录时挂键——缺省 off 时卡片逐字节不变。
        decisions = current_decision_records()
        if decisions:
            card["decisions"] = decisions
        augmented = dict(response_data)
        augmented["technique_card"] = card
        return augmented

    def _installed_runtime_version(self) -> str | None:
        try:
            manifest = self.runtime_manager.load_installed_manifest()
        except Exception:  # noqa: BLE001 - 每次技法调用都走这里（技法卡）：
            # 没装 / 坏 JSON 已由 load_installed_manifest 自己返回 None；这里兜的是字段类型异常（int() 失败）
            # 与没有该方法的桩 manager——版本号只是卡片上的一栏，拿不到就是 None，不该连整张卡一起丢。
            return None
        if isinstance(manifest, dict):
            version = manifest.get("version")
            if isinstance(version, str) and version.strip():
                return version.strip()
        return None
