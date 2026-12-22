"""推运 runner（PredictiveRunners）：年龄点、分配法、各类推运、星历、返照时间线、产前朔望、progextra 族、多重回归、129 年系统、波斯向运、法达、十年期。"""
from __future__ import annotations

import re
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from horosa_skill import predictive_text as _ptext
from horosa_skill.civil_calendar import (
    _civil_date_str_of_jdn,
    _civil_jdn,
    _civil_ymd_exists,
    _format_signed_date,
    _parse_date_parts,
)
from horosa_skill.engine.astroextra_snapshots import (
    EPHEMERIS_ROW_CAP,
    DEFAULT_MINOR_VARIANT,
    MINOR_VARIANT_LABEL,
    PROG_SNAPSHOT_VARIANTS,
    build_ephemeris_snapshot_text,
    build_prenatal_syzygy_snapshot_text,
    build_prog_snapshot_text,
    build_return_timeline_snapshot_text,
    split_syzygy_datetime,
)
from horosa_skill.engine.decennials import (
    DECENNIAL_CALENDAR_TRADITIONAL,
    DECENNIAL_DAY_METHOD_VALENS,
    DECENNIAL_ORDER_ZODIACAL,
    DECENNIAL_START_MODE_SECT_LIGHT,
    build_decennial_timeline,
)
from horosa_skill.errors import (
    HorosaSkillError,
    ToolTransportError,
    ToolValidationError,
    bilingual,
    tool_code,
)
from horosa_skill.service import _clock
from horosa_skill.service._common import (
    _date_part_of,
    _finite_number,
    _require_option,
    _to_slash_date,
)
from horosa_skill.service._context import _degrade, in_parallel
from horosa_skill.service.text.astro_core import _sign_degree
from horosa_skill.service.text.predictive import (
    _ARC_SOURCES,
    _PERSIAN_MAX_YEARS_OPTIONS,
    _PERSIAN_RATE,
    _PERSIAN_YEAR_TYPES,
    _PREDICTIVE_METHOD_NOTES,
    _TIME_LORD_YEAR_TYPES,
    _build_decennials_snapshot_text,
    _build_firdaria_snapshot_text,
    _build_jaynesprog_snapshot_text,
    _build_persianchart_section_text,
    _build_persiandirected_snapshot_text,
    _build_planetaryages_snapshot_text,
    _build_planetaryarc_snapshot_text,
    _planetaryarc_default_datetime,
    _today_for_chart,
    _wall_clock_for_chart,
)
from horosa_skill.western_vocab import TIMELORD_DEFAULTS, TIMELORD_METHOD_FIELDS, TIMELORD_VOCABULARIES, timelord_method_label

# 星历端点认的十颗星（astroextra_parts/common.py PLANET_SWISS_IDS）；认不出的它静默跳过，所以这里先校验。
EPHEMERIS_BODIES = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto")


