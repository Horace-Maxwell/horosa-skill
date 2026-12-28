"""世俗盘 runner（MundaneRunners）：入宫盘求解、地区盘、子盘段、类型卡、食相 / 周期任务。"""
from __future__ import annotations

from typing import Any

from horosa_skill.errors import ToolValidationError, bilingual
from horosa_skill.service._common import (
    _ad_of_date,
    _chart_at_moment_date_fields,
    _civil_date_str_of_ms,
    _civil_shift_moment,
    _civil_wall_ms_of_moment,
    _js_math_round,
    _leading_year_of,
    _render_snapshot_text,
    _shift_moment,
    _solunar_body_lon,
)
from horosa_skill.service._context import _degrade, attach_together
from horosa_skill.service.text.astro_core import (
    _lon_to_sign_degree,
    _mundane_chart_digest,
)
from horosa_skill.service.text.chart_family import _build_astro_snapshot_text
from horosa_skill.service.text.predictive import _today_for_chart


class MundaneRunners:
    # 恒星派入境（solunar）盘型表：逐字取自上游 divination/mundane/solunar.js 的 SOLUNAR_TYPES。
    _SOLUNAR_TYPES = {
        "capsolar": {"body": "sun", "target": 270.0, "approx": "01-14"},
        "arisolar": {"body": "sun", "target": 0.0, "approx": "04-14"},
        "cansolar": {"body": "sun", "target": 90.0, "approx": "07-16"},
        "libsolar": {"body": "sun", "target": 180.0, "approx": "10-17"},
        "caplunar": {"body": "moon", "target": 270.0, "approx": None},
        "arilunar": {"body": "moon", "target": 0.0, "approx": None},
        "canlunar": {"body": "moon", "target": 90.0, "approx": None},
        "liblunar": {"body": "moon", "target": 180.0, "approx": None},
    }
    _SOLUNAR_WEIGHTS = ("scheme_a", "scheme_b")  # 权重方案，同 vendored solunar.js 的 SOLUNAR_WEIGHTS（认不出它静默取 scheme_a）
    _SOLUNAR_MEAN_SPEED = {"sun": 0.98565, "moon": 13.17640}  # °/日，同上游 solunar.js 的 MEAN_SPEED

    def _solve_sidereal_ingress(
        self, type_key: str, year: str, payload: dict[str, Any], *, ayanamsa: str = "fagan_bradley"
    ) -> tuple[str, dict[str, Any]] | None:
        """迭代 /chart 求某体入某恒星黄道度的时刻（上游 solveSiderealIngress 的 Python 端口）。

        🔴 上游 solunar.js:150-157 明确警告的陷阱，这里逐条照搬：
        - **首步的带符号最短弧**只在「近种子」时才允许取负。太阳有 approx（±2 日内）算近种子；
          月盘无 approx、种子固定 1/1 属**远种子**，月速 13°/日、距目标常 >180°，首步若允许取负
          会有约半数年份收敛到上一年 12 月的回归。故远种子首步只许向前，其后各步已贴近真根，
          恢复双向微调。
        - 收敛判据 |diff| < 0.002°（约 7″；太阳约 3 分钟）。
        - 迭代上限：太阳 4 次、月 6 次。
        """
        spec = self._SOLUNAR_TYPES.get(type_key)
        if not spec:
            return None
        body = spec["body"]
        speed = self._SOLUNAR_MEAN_SPEED[body]
        moment = f"{year}-{spec['approx']} 12:00:00" if spec["approx"] else f"{year}-01-01 12:00:00"
        near_seed = spec["approx"] is not None
        chart: dict[str, Any] = {}
        for step in range(4 if body == "sun" else 6):
            # momentPipeline.chartAtMoment：ad / date / time 都取自时刻本身（DateTime.parse → format），不沿用页面 ad；
            # 日期只换数字间的分隔符——旧 replace("-", "/") 连公元前的前导负号一起换掉。
            chart = self._call_remote(
                "/chart",
                {
                    **_chart_at_moment_date_fields(moment),
                    "zone": payload.get("zone") or "+08:00",
                    "lat": payload.get("lat") or "31n13",
                    "lon": payload.get("lon") or "121e28",
                    "gpsLat": payload.get("gpsLat"),
                    "gpsLon": payload.get("gpsLon"),
                    "zodiacal": 1,
                    "siderealAyanamsa": ayanamsa,
                    "hsys": 10,
                    "tradition": 0,
                    "predictive": 0,
                },
            )
            lon = _solunar_body_lon(chart, body)
            if lon is None:
                return None
            diff = (spec["target"] - lon) % 360.0  # 前向弧（入境=向前到达目标）
            if diff > 180.0 and (near_seed or step > 0):
                diff -= 360.0
            if abs(diff) < 0.002:
                break
            moment = _shift_moment(moment, diff / speed)
        return moment, chart

    # 年之九主：九职的入境目标度与种子日，逐字取自上游 vedicMundane.js 的 EVENT_TARGET / APPROX_DAY。
    _NAVANAYAKA_EVENTS = {
        "ingress_0": (0.0, "04-14"),
        "ingress_60": (60.0, "06-15"),
        "ingress_90": (90.0, "07-16"),
        "ingress_120": (120.0, "08-17"),
        "ingress_180": (180.0, "10-17"),
        "ingress_240": (240.0, "12-16"),
        "ingress_270": (270.0, "01-14"),
        "ingress_ardra": (66 + 40 / 60, "06-22"),
    }
    # 各职取哪次入境（key → 事件 / 年偏移），同上游 NAVANAYAKA_OFFICES；职名、管辖与判语由 JS 取 vendored 那张表。
    # 🔴 干主 yearOffset=1：吠陀太阳年自梅沙入境起，摩羯入境（01-14）落在**次一公历年**才属同一年；与其余八职同传 year
    # 会取到梅沙年首之前 3 个月的那次，归属上一年度（上游原注）。
    _NAVANAYAKA_OFFICES = (
        ("raja", "lunar_new_year", 0), ("mantri", "ingress_0", 0), ("senadhipati", "ingress_120", 0),
        ("sasyadhipati", "ingress_90", 0), ("dhanyadhipati", "ingress_240", 0), ("arghadhipati", "ingress_60", 0),
        ("meghadhipati", "ingress_ardra", 0), ("rasadhipati", "ingress_180", 0), ("nirasadhipati", "ingress_270", 1),
    )

    def _solve_vedic_ingress(self, event_key: str, year: int, payload: dict[str, Any]) -> str | None:
        """太阳入某恒星黄道度（Lahiri）的时刻（上游 solveVedicSolarIngress 的 Python 端口）。

        与恒星派那支的关键差异：**首步也须取最短带符号弧**（上游 :60-62 明确写了「曾加 i>0 守卫 →
        种子晚于真实入境时 diff≈360⁻ 被当成向前一整年，收敛到次年的入境盘」）。九职的种子都是
        approx 近似日，属近种子，故无远种子那条限制。
        """
        spec = self._NAVANAYAKA_EVENTS.get(event_key)
        if not spec:
            return None
        target, approx = spec
        moment = f"{year}-{approx} 12:00:00"
        for _ in range(4):
            chart = self._call_remote(
                "/chart",
                {
                    **_chart_at_moment_date_fields(moment),  # chartAtMoment：纪元随时刻（见 _solve_sidereal_ingress）
                    "zone": payload.get("zone") or "+08:00",
                    "lat": payload.get("lat") or "31n13",
                    "lon": payload.get("lon") or "121e28",
                    "gpsLat": payload.get("gpsLat"),
                    "gpsLon": payload.get("gpsLon"),
                    "zodiacal": 1,
                    "siderealAyanamsa": "lahiri",
                    "hsys": 0,
                    "tradition": 0,
                    "predictive": 0,
                },
            )
            lon = _solunar_body_lon(chart, "sun")
            if lon is None:
                return None
            diff = (target - lon) % 360.0
            if diff > 180.0:
                diff -= 360.0  # 首步也取最短带符号弧 —— 见 docstring
            if abs(diff) < 0.002:
                return moment
            # 上游 v3.13.0 vedicMundane.js:66-69：民用历墙钟轴挪（1582 以前儒略历），认不出即停（chart:null）。
            next_moment = _civil_shift_moment(moment, _js_math_round(diff / 0.98565 * 86400000))
            if not next_moment:
                return moment
            moment = next_moment
        return moment

    def _solve_navanayaka(self, year: int, mesha_moment: str, payload: dict[str, Any]) -> list[dict[str, Any]]:
        """[年之九主] 各职的时刻（上游 computeNavanayaka）：八职各求一次恒星入境，「王」取梅沙入境前 35 日窗内最后一次新月。
        职星（那天的星期主）、判语由 JS 定。任一职求不出只空那一职。"""
        offices: list[dict[str, Any]] = []
        for key, event, offset in self._NAVANAYAKA_OFFICES:
            moment = None
            if event == "lunar_new_year":
                moment = self._last_new_moon_before(mesha_moment, payload)
            else:
                try:
                    moment = self._solve_vedic_ingress(event, year + offset, payload)
                except Exception as exc:  # noqa: BLE001 — 单职失败只留空
                    _degrade("navanayaka office %s failed: %s", key, exc)
            offices.append({"key": key, "moment": moment})
        return offices

    def _last_new_moon_before(self, moment: str, payload: dict[str, Any]) -> str | None:
        """梅沙入境那天为止的 35 日里最后一次新月。

        以前借 /astroextra/prenatal_syzygy，它回的是「之前最近一次朔**或望**」：那次是满月时，「王」就按满月那天的星期定了职星。"""
        at = _civil_wall_ms_of_moment(moment)
        if at is None:
            return None
        try:
            hits = self._mundane_events(payload, "newmoon", at - 35 * 86400000, at)
        except Exception as exc:  # noqa: BLE001 — 王位留空
            _degrade("navanayaka raja new moon failed: %s", exc)
            return None
        return hits[-1][1] if hits else None

    # 世运口径（上游页面设置 MUNDANE_PAGE_SETTINGS，MundaneMain.js:526-533 + 吠陀世运输入 :1330-1340）：进每张卡的 extra
    # （buildMundaneCardSections 读 ex.mundaneRuleset / mundaneOrbScheme / mundaneIngressRule / vedic*），规则集行进快照头。
    _MUNDANE_SETTING_KEYS = (
        "mundaneRuleset", "mundaneOrbScheme", "mundaneIngressRule", "vedicDashaYearLen", "vedicFoundingYear", "vedicNatalAsc",
    )
    # 世运专属输入：不进 /chart 请求体（其余键 = 页面 fields：黄道/岁差/宫制/古典全局键，与 astro 盘同一套）。
    # 行星周期盘型（mundaneType='cycles'）的页面设置（上游 v3.14.0）：世运周期表 = utils/mundaneCycles.js 的 MUNDANE_CYCLE_SETTINGS
    # （当前表 + 14 个选项键，键名照上游）；Barbault 两键 = MUNDANE_PAGE_SETTINGS 的 bbSet / bbHarm（MundaneMain.js:542-543）。
    # 值域由 JS 按引擎自带表校验（mundane_cards action=settings）；数值型选项先在这里归一成整数（上游 oneOf 是严格相等）。
    _MUNDANE_CYCLE_OPTION_KEYS = (
        "cycleTable", "conjKind", "meanTable", "flood", "cycleYear", "firdariaLevel", "firdariaYears", "profRate", "profBase",
        "dawrStart", "eraKind", "ingressPoint", "cycleVariant", "mpdKey", "weatherMonths",
    )
    _MUNDANE_CYCLE_INT_KEYS = ("firdariaYears", "ingressPoint", "weatherMonths")
    # 周期表的年份输入（上游 MundaneCycleTables state.startYear / endYear，页面输入框；不是保存的设置）。
    _MUNDANE_CYCLE_YEAR_KEYS = ("cycleStartYear", "cycleEndYear")
    _MUNDANE_BB_KEYS = ("bbSet", "bbHarm")
    # 后端 astroextra_parts/cycles.py compute_barbault：`if harm < 1 or harm > 12: harm = 1`（越界静默按原指数）。
    _MUNDANE_BB_HARM_RANGE = (1, 12)
    _MUNDANE_CYCLES_KEYS = (*_MUNDANE_CYCLE_OPTION_KEYS, *_MUNDANE_CYCLE_YEAR_KEYS, *_MUNDANE_BB_KEYS)
    # 吠陀世运入境盘（星阙 v3.15.0 挂载设置 vedicEvent，regenMundane.MUNDANE_VEDIC_EVENTS + 齿轮下拉中文名；测试读上游源对拍）。
    _MUNDANE_VEDIC_EVENTS: tuple[tuple[str, str], ...] = (
        ("ingress_0", "梅沙入境(年度主盘)"), ("ingress_90", "夏季盘"), ("ingress_180", "秋季盘"), ("ingress_270", "冬季盘"),
    )

    _MUNDANE_ONLY_KEYS = frozenset({
        "year", "ingressTerm", "mundaneType", "mhKind", "solunarType", "solunarWeights", "solunarOrb", "vedicYear",
        "regionKey", "regionCandidate", "vedicEvent", "regionTargetYear",
        *_MUNDANE_SETTING_KEYS,
        *_MUNDANE_CYCLES_KEYS,
    })

    @staticmethod
    def _mundane_invalid_setting(invalid: list[dict[str, Any]]) -> ToolValidationError:
        def allowed_text(item: dict[str, Any]) -> str:
            allowed = item.get("allowed")
            return "/".join(str(a) for a in allowed) if isinstance(allowed, (list, tuple)) else f"{allowed or ''}"

        parts = [f"{i.get('key')}={i.get('value')!r}（可选：{allowed_text(i)}）" for i in invalid if isinstance(i, dict)]
        return ToolValidationError(
            bilingual(f"世运盘设置取值无效：{'；'.join(parts)}。", f"mundane setting(s) invalid: {'; '.join(parts)}."),
            code="tool.mundane_invalid_setting",
            details={"invalid": invalid},
        )

    def _mundane_cycle_settings(self, payload: dict[str, Any], mundane_type: str) -> dict[str, Any]:
        """行星周期盘型的页面设置（世运周期表 15 键 + 年份 + Barbault 两键），有值才收。

        认不出的值一律 `tool.mundane_invalid_setting`：后端 `mundane_cycles._choice` 与 `compute_barbault` 对认不出的表 / 选项 /
        谐波都是静默取缺省，快照却只写结果——所以不许带病下发。给了键、盘型却不是 cycles → 不起作用，说出来。"""
        given = {k: payload[k] for k in self._MUNDANE_CYCLES_KEYS if payload.get(k) not in (None, "")}
        if not given:
            return {}
        invalid: list[dict[str, Any]] = []

        def as_int(key: str) -> int | None:
            raw = given[key]
            if isinstance(raw, bool):
                return None
            try:
                number = float(f"{raw}".strip())
            except ValueError:
                return None
            return int(number) if number == int(number) else None

        for key in self._MUNDANE_CYCLE_INT_KEYS:
            if key in given:
                number = as_int(key)
                if number is not None:
                    given[key] = number  # 认不出的原样留给 JS 报（带引擎词表的可选值）
        for key in self._MUNDANE_CYCLE_YEAR_KEYS:
            if key in given:
                number = as_int(key)
                # 上游 renderYear：`Number.isInteger(value) && value !== 0 ? value : null`（历史纪年无 0 年）。页面把 0 / 非整数当没填；
                # 无头调用看不到输入框被清空，所以拒。
                if number is None or number == 0:
                    invalid.append({"key": key, "value": given[key], "allowed": "非 0 整数年（公元前为负）"})
                else:
                    given[key] = number
        if "bbHarm" in given:
            number = as_int("bbHarm")
            low, high = self._MUNDANE_BB_HARM_RANGE
            if number is None or not (low <= number <= high):
                invalid.append({"key": "bbHarm", "value": given["bbHarm"], "allowed": list(range(low, high + 1))})
            else:
                given["bbHarm"] = number
        js = self.js_client.run(
            "mundane_cards",
            {"action": "settings", "settings": {k: v for k, v in given.items() if k in self._MUNDANE_CYCLE_OPTION_KEYS or k == "bbSet"}},
        )
        data = js.get("data") if isinstance(js, dict) else None
        js_invalid = data.get("invalid") if isinstance(data, dict) else None
        if isinstance(js_invalid, list):
            invalid.extend(i for i in js_invalid if isinstance(i, dict))
        if invalid:
            raise self._mundane_invalid_setting(invalid)
        if mundane_type != "cycles":
            from horosa_skill.input_fields import add_input_note

            names = " / ".join(f"`{key}`" for key in given)
            add_input_note(
                f"{names} 只作用于行星周期盘型（mundaneType=cycles 的 [世运周期表] / [Barbault 聚散指数]），本次盘型不是 cycles，未起作用。",
                f"{names} only apply to the planetary-cycles chart type (mundaneType=cycles); ignored for this chart type.",
            )
            return {}
        return given

    def _mundane_settings(self, payload: dict[str, Any]) -> dict[str, Any]:
        """世运口径键（有值才收）；给了任一键就先让 JS 按引擎自带表校验值域（认不出的报错，不静默当缺省）。"""
        settings = {k: payload[k] for k in self._MUNDANE_SETTING_KEYS if payload.get(k) not in (None, "")}
        if "vedicDashaYearLen" in settings:
            try:
                settings["vedicDashaYearLen"] = float(settings["vedicDashaYearLen"])
            except (TypeError, ValueError):
                pass
            if settings.get("vedicDashaYearLen") == 360.0:
                settings["vedicDashaYearLen"] = 360
        if "vedicFoundingYear" in settings:
            try:
                settings["vedicFoundingYear"] = int(f"{settings['vedicFoundingYear']}".strip())
            except ValueError:
                raise ToolValidationError(
                    bilingual(f"世运 vedicFoundingYear（建国年）须为整数：{settings['vedicFoundingYear']!r}",
                              f"mundane vedicFoundingYear must be an integer: {settings['vedicFoundingYear']!r}"),
                    code="tool.mundane_invalid_setting",
                    details={"invalid": [{"key": "vedicFoundingYear", "value": settings["vedicFoundingYear"], "allowed": "int"}]},
                ) from None
        if "vedicNatalAsc" in settings:
            settings["vedicNatalAsc"] = f"{settings['vedicNatalAsc']}".strip().lower()
        if not settings:
            return settings
        js = self.js_client.run("mundane_cards", {"action": "settings", "settings": settings})
        data = js.get("data") if isinstance(js, dict) else None
        invalid = data.get("invalid") if isinstance(data, dict) else None
        if invalid:
            raise self._mundane_invalid_setting(invalid)
        return settings

    def _run_mundane_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        """世俗盘：按盘种定出起盘时刻，在那一刻起盘，正文交给上游 buildAiSnapshot 的抽出件（regenMundane.resolveMundaneMoment 同一取法）。

        入宫盘 = 指定年份的节气入宫时刻；新满月 / 日月食 = 起课时刻之前最近的一次；恒星派 / 吠陀 = 指定年份的恒星入境时刻；
        行星周期 / 世运卜卦 = 起课时刻本身；地区盘 = 建置时刻与地点。"""
        mundane_type = f"{payload.get('mundaneType') or ''}".strip() or "ingress"
        invalid: list[dict[str, Any]] = []
        if mundane_type not in self._MUNDANE_SUPPORTED_TYPES:
            invalid.append({"key": "mundaneType", "value": mundane_type, "allowed": list(self._MUNDANE_SUPPORTED_TYPES)})
        for key, allowed in (("vedicEvent", tuple(k for k, _ in self._MUNDANE_VEDIC_EVENTS)), ("solunarType", tuple(self._SOLUNAR_TYPES)),
                             ("solunarWeights", self._SOLUNAR_WEIGHTS)):
            value = f"{payload.get(key) or ''}".strip()
            if value and value not in allowed:   # 上游认不出静默回缺省；skill 报错（不发任何请求）
                invalid.append({"key": key, "value": payload.get(key), "allowed": list(allowed)})
        if invalid:
            raise self._mundane_invalid_setting(invalid)
        settings = self._mundane_settings(payload)
        # 行星周期盘型的页面设置（世运周期表 / Barbault）：入口先校验，认不出的值不发任何请求。
        cycle_settings = self._mundane_cycle_settings(payload, mundane_type)
        cast = self._mundane_cast_moment(payload)
        # 地区盘：给了 regionKey 就用预置的建置时刻与地点（不看本次的时间地点）。
        if mundane_type == "region" and (f"{payload.get('regionKey') or ''}".strip() or not cast):
            return self._run_mundane_region_chart(payload, settings)
        geo = self._mundane_geo(payload)
        if mundane_type == "ingress":
            return self._run_mundane_ingress_chart(payload, settings, geo)
        self._note_unused_year(payload, cast, mundane_type)
        return self._run_mundane_event_chart(payload, settings, cycle_settings, mundane_type, geo, cast)

    def _note_unused_year(self, payload: dict[str, Any], cast: str | None, mundane_type: str) -> None:
        """这几种盘按 date 那一刻起；又给了别的年份 = 没用上，要说（以前按 1701 年要千年表，出来的是 date 那年的）。"""
        from horosa_skill.input_fields import add_input_note

        if not cast or payload.get("year") in (None, "") or mundane_type not in ("newmoon", "fullmoon", "solecl", "lunecl", "cycles", "mundanehorary"):
            return
        year = self._mundane_year(payload)
        if _leading_year_of(year) == _leading_year_of(cast):
            return
        title = self._MUNDANE_TITLES[mundane_type]
        add_input_note(
            f"「{title}」按 date / time 那一刻（{cast}）起盘，year={year} 没有用上。要看 {year} 年，请把 date 换成那一年的日期，或只给 year。",
            f"The {mundane_type} chart is cast for date / time ({cast}); year={year} was not used. For {year}, give a date in that year, or give year alone.",
        )

    @staticmethod
    def _mundane_cast_moment(payload: dict[str, Any]) -> str | None:
        """起课 / 问事时刻 'YYYY-MM-DD HH:MM:SS'（上游 cutoffOf：没给钟点按 12:00:00）；没给 date = None。"""
        date = f"{payload.get('date') or ''}".strip().replace("/", "-")
        if not date:
            return None
        clock = f"{payload.get('time') or ''}".strip() or "12:00:00"
        return f"{date} {clock}:00" if clock.count(":") == 1 else f"{date} {clock}"

    @staticmethod
    def _mundane_geo(payload: dict[str, Any]) -> dict[str, Any]:
        """起盘地点与时区。没给的按上游世运页缺省（MundaneMain :589-591 / :615-623），并在 warnings 里说出来。"""
        defaulted = [key for key in ("zone", "lat", "lon") if not payload.get(key)]
        if defaulted:
            from horosa_skill.agent_guidance.questions import ZONE_DOCUMENTED_DEFAULTS
            from horosa_skill.input_fields import add_input_note

            zh, en = ZONE_DOCUMENTED_DEFAULTS["mundane"]
            names = " / ".join(f"`{key}`" for key in defaulted)
            add_input_note(zh.format(missing=names), en.format(missing=names))
        return {
            "zone": payload.get("zone") or "+08:00", "lat": payload.get("lat") or "23n26", "lon": payload.get("lon") or "116e23",
            "gpsLat": payload.get("gpsLat"), "gpsLon": payload.get("gpsLon"),
        }

    def _mundane_year(self, payload: dict[str, Any], *keys: str) -> str:
        """年份：按 keys 的先后取第一个给了的；都没给 = 起课那一年（上游 yearOr(p.ingressYear, dp.year)）。"""
        for key in (*keys, "year"):
            value = f"{payload.get(key) if payload.get(key) is not None else ''}".strip()
            if value:
                return value
        cast = self._mundane_cast_moment(payload)
        return f"{_leading_year_of(cast)}" if cast else ""

    def _mundane_ingress_moment(self, payload: dict[str, Any], geo: dict[str, Any], year: str, term: str) -> tuple[str, dict[str, Any]]:
        """某年某节气的精确入宫时刻 + 求它用的请求体（与上游「排入宫盘」同一请求）。"""
        seed_payload = {
            "year": year,
            "ad": -1 if year.startswith("-") else 1,
            "zone": geo["zone"],
            "lon": geo["lon"],
            "lat": "23n26",  # 入宫时刻全球同一，纬度只影响用不到的种子盘
            "gpsLat": 23.43,
            "gpsLon": geo["gpsLon"] if geo["gpsLon"] is not None else 116.38,
            "timeAlg": 0,
            "jieqis": [term],
            "seedOnly": 1,
        }
        seed_response = self._call_remote("/jieqi/year", seed_payload)
        jieqi24 = seed_response.get("jieqi24") if isinstance(seed_response, dict) else None
        for entry in jieqi24 if isinstance(jieqi24, list) else []:
            if isinstance(entry, dict) and f"{entry.get('jieqi')}".strip() == term and entry.get("time"):
                return f"{entry.get('time')}".strip(), seed_payload
        raise ToolValidationError(
            f"无法取得 {year} 年「{term}」的入宫时刻。",
            code="tool.mundane_ingress_unavailable",
            details={"year": year, "ingressTerm": term, "jieqi24_count": len(jieqi24) if isinstance(jieqi24, list) else 0},
        )

    def _mundane_chart_payload(
        self, payload: dict[str, Any], geo: dict[str, Any], moment: str, overrides: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """某一刻的 /chart 请求体 = 页面 fields（黄道 / 岁差 / 宫制 / 古典全局键随盘）+ 那一刻 + 地点；世运专属键不进。"""
        date_part, _, time_part = moment.partition(" ")
        return {
            **{k: v for k, v in payload.items() if k not in self._MUNDANE_ONLY_KEYS and v is not None},
            **geo,
            "date": date_part,
            "time": time_part or "00:00:00",
            # dt.parse(时刻) → setTime(dt)：纪元随时刻本身（DateTime.parse 前导负号 = 公元前）
            "ad": _ad_of_date(date_part),
            "hsys": payload.get("hsys", 0),
            "tradition": payload.get("tradition", False),
            "predictive": 0,
            **(overrides or {}),
        }

    def _run_mundane_ingress_chart(self, payload: dict[str, Any], settings: dict[str, Any], geo: dict[str, Any]) -> dict[str, Any]:
        year = self._mundane_year(payload)
        term = f"{payload.get('ingressTerm') or '春分'}".strip()
        ingress_time, seed_payload = self._mundane_ingress_moment(payload, geo, year, term)
        try:
            year_num: int | None = int(year)
        except (TypeError, ValueError):
            year_num = None
        extra = {**settings, "mundaneType": "ingress", "ingressTerm": term, "ingressYear": year_num, "ingressMoment": ingress_time}
        season = self._mundane_season_moments(seed_payload)
        state: dict[str, Any] = {}
        if season and year_num is not None:
            # 上游「起四季盘」按钮（scanSeasonalIngresses）= fetchPreciseJieqiSeed 四枢轴 → {节气: {time…}}
            state = {"seasonSeed": {t: {"term": t, "time": v} for t, v in season.items()}, "seasonSeedYear": year_num}
        chart_payload = self._mundane_chart_payload(payload, geo, ingress_time)
        return self._mundane_own_chart_result(
            payload, chart_payload, extra, state,
            {"mundaneType": "ingress", "ingressTerm": term, "ingressYear": year, "ingressMoment": ingress_time}, settings=settings,
            head_extra=(f"入宫时刻：{ingress_time}",),
            # 入宫盘另附一组子盘：入宫前的新月 / 满月、日月食影响时长、格林尼治对照盘、慢星周期；四季入宫时刻排在分析段之后。
            before=self._build_mundane_subchart_sections(base_chart_payload=chart_payload, ingress_time=ingress_time, year=year, zone=geo["zone"]),
            after=[("地区盘推运", "\n".join(["年度四季入宫定盘序列（地区盘随每季太阳入基本宫逐季推移）：",
                                          *([f"  {t}入宫：{v}" for t, v in season.items()] or ["未能取得四季入宫时刻。"])]))],
        )

    def _mundane_season_moments(self, seed_payload: dict[str, Any]) -> dict[str, str]:
        """同一年四个入宫时刻 {节气: 时刻}；取不到 = 空表（[地区盘推运] 说明、[四季入境盘] 不出）。"""
        want = ("春分", "夏至", "秋分", "冬至")
        try:
            response = self._call_remote("/jieqi/year", {**seed_payload, "jieqis": list(want)})
        except Exception as exc:  # noqa: BLE001
            _degrade("mundane seasonal ingress failed: %s", exc)
            return {}
        rows = response.get("jieqi24") if isinstance(response, dict) else None
        by_term = {f"{e.get('jieqi')}".strip(): f"{e.get('time')}".strip() for e in rows if isinstance(e, dict) and e.get("time")} if isinstance(rows, list) else {}
        return {t: by_term[t] for t in want if t in by_term}

    def _run_mundane_event_chart(
        self, payload: dict[str, Any], settings: dict[str, Any], cycle_settings: dict[str, Any], mundane_type: str,
        geo: dict[str, Any], cast: str | None,
    ) -> dict[str, Any]:
        """入宫盘以外的盘种：在该盘种自己的时刻起盘（regenMundane.buildMundaneSnapshotForRecord）。

        没给起课时刻（只给了年份）时，新满月取那一年入宫前最近的一次、日月食取那一年入宫起的第一次、行星周期用入宫盘——取的是哪一刻
        写进 warnings。"""
        extra: dict[str, Any] = {**settings, "mundaneType": mundane_type}
        state: dict[str, Any] = {}
        overrides: dict[str, Any] = {}
        facts: dict[str, Any] = {}
        head_extra: tuple[str, ...] = ()
        located = {**payload, **geo}
        if mundane_type == "solunar":
            type_key = f"{payload.get('solunarType') or 'capsolar'}".strip()
            year = self._mundane_year(payload)
            solved = self._solve_sidereal_ingress(type_key, year, located)
            if not solved:
                raise self._mundane_event_unavailable(mundane_type, year=year, solunarType=type_key)
            moment = solved[0]
            extra |= {"solunarType": type_key, "solunarYear": _leading_year_of(year), "solunarWeights": payload.get("solunarWeights") or "scheme_a",
                      "solunarOrb": payload.get("solunarOrb") or 3}
            overrides = {"zodiacal": 1, "siderealAyanamsa": "fagan_bradley", "hsys": 10, "tradition": 0}
            facts = {"solunarType": type_key, "year": year}
        elif mundane_type == "vedicmundane":
            event = f"{payload.get('vedicEvent') or 'ingress_0'}".strip()
            year = self._mundane_year(payload, "vedicYear")
            year_num = _leading_year_of(year)
            solved_moment = self._solve_vedic_ingress(event, year_num, located) if year_num is not None else None
            if not solved_moment:
                raise self._mundane_event_unavailable(mundane_type, year=year, vedicEvent=event)
            moment = solved_moment
            extra["vedicYear"] = year_num
            overrides = {"zodiacal": 1, "siderealAyanamsa": "lahiri", "hsys": 0, "tradition": 0}
            state["vedicMoment"] = moment
            # [年之九主] 按年份算（与入境盘选哪一季无关）：王职取梅沙入境前的新月 → 梅沙时刻另求。
            mesha = moment if event == "ingress_0" else self._solve_vedic_ingress("ingress_0", year_num, located)
            if mesha:
                state["navanayakaOffices"] = self._solve_navanayaka(year_num, mesha, located)
                state["navanayakaYear"] = year_num
            facts = {"vedicEvent": event, "year": year}
            if event != "ingress_0":   # 上游头行只写「梅沙入境为年度主盘」：选了别的季要说清这张是哪一季
                head_extra = (f"入境盘：{dict(self._MUNDANE_VEDIC_EVENTS)[event]}",)
        elif mundane_type in ("newmoon", "fullmoon", "solecl", "lunecl"):
            event_row = self._mundane_sky_event(payload, geo, mundane_type, cast)
            moment = event_row["moment"]
            extra["selectedMoment"] = moment
            if mundane_type in ("solecl", "lunecl"):
                extra |= {"eclipseKind": "lunar" if mundane_type == "lunecl" else "solar", "eclipseTypeText": event_row.get("eclipseType"),
                          "scanYear": _leading_year_of(moment)}
                detail = self._mundane_eclipse_detail(moment, geo, extra["eclipseKind"])
                if detail is not None:
                    state["eclipseDetail"] = detail
        else:  # cycles / mundanehorary / region（没给地区键 = 本盘的时间地点即建置）
            moment = cast or self._mundane_year_only_moment(payload, geo, mundane_type)
            if mundane_type == "mundanehorary":
                extra["mhKind"] = payload.get("mhKind") or "war"
            elif mundane_type == "region":
                founding = _leading_year_of(moment)
                name = f"{payload.get('name') or ''}".strip()
                extra |= {"regionKey": None, "regionCn": f"{name}(本盘时间地点为建置)" if name else "本盘时间地点为建置", "regionFoundingYear": founding}
                state["progTargetYear"] = self._mundane_region_target_year(payload)
                facts = {"regionCn": extra["regionCn"], "regionFoundingYear": founding, "progTargetYear": state["progTargetYear"]}
        chart_payload = self._mundane_chart_payload(payload, geo, moment, overrides)
        if mundane_type == "cycles":
            state |= self._mundane_cycles_state(cycle_settings, chart_payload)
        return self._mundane_own_chart_result(
            payload, chart_payload, extra, state, {"mundaneType": mundane_type, "chartMoment": moment, **facts}, settings=settings, head_extra=head_extra,
        )

    def _mundane_own_chart_result(
        self, payload: dict[str, Any], chart_payload: dict[str, Any], extra: dict[str, Any], state: dict[str, Any], facts: dict[str, Any],
        *, settings: dict[str, Any], head_extra: tuple[str, ...] = (), before: list[tuple[str, str]] | None = None,
        after: list[tuple[str, str]] | None = None,
    ) -> dict[str, Any]:
        """在 chart_payload 那一刻起盘，照上游 buildAiSnapshot 的次序拼正文：头行 / 判词 / 分析段 / 右栏卡 / 盘面正文。

        head_extra / before / after = 入宫盘自己多出的头行与子盘段（判词之前、分析段之后）。"""
        chart_response = self._mundane_attach_natal_sections(self._call_remote("/chart", chart_payload), payload)
        # 行星周期盘种不出「盘型格局」等本命式卡，相位格局也就用不上。
        patterns = None if extra.get("mundaneType") == "cycles" else self._mundane_pattern_data(chart_payload)
        if patterns is not None:
            state["patData"] = patterns
        analysis = self._mundane_analysis(chart_response, extra, state)
        if analysis is not None:
            head_lines = [f"{line}" for line in (analysis.get("headLines") or [])]
            judge = f"{analysis.get('judge') or ''}".strip()
            extra_secs = [f"{b}".strip() for b in (analysis.get("extraSecs") or []) if f"{b}".strip()]
            card_texts = [f"{c.get('text') or ''}".strip() for c in (analysis.get("cards") or []) if isinstance(c, dict) and f"{c.get('text') or ''}".strip()]
        else:
            # 抽出件失败（已进 warnings）：只留盘名、规则集与起盘时刻，分析段 / 卡片缺席。
            head_lines = [f"[{self._MUNDANE_TITLES[extra['mundaneType']]}]"]
            ruleset = self._mundane_settings_meta(settings).get("rulesetLabel")
            if ruleset:
                head_lines.append(f"规则集：{ruleset}")
            if extra.get("regionCn"):
                head_lines.append(f"地区：{extra['regionCn']}")
            judge, extra_secs, card_texts = "", [], []
        head = "\n".join([*head_lines, *head_extra])
        body = _build_astro_snapshot_text(chart_payload, chart_response)
        snapshot_text = "\n\n".join(part for part in (
            head, _render_snapshot_text(before) if before else "", judge, *extra_secs, _render_snapshot_text(after) if after else "", *card_texts, body,
        ) if part).strip()
        result = {**facts, "chart": chart_response.get("chart"), "raw": chart_response, "snapshot_text": snapshot_text}
        result["export_snapshot"] = self._augment_export_payload(technique="mundane", snapshot_text=snapshot_text)
        return result

    def _mundane_event_unavailable(self, mundane_type: str, **details: Any) -> ToolValidationError:
        title = self._MUNDANE_TITLES[mundane_type]
        return ToolValidationError(
            bilingual(f"没求出「{title}」的起盘时刻，盘没有起。", f"The moment for the {mundane_type} chart could not be found; no chart was cast."),
            code="tool.mundane_event_unavailable", details={"mundaneType": mundane_type, **details},
        )

    def _mundane_year_only_moment(self, payload: dict[str, Any], geo: dict[str, Any], mundane_type: str) -> str:
        """只给了年份、没给起课时刻：用那一年所选节气的入宫时刻，并说出来。"""
        from horosa_skill.input_fields import add_input_note

        year, term = self._mundane_year(payload), f"{payload.get('ingressTerm') or '春分'}".strip()
        moment, _ = self._mundane_ingress_moment(payload, geo, year, term)
        title = self._MUNDANE_TITLES[mundane_type]
        add_input_note(
            f"没给起课时刻（date / time）：「{title}」以 {year} 年{term}入宫时刻（{moment}）为准。要按某一刻来看，请给 date + time。",
            f"No date / time given: the {mundane_type} chart is anchored to the {year} ingress ({term}, {moment}). Pass date + time to anchor it to a specific moment.",
        )
        return moment

    # 往前找事件的窗口（天）：上游 LOOKBACK_DAYS（新满月一个朔望月内必有；日月食约半年一组，取一年半保证至少一次）。
    _MUNDANE_LOOKBACK_DAYS = {"newmoon": 35, "fullmoon": 35, "solecl": 550, "lunecl": 550}

    def _mundane_sky_event(self, payload: dict[str, Any], geo: dict[str, Any], mundane_type: str, cast: str | None) -> dict[str, Any]:
        """新月 / 满月 / 日食 / 月食的时刻：给了起课时刻 = 那一刻之前最近的一次（上游 pickLatestEvent）。

        只给年份：新满月 = 入宫前最近的一次（入宫盘与它前面的朔望对照着看）；日月食 = 入宫前两日起的第一次（那一年的食）。"""
        is_eclipse = mundane_type in ("solecl", "lunecl")
        anchor = cast or self._mundane_year_only_moment(payload, geo, mundane_type)
        anchor_ms = _civil_wall_ms_of_moment(anchor)  # 民用历墙钟轴（公元前历史纪年、1582 以前儒略历）
        if anchor_ms is None:
            raise self._mundane_event_unavailable(mundane_type, moment=anchor)
        forward = is_eclipse and cast is None
        day = 86400000
        low_ms, high_ms = (anchor_ms - 2 * day, anchor_ms + 398 * day) if forward else (anchor_ms - self._MUNDANE_LOOKBACK_DAYS[mundane_type] * day, anchor_ms)
        hits = [hit for hit in self._mundane_events(geo, mundane_type, low_ms, high_ms) if low_ms <= hit[0] <= high_ms]
        if not hits:
            raise self._mundane_event_unavailable(mundane_type, moment=anchor, searched=[_civil_date_str_of_ms(low_ms), _civil_date_str_of_ms(high_ms)])
        _, moment, row = hits[0] if forward else hits[-1]
        return {"moment": moment, "eclipseType": row.get("eclipseType")}

    def _mundane_events(self, geo: dict[str, Any], mundane_type: str, low_ms: int, high_ms: int) -> list[tuple[int, str, dict[str, Any]]]:
        """[low, high] 两天之间（含首尾整天）的新月 / 满月 / 日食 / 月食，按时刻先后：(民用历毫秒, 当地时刻, 原行)。

        请求体照上游 momentPipeline.fetchMundaneEvents（tables = 只算要的那张表）。"""
        is_eclipse = mundane_type in ("solecl", "lunecl")
        table = "eclipses" if is_eclipse else "lunarPhases"
        response = self._call_remote("/astroextra/ephemeris", {
            "date": _civil_date_str_of_ms(low_ms),
            "time": "00:00:00",
            "startDate": _civil_date_str_of_ms(low_ms),
            "endDate": _civil_date_str_of_ms(high_ms),
            "startTime": "00:00:00",
            "endTime": "23:59:59",
            "zone": geo["zone"],
            "lat": geo["lat"],
            "lon": geo["lon"],
            "gpsLat": geo["gpsLat"] if geo.get("gpsLat") is not None else 0,
            "gpsLon": geo["gpsLon"] if geo.get("gpsLon") is not None else 0,
            "includeTransits": False,
            "tables": [table],
        })
        rows = response.get(table) if isinstance(response, dict) else None
        hits: list[tuple[int, str, dict[str, Any]]] = []
        for row in rows if isinstance(rows, list) else []:
            if not isinstance(row, dict):
                continue
            if is_eclipse:
                wanted = (row.get("type") == "lunar_eclipse") == (mundane_type == "lunecl")
            else:
                wanted = ("new" if mundane_type == "newmoon" else "full") in f"{row.get('phase') or ''}".lower()
            local = row.get("datetime") or (f"{row.get('date')} {row.get('time')}" if row.get("date") and row.get("time") else row.get("date"))
            at = _civil_wall_ms_of_moment(f"{local or ''}".strip()) if wanted else None
            if at is not None:
                hits.append((at, f"{local}", row))
        return sorted(hits, key=lambda hit: hit[0])

    def _mundane_eclipse_detail(self, moment: str, geo: dict[str, Any], kind: str) -> dict[str, Any] | None:
        """食时长（上游页面选中一次食时打的 /astroextra/eclipsedetail）；取不到只少「时长」那一行。"""
        date_part, _, time_part = moment.partition(" ")
        try:
            detail = self._call_remote("/astroextra/eclipsedetail", {
                "date": date_part, "time": time_part or "00:00:00", "zone": geo["zone"], "lat": geo["lat"], "lon": geo["lon"], "eclipseKind": kind,
            })
        except Exception as exc:  # noqa: BLE001
            _degrade("mundane eclipsedetail failed: %s", exc)
            return None
        return detail if isinstance(detail, dict) and not detail.get("err") else None

    def _mundane_region_target_year(self, payload: dict[str, Any]) -> int:
        """地区盘推运目标年：regionTargetYear > year > 起课那年（给了地区键时）> 今年（上游 progTargetYear 的缺省）。"""
        for key in ("regionTargetYear", "year"):
            if payload.get(key) in (None, ""):
                continue
            try:
                return int(f"{payload[key]}".strip())
            except (TypeError, ValueError):
                raise ToolValidationError(
                    bilingual(f"地区盘的 {key}（推运目标年）须为整数：{payload.get(key)!r}",
                              f"mundane region: {key} (progression target year) must be an integer: {payload.get(key)!r}"),
                    code="tool.mundane_invalid_setting",
                    details={"invalid": [{"key": key, "value": payload.get(key), "allowed": "int"}]},
                ) from None
        cast = self._mundane_cast_moment(payload)
        if cast and f"{payload.get('regionKey') or ''}".strip():
            return int(_leading_year_of(cast) or _today_for_chart(payload.get("zone"))[:4])
        return int(_today_for_chart(payload.get("zone"))[:4])

    def _mundane_analysis(
        self, chart_response: dict[str, Any], extra: dict[str, Any], state: dict[str, Any]
    ) -> dict[str, Any] | None:
        """上游 buildAiSnapshot（MundaneMain.js:2849-2997）的 headLines / judge / extraSecs / cardSecs：vendored 抽出件
        buildMundaneAiSnapshotParts（经 JS 工具 mundane_cards action=analysis）。chart = 该盘型自己的盘；extra = 页面 extra
        （盘型键 + 世运口径 mundaneRuleset…）；state = 页面按需拉取物（progTargetYear / patData…）。失败 → warnings + None（不出段）。"""
        try:
            js = self.js_client.run("mundane_cards", {"action": "analysis", "chart": chart_response, "extra": extra, "state": state})
        except Exception as exc:  # noqa: BLE001 — 分析段失败不许带崩世俗盘，但必须说出来
            _degrade("mundane analysis sections failed: %s", exc)
            return None
        data = js.get("data") if isinstance(js, dict) else None
        if not isinstance(data, dict) or not data.get("ok"):
            err = data.get("error") if isinstance(data, dict) and isinstance(data.get("error"), dict) else {}
            _degrade("mundane analysis sections failed: %s", err.get("message") or err.get("code") or "unknown")
            return None
        return data

    def _mundane_attach_natal_sections(self, chart_response: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
        """本命附加三段 + [埃及历]（上游 mundane preset 含该段；buildAstroSnapshotContent 对任意盘按 fields 的 egypt_* 七轴产出，
        astroAiSnapshot.js:1733）。与嵌入盘同：无 /astroextra/analysis 的天狼偕日升行。"""
        return attach_together(chart_response, [
            lambda chart: self._attach_natal_extras("mundane", chart, payload),
            lambda chart: self._attach_egypt(chart, payload),
        ])

    def _run_mundane_region_chart(self, payload: dict[str, Any], settings: dict[str, Any]) -> dict[str, Any]:
        """地区盘（上游 MUNDANE_TYPES 'region'）：MundaneMain.applyRegion（:715-733）按 regionKey 取 regionCharts.js 预置建置记录
        （多候选时刻取 regionCandidate，缺省首候选 = 最通行者），把 日期/时刻/时区/经纬度 打进页面 fields 起普通 /chart，extra =
        {mundaneType:'region', regionKey, regionCn, regionFoundingYear}；快照 = buildAiSnapshot（:2849-2997）：
        头行 [地区盘] / 规则集 / 地区 → [世俗宫义] → [定局·年主/盘主] → [地理分野] → [地区盘推运]（盘龄 = 目标年 − 建置年，小限 + 法达；
        返照/次限是页面按需拉取，headless 不出）→ 右栏卡（[地区盘·12世俗宫]/[时刻校正] + 本命式各卡）→ 盘面正文。"""
        resolved = self.js_client.run(
            "mundane_cards",
            {"action": "region", "regionKey": payload.get("regionKey"), "regionCandidate": payload.get("regionCandidate")},
        )
        data = resolved.get("data") if isinstance(resolved, dict) else None
        if not isinstance(data, dict) or not data.get("ok"):
            err = data.get("error") if isinstance(data, dict) and isinstance(data.get("error"), dict) else {}
            keys = list((data or {}).get("keys") or []) if isinstance(data, dict) else []
            raise ToolValidationError(
                bilingual(
                    f"地区盘 {err.get('message') or '取盘失败'}；可选 regionKey：{'/'.join(keys) or '（无）'}。",
                    f"mundane region chart: {err.get('message') or 'lookup failed'}; regionKey must be one of {keys}.",
                ),
                code="tool.mundane_unknown_region",
                details={
                    "regionKey": payload.get("regionKey"), "regionCandidate": payload.get("regionCandidate"),
                    "allowed": keys, "candidates": (data or {}).get("candidates") if isinstance(data, dict) else None,
                    "reason": err.get("code"),
                },
            )
        fields = data.get("fields") or {}
        extra = {**settings, **(data.get("extra") or {})}
        region = data.get("region") or {}
        target_year = self._mundane_region_target_year(payload)
        # 建置盘 = 页面 fields（黄道/岁差/宫制/古典全局键随盘）+ 建置记录的时刻与地点（applyRegion 的 patchFields 同键）。
        moment = f"{fields.get('date')} {fields.get('time') or '12:00:00'}"
        geo = {key: fields.get(key) for key in ("lat", "lon", "gpsLat", "gpsLon", "pos")} | {"zone": fields.get("zone") or "+00:00"}
        facts = {
            "mundaneType": "region",
            "regionKey": extra.get("regionKey"),
            "regionCn": extra.get("regionCn"),
            "regionFoundingYear": extra.get("regionFoundingYear"),
            "regionCandidate": (region.get("candidate") or {}).get("key") if isinstance(region.get("candidate"), dict) else None,
            "regionMoment": f"{moment} {geo['zone']}",
            "progTargetYear": target_year,
        }
        return self._mundane_own_chart_result(
            payload, self._mundane_chart_payload(payload, geo, moment), extra, {"progTargetYear": target_year}, facts, settings=settings,
        )

    def _mundane_settings_meta(self, settings: dict[str, Any]) -> dict[str, Any]:
        """快照头的查名（规则集 label / 两条页面级覆盖行）：JS mundane_cards action=settings 的 meta；失败回 {}（已 _degrade）。"""
        try:
            js = self.js_client.run("mundane_cards", {"action": "settings", "settings": settings or {}})
            data = js.get("data") if isinstance(js, dict) else None
            meta = data.get("meta") if isinstance(data, dict) else None
            return dict(meta) if isinstance(meta, dict) else {}
        except Exception as exc:  # noqa: BLE001
            _degrade("mundane settings meta failed: %s", exc)
            return {}

    def _build_mundane_subchart_sections(
        self,
        *,
        base_chart_payload: dict[str, Any],
        ingress_time: str,
        year: str,
        zone: str,
    ) -> list[tuple[str, str]]:
        # 每个子盘独立 try/except：任一端点失败只降级该段为说明文本，绝不破坏世俗盘主流程。
        ing_date = base_chart_payload.get("date")
        ing_time = base_chart_payload.get("time")
        lat = base_chart_payload.get("lat")
        lon = base_chart_payload.get("lon")
        try:
            year_num = int(str(year).strip())
        except (TypeError, ValueError):
            year_num = 0
        sections: list[tuple[str, str]] = []

        # ── 新月图 / 满月图：自入宫时刻回溯最近朔望，再自该朔望回溯得另一相，一朔一望各起子盘 ──
        syz_by_type: dict[str, dict[str, Any]] = {}
        try:
            s1 = self._call_remote(
                "/astroextra/prenatal_syzygy",
                {"date": ing_date, "time": ing_time, "zone": zone, "lat": lat, "lon": lon},
            )
            if isinstance(s1, dict) and s1.get("type"):
                syz_by_type[s1["type"]] = s1
                # 另一相恒在首相之前 ~14.77 天：探针取首相前一日再回溯。若直接从首相时刻起搜，
                # 该时刻按秒舍入恰落在真朔/望点之后时，回溯会把同一相当场重捕，另一相就丢了。
                probe_date, probe_time = s1.get("date"), s1.get("time")
                # 民用历墙钟轴上退一日（公元前 / 1582 以前儒略历；旧 strptime 对公元前直接失败 → 探针原地重捕同一相）
                probe = _civil_shift_moment(f"{probe_date} {probe_time}", -86400000)
                if probe:
                    probe_date, probe_time = probe.split(" ")
                s2 = self._call_remote(
                    "/astroextra/prenatal_syzygy",
                    {"date": probe_date, "time": probe_time, "zone": zone, "lat": lat, "lon": lon},
                )
                if isinstance(s2, dict) and s2.get("type") and s2["type"] not in syz_by_type:
                    syz_by_type[s2["type"]] = s2
        except Exception as exc:  # noqa: BLE001 - degrade to a note, never break mundane
            _degrade("mundane prenatal_syzygy failed: %s", exc)
        for title, syz_type, phase_cn in (("新月图", "new", "朔（新月·日月合）"), ("满月图", "full", "望（满月·日月冲）")):
            syz = syz_by_type.get(syz_type)
            if not isinstance(syz, dict):
                sections.append((title, f"未能定位入宫前最近的{phase_cn}。"))
                continue
            moment = syz.get("datetime") or f"{syz.get('date', '')} {syz.get('time', '')}".strip()
            lines = [
                f"{phase_cn}时刻：{moment}",
                f"日黄经 {syz.get('sunLon')}°，月黄经 {syz.get('moonLon')}°",
            ]
            try:
                sub_chart = self._call_remote(
                    "/chart", {**base_chart_payload, "date": syz.get("date"), "time": syz.get("time"), "ad": _ad_of_date(syz.get("date"))}
                )
                digest = _mundane_chart_digest(sub_chart)
                if digest:
                    lines.append("子盘四轴/日月：" + "；".join(digest))
            except Exception as exc:  # noqa: BLE001
                _degrade("mundane %s chart failed: %s", title, exc)
            sections.append((title, "\n".join(lines)))

        # ── 日食图 / 月食图：eclipsedetail 只回全球食时长（食时长定则的关键量），呈影响时长判词 ──
        for title, kind, phase_cn, unit_default, rule in (
            ("日食图", "solar", "日食", "年", "日食时长 N 小时 → 影响约 N 年"),
            ("月食图", "lunar", "月食", "月", "月食时长 N 小时 → 影响约 N 月"),
        ):
            try:
                ed = self._call_remote(
                    "/astroextra/eclipsedetail",
                    {"date": ing_date, "time": ing_time, "zone": zone, "eclipseKind": kind},
                )
            except Exception as exc:  # noqa: BLE001
                _degrade("mundane eclipsedetail(%s) failed: %s", kind, exc)
                ed = {}
            if isinstance(ed, dict) and ed.get("durationHours"):
                unit = ed.get("influenceUnit") or unit_default
                sections.append((
                    title,
                    "\n".join([
                        f"自入宫时刻顺推最近{phase_cn}：全球食持续约 {ed.get('durationHours')} 小时。",
                        f"食时长定则（{rule}）→ 本次影响约 {ed.get('influence')} {unit}。",
                        "（食盘极大时刻的整轮定盘属交互功能，此处给出无头可复算的影响时长判词。）",
                    ]),
                ))
            else:
                sections.append((title, f"自入宫时刻顺推未检索到{phase_cn}。"))

        # ── 地区盘：以入宫（全球统一）时刻定盘于格林尼治（世界年图基准），与本地入宫盘对照 ──
        try:
            world_chart = self._call_remote(
                "/chart",
                {**base_chart_payload, "lat": "51n29", "lon": "0e00", "gpsLat": 51.48, "gpsLon": 0.0},
            )
            digest = _mundane_chart_digest(world_chart)
            body = [f"以入宫时刻（{ingress_time}）定盘于格林尼治（0°经线 51°29′N，世界年图基准）："]
            body.extend(digest or ["未取得地区盘轴点。"])
            body.append("——同一天象、异地宫位；与上文本地入宫盘四轴对照可见地域落点差异。")
            sections.append(("地区盘", "\n".join(body)))
        except Exception as exc:  # noqa: BLE001
            _degrade("mundane world chart failed: %s", exc)
            sections.append(("地区盘", "未能取得世界年图基准盘。"))

        # ── 行星周期：木土大合相（前后 20 年最近三次）+ Barbault 行星聚散指数拐点 ──
        cycle_lines: list[str] = []
        if year_num:
            try:
                gc = self._call_remote("/astroextra/greatconj", {"startYear": year_num - 20, "endYear": year_num + 20})
                conjs = gc.get("conjunctions") if isinstance(gc, dict) else None
                if isinstance(conjs, list) and conjs:
                    nearest = sorted(conjs, key=lambda c: abs(int(c.get("year", 0)) - year_num))[:3]
                    cycle_lines.append("木土大合相（前后 20 年内，至多三次）：")
                    for c in sorted(nearest, key=lambda c: int(c.get("year", 0))):
                        cycle_lines.append(f"  {c.get('year')}-{int(c.get('month', 0)):02d} 合于 {_lon_to_sign_degree(c.get('lon'))}")
            except Exception as exc:  # noqa: BLE001
                _degrade("mundane greatconj failed: %s", exc)
            try:
                bb = self._call_remote(
                    "/astroextra/barbault",
                    {"startYear": year_num - 10, "endYear": year_num + 10, "stepMonths": 1},
                )
                extrema = bb.get("extrema") if isinstance(bb, dict) else None
                if isinstance(extrema, list) and extrema:
                    near = sorted(extrema, key=lambda e: abs(int(e.get("year", 0)) - year_num))[:2]
                    planets = "、".join(str(p) for p in (bb.get("planets") or []))
                    cycle_lines.append(f"Barbault 行星聚散指数（{planets}；满值 {bb.get('maxIndex')}）最近拐点：")
                    for e in sorted(near, key=lambda e: int(e.get("year", 0))):
                        kind_cn = "极小（聚集·危机/紧张）" if e.get("kind") == "min" else "极大（四散·扩张/繁荣）"
                        cycle_lines.append(f"  {e.get('year')}-{int(e.get('month', 0)):02d} 指数 {e.get('index')} {kind_cn}")
            except Exception as exc:  # noqa: BLE001
                _degrade("mundane barbault failed: %s", exc)
        sections.append(("行星周期", "\n".join(cycle_lines) if cycle_lines else "未能取得慢星周期数据（需有效年份）。"))

        return sections

    # 盘种与它在快照里的段头（上游 buildAiSnapshot 的 TITLE，次序同 regenMundane.MUNDANE_HEADLESS_TYPES）。
    _MUNDANE_TITLES: dict[str, str] = {
        "ingress": "世俗入宫", "newmoon": "新月图", "fullmoon": "满月图", "solecl": "日食图", "lunecl": "月食图", "region": "地区盘",
        "cycles": "行星周期", "solunar": "恒星派入境", "vedicmundane": "吠陀世运", "mundanehorary": "世运卜卦",
    }
    _MUNDANE_SUPPORTED_TYPES = tuple(_MUNDANE_TITLES)
    # 行星周期卡的页面物料（type==='cycles'）：
    #   木土会合表 = 页面挂载即自动算的 computeGreatConj（:576 componentDidMount → :753），state 缺省
    #   gcStart 1300 / gcEnd 2200 / gcPair 'jupiter-saturn' / gcAspect 0（:554），木土合相走 /astroextra/greatconj、
    #   gcMode 置 'ages'（:769）。builder 自己的显示回落 clampYear(st.gcStart, 1300)（:476）与之同值。
    #   Barbault 指数 = 「绘制」按钮 computeBarbault（v3.14.0 :807）：缺省 bbStart 1900 / bbEnd 2050（:575）；慢星组合 bbSet 与谐波
    #   bbHarm 是页面设置（:542-543，缺省 slow5 / 1），行星名表取 vendored BARBAULT_SETS（JS mundane_cards action=cycles_request），
    #   stepMonths = 跨度>160 年 12、>80 年 6、否则 3（:814）；`harm` 只在 >1 时下发（:819）。
    #   世运周期表 = 「周期表」页签 MundaneCycleTables（v3.14.0）：请求体 = chartParams(盘) + targetDate / targetTime（盘面日期时刻）
    #   + mundaneCycleRequestFields(设置, 年份)（MundaneCycleTables.body / MundaneMain.ensureCycleTableText :3022-3035）。
    _MUNDANE_GC_DEFAULT_STATE = {"gcStart": 1300, "gcEnd": 2200, "gcPair": "jupiter-saturn", "gcAspect": 0, "gcMode": "ages"}
    _MUNDANE_BB_DEFAULT_STATE = {"bbStart": 1900, "bbEnd": 2050, "bbSet": "slow5"}
    _MUNDANE_BB_DEFAULT_PLANETS = ("Jupiter", "Saturn", "Uranus", "Neptune", "Pluto")

    def _mundane_pattern_data(self, chart_payload: dict[str, Any]) -> list[Any] | None:
        """[盘型格局] 的「相位格局」行：上游「查格局」按钮（MundaneMain.js:836 computeMundanePatterns）以
        chartParams(chart) 打 /astroextra/analysis、取 `patterns`（后端 detect_patterns）。

        请求体照 AstroExtraCommon.chartParams 的键：盘面时刻/地点/宫制/黄道 + tradition=false·predictive=false。
        失败返回 None（该几行不出）并记降级——**不**像上游那样把错误信封读成「本盘无显著相位格局」。
        """
        body = {
            "date": chart_payload.get("date"),
            "time": chart_payload.get("time"),
            "ad": chart_payload.get("ad", 1),
            "zone": chart_payload.get("zone"),
            "lat": chart_payload.get("lat"),
            "lon": chart_payload.get("lon"),
            "hsys": chart_payload.get("hsys", 0),
            "zodiacal": chart_payload.get("zodiacal", 0),
            "siderealAyanamsa": chart_payload.get("siderealAyanamsa") or "",
            "tradition": False,
            "predictive": False,
        }
        try:
            rsp = self._call_remote("/astroextra/analysis", body)
        except Exception as exc:  # noqa: BLE001
            _degrade("mundane aspect patterns (/astroextra/analysis) failed: %s", exc)
            return None
        if not isinstance(rsp, dict):
            _degrade("mundane aspect patterns: /astroextra/analysis 返回非对象")
            return None
        pats = rsp.get("patterns")
        # 上游：`(r && r.patterns) ? r.patterns : []` —— 成功但无格局 = 空表（卡内写「本盘无显著相位格局」）。
        return pats if isinstance(pats, list) else []

    def _mundane_cycles_state(self, cycle_settings: dict[str, Any], chart_payload: dict[str, Any]) -> dict[str, Any]:
        state: dict[str, Any] = {}
        try:
            gc = self._call_remote(
                "/astroextra/greatconj",
                {"startYear": self._MUNDANE_GC_DEFAULT_STATE["gcStart"], "endYear": self._MUNDANE_GC_DEFAULT_STATE["gcEnd"]},
            )
            # 上游 :768：`(r && r.conjunctions) ? r.conjunctions : (Array.isArray(r) ? r : [])`。
            conjs = gc.get("conjunctions") if isinstance(gc, dict) else (gc if isinstance(gc, list) else None)
            state.update(self._MUNDANE_GC_DEFAULT_STATE)
            state["gcResults"] = conjs if isinstance(conjs, list) else []
        except Exception as exc:  # noqa: BLE001
            _degrade("mundane cycles greatconj failed: %s", exc)
        # 两份请求的构参取自 vendored 上游表 / 函数（BARBAULT_SETS、mundaneCycleRequestFields）：Python 不手抄组合表与字段映射。
        request: dict[str, Any] = {}
        try:
            js = self.js_client.run(
                "mundane_cards",
                {
                    "action": "cycles_request",
                    "settings": {k: v for k, v in cycle_settings.items() if k in self._MUNDANE_CYCLE_OPTION_KEYS or k == "bbSet"},
                    "years": {"startYear": cycle_settings.get("cycleStartYear"), "endYear": cycle_settings.get("cycleEndYear")},
                },
            )
            data = js.get("data") if isinstance(js, dict) else None
            if isinstance(data, dict) and data.get("ok"):
                request = data
            else:
                _degrade("mundane cycles request builder: JS 工具返回形状异常")
        except Exception as exc:  # noqa: BLE001
            _degrade("mundane cycles request builder failed: %s", exc)
        barbault = request.get("barbault") if isinstance(request.get("barbault"), dict) else {}
        planets = barbault.get("planets") if isinstance(barbault.get("planets"), list) and barbault.get("planets") else None
        if planets is None and "bbSet" not in cycle_settings:
            planets = list(self._MUNDANE_BB_DEFAULT_PLANETS)  # 构参取不到时只有缺省组合可以照算（表由测试锚到 vendored 源）
        set_key = barbault.get("setKey") or self._MUNDANE_BB_DEFAULT_STATE["bbSet"]
        harm = int(cycle_settings.get("bbHarm") or 1)
        start, end = self._MUNDANE_BB_DEFAULT_STATE["bbStart"], self._MUNDANE_BB_DEFAULT_STATE["bbEnd"]
        span = end - start
        step_months = 12 if span > 160 else (6 if span > 80 else 3)
        if planets is None:
            _degrade("mundane cycles barbault: 慢星组合 bbSet=%s 的行星名表取不到，本段不出", cycle_settings.get("bbSet"))
        else:
            try:
                bb = self._call_remote(
                    "/astroextra/barbault",
                    {"startYear": start, "endYear": end, "stepMonths": step_months, "planets": list(planets), **({"harm": harm} if harm > 1 else {})},
                )
                # 上游 :822-825：`drawn = (r && r.points) ? { ...r, setKey: set.key, harm: r.harm || bbHarm, startYear, endYear } : null`
                # —— 快照写算图时的组合 / 谐波 / 年段。
                if isinstance(bb, dict) and bb.get("points"):
                    echoed = bb.get("harm")
                    if harm > 1 and echoed != harm:
                        # 后端没按请求的谐波算（旧引擎不认 harm / 越界被归 1）：照写会把原指数标成 N 次谐波。
                        _degrade(
                            "mundane cycles barbault: harm=%s 未被后端采用（回显 %r）", harm, echoed,
                            note=f"Barbault 指数：请求的 {harm} 次谐波未被排盘引擎采用（回显 {echoed!r}），[Barbault 聚散指数] 本次不出。",
                        )
                    else:
                        state.update(self._MUNDANE_BB_DEFAULT_STATE)
                        state["bbSet"], state["bbHarm"] = set_key, harm
                        state["bbData"] = {**bb, "setKey": set_key, "harm": echoed or harm, "startYear": start, "endYear": end}
                else:
                    _degrade("mundane cycles barbault: 响应无 points")
            except Exception as exc:  # noqa: BLE001
                _degrade("mundane cycles barbault failed: %s", exc)
        table = request.get("cycleTable") if isinstance(request.get("cycleTable"), dict) else None
        fields = table.get("fields") if table and isinstance(table.get("fields"), dict) else None
        if fields is None:
            _degrade("mundane cycle table: 请求字段取不到，[世运周期表] 本次不出")
            return state
        ignored = [f"{k}" for k in (table.get("ignored") or [])]
        if ignored:
            from horosa_skill.input_fields import add_input_note

            names = " / ".join(f"`{key}`" for key in ignored)
            label = table.get("label") or table.get("table")
            add_input_note(
                f"{names} 对所选周期表「{label}」不起作用（上游该表不显示这些选项），未下发。",
                f"{names} do not apply to the selected cycle table ({table.get('table')}); not sent.",
            )
        # 上游 MundaneCycleTables.body()：`{ ...chartParams(盘), targetDate: base.date, targetTime: base.time || '12:00:00', ...fields }`。
        # chartParams = 盘自己的起盘参数 + tradition:false / predictive:false（同 PredictiveRunners._astroextra_chart_params）。
        body = {
            **{k: v for k, v in chart_payload.items() if v is not None},
            "tradition": False,
            "predictive": False,
            "targetDate": chart_payload.get("date"),
            "targetTime": chart_payload.get("time") or "12:00:00",
            **fields,
        }
        try:
            result = self._call_remote("/astroextra/mundanecycles", body)
        except Exception as exc:  # noqa: BLE001 — 上游：接口算不出来（年份超出星历）→ 这一段不出，其余照常
            _degrade(
                "mundane cycle table failed: %s", exc,
                note=f"[世运周期表]（{table.get('label') or fields.get('table')}）本次未产出：排盘引擎没有算出这张表（多为年份超出星历范围）：{exc}",
            )
            return state
        if not isinstance(result, dict) or result.get("table") != fields.get("table") or not isinstance(result.get("rows"), list):
            _degrade(
                "mundane cycle table: 响应形状异常（要 table=%s + rows）", fields.get("table"),
                note=f"[世运周期表]（{table.get('label') or fields.get('table')}）本次未产出：排盘引擎回的不是所请求的表。",
            )
            return state
        if not result["rows"]:
            # 上游页面写「这段年份里没有」，快照不成段（buildMundaneCycleText 对空 rows 回空串）。
            _degrade(
                "mundane cycle table: empty rows (table=%s)", fields.get("table"),
                note=f"[世运周期表]（{table.get('label') or fields.get('table')}）这段年份 / 这张盘里没有内容，未成段。",
            )
            return state
        state["cycleTableResult"] = result
        state["cycleTableRequest"] = body
        return state