class PredictiveRunners:
    # [起盘信息] 生辰行只要本命盘的这几项（上游 buildPredictiveBirthLines 读 params + chart.{dayofweek,nongli,
    # zodiacal,hsys,isDiurnal,siderealAyanamsa}）——只留这些，不把 ~170 KB 的整盘塞进响应。
    _NATAL_HEADER_CHART_KEYS = ("dayofweek", "nongli", "zodiacal", "hsys", "isDiurnal", "siderealAyanamsa")

    def _natal_header(self, tool_name: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        """A 组星运键（agepoint/distributions/extrareturns：后端只回自家时间线、不带盘）补拉本命 /chart，
        供 [起盘信息]（上游 fetchChartResultForRecord → buildPredictiveBirthHeaderLines 同源）。
        拉取失败 → 降级为只用载荷的生辰行 + envelope 警告，不拖垮技法本身。"""
        natal_payload = {**payload, "predictive": 0}
        for key in ("datetime", "dirZone", "dirLat", "dirLon"):
            natal_payload.pop(key, None)
        try:
            natal = self._call_remote("/chart", natal_payload)
        except HorosaSkillError as exc:
            _degrade("predictive natal header fetch failed (tool=%s): %s", tool_name, exc)
            return None
        chart = natal.get("chart") if isinstance(natal.get("chart"), dict) else {}
        params = natal.get("params") if isinstance(natal.get("params"), dict) else {}
        header_chart = {key: chart.get(key) for key in self._NATAL_HEADER_CHART_KEYS if key in chart}
        # 极区天顶说明行（buildPredictiveBirthLines → polarMcOf(chart)）只读 houses[].polarMc：只带这一个字段。
        polar = [{"polarMc": h.get("polarMc")} for h in (chart.get("houses") or []) if isinstance(h, dict) and h.get("polarMc")]
        if polar:
            header_chart["houses"] = polar
        return {"params": params, "chart": header_chart}

    # 上游 v3.13.0 年龄推进点 / 界推运各四项口径（utils/agePointOptions.js · utils/distributionsOptions.js，与后端
    # agepoint.py / distributions.py、Java PredictiveController 白名单同名）。值域与 vendored 两份 options 文件互锚
    # （tests/test_sync313_predictive.py）。认不出就报错——上游 normalize 会静默回落出厂值，那正是本仓要防的形状。
    _PREDICT_RESULT_OPTION_DOMAINS: dict[str, dict[str, tuple[Any, ...]]] = {
        "agepoint": {
            "apMethod": ("koch", "equal5"),
            "apEvents": ("full", "conj"),
            "apYear": ("tropical", "sidereal"),
            "apMaxAge": (72, 100, 120, 144),
        },
        "distributions": {
            "distReleaser": (
                "Asc", "MC", "Desc", "IC", "Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn",
                "Uranus", "Neptune", "Pluto", "North Node", "Vertex", "Pars Fortuna", "Spirit", "Syzygy",
            ),
            "distMethod": ("classical", "exact", "qisma"),
            "distYear": ("tropical", "egyptian", "julian"),
            "distYears": (60, 80, 100, 120, 150),
        },
    }
    # 出厂值（AP_DEFAULTS / DIST_DEFAULTS）：请求体只带与之不同的键（apRequestParams / distRequestParams 同律——缺省请求
    # 与旧版逐字节相同）。
    _PREDICT_RESULT_OPTION_DEFAULTS: dict[str, dict[str, Any]] = {
        "agepoint": {"apMethod": "koch", "apEvents": "full", "apYear": "tropical", "apMaxAge": 72},
        "distributions": {"distReleaser": "Asc", "distMethod": "classical", "distYear": "tropical", "distYears": 100},
    }

    def _predict_result_options(self, payload: dict[str, Any], technique: str) -> dict[str, Any]:
        options: dict[str, Any] = {}
        for field, allowed in self._PREDICT_RESULT_OPTION_DOMAINS[technique].items():
            value = payload.get(field)
            if value is None or value == "":
                continue
            if isinstance(allowed[0], int):
                number = _finite_number(value)
                value = int(number) if number is not None and number == int(number) else value
            _require_option(value, allowed, field=field, tool=technique)
            options[field] = value
        return options

    def _run_predict_result_tool(
        self, payload: dict[str, Any], technique: str, endpoint: str, fetch: Callable[[dict[str, Any]], dict[str, Any]]
    ) -> dict[str, Any]:
        """年龄推进点 / 界推运（上游 v3.13.0）：后端算时间线，vendored 上游 buildXxxSnapshotFromResult 排版。

        与上游无头路径同形（AstroAgePoint.js / AstroDistributions.js buildXxxSnapshotText）：请求体 = 本盘排盘参数 +
        与出厂值不同的口径键；结果交 builder(chartObj, r, opts)。builder 自带的 [当前时点] 定位行（当前年龄点 / 下一事件 /
        当前分配星 / 当前伙伴星）经 progextra 回传，[起盘信息]/[当前时点]/[方法说明] 由 Python 公共段出。
        """
        options = self._predict_result_options(payload, technique)
        defaults = self._PREDICT_RESULT_OPTION_DEFAULTS[technique]
        remote_payload = {key: value for key, value in payload.items() if key not in defaults}
        remote_payload["predictive"] = payload.get("predictive", 1)
        remote_payload.update({key: value for key, value in options.items() if value != defaults[key]})
        response = fetch(remote_payload)
        natal_header = self._natal_header(technique, payload)
        chart_obj = natal_header or _ptext.payload_chart_wrap(payload)
        try:
            js = self.js_client.run("progextra", self._progextra_payload(technique, chart_obj, options, response))
            snapshot_text, moment_lines, js_error = self._progextra_unpack(technique, js)
        except ToolTransportError:
            raise   # 引擎超时 / 缺失：原码自带重试与安装提示，不改写成「没有时间线」
        except Exception as exc:
            _degrade("progextra JS engine failed (technique=%s): %s", technique, exc)
            snapshot_text, moment_lines, js_error = "", [], f"{exc}"
        if not snapshot_text:
            # 上游 builder 无数据返回 ''（挂载显示「缺失」）；skill 侧空快照会落 generated_template 假导出——一律报错（§5.9）。
            raise ToolValidationError(
                f"{endpoint} 没有返回可排版的{technique}时间线（上游此时显示「缺失」）{f'：{js_error}' if js_error else ''}"
                f" / {endpoint} returned no {technique} timeline to format",
                code=tool_code(technique, "empty"),
                details={"tool": technique, "endpoint": endpoint, "options": options, "js_error": js_error},
            )
        result: dict[str, Any] = {"options": options, "raw": response, "snapshot_text": snapshot_text}
        if technique == "agepoint":
            agepoint = response.get("agepoint") if isinstance(response.get("agepoint"), dict) else {}
            result.update({"agepoint": agepoint, "points": agepoint.get("points", [])})
        else:
            result.update({"distributions": response.get("dist", []), "partners": response.get("distPartners", [])})
        if natal_header:
            result["natalHeader"] = natal_header
        result["_moment_lines"] = moment_lines
        result["export_snapshot"] = self._augment_export_payload(technique=technique, snapshot_text=snapshot_text)
        return result

    def _run_agepoint_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 年龄推进点 (Age Point / Huber): backend /predict/agepoint computes the cycle; vendored upstream builder formats.
        return self._run_predict_result_tool(
            payload, "agepoint", "/predict/agepoint", lambda body: self._call_remote("/predict/agepoint", body)
        )

    def _run_distributions_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 界推运 (Distributions / 分配法): backend /predict/dist computes distributor + partner periods.
        return self._run_predict_result_tool(
            payload, "distributions", "/predict/dist", lambda body: self._call_remote("/predict/dist", body)
        )

    # ── 推运图族四法（上游 v3.13.0 之后 219d8a67 / 8964bfd5）：演进推运 Néroman / 推运图 Bezza / 周日小限 Jay / 双黄道 Michon ──
    # 后端 astrostudy/directed_figures.py 按定义算（/astroextra/<接口>，JS 层不发 HTTP）；vendored 上游
    # utils/directedFigures.js buildDirectedFigureText 经 AstroDirectedFigures.snapshotText（tools/progextra.js）排版。
    # 设置名 = 上游挂载齿轮字段 = 星阙页保存键（techniqueMountSettings.js NEROMAN_FIELDS…MICHON_FIELDS、directionPageSettings.js），
    # 值域 = 齿轮 select 选项 / number 的 min–max。认不出就报错——上游 directedFigureRequestFields 的 num(…, 缺省) 会静默回落缺省。
    _DIRECTED_FIGURE_ENDPOINTS: dict[str, str] = {
        "neroman": "/astroextra/neroman",
        "bezzafigure": "/astroextra/bezzafigure",
        "jayprofection": "/astroextra/jayprofection",
        "michon": "/astroextra/michon",
        "timelords": "/astroextra/timelords",
    }
    _DIRECTED_FIGURE_SELECTS: dict[str, dict[str, tuple[Any, ...]]] = {
        "neroman": {"nerKeepDec": (False, True), "nerOrb": (0.5, 1, 2, 3)},
        "bezzafigure": {"bezzaOrb": (0.5, 1, 2, 3, 5)},
        "jayprofection": {"jayFrom": (-1, 0, 12, 24, 36, 48, 60, 72, 84, 96, 108, 120)},
        "michon": {"michonOrb": (0.5, 1, 1.5, 2), "michonSwap": (False, True), "michonEqual": (False, True)},
        # 时主轮转十二法（上游 v3.14.0 utils/timeLordTables.js）：值域 = western_vocab.TIMELORD_VOCABULARIES（schema 层先读成规范值，
        # 这里是第二道闸）；与 vendored TIMELORD_METHODS / TIMELORD_OPTIONS 逐键互锚（tests/test_sync314_predictive_timelords.py）。
        "timelords": {**{field: tuple(vocab.labels) for field, vocab in TIMELORD_VOCABULARIES.items()}, "tlNineReverse": (False, True)},
    }
    _DIRECTED_FIGURE_RANGES: dict[str, dict[str, tuple[float, float]]] = {
        "neroman": {"nerK": (1, 5000), "nerT0": (0.01, 10)},
    }
    # 出厂值 = directedFigures.js NEROMAN_DEFAULTS / BEZZA_DEFAULTS / JAY_DEFAULTS / MICHON_DEFAULTS（按页面键；与后端缺省同值）。
    _DIRECTED_FIGURE_DEFAULTS: dict[str, dict[str, Any]] = {
        "neroman": {"nerK": 273.18, "nerT0": 0.75, "nerKeepDec": False, "nerOrb": 1},
        "bezzafigure": {"bezzaOrb": 1},
        "jayprofection": {"jayFrom": -1},
        "michon": {"michonOrb": 1, "michonSwap": False, "michonEqual": False},
        "timelords": dict(TIMELORD_DEFAULTS),   # = timeLordTables.js TIMELORD_DEFAULTS（页面键加 tl 前缀）
    }
    # 时主轮转：每法读哪几项 = western_vocab.TIMELORD_METHOD_FIELDS（= timeLordTables.js TIMELORD_METHOD_FIELDS，测试互锚）。
    _TIMELORD_METHOD_FIELDS = TIMELORD_METHOD_FIELDS
    # 页面键 → 请求键（directedFigureOptsFromSettings 的 timelords 分支去掉 tl 前缀、首字母小写）。
    _TIMELORD_REQUEST_KEYS: dict[str, str] = {
        "tlTurnStart": "turnStart", "tlTurnOrder": "turnOrder", "tlOrbMode": "orbMode", "tlAnnualDays": "annualDays",
        "tlAnnualOrder": "annualOrder", "tlReleaser": "releaser", "tlVariant": "variant", "tlNineTime": "nineTime",
        "tlNineReverse": "nineReverse", "tlRateKind": "rateKind", "tlMovingStart": "movingStart", "tlDevBasis": "devBasis",
        "tlDiurnalMode": "diurnalMode",
    }
    # 后端回显的键 → 请求键（= timeLordTables.js ECHO_FIELDS，上游用它在正文里写「这张表按什么口径算的」）。runner 拿它核对：
    # 后端对算不出的选项会静默换档（释放星 / 匀速点起点选产前朔望而朔望求不出 → 月亮 / 上升），回显与请求不符即报错。
    _TIMELORD_ECHO: dict[str, dict[str, str]] = {
        "turn": {"order": "turnOrder"}, "orb": {"mode": "orbMode"}, "annual": {"dayTable": "annualDays", "order": "annualOrder"},
        "quarters": {"releaser": "releaser"}, "moonnine": {"variant": "variant"},
        "nineparts": {"time": "nineTime", "reverse": "nineReverse", "variant": "variant"},
        "moving": {"rateKind": "rateKind", "startPoint": "movingStart"}, "devages": {"basis": "devBasis", "variant": "variant"},
        "diurnal": {"mode": "diurnalMode", "variant": "variant"}, "moondays": {"variant": "variant"},
    }
    # 后端 build_timelords 还认一个 maxAge（列表年限），但星阙页面与挂载都不发、Java 白名单（AstroExtraController.OPTIONAL_KEYS）
    # 也不放行——桌面端永远是后端缺省。skill 直连 chart 服务没有那层白名单，所以这里显式挡掉，连同裸的请求键。
    _TIMELORD_RAW_KEYS = frozenset({"method", "yearType", "maxAge", *_TIMELORD_REQUEST_KEYS.values()})
    # 双黄道与目标时刻无关（techniqueMountSettings MICHON_FIELDS 不收目标日期；请求体照上游仍带「今日 12:00」）。
    _DIRECTED_FIGURE_TARGETED = frozenset({"neroman", "bezzafigure", "jayprofection", "timelords"})
    _BOOL_TEXT = {"true": True, "1": True, "false": False, "0": False}

    def _directed_figure_settings(self, payload: dict[str, Any], technique: str) -> dict[str, Any]:
        """页面键口径（缺省补齐）。bool 收 true/false/1/0（上游 DF_BOOL），数值收数或数字串。"""
        settings = dict(self._DIRECTED_FIGURE_DEFAULTS[technique])
        for field, allowed in self._DIRECTED_FIGURE_SELECTS[technique].items():
            value = payload.get(field)
            if value is None or value == "":
                continue
            if allowed[0] is False:
                parsed = value if isinstance(value, bool) else self._BOOL_TEXT.get(f"{value}".strip().lower())
                if parsed is None and isinstance(value, (int, float)) and value in (0, 1):
                    parsed = bool(value)
                value = parsed if parsed is not None else value
            else:
                # bool 不是数（False == 0 会混进 jayFrom 的 0 档）：原样转字符串让值域闸报错。
                number = None if isinstance(value, bool) else _finite_number(value)
                value = (int(number) if number == int(number) else number) if number is not None else f"{value}"
            _require_option(value, allowed, field=field, tool=technique)
            settings[field] = value
        for field, (low, high) in self._DIRECTED_FIGURE_RANGES.get(technique, {}).items():
            value = payload.get(field)
            if value is None or value == "":
                continue
            number = _finite_number(value)
            if number is None or not low <= number <= high:
                raise ToolValidationError(
                    f"{technique} 的 {field}={value!r} 须在 {low}–{high} 之间 / {field} must be a number within {low}-{high}.",
                    code="tool.predictive_invalid_option",
                    details={"tool": technique, "field": field, "value": value, "allowed": [low, high]},
                )
            settings[field] = int(number) if number == int(number) else number
        return settings

    @staticmethod
    def _directed_figure_request_fields(technique: str, settings: dict[str, Any]) -> dict[str, Any]:
        """= 上游 directedFigureRequestFields(key, directedFigureOptsFromSettings(key, settings))（缺省值照发）。
        progextra 用 vendored 上游函数在 JS 侧重算一遍，runner 逐键比对（不一致即报错）——这份移植漂移不会静默。"""
        if technique == "neroman":
            return {"nerK": settings["nerK"], "nerT0": settings["nerT0"], "nerKeepDec": 1 if settings["nerKeepDec"] else 0, "orb": settings["nerOrb"]}
        if technique == "bezzafigure":
            return {"orb": settings["bezzaOrb"]}
        if technique == "jayprofection":
            return {"jayFrom": int(settings["jayFrom"])}
        if technique == "timelords":
            # = timeLordRequestFields(normalizeTimeLordOpts(opts))：method + 这一法读的年长 + 这一法的选项（九分主反转发 1 / 0）。
            method = settings["tlMethod"]
            fields: dict[str, Any] = {"method": method}
            year_field = PredictiveRunners._TIMELORD_METHOD_FIELDS[method][0]
            if year_field:
                fields["yearType"] = settings[year_field]
            for key in PredictiveRunners._timelord_fields(settings):
                value = settings[key]
                fields[PredictiveRunners._TIMELORD_REQUEST_KEYS[key]] = (1 if value else 0) if key == "tlNineReverse" else value
            return fields
        return {"orb": settings["michonOrb"], "mzSwap": 1 if settings["michonSwap"] else 0, "mzEqual": 1 if settings["michonEqual"] else 0}

    @staticmethod
    def _timelord_fields(settings: dict[str, Any]) -> tuple[str, ...]:
        """= timeLordFields(opts)：这一法当前真正起作用的选项键。发展年龄按星座分段时两档算法结果相同，算法档不算在内。"""
        fields = PredictiveRunners._TIMELORD_METHOD_FIELDS[settings["tlMethod"]][1]
        if settings["tlMethod"] == "devages" and settings["tlDevBasis"] != "house":
            return tuple(key for key in fields if key != "tlVariant")
        return fields

    def _timelord_ignored(self, payload: dict[str, Any], settings: dict[str, Any]) -> list[str]:
        """调用方给了、但所选方法不读的口径键（上游挂载齿轮用 showWhen 把它们藏起来；headless 入口没有那层界面）。
        月亮日不看目标时刻，但 targetDate 不算在内：dispatch 对「本命 + 目标」类技法恒带目标日，为它告警只会把正常结果标成降级。"""
        year_field, _fields = self._TIMELORD_METHOD_FIELDS[settings["tlMethod"]]
        used = {"tlMethod", year_field, *self._timelord_fields(settings)}
        return [key for key in self._DIRECTED_FIGURE_DEFAULTS["timelords"] if payload.get(key) not in (None, "") and key not in used]

    def _directed_figure_target(self, payload: dict[str, Any], technique: str) -> dict[str, str]:
        """上游 buildDirectedFigureSnapshotText：targetDate 空 = 本盘时区今日（today(chartZone)）、targetTime 空 = 12:00:00。"""
        if technique in self._DIRECTED_FIGURE_TARGETED:
            target_date = self._astroextra_date(payload, "targetDate", code="tool.directed_invalid_target")
            raw_time = f"{payload.get('targetTime') or ''}".strip()
        else:
            target_date, raw_time = None, ""
        target_time = "12:00:00"
        if raw_time:
            match = re.fullmatch(r"(\d{1,2}):(\d{2})(?::(\d{2}))?", raw_time)
            if not match or int(match.group(1)) > 23 or int(match.group(2)) > 59 or int(match.group(3) or 0) > 59:
                raise ToolValidationError(
                    f"targetTime 不是合法时刻（要 HH:mm:ss）：{raw_time!r} / targetTime is not a valid time (expected HH:mm:ss).",
                    code="tool.directed_invalid_target",
                    details={"field": "targetTime", "value": payload.get("targetTime")},
                )
            target_time = f"{int(match.group(1)):02d}:{match.group(2)}:{match.group(3) or '00'}"
        return {"targetDate": target_date or _today_for_chart(payload.get("zone")), "targetTime": target_time}

    def _directed_figure_body(
        self, payload: dict[str, Any], technique: str, target: dict[str, Any], request_fields: dict[str, Any], *, with_chart: bool
    ) -> dict[str, Any]:
        """推运图族的请求体（工具调用与报告补算同一份）：本命盘参数（AstroExtraCommon.chartParams）+ 目标时刻 + 技法口径。"""
        knob_keys = set(self._DIRECTED_FIGURE_DEFAULTS[technique]) | {"orb", "mzSwap", "mzEqual", "withChart"}
        if technique == "timelords":
            knob_keys |= self._TIMELORD_RAW_KEYS
        natal_payload = {k: v for k, v in self._astroextra_natal_payload(payload).items() if k not in knob_keys}
        return {**self._astroextra_chart_params(natal_payload), **target, **request_fields, "withChart": 1 if with_chart else 0}

    # ── 出报告时补算的盘（reports/aux_charts.py 用）：结果里没有、app 却画着的那张盘 ──────────────────────────
    # 只在出报告时由 ReportsAPI._aux_engine_charts 调；不写存档、不进工具返回体。输入 = 存档里的 input_normalized + 结果里
    # 实际用过的时刻 / 口径（不按「今天」重算缺省目标日），所以补出来的盘与正文是同一次起盘。

    def _aux_directed_figure_charts(self, payload: dict[str, Any], technique: str, data: dict[str, Any]) -> dict[str, Any]:
        """推运图族双盘 = 页面 DirectedFigurePage.renderWheel：内圈本命盘（页面主盘 /chart），外圈 = 同一请求带 withChart:1
        时后端另起的整盘（astrostudy/directed_figures.py `_relocated_chart`）。"""
        target, request_fields = data.get("target"), data.get("request")
        if not isinstance(request_fields, dict) or not isinstance(target, dict):
            raise ValueError(bilingual("存档结果里没有可重发的目标时刻 / 请求口径", "stored result has no target / request fields to repeat"))
        endpoint = self._DIRECTED_FIGURE_ENDPOINTS[technique]
        response = self._call_remote(endpoint, self._directed_figure_body(payload, technique, target, request_fields, with_chart=True))
        outer = response.get("chart") if isinstance(response, dict) else None
        if not isinstance(outer, dict) or not isinstance(outer.get("chart"), dict):
            raise ValueError(bilingual(f"{endpoint}（withChart=1）没有回推运外圈盘", f"{endpoint} (withChart=1) returned no directed chart"))
        natal = self._call_remote("/chart", self._astroextra_natal_payload(payload))
        return {"natal": natal, "outer": outer, "moment": f"{target.get('targetDate') or ''} {target.get('targetTime') or ''}".strip()}

    def _aux_progression_charts(self, payload: dict[str, Any], technique: str, data: dict[str, Any]) -> dict[str, Any]:
        """推运页 ProgMethodPanel（AstroProgChart.js）：外圈 = 所选推运法（页面缺省 secondary 次限）的推运时刻起的 /chart 整盘，
        请求体 = chartParams(本命) + 推运日期 / 时刻（splitDateTime）；恒星推运（mode=sidereal）两圈都强制 zodiacal:1 重取。"""
        method = next((m for m in data.get("methods") or [] if isinstance(m, dict) and m.get("method") == "secondary"), None)
        moment = f"{((method or {}).get('progressedDate') or {}).get('datetime') or ''}".strip()
        if not moment:
            raise ValueError(bilingual("存档结果里没有次限推运时刻", "stored result has no secondary-progression moment"))
        parts = moment.replace("T", " ").split(" ")
        date, time = parts[0].replace("/", "-"), (parts[1] if len(parts) > 1 and parts[1] else "12:00:00")
        natal_payload = self._astroextra_natal_payload(payload)
        chart_params = self._astroextra_chart_params(natal_payload)
        if technique == "vedicprog":
            natal = self._call_remote("/chart", {**chart_params, "zodiacal": 1})
            outer = self._call_remote("/chart", {**chart_params, "zodiacal": 1, "date": date, "time": time})
        else:
            natal = self._call_remote("/chart", natal_payload)
            outer = self._call_remote("/chart", {**chart_params, "date": date, "time": time})
        return {"natal": natal, "outer": outer, "moment": moment}

    def _aux_prenatal_syzygy_chart(self, payload: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
        """产前朔望页（AstroPrenatalSyzygy.load）：以朔望时刻、出生地起的整盘——与正文 [产前朔望盘·星体位置] 同一请求。"""
        syzygy = data.get("syzygy") if isinstance(data.get("syzygy"), dict) else {}
        moment = split_syzygy_datetime(syzygy.get("datetime")) if syzygy.get("type") else None
        if moment is None:
            raise ValueError(bilingual("存档结果里没有朔望时刻", "stored result has no syzygy moment"))
        chart = self._call_remote("/chart", self._prenatal_syzygy_chart_body(payload, moment))
        return {"chart": chart, "moment": f"{syzygy.get('datetime')}", "type": syzygy.get("type")}

    def _prenatal_syzygy_chart_body(self, payload: dict[str, Any], moment: dict[str, Any]) -> dict[str, Any]:
        return {**self._astroextra_chart_params(self._astroextra_natal_payload(payload)), "date": moment["date"], "time": moment["time"]}

    def _run_directed_figure_tool(
        self, payload: dict[str, Any], technique: str, fetch: Callable[[dict[str, Any]], dict[str, Any]]
    ) -> dict[str, Any]:
        endpoint = self._DIRECTED_FIGURE_ENDPOINTS[technique]
        settings = self._directed_figure_settings(payload, technique)
        request_fields = self._directed_figure_request_fields(technique, settings)
        target = self._directed_figure_target(payload, technique)
        # withChart: 0 —— 后端缺省另起一张「推运外圈」整盘（星阙页面双盘绘图用，~100 KB）；快照正文不读它，headless 不要。
        # 报告要画双盘时由 _aux_directed_figure_charts 在出报告那一刻按存档的 target / request 另取（结果与存档不带它）。
        body = self._directed_figure_body(payload, technique, target, request_fields, with_chart=False)
        response = fetch(body)
        natal_header = self._natal_header(technique, payload)
        chart_obj = natal_header or _ptext.payload_chart_wrap(payload)
        js: Any = None
        try:
            js = self.js_client.run("progextra", self._progextra_payload(technique, chart_obj, settings, response))
            snapshot_text, moment_lines, js_error = self._progextra_unpack(technique, js)
        except ToolTransportError:
            raise   # 引擎超时 / 缺失：原码自带重试与安装提示，不改写成「没有时间线」
        except Exception as exc:
            _degrade("progextra JS engine failed (technique=%s): %s", technique, exc)
            snapshot_text, moment_lines, js_error = "", [], f"{exc}"
        js_request = js.get("request_fields") if isinstance(js, dict) else None
        if snapshot_text and js_request != request_fields:
            raise ToolValidationError(
                f"{technique} 的请求体与上游 directedFigureRequestFields 不一致（Python 发 {request_fields}，上游算 {js_request}）"
                f" / {technique}: request fields diverge from the vendored upstream mapping",
                code="tool.directed_request_mismatch",
                details={"tool": technique, "sent": request_fields, "upstream": js_request},
            )
        if not snapshot_text:
            raise ToolValidationError(
                f"{endpoint} 没有返回可排版的{technique}结果（上游此时显示「缺失」）{f'：{js_error}' if js_error else ''}"
                f" / {endpoint} returned no {technique} result to format",
                code=tool_code(technique, "empty"),
                details={"tool": technique, "endpoint": endpoint, "settings": settings, "js_error": js_error},
            )
        result: dict[str, Any] = {
            "settings": settings,
            "request": request_fields,
            "target": target if technique in self._DIRECTED_FIGURE_TARGETED else None,
            "raw": response,
            "snapshot_text": snapshot_text,
        }
        if technique == "timelords":
            self._timelord_result_extras(payload, settings, response, result)
        if natal_header:
            result["natalHeader"] = natal_header
        result["_moment_lines"] = moment_lines
        result["export_snapshot"] = self._augment_export_payload(technique=technique, snapshot_text=snapshot_text)
        return result

    def _timelord_result_extras(
        self, payload: dict[str, Any], settings: dict[str, Any], response: dict[str, Any], result: dict[str, Any]
    ) -> None:
        """时主轮转：回执只留这一法真正读的口径（别的键没进请求体，不能写成「已按它算」）；后端回显的方法 / 年长 / 各选项与请求
        不符即报错（后端对认不出、算不出的值静默回落缺省——那会是另一张表配着这张表的标题）。"""
        method = settings["tlMethod"]
        year_field, _fields = self._TIMELORD_METHOD_FIELDS[method]
        request_fields = result["request"]
        echoed = {"method": response.get("method"), **({"yearType": response.get("yearType")} if year_field else {})}
        expected = {key: request_fields[key] for key in echoed}
        for response_key, request_key in self._TIMELORD_ECHO.get(method, {}).items():
            if request_key not in request_fields:
                continue   # 发展年龄按星座分段：算法档没发，后端回显的是它自己的缺省
            if request_key == "nineTime" and response.get("polar"):
                continue   # 极圈内上升时档不成立，后端改按度数——上游正文写明（TIMELORD_POLAR_NOTE），不算静默
            wanted = bool(request_fields[request_key]) if request_key == "nineReverse" else request_fields[request_key]
            echoed[request_key], expected[request_key] = response.get(response_key), wanted
        if echoed != expected:
            raise ToolValidationError(
                f"/astroextra/timelords 回显的口径与请求不符（请求 {expected}，后端按 {echoed} 算）"
                f" / the backend computed a different time-lord table than requested",
                code="tool.timelords_echo_mismatch",
                details={"tool": "timelords", "requested": expected, "echoed": echoed},
            )
        result["method"] = method
        result["kind"] = response.get("kind")
        used = ("tlMethod", *([year_field] if year_field else []), *self._timelord_fields(settings))
        result["settings"] = {key: settings[key] for key in used}
        # 这一法不读的键（技法依据卡据此不印它们；settings_ignored 是其中调用方明确给了的那几项）。
        result["settings_not_applicable"] = [key for key in self._DIRECTED_FIGURE_DEFAULTS["timelords"] if key not in used]
        if method == "moondays":
            result["target"] = None
            result["settings_not_applicable"] += ["targetDate", "targetTime"]
        ignored = self._timelord_ignored(payload, settings)
        if ignored:
            label = timelord_method_label(method)
            result["settings_ignored"] = ignored
            result["_warnings"] = [bilingual(
                f"时主轮转「{label}」不读这些设置，未下发、结果与它们无关：{'、'.join(ignored)}（各法读哪些键见 horosa_agent_guidance）。",
                f"time-lord method {method} does not read these settings; they were not sent and did not affect the result: {', '.join(ignored)}.",
            )]

    def _run_timelords_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 时主轮转十二法（上游 v3.14.0）：后端 astrostudy/timelord_tables.py 算期表 / 事件表，vendored utils/timeLordTables.js
        # buildTimeLordText 经推运图族同一条排版路径出正文（上游 directedFigures.js 的 timelords 键）。
        return self._run_directed_figure_tool(
            payload, "timelords", lambda body: self._call_remote("/astroextra/timelords", body)
        )

    def _run_neroman_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 演进推运（Néroman）：对数时标弧 K·ln(1 + 年龄 ⁄ t0)，各点赤经逆行减弧。
        return self._run_directed_figure_tool(
            payload, "neroman", lambda body: self._call_remote("/astroextra/neroman", body)
        )

    def _run_bezzafigure_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 推运图（Bezza）：真太阳弧下的 Placidus 世俗推进与四类接触。
        return self._run_directed_figure_tool(
            payload, "bezzafigure", lambda body: self._call_remote("/astroextra/bezzafigure", body)
        )

    def _run_jayprofection_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 周日小限（Jay）：赤经中天每年 +30°。
        return self._run_directed_figure_tool(
            payload, "jayprofection", lambda body: self._call_remote("/astroextra/jayprofection", body)
        )

    def _run_michon_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 双黄道（Michon）：回归 / 恒星黄道叠合的五类谐波族。
        return self._run_directed_figure_tool(
            payload, "michon", lambda body: self._call_remote("/astroextra/michon", body)
        )

    def _progression_target(self, payload: dict[str, Any]) -> dict[str, Any]:
        """目标时刻型推运（vedicprog/jaynesprog）的请求三键，缺省与上游 builder 同律（F10）：

        上游 AstroJaynesProgressions.js:37-39 / astroProgSnapshot.js:57-59：
        targetDate 缺省 today()（本地日期）、targetTime 缺省 12:00:00、minorVariant 缺省 synodic（[Q-180]，
        后端 progression_date 同缺省）。旧实现把 targetDate 缺省成**出生日**——推运零年、结果恒等本命，
        与上游和本仓自己的 guidance（「缺省=今天」）都不一致。
        """
        minor_variant = payload.get("minorVariant")
        if minor_variant is not None:
            _require_option(minor_variant, tuple(_ptext.MINOR_VARIANT_LABEL), field="minorVariant", tool="progression")
        return {
            # v3.12.0：缺省「今日」按本盘时区（astroProgSnapshot.js:18-21 today(chartZone(chartObj))）。
            "targetDate": f"{payload.get('targetDate') or _today_for_chart(payload.get('zone'))}".strip(),
            "targetTime": f"{payload.get('targetTime') or '12:00:00'}".strip(),
            "minorVariant": minor_variant or _ptext.DEFAULT_MINOR_VARIANT,
        }

    def _run_jaynesprog_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # Jayne 赤纬推运 (v2.5.0): /astroextra/jaynesprog — secondary progression + declination parallels.
        target = self._progression_target(payload)
        remote_payload = {**payload, **target, "orb": payload.get("orb", 1.0)}
        response = self._call_remote("/astroextra/jaynesprog", remote_payload)
        # 上游 [本命盘配置]（生辰 + 星与虚点 + 宫位宫头 + ◆ 本命赤纬）要本命盘——/astroextra/jaynesprog 只回推运结果。
        response = self._attach_predictive_chart_context("jaynesprog", payload, response)
        snapshot_text = _build_jaynesprog_snapshot_text(
            response, payload, target_date=target["targetDate"], target_time=target["targetTime"],
            minor_variant=target["minorVariant"],
        )
        return {
            "methods": response.get("methods", []),
            "target": target,
            "raw": response,
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="jaynesprog", snapshot_text=snapshot_text),
        }

    def _run_vedicprog_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 恒星推运 Vedic (v2.5.0): /astroextra/progressions with zodiacal=1 (sidereal).
        target = self._progression_target(payload)
        remote_payload = {**payload, **target, "zodiacal": 1, "orb": payload.get("orb", 1.5)}
        response = self._call_remote("/astroextra/progressions", remote_payload)
        # execution="local" 的工具不走统一出口的 _attach_predictive_chart_context（那一支只对
        # remote 工具生效），所以这里显式补拉本命盘 —— [本命盘配置] 段要它。
        response = self._attach_predictive_chart_context("vedicprog", payload, response)
        # 与 prog 共用 engine/astroextra_snapshots.py 的逐字移植 builder（已对上游 astroProgSnapshot.js 逐字节核过；
        # 此前本仓有第二份 service 内移植，[本命盘配置] 还是 v3.11 前的逐行旧形——合并时去重）。
        natal = response.get("natalChart") if isinstance(response, dict) else None
        snapshot_text = build_prog_snapshot_text(
            natal if isinstance(natal, dict) else {},
            response,
            "vedicprog",
            target_date=target["targetDate"],
            target_time=target["targetTime"],
            minor_variant=target["minorVariant"],
            now=_clock.now(),
            method_notes=_PREDICTIVE_METHOD_NOTES["vedicprog"],
        )
        if not snapshot_text:
            raise ToolValidationError(
                "推运端点没有返回二次推运位置（上游此时显示「缺失」） / /astroextra/progressions returned no secondary positions",
                code="tool.vedicprog_empty",
                details={"tool": "vedicprog", "targetDate": target["targetDate"]},
            )
        return {
            "methods": response.get("methods", []),
            "target": target,
            "raw": response,
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="vedicprog", snapshot_text=snapshot_text),
        }

    # ── 星运四键（上游 v3.11：[Q-106/T-10] 星历/回归轴/产前朔望三页 + [#80] 回归黄道二次推运）──────────────
    # 与上游无头路径 aiAnalysisContext.regenerateChartTechniqueSnapshot（:2956-2983）同形：先取本命盘
    # （chartObj——[起盘信息] 与 prog 的 [本命盘配置] 由它出），再以页面同一请求体（AstroExtraCommon.chartParams：
    # tradition / predictive 恒 false）打 /astroextra/*，最后交给 engine/astroextra_snapshots.py 的逐字移植 builder。
    # 上游 builder 求不得数据时返回 ''（挂载面显示「缺失」）；skill 侧空快照会落 generated_template 假导出，
    # 故一律抛结构化错误（AGENTS §5.9 勿静默回退）。本命盘 fetch 失败同样直接抛（没有它就没有 [起盘信息]）。
    _ASTROEXTRA_OPTION_KEYS = frozenset({
        "startDate", "endDate", "includeTransits", "eclipseTimeMode", "startYear", "count",
        "targetDate", "targetTime", "minorVariant", "planets", "transitPlanets", "erBodies", "erCount", "erAfter",
    })

    def _astroextra_natal_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        natal = {key: value for key, value in payload.items() if key not in self._ASTROEXTRA_OPTION_KEYS}
        natal["predictive"] = 0
        for key in ("datetime", "dirZone", "dirLat", "dirLon"):
            natal.pop(key, None)
        return natal

    @staticmethod
    def _astroextra_chart_params(natal_payload: dict[str, Any]) -> dict[str, Any]:
        # AstroExtraCommon.chartParams（:126-150）：随本命盘透传，tradition / predictive 恒 false。
        return {**natal_payload, "tradition": False, "predictive": False}

    @staticmethod
    def _astroextra_date(payload: dict[str, Any], key: str, *, code: str) -> str | None:
        """YYYY-MM-DD（亦收 YYYY/MM/DD、单位数月日）→ 规范 YYYY-MM-DD；缺省/空 → None（走上游缺省）。

        民用历口径（civil_calendar）：带号 1–6 位年（公元前 / 五位年）照收，1582-10-15 前按儒略历判日子存不存在、
        无年 0；输出 dateStrSafe.formatSignedDate 同形（上游页面把日期选择器的串原样下发给后端）。此前是四位年正则 +
        `datetime()`，公元前本命盘的 targetDate / 星历区间一律报「不是合法日期」。"""
        raw = payload.get(key)
        text = f"{raw if raw is not None else ''}".strip()
        if not text:
            return None
        match = re.fullmatch(r"([+-]?\d{1,6})[-/](\d{1,2})[-/](\d{1,2})", text, re.ASCII)
        ymd = (int(match.group(1)), int(match.group(2)), int(match.group(3))) if match else None
        if ymd is None or not (1 <= ymd[1] <= 12) or not _civil_ymd_exists(*ymd):
            raise ToolValidationError(
                f"{key} 不是合法日期（要 YYYY-MM-DD）：{text!r} / {key} is not a valid date (expected YYYY-MM-DD): {text!r}",
                code=code,
                details={"field": key, "value": raw},
            )
        return _format_signed_date(*ymd)

    def _exact_retrograde_ingresses(self, natal_payload: dict[str, Any], response: dict[str, Any]) -> dict[str, Any]:
        """逆行退回上一座的入座时刻校正（上游 calc_ingresses 至今的缺陷，最新主线 82233ce2 同）。

        上游求根的目标恒取新星座的 0° 边界；逆行是从 30° 那头进来的，根不在区间里，二分退到采样格点——时刻恒为当日的取样钟点
        （如 00:00:00、宝瓶 29.21°），最多晚一天、可能差一个日期。这里不自己求根：让同一端点算「这颗星与它自己那一刻的位置成
        (30° − 位置) 度」的精确时刻（行运相位的求根顺逆都对），窗口只取前后一天。取不到 → 原值照留并写进警告。"""
        rows = response.get("ingresses")
        if not isinstance(rows, list):
            return response
        late = [(at, row) for at, row in enumerate(rows) if isinstance(row, dict) and isinstance(row.get("lon"), (int, float))
                and isinstance(row.get("date"), str) and 15.0 < row["lon"] % 30.0 < 29.999]
        if not late:
            return response

        def _exact(row: dict[str, Any]) -> dict[str, Any] | None:
            gap = 30.0 - row["lon"] % 30.0
            day = _civil_jdn(*_parse_date_parts(row["date"]))
            answer = self._call_remote("/astroextra/ephemeris", {
                **self._astroextra_chart_params({**natal_payload, "date": row["date"], "time": row.get("time") or "00:00:00"}),
                "zodiacal": 0, "startDate": _civil_date_str_of_jdn(day - 2), "endDate": _civil_date_str_of_jdn(day),
                "includeTransits": True, "planets": [row["body"]], "natalPoints": [row["body"]], "aspects": [round(gap, 7)],
            })
            for hit in (answer.get("transitAspects") if isinstance(answer, dict) else None) or []:
                off = (float(hit.get("lon") or 0.0) - (row["lon"] + gap) + 180.0) % 360.0 - 180.0
                if hit.get("transitBody") == row["body"] and (hit.get("speed") or 0) < 0 and abs(off) < 0.001:
                    return hit
            return None

        try:
            exact = in_parallel([lambda row=row: _exact(row) for _at, row in late])
        except Exception as exc:  # noqa: BLE001 — 校正失败不该丢掉整份星历
            _degrade("ephemeris retrograde ingress refinement failed: %s", exc, note=self._RETRO_INGRESS_NOTE)
            return response
        fixed = list(rows)
        for (at, row), hit in zip(late, exact, strict=True):
            if hit is None:
                _degrade("ephemeris retrograde ingress not refined: %s %s", row.get("body"), row.get("datetime"), note=self._RETRO_INGRESS_NOTE)
                continue
            fixed[at] = {**row, **{key: hit[key] for key in ("jd", "datetime", "date", "time", "lon", "speed") if key in hit}}
        fixed.sort(key=lambda row: row.get("jd") or 0)
        return {**response, "ingresses": fixed}

    _RETRO_INGRESS_NOTE = bilingual(
        "星历里有逆行退回上一座的入座，时刻只准到当天（最多晚一天），没能校正到分秒。",
        "The ephemeris lists a retrograde re-entry into the previous sign whose time is only accurate to the day (up to one day late); it could not be refined.",
    )

    @staticmethod
    def _ephemeris_cut_notes(response: dict[str, Any]) -> list[str]:
        """正文每张表最多 60 行（上游 cap）：超出的说清列到哪一天为止，不让人以为后面没有事件。"""
        notes = []
        for key, zh, en in (("ingresses", "入座", "ingresses"), ("transitAspects", "行运触发本命", "transits to the natal chart")):
            items = response.get(key)
            if isinstance(items, list) and len(items) > EPHEMERIS_ROW_CAP:
                last = (items[EPHEMERIS_ROW_CAP - 1] or {}).get("datetime")
                notes.append(bilingual(
                    f"星历的「{zh}」表只列到 {last}（前 {EPHEMERIS_ROW_CAP} 条，区间内还有），之后的没有列出。要看全：缩短区间，或用 planets / transitPlanets 去掉月亮等快星。",
                    f"The ephemeris table of {en} stops at {last} (first {EPHEMERIS_ROW_CAP} rows; the window has more). Shorten the window, or drop the Moon "
                    "and other fast bodies with planets / transitPlanets.",
                ))
        return notes

    @staticmethod
    def _ephemeris_planets(payload: dict[str, Any], field: str) -> list[str]:
        """planets / transitPlanets：列表或逗号分隔串 → 后端星名（按固定次序、去重）；没给 → []；认不出报错。"""
        raw = payload.get(field)
        if raw in (None, "", []):
            return []
        items = raw if isinstance(raw, (list, tuple)) else f"{raw}".replace("，", ",").split(",")
        by_name = {name.lower(): name for name in EPHEMERIS_BODIES}
        picked = {by_name.get(f"{item}".strip().lower(), f"{item}".strip()) for item in items if f"{item}".strip()}
        for item in sorted(picked - set(EPHEMERIS_BODIES)):
            _require_option(item, EPHEMERIS_BODIES, field=field, tool="ephemeris")
        return [name for name in EPHEMERIS_BODIES if name in picked]

    def _run_ephemeris_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        """星历（AstroEphemeris.buildEphemerisSnapshotText）：区间内入座/留逆/朔望弦/食相 + 行运触发本命。

        缺省窗 = 上游 defaultEphemerisWindow：今日起 90 天、含行运触发（startDate/endDate 各自缺省，与页面
        `{...defaults, ...opts}` 同语义）；eclipseTimeMode 是上游全局口径（缺省 max=食甚，非 max 才下发）。
        """
        natal_payload = self._astroextra_natal_payload(payload)
        natal = self._call_remote("/chart", natal_payload)
        # v3.12.0 defaultEphemerisWindow(zone)：「今日」按本盘时区钟面（DateTime.wallClockForChart；无时区 = 本机今日）。
        today = _wall_clock_for_chart(payload.get("zone"))
        given_start = self._astroextra_date(payload, "startDate", code="tool.ephemeris_invalid_window")
        given_end = self._astroextra_date(payload, "endDate", code="tool.ephemeris_invalid_window")
        start_date = given_start or today.strftime("%Y-%m-%d")
        if given_end:
            end_date = given_end
        elif given_start:
            # v3.15.0 ephemerisWindowFromOptions（挂载 ephStartDate / ephEndDate，外部智能体口径）：只给起始日 = 起始日后 90 天
            # 。民用历 JDN 加天数，带号年也对。
            end_date = _civil_date_str_of_jdn(_civil_jdn(*_parse_date_parts(given_start)) + 90)
        else:
            end_date = (today + timedelta(days=90)).strftime("%Y-%m-%d")
        if _civil_jdn(*_parse_date_parts(end_date)) < _civil_jdn(*_parse_date_parts(start_date)):   # 带号年不能比字符串
            raise ToolValidationError(
                f"星历结束日早于开始日：{start_date} → {end_date}"
                f" / ephemeris endDate precedes startDate: {start_date} → {end_date}",
                code="tool.ephemeris_invalid_window",
                details={"startDate": start_date, "endDate": end_date},
            )
        include_transits = payload.get("includeTransits") is not False
        eclipse_mode = f"{payload.get('eclipseTimeMode') or ''}".strip() or "max"
        if eclipse_mode not in {"max", "syzygy"}:
            raise ToolValidationError(
                f"eclipseTimeMode 只能是 max（食甚时刻）或 syzygy（精确朔望）：{eclipse_mode!r}"
                f" / eclipseTimeMode must be 'max' or 'syzygy': {eclipse_mode!r}",
                code="tool.ephemeris_invalid_option",
                details={"field": "eclipseTimeMode", "value": eclipse_mode, "allowed": ["max", "syzygy"]},
            )
        body = {
            **self._astroextra_chart_params(natal_payload),
            "startDate": start_date,
            "endDate": end_date,
            "includeTransits": include_transits,
        }
        if eclipse_mode != "max":
            body["eclipseTimeMode"] = eclipse_mode
        planets = self._ephemeris_planets(payload, "planets")
        transit_planets = self._ephemeris_planets(payload, "transitPlanets") or planets
        if planets:
            body["planets"] = planets
        # 「留」的时刻与顺逆方向直接用上游：v3.15.0 起由位置求黄经极值、方向由速率变号定（此前按留点≈0 速度的正负定向，
        # 是噪声，本仓 v0.40.0–v0.52.x 用 engine/ephemeris_stations.py 按逐日速度纠正；上游修好后撤除）。
        split = include_transits and transit_planets != planets
        response = self._call_remote("/astroextra/ephemeris", {**body, "includeTransits": False} if split else body)
        if split:
            # 行运触发另定星体：再取一次，只用它的行运表与行运截断数。
            transits = self._call_remote("/astroextra/ephemeris", {**body, "planets": transit_planets})
            params = response.get("params") if isinstance(response.get("params"), dict) else {}
            limits = ((transits.get("params") or {}).get("limits") or {}) if isinstance(transits.get("params"), dict) else {}
            merged = {**(params.get("limits") or {}), **{key: value for key, value in limits.items() if key.startswith("transit")}}
            response = {**response, "transitAspects": transits.get("transitAspects"), "params": {**params, "limits": merged}}
        response = self._exact_retrograde_ingresses(natal_payload, response)
        snapshot_text = build_ephemeris_snapshot_text(
            natal,
            response,
            start_date=start_date,
            end_date=end_date,
            include_transits=include_transits,
            now=_clock.now(),
            method_notes=_PREDICTIVE_METHOD_NOTES["ephemeris"],
            planets=planets,
            transit_planets=transit_planets,
        )
        if not snapshot_text:
            raise ToolValidationError(
                f"星历区间 {start_date} 至 {end_date} 内没有任何可列事件（入座/留逆/朔望弦/食相/行运触发皆空；上游此时显示「缺失」）"
                f" / no ephemeris events in {start_date}..{end_date} — widen the window",
                code="tool.ephemeris_empty",
                details={"startDate": start_date, "endDate": end_date, "endpoint": "/astroextra/ephemeris"},
            )
        # data 只带 builder 实际消费的事件表（每日位置/升落现象是页面专属 tab，不进上游 AI 导出；整份 ~0.4 MB）。
        return {
            "_warnings": self._ephemeris_cut_notes(response),
            "window": {
                "startDate": start_date,
                "endDate": end_date,
                "includeTransits": include_transits,
                "eclipseTimeMode": eclipse_mode,
            },
            "ephemeris": {
                key: response.get(key)
                for key in ("params", "ingresses", "stations", "lunarPhases", "eclipses", "transitAspects")
            },
            "natal_params": natal.get("params"),
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="ephemeris", snapshot_text=snapshot_text),
        }

    def _run_returntimeline_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        """回归轴（AstroReturnTimeline.buildReturnTimelineSnapshotText）：逐年太阳返照 + 该年首个月亮返照 + 两盘上升。

        缺省 = 上游 `{startYear: 今年, count: 12}`；后端把 count 夹到 1–40，页面输入框同界——越界直接报错，
        免得段头写「50 年」而表里只有 40 行。
        """
        natal_payload = self._astroextra_natal_payload(payload)
        natal = self._call_remote("/chart", natal_payload)
        start_year = payload.get("startYear")
        if start_year in (None, "", 0):
            # v3.12.0 AstroReturnTimeline.js:18：「今年」按本盘时区钟面（DateTime.wallClockForChart）。
            start_year = _wall_clock_for_chart(payload.get("zone")).year
        count = payload.get("count")
        if count in (None, "", 0):
            count = 12
        try:
            start_year = int(start_year)
            count = int(count)
        except (TypeError, ValueError):
            raise ToolValidationError(
                f"startYear / count 必须是整数：{start_year!r} / {count!r} / startYear and count must be integers",
                code="tool.returntimeline_invalid_range",
                details={"startYear": start_year, "count": count},
            ) from None
        if not 1 <= count <= 40:
            raise ToolValidationError(
                f"回归轴年数 count 须在 1–40 之间（后端上限 40）：{count} / count must be within 1–40 (backend clamp): {count}",
                code="tool.returntimeline_invalid_range",
                details={"count": count, "min": 1, "max": 40},
            )
        body = {**self._astroextra_chart_params(natal_payload), "startYear": start_year, "count": count}
        response = self._call_remote("/astroextra/returns", body)
        rows = response.get("rows")
        if not isinstance(rows, list):
            raise ToolTransportError(
                "回归轴端点返回了意外形状（缺 rows 数组） / /astroextra/returns returned an unexpected shape (no rows list)",
                code="transport.invalid_result_shape",
                details={"endpoint": "/astroextra/returns", "keys": sorted(response)},
            )
        snapshot_text = build_return_timeline_snapshot_text(
            natal,
            rows,
            start_year=start_year,
            count=count,
            now=_clock.now(),
            method_notes=_PREDICTIVE_METHOD_NOTES["returntimeline"],
        )
        if not snapshot_text:
            raise ToolValidationError(
                f"回归轴没有返回任何年份行（startYear={start_year}, count={count}） / the return timeline returned no rows",
                code="tool.returntimeline_empty",
                details={"startYear": start_year, "count": count, "endpoint": "/astroextra/returns"},
            )
        return {
            "range": {"startYear": start_year, "count": count},
            "rows": rows,
            "natal_params": natal.get("params"),
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="returntimeline", snapshot_text=snapshot_text),
        }

    def _run_prenatalsyzygy_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        """产前朔望（AstroPrenatalSyzygy.buildPrenatalSyzygySnapshotText）：回溯最近朔/望 + 以该时刻、出生地起盘。

        第二张盘（朔望时刻 /chart）取不到时上游照出段并写「暂缺」行——同样照写，另经 _degrade 进 envelope.warnings。
        """
        natal_payload = self._astroextra_natal_payload(payload)
        natal = self._call_remote("/chart", natal_payload)
        base = self._astroextra_chart_params(natal_payload)
        syzygy = self._call_remote("/astroextra/prenatal_syzygy", base)
        if not syzygy.get("type"):
            raise ToolValidationError(
                "未能求得产前朔望（极区或星历不可用；上游此时显示「缺失」） / prenatal syzygy could not be solved "
                "(polar latitude or ephemeris unavailable)",
                code="tool.prenatalsyzygy_unavailable",
                details={"endpoint": "/astroextra/prenatal_syzygy", "result": syzygy},
            )
        syzygy_chart: dict[str, Any] | None = None
        moment = split_syzygy_datetime(syzygy.get("datetime"))
        if moment is None:
            _degrade("prenatalsyzygy: 朔望结果缺 datetime，无法以朔望时刻排盘（[产前朔望盘·星体位置] 写「暂缺」行）")
        else:
            try:
                syzygy_chart = self._call_remote("/chart", self._prenatal_syzygy_chart_body(payload, moment))
            except HorosaSkillError as exc:
                _degrade("prenatalsyzygy: 以朔望时刻排盘失败（[产前朔望盘·星体位置] 写「暂缺」行）: %s", exc)
        snapshot_text = build_prenatal_syzygy_snapshot_text(
            natal,
            syzygy,
            syzygy_chart,
            now=_clock.now(),
            method_notes=_PREDICTIVE_METHOD_NOTES["prenatalsyzygy"],
        )
        syzygy_objects = []
        chart_body = syzygy_chart.get("chart") if isinstance(syzygy_chart, dict) else None
        for obj in (chart_body.get("objects") if isinstance(chart_body, dict) else None) or []:
            if isinstance(obj, dict) and obj.get("id"):
                syzygy_objects.append({key: obj.get(key) for key in ("id", "sign", "signlon", "lon") if key in obj})
        return {
            "syzygy": syzygy,
            "syzygy_chart": {
                "params": syzygy_chart.get("params") if isinstance(syzygy_chart, dict) else None,
                "objects": syzygy_objects,
            },
            "natal_params": natal.get("params"),
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="prenatalsyzygy", snapshot_text=snapshot_text),
        }

    def _run_prog_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        """二次推运·回归黄道（astroProgSnapshot.buildProgSnapshotText variant 'prog'）。

        与 vedicprog 同一后端 /astroextra/progressions、同一 builder 族；本支**不下发 zodiacal 覆写**（随盘自身黄道，
        上游 PROG_SNAPSHOT_VARIANTS.prog.zodiacal = null）。缺省 = 上游 targetDate 今天 / targetTime 12:00:00 /
        minorVariant synodic；orb 上游写死 1.5。`datetime`（YYYY-MM-DD HH:MM:SS）只在没给 targetDate 时作目标时刻用
        （后端 build_progressions 的同一回退顺序），目标日期行照实写出，不静默吞。
        """
        natal_payload = self._astroextra_natal_payload(payload)
        natal = self._call_remote("/chart", natal_payload)
        target_date = self._astroextra_date(payload, "targetDate", code="tool.prog_invalid_option")
        target_time_raw = f"{payload.get('targetTime') or ''}".strip()
        if target_date is None and payload.get("datetime"):
            parts = f"{payload['datetime']}".strip().replace("T", " ").split(" ")
            target_date = self._astroextra_date({"datetime": parts[0]}, "datetime", code="tool.prog_invalid_option")
            if not target_time_raw and len(parts) > 1:
                target_time_raw = parts[1]
        target_date = target_date or _today_for_chart(payload.get("zone"))  # v3.12.0：今日按本盘时区
        target_time = "12:00:00"
        if target_time_raw:
            time_match = re.fullmatch(r"(\d{1,2}):(\d{1,2})(?::(\d{1,2}))?", target_time_raw)
            if not time_match or int(time_match.group(1)) > 23 or int(time_match.group(2)) > 59 or int(time_match.group(3) or 0) > 59:
                raise ToolValidationError(
                    f"targetTime 不是合法时刻（要 HH:MM[:SS]）：{target_time_raw!r} / targetTime must be HH:MM[:SS]: {target_time_raw!r}",
                    code="tool.prog_invalid_option",
                    details={"field": "targetTime", "value": target_time_raw},
                )
            target_time = f"{int(time_match.group(1)):02d}:{int(time_match.group(2)):02d}:{int(time_match.group(3) or 0):02d}"
        minor_variant = f"{payload.get('minorVariant') or ''}".strip() or DEFAULT_MINOR_VARIANT
        if minor_variant not in MINOR_VARIANT_LABEL:
            raise ToolValidationError(
                f"minorVariant 只能是 {'/'.join(MINOR_VARIANT_LABEL)}：{minor_variant!r}"
                f" / minorVariant must be one of {', '.join(MINOR_VARIANT_LABEL)}: {minor_variant!r}",
                code="tool.prog_invalid_option",
                details={"field": "minorVariant", "value": minor_variant, "allowed": list(MINOR_VARIANT_LABEL)},
            )
        body = {
            **self._astroextra_chart_params(natal_payload),
            "targetDate": target_date,
            "targetTime": target_time,
            "minorVariant": minor_variant,
            "orb": 1.5,
        }
        variant_zodiacal = PROG_SNAPSHOT_VARIANTS["prog"]["zodiacal"]
        if variant_zodiacal:
            body["zodiacal"] = variant_zodiacal
        response = self._call_remote("/astroextra/progressions", body)
        snapshot_text = build_prog_snapshot_text(
            natal,
            response,
            "prog",
            target_date=target_date,
            target_time=target_time,
            minor_variant=minor_variant,
            now=_clock.now(),
            method_notes=_PREDICTIVE_METHOD_NOTES["prog"],
        )
        if not snapshot_text:
            raise ToolValidationError(
                "推运端点没有返回二次推运位置（上游此时显示「缺失」） / /astroextra/progressions returned no secondary positions",
                code="tool.prog_empty",
                details={"endpoint": "/astroextra/progressions", "targetDate": target_date, "targetTime": target_time},
            )
        return {
            "target": {"targetDate": target_date, "targetTime": target_time, "minorVariant": minor_variant},
            "methods": response.get("methods", []),
            "ageDays": response.get("ageDays"),
            "natal_params": natal.get("params"),
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="prog", snapshot_text=snapshot_text),
        }

    def _run_planetaryarc_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 行星弧 (v2.5.0): /predict/planetaryarc — directs the whole chart by the arc of arcSource (default Moon).
        # 目标时刻缺省 = 上游 todayStr()（明天此刻，AstroPlanetaryArc.js:46）；旧实现缺省成**出生日**（零弧）。
        arc_source = payload.get("arcSource", "Moon")
        _require_option(arc_source, _ARC_SOURCES, field="arcSource", tool="planetaryarc")
        remote_payload = {
            **payload,
            "datetime": payload.get("datetime") or payload.get("targetDate") or _planetaryarc_default_datetime(zone=payload.get("zone")),
            "asporb": payload.get("asporb", 1),
            "arcSource": arc_source,
        }
        response = self._call_remote("/predict/planetaryarc", remote_payload)
        # 后端随回的 natalChart 只有 {hsys,houses,objects,isDiurnal}：无 params/星期/黄道，也无本命 lots——
        # 旧实现经 _as_chart_wrap 的 fallback_lots 把顶层的**向运** lots 当本命 lots 印进 [本命盘配置]。
        # 上游 formatArcSnapshot 的本命块读的是真本命 chartObj（buildPredictiveBirthLines + 星与虚点 + 宫位宫头），
        # 故补拉本命 /chart 顶替之；拉取失败则退回后端那份（_degrade 已留警告）。
        natal_payload = {**payload, "predictive": 0}
        for key in ("datetime", "dirZone", "dirLat", "dirLon"):
            natal_payload.pop(key, None)
        try:
            response = {**response, "natalChart": self._call_remote("/chart", natal_payload)}
        except HorosaSkillError as exc:
            _degrade("planetaryarc natal chart fetch failed: %s", exc)
        snapshot_text = _build_planetaryarc_snapshot_text(response, payload)
        return {
            "chart": response.get("chart"),
            "target": {"datetime": remote_payload["datetime"], "arcSource": arc_source},
            "raw": response,
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="planetaryarc", snapshot_text=snapshot_text),
        }

    def _run_planetaryages_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 行星年龄 (v2.5.0): Ptolemy seven ages of man — reads the natal chart, marks the current band.
        chart_payload = {**payload, "predictive": 0}
        response = self._call_remote("/chart", chart_payload)
        as_of = payload.get("asOf") or payload.get("targetDate")
        moment_lines: list[str] = []
        snapshot_text = _build_planetaryages_snapshot_text(response, as_of, moment_lines=moment_lines)
        return {
            "_moment_lines": moment_lines,
            "chart": response.get("chart"),
            "raw": response,
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="planetaryages", snapshot_text=snapshot_text),
        }

    # 上游挂载齿轮（techniqueMountSettings.js:1237-1274）→ builder opts 的键与值域（aiAnalysisContext.js:2998-3013
    # regen 传的就是这几键）。值域抄 vendored builder 自己的常量表（balbillus.js BALBILLUS_YEAR_TYPES/MODES、
    # triplicityRulers.js TRIPLICITY_SYSTEMS/DIVISIONS、keypoints120.js RELEASE_MODES）——认不出就报错，
    # 不像 builder 那样静默回落缺省。
    _PROGEXTRA_OPTION_DOMAINS: dict[str, dict[str, tuple[str, ...]]] = {
        "balbillus": {
            "startPlanet": ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"),
            # 上游 v3.13.0：年制扩成 utils/timeLordYears.js TIME_LORD_YEAR_TYPES（与 129 年系统共用一张表；v3.14.0 起七档：Bija 拆成 bija / bijaClassic）。
            "yearType": _TIME_LORD_YEAR_TYPES,
            "mode": ("nearest", "forward"),
            # 上游 v3.13.0 新增子限铺法（balbillus.js BALBILLUS_SUB_RULES；缺省 once）。
            "subRule": ("once", "cycle", "fill"),
        },
        "triplicityrulers": {
            "system": ("Dorothean", "Ptolemaic", "PtolemaicWaterVariant"),
            "division": ("thirds", "halves"),
        },
        "keypoints": {"mode": ("soul", "body")},
        # 上游 v3.13.0 utils/yearSystem129.js:33-46（YS129_START_OPTIONS / YS129_ORDERS / YS129_YEAR_TYPES /
        # YS129_SUB_RULES）。入参键带 ys129 前缀（= 上游页面保存键与挂载齿轮键，techniqueMountSettings.js:1509-1518），
        # 下发给 builder 时按 _PROGEXTRA_OPTION_KEYS 换成 opts 键（regenChart.js:263-267 同一映射）。
        "yearsystem129": {
            "ys129StartPlanet": ("sect", "Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"),
            "ys129Order": ("zodiacal", "chaldean"),
            "ys129YearType": _TIME_LORD_YEAR_TYPES,
            "ys129SubRule": ("days", "proportional", "equal"),
        },
    }
    # 入参键 → builder opts 键（未列 = 同名）。
    _PROGEXTRA_OPTION_KEYS: dict[str, dict[str, str]] = {
        "yearsystem129": {
            "ys129StartPlanet": "startPlanet", "ys129Order": "order", "ys129YearType": "yearType", "ys129SubRule": "subRule",
        },
    }
    # triplicityrulers.lifespan：上游齿轮 number 30–120（缺省 75）。
    _TRIPLICITY_LIFESPAN_RANGE = (30, 120)

    def _progextra_options(self, payload: dict[str, Any], technique: str) -> dict[str, Any]:
        options: dict[str, Any] = {}
        for field, allowed in self._PROGEXTRA_OPTION_DOMAINS.get(technique, {}).items():
            value = payload.get(field)
            if value is None:
                continue
            _require_option(value, allowed, field=field, tool=technique)
            options[self._PROGEXTRA_OPTION_KEYS.get(technique, {}).get(field, field)] = value
        if technique == "triplicityrulers" and payload.get("lifespan") is not None:
            lifespan = _finite_number(payload.get("lifespan"))
            low, high = self._TRIPLICITY_LIFESPAN_RANGE
            if lifespan is None or not low <= lifespan <= high:
                raise ToolValidationError(
                    f"triplicityrulers 的 lifespan={payload.get('lifespan')!r} 须在 {low}–{high} 之间 / "
                    f"lifespan must be a number within {low}-{high}.",
                    code="tool.predictive_invalid_option",
                    details={"tool": technique, "field": "lifespan", "value": payload.get("lifespan"), "allowed": [low, high]},
                )
            options["lifespan"] = lifespan
        return options

    @staticmethod
    def _progextra_payload(
        technique: str, chart: dict[str, Any], options: dict[str, Any], result: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """horosa-core-js progextra 的入参。`now_ms` 把服务层的「此刻」（`_clock.now()`，测试可冻结）交给 JS：builder 的
        定位行（当前主限 / 当前年龄点 / 当前分配星…）按 `Date.now()` 算，progextra 在调用期间把它钉到这个瞬时——
        与 Python 侧 [当前时点] 同一个「此刻」。"""
        payload: dict[str, Any] = {
            "technique": technique, "chart": chart, "options": options,
            "now_ms": int(_clock.now().astimezone().timestamp() * 1000),
        }
        if result is not None:
            payload["result"] = result
        return payload

    @staticmethod
    def _progextra_unpack(technique: str, js: Any) -> tuple[str, list[str], str]:
        """progextra 回包 → (snapshot_text, [当前时点] 定位行, 失败原因)；builder 失败经 _degrade 进 envelope 警告。"""
        if not isinstance(js, dict):
            return "", [], "progextra returned a non-object"
        # builder 自算的 [当前时点] 定位行（当前主限 / 当前所处阶段 / 当前推运月相…）。
        moment_lines = [f"{line}" for line in (js.get("moment_lines") or []) if line]
        js_data = js.get("data") if isinstance(js.get("data"), dict) else {}
        error = ""
        if js_data.get("ok") is False:
            error = f"{js_data.get('reason') or ''} {js_data.get('error') or ''}".strip()
            _degrade("progextra builder failed (technique=%s): %s", technique, error)
        return f"{js.get('snapshot_text') or ''}".strip(), moment_lines, error

    def _run_progextra_js_tool(self, payload: dict[str, Any], technique: str) -> dict[str, Any]:
        # v2.5.0 推运 builders that are too algorithm-heavy to re-port (balbillus 129年旺距削减 / persiandirected /
        # yearsystem129): cast the natal /chart, then run the vendored 星阙 frontend builder via horosa-core-js,
        # which emits the single-section snapshot text directly.
        options = self._progextra_options(payload, technique)
        chart_payload = {**payload, "predictive": 0}
        chart_payload.pop("datetime", None)
        chart_payload.pop("dirZone", None)
        chart_payload.pop("dirLat", None)
        chart_payload.pop("dirLon", None)
        response = self._call_remote("/chart", chart_payload)
        try:
            js = self.js_client.run("progextra", self._progextra_payload(technique, response, options))
        except ToolTransportError as exc:
            if f"{exc.code}".startswith("js_engine."):
                raise  # 引擎缺失 / node 过旧：原码自带安装与 HOROSA_CORE_JS_ROOT 的恢复提示，原样上抛
            js, js_error = None, f"{exc}"
        except Exception as exc:  # noqa: BLE001 — builder 内部异常同样按「没算出」报，不吞成占位
            js, js_error = None, f"{exc}"
        snapshot_text, moment_lines = "", []
        if js is not None:
            snapshot_text, moment_lines, js_error = self._progextra_unpack(technique, js)
        if not snapshot_text:
            # 此前这里返回 ok=true + 每段占位（W-6）：与兄弟技法（agepoint / distributions / 推运图族）不一致，
            # 也违反「勿落 generated_template 假导出」（AGENTS §5.9）。现在同样结构化报错。
            raise ToolValidationError(
                f"{technique} 的本地 JS 推运引擎没有算出结果{f'：{js_error}' if js_error else ''}"
                f" / the local JS engine returned no {technique} result",
                code=tool_code(technique, "empty_snapshot"),
                details={"tool": technique, "options": options, "js_error": js_error},
            )
        return {
            "chart": response.get("chart"),
            "options": options,
            "_moment_lines": moment_lines,
            "raw": response,
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique=technique, snapshot_text=snapshot_text),
        }

    def _run_balbillus_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # Balbillus 129年系统（旺距削减）: vendored JS builder (see horosa-core-js progextra).
        return self._run_progextra_js_tool(payload, "balbillus")

    # 多重回归 (星阙 v2.6.x): 土/木/月交三体返照。上游前端 buildExtraReturnsSnapshotText 是「请求型」——
    # 逐体拉 /astroextra/planetreturn。skill 把这三次后端调用放在 Python 侧（headless JS 不发 HTTP），
    # 再按上游同格式拼 [多重回归] 段。
    # 上游 AstroExtraReturns.js BODIES（页面可逐个查看的十一体，键 / 中文名 / 周期；测试读上游源逐项对拍）与 AI 快照缺省三体。
    _EXTRARETURNS_ALL_BODIES = (
        ("Saturn", "土星返照", "≈29.5 年"), ("Jupiter", "木星返照", "≈11.9 年"), ("Node", "月交返照", "≈18.6 年"),
        ("Sun", "太阳返照", "≈1 年"), ("Moon", "月亮返照", "≈27.3 天"), ("Mercury", "水星返照", "≈1 年"),
        ("Venus", "金星返照", "≈1 年"), ("Mars", "火星返照", "≈1.9 年"), ("Uranus", "天王星返照", "≈84 年"),
        ("Neptune", "海王星返照", "≈165 年"), ("Pluto", "冥王星返照", "≈248 年"),
    )
    _EXTRARETURNS_SNAPSHOT_BODIES = ("Saturn", "Jupiter", "Node")
    # COUNT_OPTIONS（页面下拉）与缺省回数 EXTRA_RETURN_SNAPSHOT_COUNT（与组件 state.count=5 对齐）。
    _EXTRARETURNS_COUNT_OPTIONS = (1, 2, 3, 4, 5, 6, 8, 10, 12)
    _EXTRARETURNS_COUNT = 5

    @classmethod
    def _extrareturns_pick(cls, payload: dict[str, Any]) -> tuple[list[tuple[str, str, str]], int]:
        """星阙 v3.15.0 挂载设置 erBodies / erCount（buildExtraReturnsSnapshotText opts）：星体按页面表的顺序出、缺 = 三体，
        回数只认下拉里的档、缺 = 5。上游对认不出的键 / 档静默丢弃回缺省；skill 报错（不让「要了海王星却出土木交」无声发生）。"""
        known = [key for key, _cn, _period in cls._EXTRARETURNS_ALL_BODIES]
        raw_bodies = payload.get("erBodies")
        if raw_bodies in (None, "", []):
            picked = list(cls._EXTRARETURNS_SNAPSHOT_BODIES)
        else:
            items = raw_bodies if isinstance(raw_bodies, (list, tuple)) else f"{raw_bodies}".replace("，", ",").split(",")
            picked = [f"{item}".strip() for item in items if f"{item}".strip()]
            bad = [item for item in picked if item not in known]
            if bad or not picked:
                _require_option(bad[0] if bad else raw_bodies, tuple(known), field="erBodies", tool="extrareturns")
        raw_count = payload.get("erCount")
        count = cls._EXTRARETURNS_COUNT
        if raw_count not in (None, ""):
            try:
                count = int(f"{raw_count}".strip())
            except ValueError:
                count = -1
            if isinstance(raw_count, bool) or count not in cls._EXTRARETURNS_COUNT_OPTIONS:
                # 值域闸按字符串比（True == 1 在 `in` 下会混过去）
                _require_option(f"{raw_count}", tuple(f"{n}" for n in cls._EXTRARETURNS_COUNT_OPTIONS), field="erCount", tool="extrareturns")
        return [body for body in cls._EXTRARETURNS_ALL_BODIES if body[0] in picked], count

    @staticmethod
    def _extrareturns_node_type_text(natal_params: dict[str, Any] | None, payload: dict[str, Any]) -> str:
        """上游 AstroExtraReturns.js:44-48 nodeTypeText(chartObj)：本盘 westNodeType / guolaoNodeType 为 'true' → 真交点，
        否则平交点（缺省）。chartObj.params 取本命 /chart 回显，回显缺键时退回请求载荷（同一组排盘参数）。"""
        params = natal_params if isinstance(natal_params, dict) else {}

        def pick(key: str) -> Any:
            return params.get(key) if params.get(key) is not None else payload.get(key)

        return "真交点" if pick("westNodeType") == "true" or pick("guolaoNodeType") == "true" else "平交点"

    @staticmethod
    def _extrareturns_body_line(cn: str, period: str, resp: dict[str, Any], rows: list[dict[str, Any]], node_txt: str = "") -> str:
        """逐字镜像上游 AstroExtraReturns.js:72-82（v3.13.0）的每体一行。

        [Q-366/T-345] 后端同一回列全部逆行三过（passes，顺→逆→顺）：>1 过时写 `第N回 d1/d2(逆)/d3`，
        单过仍是一个日期；行尾追加各回时刻 + 本命黄经（toFixed(1)，与 UI 同口径）。v3.13.0：后端在星历范围外求不到的回
        带 `found: false` → 日期格写「范围内未找到」、时刻格写「-」；月交行在体名后标（真交点）/（平交点）。
        """
        def passes_of(row: dict[str, Any]) -> list[Any]:
            passes = row.get("passes")
            return passes if isinstance(passes, list) else []

        def dates_cell(row: dict[str, Any]) -> str:
            if row.get("found") is False:
                return f"第{_ptext.js_str(row.get('which'))}回 范围内未找到"
            passes = passes_of(row)
            if len(passes) > 1:
                joined = "/".join(
                    f"{pp.get('date')}{'(逆)' if pp.get('retrograde') else ''}" for pp in passes if isinstance(pp, dict)
                )
                return f"第{_ptext.js_str(row.get('which'))}回 {joined}"
            return f"第{_ptext.js_str(row.get('which'))}回 {row.get('date')}"

        dates_txt = "，".join(dates_cell(row) for row in rows)
        times_txt = "，".join(
            f"第{_ptext.js_str(row.get('which'))}回 {'-' if row.get('found') is False else (row.get('time') or '-')}" for row in rows
        )
        natal_lon = resp.get("natalLon")
        natal_lon_txt = f"；本命黄经 {_ptext.js_to_fixed(natal_lon, 1)}°" if natal_lon is not None else ""
        node = f"（{node_txt}）" if node_txt else ""
        return f"{cn}{node}（{period}）：{dates_txt}；时刻：{times_txt}{natal_lon_txt}"

    def _extrareturns_after(self, payload: dict[str, Any], bodies: list[tuple[str, str, str]], after: str) -> tuple[str, list[dict[str, Any]]]:
        """[指定日期后的回归]（skill 自加，给 erAfter 才出）：上游从出生起数第 1…12 回，三十多岁的人问「下一次金星回归」查不到。

        不另算：用星历端点「行运星 0° 合本命同一颗星」的精确时刻（与星历页同一引擎），区间 = 该日起 732 天（端点上限）。"""
        names = {key: cn for key, cn, _period in bodies if key != "Node"}   # 端点的行运星表没有月交点
        end = _civil_date_str_of_jdn(_civil_jdn(*_parse_date_parts(after)) + 731)
        lines = ["[指定日期后的回归]", f"区间：{after} 至 {end}（以本命盘时区计；逆行会使同一次回归经过两到三遍）"]
        hits: list[dict[str, Any]] = []
        if names:
            response = self._call_remote("/astroextra/ephemeris", {
                **self._astroextra_chart_params(self._astroextra_natal_payload(payload)), "startDate": after, "endDate": end,
                "includeTransits": True, "planets": list(names), "natalPoints": list(names), "aspects": [0],
            })
            rows = response.get("transitAspects") if isinstance(response, dict) else None
            if not isinstance(rows, list):
                raise ToolTransportError(
                    "星历端点返回了意外形状（缺 transitAspects） / /astroextra/ephemeris returned no transitAspects list",
                    code="transport.invalid_result_shape", details={"endpoint": "/astroextra/ephemeris"},
                )
            hits = [{"body": row["transitBody"], "datetime": row.get("datetime"), "retrograde": (row.get("speed") or 0) < 0}
                    for row in rows if isinstance(row, dict) and row.get("transitBody") == row.get("natalPoint")]
        for key, cn in names.items():
            shown = [f"{hit['datetime']}{'（逆行经过）' if hit['retrograde'] else ''}" for hit in hits if hit["body"] == key]
            lines.append(f"{cn}：{'、'.join(shown) if shown else '这段时间内没有'}")
        if any(key == "Node" for key, _cn, _period in bodies):
            lines.append("月交返照：这里不列，见 [多重回归]")
        return "\n".join(lines), hits

    def _run_extrareturns_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        bodies, count = self._extrareturns_pick(payload)   # 先校验（坏值在任何后端调用之前报）
        after = self._astroextra_date(payload, "erAfter", code="tool.extrareturns_invalid_date")
        remote_base = {**payload, "predictive": 0}
        for key in ("datetime", "dirZone", "dirLat", "dirLon", "erBodies", "erCount", "erAfter"):
            remote_base.pop(key, None)
        lines = ["[多重回归]"]
        # 本命盘先取（[起盘信息] + 月交行的真/平交点标注都读它；上游 chartObj 同一份）。
        natal_header = self._natal_header("extrareturns", remote_base)
        node_txt = self._extrareturns_node_type_text((natal_header or {}).get("params"), payload)
        for body_key, cn, period in bodies:
            try:
                resp = self._call_remote(
                    "/astroextra/planetreturn", {**remote_base, "body": body_key, "count": count}
                )
            except Exception as exc:
                _degrade("extrareturns planetreturn failed (body=%s): %s", body_key, exc)
                continue
            rows = resp.get("returns") if isinstance(resp, dict) else None
            if not isinstance(rows, list) or not rows:
                continue
            rows = [r for r in rows if isinstance(r, dict)]
            if rows:
                lines.append(self._extrareturns_body_line(cn, period, resp, rows, node_txt if body_key == "Node" else ""))
        snapshot_text = "\n".join(lines) if len(lines) > 1 else ""
        result: dict[str, Any] = {}
        if natal_header:
            result["natalHeader"] = natal_header
        if after:
            section, result["upcoming"] = self._extrareturns_after(payload, bodies, after)
            snapshot_text = f"{snapshot_text}\n\n{section}" if snapshot_text else section
        # [日月返照年表]（v0.33.0 批 I-3，/astroextra/returns）：逐年日返/月返精确时刻 + 返照上升。
        # 条件段：给 timelineStartYear/timelineCount 才产，零回归。
        if payload.get("timelineStartYear") is not None or payload.get("timelineCount") is not None:
            timeline_remote = {**remote_base}
            if payload.get("timelineStartYear") is not None:
                timeline_remote["startYear"] = payload.get("timelineStartYear")
            if payload.get("timelineCount") is not None:
                timeline_remote["count"] = payload.get("timelineCount")
            timeline = self._call_remote("/astroextra/returns", timeline_remote)
            t_rows = timeline.get("rows") if isinstance(timeline, dict) else None
            if not isinstance(t_rows, list):
                raise ToolTransportError(
                    "日月返照年表端点返回了意外形状。",
                    code="tool.extrareturns_timeline_failed",
                    details={"endpoint": "/astroextra/returns"},
                )
            result["timeline"] = t_rows
            timeline_lines = ["[日月返照年表]"]
            for row in t_rows:
                if not isinstance(row, dict):
                    continue
                solar = row.get("solarReturn") if isinstance(row.get("solarReturn"), dict) else {}
                lunar = row.get("lunarReturn") if isinstance(row.get("lunarReturn"), dict) else {}
                solar_asc = row.get("solarAsc") if isinstance(row.get("solarAsc"), dict) else {}
                lunar_asc = row.get("lunarAsc") if isinstance(row.get("lunarAsc"), dict) else {}
                bits = [f"{row.get('year')}："]
                if solar.get("datetime"):
                    asc_txt = f"（升 {_sign_degree(solar_asc.get('lon'))}）" if solar_asc.get("lon") is not None else ""
                    bits.append(f"日返 {solar.get('datetime')}{asc_txt}")
                if lunar.get("datetime"):
                    asc_txt = f"（升 {_sign_degree(lunar_asc.get('lon'))}）" if lunar_asc.get("lon") is not None else ""
                    bits.append(f"　首月返 {lunar.get('datetime')}{asc_txt}")
                timeline_lines.append("".join(bits))
            section = "\n".join(timeline_lines)
            snapshot_text = f"{snapshot_text}\n\n{section}" if snapshot_text else section
        result["snapshot_text"] = snapshot_text
        result["export_snapshot"] = self._augment_export_payload(technique="extrareturns", snapshot_text=snapshot_text)
        return result

    def _run_yearsystem129_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 129 年系统：上游 v3.13.0 删了后端 astrostudy/yearsystem129.py（/chart 不再回 predictives.yearsystem129——
        # 旧 runner 读这个字段，于是恒出「本盘无数据」）。现由 vendored 上游 utils/yearSystem129.js 在本命盘上推算
        # （horosa-core-js progextra），起始星 / 次序 / 年制 / 子限铺法四项经 ys129* 入参下发。
        return self._run_progextra_js_tool(payload, "yearsystem129")

    @staticmethod
    def _persian_target_datetime(payload: dict[str, Any]) -> str:
        """datetime → 'YYYY-MM-DD HH:mm:ss'；只给日期补正午（与上游 predict 面板日期选择同义）。
        「只有日期」按日期段整串判（公元前 '-0450-03-21' 11 个字符、五位年 12 个——旧 len()==10 判不出、不补正午）。"""
        target = str(payload.get("datetime") or "").strip().replace("/", "-").replace("T", " ")
        if target and _date_part_of(target) == target:
            target = f"{target} 12:00:00"
        return target

    def _run_persiandirected_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 波斯向运 (Persian Directed)：纯算术读本命盘 objects/houses/birth（上游 AstroPersianDirected.js）。
        # F6（上游 v3.11 [Q-168/T-102]）：主表此前写死 1°/年·顺向·90 年，声明的 rateKey/direction 只进了
        # 可选的指定日期盘；现在 rateKey/direction/maxYears 同时驱动主表（= 上游 builder opts）。
        # 上游 v3.14.0：rateKey 多一档 periodic（周期律：十星各按自身周期）；persianYear 年长五档（缺省 solar，结果不变）。
        rate_key = payload.get("rateKey")
        direction = payload.get("direction")
        max_years = payload.get("maxYears")
        persian_year = payload.get("persianYear")
        if rate_key is not None:
            _require_option(rate_key, tuple(_PERSIAN_RATE), field="rateKey", tool="persiandirected")
        if direction is not None:
            _require_option(direction, ("direct", "converse"), field="direction", tool="persiandirected")
        if persian_year is not None:
            _require_option(persian_year, tuple(_PERSIAN_YEAR_TYPES), field="persianYear", tool="persiandirected")
        if max_years is not None:
            number = _finite_number(max_years)
            if number is None or number <= 0:
                raise ToolValidationError(
                    f"persiandirected 的 maxYears={max_years!r} 必须为正数 / maxYears must be a positive number "
                    f"(上游齿轮五档 {list(_PERSIAN_MAX_YEARS_OPTIONS)})。",
                    code="tool.predictive_invalid_option",
                    details={"tool": "persiandirected", "field": "maxYears", "value": max_years,
                             "allowed": list(_PERSIAN_MAX_YEARS_OPTIONS)},
                )
        chart_payload = {**payload, "predictive": 0}
        chart_payload.pop("datetime", None)
        chart_payload.pop("dirZone", None)
        chart_payload.pop("persianYear", None)   # 向运口径，不是起盘参数
        response = self._call_remote("/chart", chart_payload)
        target = self._persian_target_datetime(payload) if payload.get("datetime") else ""
        moment_lines: list[str] = []
        snapshot_text = _build_persiandirected_snapshot_text(
            response,
            {"rateKey": rate_key, "direction": direction, "maxYears": max_years, "persianYear": persian_year, "datetime": target},
            moment_lines=moment_lines,
        )
        result: dict[str, Any] = {
            "chart": response.get("chart"),
            "raw": response,
            "_moment_lines": moment_lines,
        }
        # [指定日期向运盘]（v0.33.0 批 I-2）：datetime 时后端整铸该日向运盘（/predict/persianchart，
        # getPersianDirectedByDate）。条件段：缺省不产，零回归。
        if payload.get("datetime"):
            directed = self._persianchart_by_date(payload)
            result["directed_chart"] = directed
            section = _build_persianchart_section_text(directed, persian_year)
            if snapshot_text and section:
                snapshot_text = f"{snapshot_text}\n\n{section}"
        result["snapshot_text"] = snapshot_text
        result["export_snapshot"] = self._augment_export_payload(
            technique="persiandirected", snapshot_text=snapshot_text
        )
        return result

    def _persianchart_by_date(self, payload: dict[str, Any]) -> dict[str, Any]:
        # toSlashDate：只换数字之间的 '-'（旧 replace("-", "/") 连公元前前导负号一起换掉）
        target = _to_slash_date(self._persian_target_datetime(payload))
        remote = {**payload, "datetime": target, "predictive": 0}
        # 上游 v3.11 [Q-173]：/predict/persianchart 按 dirZone 解释目标时刻（空则本命时区）——dirZone 必须透传，
        # 不能再剥。
        # persianYear（v3.14.0）：后端按它把「目标时刻 − 出生」折成向运年龄（webpredictsrv / Java PredictiveController 同名键）。
        for key in ("rateKey", "direction", "nodeRetrograde", "dirZone", "persianYear"):
            if payload.get(key) is None:
                remote.pop(key, None)
        return self._call_remote("/predict/persianchart", remote)

    def _run_firdaria_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        remote_payload = {**payload, "predictive": True}
        response = self._call_remote("/chart", remote_payload)
        snapshot_text = _build_firdaria_snapshot_text(response)
        result = {
            "chart": response.get("chart"),
            "params": response.get("params", remote_payload),
            "predictives": response.get("predictives", {}),
            "firdaria": response.get("predictives", {}).get("firdaria", {}) if isinstance(response.get("predictives"), dict) else [],
            "snapshot_text": snapshot_text,
        }
        result["export_snapshot"] = self._augment_export_payload(technique="firdaria", snapshot_text=snapshot_text)
        return result

    def _run_decennials_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        remote_payload = {**payload, "predictive": True}
        response = self._call_remote("/chart", remote_payload)
        response = dict(response)
        if "params" not in response or not isinstance(response.get("params"), dict):
            response["params"] = remote_payload
        settings = {
            "startMode": payload.get("startMode", DECENNIAL_START_MODE_SECT_LIGHT),
            "orderType": payload.get("orderType", DECENNIAL_ORDER_ZODIACAL),
            "dayMethod": payload.get("dayMethod", DECENNIAL_DAY_METHOD_VALENS),
            "calendarType": payload.get("calendarType", DECENNIAL_CALENDAR_TRADITIONAL),
        }
        ai_state = {
            "aiMode": payload.get("aiMode", "l1_all"),
            "aiL1Idx": payload.get("aiL1Idx", 0),
            "aiL2Idx": payload.get("aiL2Idx", 0),
            "aiL3Idx": payload.get("aiL3Idx", 0),
        }
        timeline = build_decennial_timeline(response, settings)
        snapshot_holder = {"chart": response.get("chart"), "params": response.get("params"), "timeline": timeline}
        snapshot_text = _build_decennials_snapshot_text(snapshot_holder, settings, ai_state)
        result = {
            "chart": response.get("chart"),
            "params": response.get("params"),
            "timeline": timeline,
            "settings": settings,
            "aiState": ai_state,
            "snapshot_text": snapshot_text,
        }
        result["export_snapshot"] = self._augment_export_payload(technique="decennials", snapshot_text=snapshot_text)
        return result
