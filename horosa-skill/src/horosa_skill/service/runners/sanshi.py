"""三式 runner（SanshiRunners）：奇门 / 太乙 / 金口诀（ken 后端）、大六壬、三式合一。"""
from __future__ import annotations

import re
from typing import Any

from horosa_skill.civil_calendar import _leading_year_of
from horosa_skill.errors import (
    HorosaSkillError,
    ToolTransportError,
    ToolValidationError,
    bilingual,
    engine_tool_code,
)
from horosa_skill.service._context import _degrade, in_parallel
from horosa_skill.service.envelope import _build_compact_subresult_contract
from horosa_skill.service.options_cn import (
    _day_boundary_switches,
    _gua_year_ganzi,
    _jinkou_manual_branch,
    _jinkou_resolve_difen,
    _jinkou_school_overrides,
    _jinkou_validate_options,
    _js_parse_int,
    _ken_moment,
    _liureng_chart_payload,
    _liureng_gods_payload,
    _liureng_remote_payload,
    _liureng_runyear_from,
    _liureng_time_alg,
    _qimen_effective_options,
    _qimen_ken_payload,
    _qimen_local_route_reasons,
    _raise_js_option_error,
    _resolved_day_switches,
    _sanshi_liureng_options,
    _warn_asc_ra_mode_inert,
)


# 同时刻的星盘只是大六壬的上下文：取不到不拖累课传，但依赖它的段落会缺席，调用方要知道原因。
_LIURENG_NO_CHART = bilingual(
    "大六壬：这次没取到同时刻的星盘，依赖星盘的段落缺席；四课三传不受影响。",
    "Liu Ren: the same-moment chart could not be fetched, so sections that depend on it are absent; the lessons and transmissions are unaffected.",
)




# 太乙积数两项（上游 359773e4 TaiYiCore TAIYI_YEAR_BOUND_OPTIONS / TAIYI_DAY_CONST_OPTIONS，首项 = 缺省；tests/test_sync20261211.py 对 vendored 表锚定）。
_TAIYI_ACCUM_VOCAB: dict[str, dict[str, str]] = {
    "yearBound": {"pillar": "随四柱（立春换年、交节换月）", "lunar": "按农历（正月初一换年、农历月）"},
    "dayConst": {"sync": "与日辰同步", "literal": "各派原常数"},
}
_TAIYI_ACCUM_SYNONYMS = {"随四柱": "pillar", "立春": "pillar", "按农历": "lunar", "农历": "lunar", "正月初一": "lunar",
                         "与日辰同步": "sync", "各派原常数": "literal", "原常数": "literal"}


def _taiyi_accum_request(options: dict[str, Any]) -> dict[str, str]:
    """上游 fetchTaiyiPan 同一条件：只在选了非缺省档、且这一档对这种盘式起作用时下发——命法盘（5）两项都不涉，日计积日只管日计（2）。"""
    style = _js_parse_int(options.get("style", 3))
    out: dict[str, str] = {}
    if options.get("yearBound") == "lunar" and style != 5:
        out["yearBound"] = "lunar"
    if options.get("dayConst") == "literal" and style == 2:
        out["dayConst"] = "literal"
    return out


def _stamp_lesson_zone(liureng: Any, zone: Any) -> None:
    """上游 v3.16.0 jinkou/calc/basics.stampLessonZone（regenDivination / JinKou requests 同用）：/liureng/gods 回的农历不带时区，
    把起课时区记到一课的农历上（已经带了的不改）——月将 / 十二建星按起课所在时区比交节、交中气（东八区以外起课不再错一天）。"""
    if isinstance(liureng, dict) and isinstance(liureng.get("nongli"), dict) and not liureng["nongli"].get("zone") \
            and isinstance(zone, str) and re.fullmatch(r"[+-]\d{1,2}:?\d{2}", zone.strip()):
        liureng["nongli"]["zone"] = zone.strip()

def _note_querent_born_after_cast(js: Any, payload: dict[str, Any]) -> None:
    if not isinstance(js, dict) or not js.get("querent_born_after_cast"):
        return
    from horosa_skill.input_fields import add_input_note

    born, cast = payload.get("querentBirth"), payload.get("guaDate") or payload.get("date")
    add_input_note(f"`querentBirth`（{born}）晚于起课（{cast}）：没有行年可排，[行年] 段写「无」，本命 / 行年各档按没有给出生处理。请核对日期。",
                   f"`querentBirth` ({born}) is after the cast ({cast}): there is no running year, so [行年] reads 无. Check the dates.")


class SanshiRunners:
    _TIAN_GAN = ("甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸")

    def _normalize_fa_related_people(self, payload: dict[str, Any]) -> list[dict[str, Any]] | None:
        """法奇门「相关人员」：把 [{name, yearGan|birth}] 归一化为上游 stamp 形状 [{name, yearGan}]。

        yearGan 直接收十天干字符；birth（公历 YYYY-MM-DD[ HH:mm:ss]）走 /nongli/time 的
        yearJieqi（立春界年干支）取年干——与上游 birthToYearGan 同口径（1-2 月出生立春前后
        归属不同年）。解析不出的人员跳过：computeProtect 对 falsy yearGan 同样不出行。
        """
        raw = payload.get("faRelatedPeople")
        if not isinstance(raw, list):
            return None
        normalized: list[dict[str, Any]] = []
        for person in raw:
            if not isinstance(person, dict):
                continue
            name = str(person.get("name") or "").strip() or "相关人员"
            year_gan = str(person.get("yearGan") or "").strip()
            if year_gan not in self._TIAN_GAN:
                year_gan = ""
                birth = str(person.get("birth") or "").strip()
                if birth:
                    birth_date, _, birth_time = birth.partition(" ")
                    birth_time = birth_time.strip() or "12:00:00"
                    if len(birth_time) == 5:
                        birth_time = f"{birth_time}:00"
                    try:
                        person_nongli = self._call_remote(
                            "/nongli/time",
                            {
                                "date": birth_date,
                                "time": birth_time,
                                "zone": payload.get("zone"),
                                "lat": payload.get("lat"),
                                "lon": payload.get("lon"),
                                "gpsLat": payload.get("gpsLat"),
                                "gpsLon": payload.get("gpsLon"),
                                "ad": 1,
                            },
                        )
                        year_jieqi = str((person_nongli or {}).get("yearJieqi") or "")
                        if year_jieqi[:1] in self._TIAN_GAN:
                            year_gan = year_jieqi[0]
                    except Exception as exc:  # noqa: BLE001 - one person's lookup must not sink the whole pan
                        # 此前静默丢人——用户明说的相关人员从「八门化气大阵」护持行里消失，调用方无从知道。
                        _degrade(
                            "faRelatedPeople %s /nongli/time failed: %s", name, exc,
                            note=f"降级：相关人员「{name}」的出生年干没算出来（/nongli/time 失败：{exc}），八门化气大阵的护持行缺这一人。",
                        )
                        year_gan = ""
            if year_gan:
                normalized.append({"name": name, "yearGan": year_gan})
        return normalized

    def _display_solar_time(self, nongli_request: dict[str, Any], nongli: Any, *, label: str) -> str:
        """正文与盘图「真太阳时」一行要写的时刻（上游 resolveDisplaySolarTime，奇门页与三式合一页同一口径）。

        `nongli.birth` 是**起局用的**那一刻：timeAlg=0 时就是真太阳时；直接时间档它是钟表时，要另取一份 timeAlg=0 的农历。
        只供显示，不进起局。取不到时与上游一样写起局用的那一刻，并在 warnings 里说明。"""
        current = str((nongli if isinstance(nongli, dict) else {}).get("birth") or "")
        if nongli_request.get("timeAlg") in (None, 0):
            return current
        try:
            solar = self._call_remote("/nongli/time", {**nongli_request, "timeAlg": 0})
        except ToolTransportError as exc:   # 上游 catch 同：显示用的那一次失败不中断排盘
            solar = {"error": str(exc)}
        birth = solar.get("birth") if isinstance(solar, dict) else None
        if birth:
            return str(birth)
        _degrade("%s display solar time unavailable: %s", label, solar,
                 note=f"降级：{label}的真太阳时没取到，「真太阳时」一行写的是钟表时间（起局按直接时间，不受影响）。")
        return current

    def _run_qimen_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 上游 DunJiaMain（:1765）`parseInt(flds.date.value.format('YYYY'))` = DateTime 的 ad × year：带符号显示年
        # （公元前 '-0500-03-21' → -500；五位年原样）。旧 int(date[:4]) 把 '-0500' 切成 -50、'10000' 切成 1000 →
        # 节气种子年全错。日期不带负号而 ad=-1（公元前的另一种写法）同样读成负年。
        year = _leading_year_of(payload["date"])
        if year is None:
            raise ToolValidationError(
                bilingual(f"奇门遁甲：读不出日期的年份：{payload['date']!r}。", f"qimen: cannot read the year of date {payload['date']!r}."),
                code="tool.qimen_invalid_date",
                details={"date": payload.get("date")},
            )
        if year > 0 and _js_parse_int(payload.get("ad")) == -1:
            year = -year
        options = _qimen_effective_options(payload)
        time_alg = options.get("timeAlg", 0)
        nongli = payload.get("nongli")
        nongli_request = {
            "date": payload["date"],
            "time": payload["time"],
            "zone": payload["zone"],
            "lon": payload["lon"],
            "lat": payload["lat"],
            "gpsLat": payload.get("gpsLat"),
            "gpsLon": payload.get("gpsLon"),
            # 日界/晚子时开关与 ken 权威引擎同口径：仅显式给定时发送，缺省沿用后端默认(1/1)。显式值只在顶层
            # （入口已把 options 里的写法合上来）；options 里的是已补缺省的生效值，供 JS 标签用。
            **_day_boundary_switches(payload),
            "timeAlg": time_alg,
            "ad": payload.get("ad", 1),
        }
        if not isinstance(nongli, dict):
            nongli = self._call_remote("/nongli/time", nongli_request)
        # 三式合一已把显示用的真太阳时放进 context；单独的奇门与奇门择时的展示盘在这里补，正文与盘图都读它。
        context = dict(payload["context"]) if isinstance(payload.get("context"), dict) else {}
        if not context.get("displaySolarTime"):
            context["displaySolarTime"] = self._display_solar_time(nongli_request, nongli, label="奇门遁甲")
        payload = {**payload, "context": context}

        def _jieqi_year(target_year: int) -> Any:
            return self._call_remote(
                "/jieqi/year",
                {"year": target_year, "zone": payload["zone"], "lat": payload["lat"], "lon": payload["lon"], "time": payload["time"], "gpsLat": payload.get("gpsLat"), "gpsLon": payload.get("gpsLon"), "ad": -1 if target_year < 0 else 1, "timeAlg": time_alg},
            )

        prev_year = payload.get("jieqi_year_prev")
        if not isinstance(prev_year, dict):
            prev_year = _jieqi_year(year - 1)
        current_year = payload.get("jieqi_year_current")
        if not isinstance(current_year, dict):
            current_year = _jieqi_year(year)
        # 日家(2)/金函(6) 腊月过冬至需次年至日 → 种子年 y-1,y,y+1（上游 jieqiSeedYears，DunJiaCalc.js:1272）。
        next_year = None
        if _js_parse_int(options.get("paiPanType")) in (2, 6):
            next_year = payload.get("jieqi_year_next")
            if not isinstance(next_year, dict):
                next_year = _jieqi_year(year + 1)
        # 路由与上游 DunJiaMain.getResolvedPan 同判据（isQimenLocalRoute）：本地家/飞盘/混合/报数/七组本地口径 →
        # 本地 calcDunJia，**不打** ken（后端不认这些口径）；其余（时家/综合·转盘·全缺省口径）ken 是唯一算权。
        route_reasons = _qimen_local_route_reasons(options)
        ken_response = None
        if not route_reasons:
            ken_response = self._call_remote("/qimen/pan", _qimen_ken_payload(payload, options, nongli))
            self._require_ken_pan(ken_response, engine="kinqimen", endpoint="/qimen/pan")
        js_payload = {
            **{k: v for k, v in payload.items() if k not in ("ken_response", "kenResponse")},
            "options": options,
            "nongli": nongli,
            "jieqi_year_prev": prev_year,
            "jieqi_year_current": current_year,
            **({"jieqi_year_next": next_year} if isinstance(next_year, dict) else {}),
            **({"ken_response": ken_response} if ken_response is not None else {}),
        }
        fa_related_people = self._normalize_fa_related_people(payload)
        if fa_related_people is not None:
            js_payload["faRelatedPeople"] = fa_related_people
        js_result = self.js_client.run("qimen", js_payload)
        js_route = js_result.get("route") if isinstance(js_result, dict) else None
        if isinstance(js_route, dict) and bool(js_route.get("local")) != bool(route_reasons):
            raise ToolTransportError(
                "奇门路由判据漂移：Python 镜像与 vendored isQimenLocalRoute 结论不一致。",
                code="tool.qimen_route_check_failed",
                details={"python_local_reasons": route_reasons, "js_route": js_route, "options": options},
            )
        snapshot_text = js_result.get("snapshot_text")
        result: dict[str, Any] = {
            "pan": js_result.get("data", {}),
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="qimen", snapshot_text=snapshot_text),
            "prerequisites": {
                "nongli": nongli, "jieqi_year_prev": prev_year, "jieqi_year_current": current_year,
                **({"jieqi_year_next": next_year} if isinstance(next_year, dict) else {}),
            },
            "route": {"local": bool(route_reasons), "reasons": route_reasons},
        }
        if route_reasons:
            # 算源如实：本地路由的盘不带 pan.source，依据卡按 compute_sources 标注（technique_provenance 已声明该引擎）。
            result["compute_sources"] = {"pan": "local_route_calcDunJia"}
        return result

    def _run_taiyi_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 日界两开关只有一个生效值：入口已把 options 里的写法合到顶层（input_normalization._lift_day_switches）。农历前置与
        # /taiyi/pan 只收显式值（缺省不发 = 后端缺省 1 / 1，与上游出厂缺省同值，live 守卫钉住），快照的「换日」行（JS buildOptions
        # 按 `=== 1` 标）吃补了缺省的同一份值。此前缺省时快照印「24 点算第二天」而日柱按 23 点进位，options.after23NewDay
        # 又只到了快照（盘头辛酉、正文壬戌）。
        day_switches = _day_boundary_switches(payload)
        options = {**(payload.get("options") or {}), **_resolved_day_switches(payload)}
        # 时间基准（上游 TaiYiMain TAIYI_PAGE_SETTINGS.timeBasis def 'direct'，TIME_BASIS_OPTIONS 两档）：
        # trueSolar 时 ken 按 nongli.birth 的真太阳时分量起局（上游 resolveCalculationDateTime，TaiYiCalc.js:204）。
        # 此前该档既不发也不施加，快照却标「真太阳时」—— ken 恒按钟表时起局。
        time_basis = options.get("timeBasis") or "direct"
        if time_basis not in ("direct", "trueSolar"):
            raise ToolValidationError(
                bilingual(
                    f"太乙 timeBasis 取值无效：{time_basis!r}（可选：direct=直接时间 / trueSolar=真太阳时）。",
                    f"taiyi timeBasis is invalid: {time_basis!r} (allowed: direct / trueSolar).",
                ),
                code="tool.taiyi_invalid_option",
                details={"field": "timeBasis", "value": time_basis, "allowed": ["direct", "trueSolar"]},
            )
        options["timeBasis"] = time_basis
        # 年月计交界 / 日计积日（上游 359773e4 TaiYiCore）：缺省 = 随四柱 / 与日辰同步；认不出报错（上游引擎静默归缺省）。
        for key, allowed in _TAIYI_ACCUM_VOCAB.items():
            value = options.get(key)
            if value in (None, ""):
                options.pop(key, None)
                continue
            value = _TAIYI_ACCUM_SYNONYMS.get(f"{value}".strip(), value)
            if value not in allowed:
                raise ToolValidationError(
                    bilingual(
                        f"太乙 {key} 取值无效：{value!r}（可选：{' / '.join(f'{k}={label}' for k, label in allowed.items())}）。",
                        f"taiyi {key} is invalid: {value!r} (allowed: {' / '.join(allowed)}).",
                    ),
                    code="tool.taiyi_invalid_option",
                    details={"field": key, "value": value, "allowed": list(allowed)},
                )
            options[key] = value
        nongli = payload.get("nongli")
        if not isinstance(nongli, dict):
            nongli = self._call_remote(
                "/nongli/time",
                {
                    "date": payload["date"],
                    "time": payload["time"],
                    "zone": payload["zone"],
                    "lon": payload["lon"],
                    "lat": payload["lat"],
                    "gpsLat": payload.get("gpsLat"),
                    "gpsLon": payload.get("gpsLon"),
                    **day_switches,
                    # 真太阳时基准要的是 nongli.birth = 真太阳时（上游太乙取农历不带 timeAlg = 后端缺省真太阳时）。
                    "timeAlg": 0 if time_basis == "trueSolar" else payload.get("timeAlg", 0),
                    "ad": payload.get("ad", 1),
                },
            )
        # taiyi ken 期望 sex 为 '男'/'女' 字符串；gender 经 input_normalization 已归一为 0(女)/1(男)，
        # 故此处显式映射（不能靠 `or gender` —— int 0 为 falsy 会误落默认「男」）。
        _g = payload.get("gender")
        _sex_from_gender = "女" if _g in (0, "0", False, "女", "female", "f") else "男"
        sex = options.get("sex") or _sex_from_gender
        ken_parts = _ken_moment(payload, (nongli or {}).get("birth") if time_basis == "trueSolar" else None)
        # 上游 v3.16.1 fetchTaiyiPan：盘上显示的四柱 + 钟面时刻 + 出生地时区随请求下发，计算服务以这份四柱算局（此前按东八区自己取柱，
        # 出生地不在东八区 / 真太阳时跨交节时年计、月计差一柱）。四柱取法跑 vendored displayPillars（JS taiyi_context），不在 Python 重写。
        taiyi_ctx = self.js_client.run("taiyi_context", {**payload, "options": options, "nongli": nongli})
        ctx_body = {k: taiyi_ctx[k] for k in ("pillars", "clock") if isinstance(taiyi_ctx, dict) and taiyi_ctx.get(k)}
        ken_response = self._call_remote(
            "/taiyi/pan",
            {
                **ken_parts,
                "zone": payload.get("zone"),
                "style": options.get("style", 3),
                "tn": options.get("tn", 0),
                "sex": sex,
                "timeBasis": time_basis,
                "enableGameTheory": bool(options.get("gameTheory") in (1, True, "1")),
                "realSunTime": (nongli or {}).get("birth", ""),
                "jiedelta": (nongli or {}).get("jiedelta", ""),
                **day_switches,
                **_taiyi_accum_request(options),
                **ctx_body,
            },
        )
        if isinstance(ken_response, dict) and ken_response.get("reason") == "accum_before_epoch":
            # 上游 v3.16.1：所选计式在这一天没有积数（如太乙局日计以「天启三年」一例为锚，起点是公元 423 年 12 月 19 日）——
            # 不是参数错也不是引擎故障，后端回了人读得懂的原因（页面 / AI 工具原样显示）。三式合一据此只把太乙这一块标「未排」。
            reason = f"{ken_response.get('Result') or ''}".strip()
            raise ToolValidationError(
                bilingual(f"太乙这一天排不出：{reason}", f"taiyi cannot be cast for this date with the chosen accumulation method: {reason}"),
                code="tool.taiyi_accum_before_epoch",
                details={"reason": "accum_before_epoch", "backend_reason": reason, "tn": options.get("tn", 0)},
            )
        self._require_ken_pan(ken_response, engine="kintaiyi", endpoint="/taiyi/pan")
        js_result = self.js_client.run(
            "taiyi", {**payload, "options": options, "nongli": nongli, "ken_response": ken_response}
        )
        # 流派六轴（options.school / 平铺键 / 顶层 school）由 JS 按上游 TAIYI_SCHOOL_OPTIONS 校验。
        _raise_js_option_error("taiyi", js_result)
        if js_result.get("school_ignored"):
            _degrade("taiyi retired school axis ignored: %s", js_result.get("school_ignored"),
                     note=bilingual("太乙流派「始击坐标」(shijiCoord) 上游 v3.16.1 已撤去（始击随计神、文昌重推），这一项已忽略。",
                                    "taiyi school axis shijiCoord was retired upstream in v3.16.1 and is ignored."))
        snapshot_text = js_result.get("snapshot_text")
        return {
            "pan": js_result.get("data", {}),
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="taiyi", snapshot_text=snapshot_text),
            "prerequisites": {"nongli": nongli},
        }

    def _run_jinkou_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        options = dict(payload.get("options") or {})
        _jinkou_validate_options(options)
        liureng = payload.get("liureng")
        if not isinstance(liureng, dict):
            # v3.12.0 起四柱 / 占时随「时间基准」取（JinKouMain.genGodsParams:1389-1412、无头 regenDivination.js:176-178：
            # timeAlg = trueSolar ? 0 : 1，缺省 direct = 按钟表时）。此前不带 timeAlg → 后端恒按真太阳时，而 ken 四位按钟表时，
            # 一张课两个时辰；本地引擎（流派非缺省）则时间基准整个无效。
            jinkou_time_alg = 0 if (options.get("timeBasis") or "direct") == "trueSolar" else 1
            remote = self._call_remote(
                "/liureng/gods",
                _liureng_gods_payload("liureng_gods", payload, jinkou_time_alg),
            )
            liureng = remote.get("liureng", remote)
            _stamp_lesson_zone(liureng, payload.get("zone"))
        nongli = liureng.get("nongli") if isinstance(liureng, dict) and isinstance(liureng.get("nongli"), dict) else {}
        # 地分缺省 = 自动取占时支（上游 JinKouMain.js:902 diFenAuto:true → resolveJinKouDiFen 首次起课取
        # 占时支）。此前缺省发「子」给 ken（本地脚手架却取占时支），默认盘恒按子地分起。
        given_difen = payload.get("diFen") or options.get("diFen")
        difen = _jinkou_resolve_difen(given_difen, nongli.get("time"))
        options["diFen"] = difen
        time_basis = options.get("timeBasis") or "direct"
        # 路由（上游 JinKouMain.assembleJinKouData:1255-1270 + schoolsAllDefault:1288）：五项流派/盘法全缺省才用
        # ken /jinkou/pan（再由 JS 判两源日柱是否对齐），任一非缺省即本地 buildJinKouData —— ken 不认这五项，照打会
        # 得到「按缺省流派出盘、快照却按所选解读」。
        school_overrides = _jinkou_school_overrides(options)
        warnings: list[str] = []
        ken_response = None
        if not school_overrides:
            # 上游 fetchJinKouPan → resolveCalculationDateTime（v3.13.0）：真太阳时 = liureng.nongli.birth。
            ken_parts = _ken_moment(payload, nongli.get("birth") if time_basis == "trueSolar" else None)
            # 上游 v3.16.0 fetchJinKouPan：没手选月将时也把本地按起课时刻（含中气）算好的月将带给 ken——ken 只认 jiedelta
            # （「某节后第 N 天」，不认中气），中气到下一个节之间的半个月月将会晚一宫。
            ken_yuejiang = _jinkou_manual_branch(options.get("yueJiang") or options.get("yuejiang"))
            if not ken_yuejiang and nongli:
                auto = self.js_client.run("jinkou_yuejiang", {"nongli": nongli, "school": options.get("schoolYueJiang"),
                                                              "zone": payload.get("zone")}) or {}
                ken_yuejiang = f"{((auto.get('data') or {}) if isinstance(auto, dict) else {}).get('yueJiang') or ''}"
            ken_response = self._call_remote(
                "/jinkou/pan",
                {
                    **ken_parts,
                    "zone": payload.get("zone"),
                    "difen": difen,
                    "yuejiang": ken_yuejiang,
                    "zhanshi": _jinkou_manual_branch(options.get("zhanShi") or options.get("zhanshi")),
                    "timeBasis": time_basis,
                    "realSunTime": nongli.get("birth", ""),
                    "jiedelta": nongli.get("jiedelta", ""),
                    # 日界 + 晚子时两开关（上游 JinKouCalc.js:2747-2748 fetchJinKouPan 两键齐发，缺省=defaultAfter23NewDay()=1）：
                    # 显式给定才发送，缺省不发 → ken 缺省 1/1（webjinkousrv.py:244-245）= 上游出厂缺省，且与六壬前置同口径
                    # （LiuRengGodsInput.after23NewDay 缺省不再硬塞 False）。
                    **_day_boundary_switches(payload),
                },
            )
            self._require_ken_pan(ken_response, engine="kinjinkou", endpoint="/jinkou/pan")
        # 贵神昼夜按真实地平（上游无头 regenerateJinkouSnapshot → ensureLiurengChartObjects：/liureng/gods 回包缺 isDiurnal
        # 时补一份 /chart 取 isDiurnal，取不到才留 null = 按时支粗判；页面 castIsDiurnal 同为地平口径）。此前 skill 只认调用方
        # 显式 isDiurnal，缺省恒按时支粗判 —— 日出 / 日落前后的课贵人昼夜取反。
        jinkou_payload = dict(payload)
        board_chart: Any = None
        if jinkou_payload.get("isDiurnal") is None:
            lr_diurnal = liureng.get("isDiurnal") if isinstance(liureng, dict) else None
            if lr_diurnal is None:
                try:
                    chart = self._call_remote("/chart", _liureng_chart_payload(payload))
                    board_chart = chart
                    inner = chart.get("chart") if isinstance(chart.get("chart"), dict) else chart
                    lr_diurnal = inner.get("isDiurnal")
                except Exception as exc:  # noqa: BLE001 — 取不到昼夜只回退时支粗判（上游同），须留痕
                    _degrade(
                        "jinkou isDiurnal chart fetch failed: %s", exc,
                        note="金口诀贵神昼夜：取 /chart 昼夜失败，本次按占时支粗判昼夜（上游取不到时同样回退）。",
                    )
            if lr_diurnal is not None:
                jinkou_payload["isDiurnal"] = bool(lr_diurnal)
        js_result = self.js_client.run(
            "jinkou",
            {**jinkou_payload, "options": options, "liureng": liureng, "ken_response": ken_response},
        )
        _raise_js_option_error("jinkou", js_result)
        _note_querent_born_after_cast(js_result, payload)
        js_route = js_result.get("route") if isinstance(js_result, dict) else None
        if isinstance(js_route, dict) and bool(js_route.get("schoolsDefault")) != (not school_overrides):
            raise ToolTransportError(
                "金口诀路由判据漂移：Python 与 JS 对「五项流派是否全缺省」结论不一致。",
                code="tool.jinkou_route_check_failed",
                details={"python_overrides": school_overrides, "js_route": js_route},
            )
        data = js_result.get("data", {}) if isinstance(js_result.get("data"), dict) else {}
        if isinstance(data.get("daySourceNote"), str) and data["daySourceNote"]:
            # 上游只在页面上显示这条（不进快照）；headless 必须说出来：盘由本地引擎重出，不是 ken 盘。
            warnings.append(data["daySourceNote"])
        route_reason = js_route.get("reason") if isinstance(js_route, dict) else None
        if ken_response is not None and route_reason == "no_ken":
            warnings.append("金口诀 ken 盘未带四位行（rows），本次由本地引擎出课 —— 与星阙 ken 盘可能不一致。")
        snapshot_text = js_result.get("snapshot_text")
        if board_chart is None:
            # 报告盘图（app 原版 JinKouPanChart）要起课时刻那张盘：太阳宫定月将、农历定日柱。昼夜已另有来源时这里补取一次；
            # 取不到只影响盘图（报告退回不画这张），写进 warnings。
            try:
                board_chart = self._call_remote("/chart", _liureng_chart_payload(payload))
            except Exception as exc:  # noqa: BLE001 — 盘图上下文缺失只影响报告配图，须留痕
                _degrade("jinkou board chart fetch failed: %s", exc, note="金口诀报告盘图：取起课盘失败，报告里不画金口诀盘。")
        board_context = _liureng_board_context(board_chart, payload, "jinkou")
        if board_context is not None and isinstance(js_result.get("runyear"), dict):
            board_context["runyear"] = js_result["runyear"]  # 盘图右下的行年 / 年龄 = [行年] 段那一份
        result: dict[str, Any] = {
            "jinkou": data,
            "board_context": board_context,
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="jinkou", snapshot_text=snapshot_text),
            "prerequisites": {"liureng": liureng},
            "route": js_route if isinstance(js_route, dict) else {"schoolOverrides": school_overrides},
            # 起课方式（同六爻 data.cast_method）：金口诀恒以占时起课；手选的月将 / 占时 / 地分列在 manual_overrides。
            "cast_method": "time",
            "manual_overrides": [key for key, value in (("yueJiang", options.get("yueJiang") or options.get("yuejiang")),
                                                        ("zhanShi", options.get("zhanShi") or options.get("zhanshi")),
                                                        ("diFen", given_difen))
                                 if value not in (None, "", "auto")],
        }
        # 只给**上游同判据**的本地路由（五项流派非缺省 / 两源日柱不齐）标声明过的本地算源；ken 畸形被迫回退本地
        # 不标 —— 依据卡照旧把它显示成「与声明不一致」（AGENTS §4 静默回退形状）。
        if data.get("source") != "kinjinkou" and route_reason in ("school", "day_misaligned", "four_positions_differ"):
            result["compute_sources"] = {"jinkou": "local_route_buildJinKouData"}
        if warnings:
            result["_warnings"] = warnings
        return result

    def _run_liureng_tool(self, tool_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        time_alg = _liureng_time_alg(payload)
        gods_payload = _liureng_gods_payload(tool_name, payload, time_alg)
        remote = self._call_remote("/liureng/gods", gods_payload)
        liureng = remote.get("liureng", remote)
        _stamp_lesson_zone(liureng, gods_payload.get("zone") or payload.get("zone"))
        runyear = None
        remote_payloads: dict[str, Any] = {"/liureng/gods": gods_payload}
        if tool_name == "liureng_runyear":
            # 上游 genRunYearParams（LiuRengMain.js:619）：出生档 + 起课档，卦年干支取起课盘年柱。
            runyear_payload = _liureng_remote_payload("liureng_runyear", payload)
            if not runyear_payload.get("guaYearGanZi"):
                gua_year = _gua_year_ganzi(liureng)
                if gua_year:
                    runyear_payload["guaYearGanZi"] = gua_year
            remote_payloads["/liureng/runyear"] = runyear_payload
            runyear = _liureng_runyear_from(self._call_remote("/liureng/runyear", runyear_payload))
        chart: dict[str, Any] = {}
        chart_error: dict[str, Any] | None = None
        try:
            chart = self._call_remote("/chart", _liureng_chart_payload(payload))
        except HorosaSkillError as exc:
            chart_error = {"code": exc.code, "message": str(exc), "details": exc.details}
            _degrade("liureng chart context fetch failed: %s", exc, note=_LIURENG_NO_CHART)
        except Exception as exc:
            chart_error = {"code": "liureng.chart_context_unavailable", "message": str(exc), "details": {}}
            _degrade("liureng chart context failed: %s", exc, note=_LIURENG_NO_CHART)

        # 决策层 S3（可选，缺省关）：没给 zhanCategory 时按问题文本分门类，驱动 [占断向导] 段。
        payload = self._decide_zhan_category(payload)
        js_result = self.js_client.run(
            "liureng",
            {
                **payload,
                "liureng": liureng,
                "runyear": runyear,
                "chart": chart,
                "guirengType": payload.get("guirengType", 2),
            },
        )
        # 起课口径（castMethod / 换将 / 分昼夜 / 涉害 / 阴阳系 / 十二长生五行 / 贵人 0–4）由 JS 按上游
        # LIURENG_PAGE_SETTINGS / QI_METHODS 词表校验；认不出的值 → 结构化报错（不回落缺省盘）。
        _raise_js_option_error("liureng", js_result)
        snapshot_text = js_result.get("snapshot_text")
        data = js_result.get("data", {}) if isinstance(js_result.get("data"), dict) else {}
        _note_querent_born_after_cast(data, payload)
        result = {
            "liureng": {
                **(liureng if isinstance(liureng, dict) else {}),
                "layout": data.get("layout"),
                "ke": data.get("ke", {}).get("raw") if isinstance(data.get("ke"), dict) else None,
                "keText": data.get("ke", {}).get("lines") if isinstance(data.get("ke"), dict) else None,
                "sanChuan": data.get("sanChuan"),
                "panStyle": data.get("panStyleName"),
            },
            "runyear": runyear,
            "headless_liureng": data,
            # 报告盘图用星阙 app 原版 RengChart 画（reports/app_charts.py）：它要起课时刻那张盘里的 nongli / objects（太阳宫 → 月将）/
            # isDiurnal，以及本次实际用的贵人取法与性别——都是上面已取到的引擎数据与入参，原样留一份，不另算。
            "board_context": _liureng_board_context(chart, payload, tool_name, time_alg),
            "snapshot_text": snapshot_text,
            "prerequisites": {
                "remote_payload": gods_payload,
                **({"runyear_payload": remote_payloads["/liureng/runyear"]} if "/liureng/runyear" in remote_payloads else {}),
                "chart_available": bool(chart),
                "chart_error": chart_error,
            },
        }
        result["export_snapshot"] = self._augment_export_payload(technique="liureng", snapshot_text=snapshot_text)
        return result

    def _run_sanshiunited_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        """三式合一 —— 快照正文交给 vendored 上游 buildSanShiUnitedSnapshotText（JS 工具 sanshiunited）。

        数据链逐步对齐上游 components/sanshi/SanShiUnitedMain.js（v3.11.x）：
        ① 三式农历 = genParams → fetchPreciseNongli（:3235-3265 / :3984）：timeAlg 与日界两键随三式 options，
           出厂 0 / 1 / 1（构造器 :2037-2047，日界两键 = 全局出厂值），上游恒显式发送；
        ② 真太阳时显示值 = resolveDisplaySolarTime（:2226-2248）：timeAlg=0 即该农历 birth，否则另取一份真太阳时农历；
        ③ 星盘 = props.chartObj（主页全局盘，三式与之共享 hsys / zodiacal，出厂 1 / 0 —— utils/newChartSeeds.js:42-45）；
        ④ 奇门盘 = getKinqimenDunJia（:2281-2308）：同一份三式农历，context = {displaySolarTime, isDiurnal=星盘昼夜}
           （calcDunJia 的神煞贵人按它分昼夜，normalizeKinqimenData 沿用这层）；getQimenOptions（:3297-3346）显式带日界两键；
        ⑤ 太乙盘 = getKintaiyiPan（:2319-2340）：同一份三式农历（trueSolar 基准取它的 birth）；
        ⑥ 六壬层**不另起盘**（此前另打 /liureng/gods，占时取真太阳时农历、不随三式 timeAlg）：JS 侧按 performRecalcByNongli
           （:3677-3876）用 ①④③ 起课 —— 占日 / 占时 = 奇门盘干支（buildLrNongli），月将 / 昼夜 = 星盘。
        """
        time_alg_raw = payload.get("timeAlg", 0)
        if time_alg_raw in (None, ""):
            time_alg_raw = 0
        if isinstance(time_alg_raw, bool) or str(time_alg_raw).strip() not in {"0", "1"}:
            raise ToolValidationError(
                bilingual(
                    f"三式合一 timeAlg 取值无效：{time_alg_raw!r}（可选：0=真太阳时 / 1=直接时间）。",
                    f"sanshiunited timeAlg is invalid: {time_alg_raw!r} (allowed: 0=true solar time / 1=clock time).",
                ),
                code="tool.sanshiunited_invalid_option",
                details={"field": "timeAlg", "value": time_alg_raw, "allowed": [0, 1]},
            )
        time_alg = int(str(time_alg_raw).strip())
        # 上游三式 options 的日界两键出厂 1 / 1（全局出厂「23 点算第二天」「晚子时用次日」），genParams / getQimenOptions /
        # getKintaiyiPan 都显式发送；显式给定则随之。
        day_switches = _resolved_day_switches(payload)
        gender = payload.get("gender")
        sex = 0 if gender in (0, "0", False, "女", "female", "f") else 1
        shared = {
            "date": payload["date"],
            "time": payload["time"],
            "zone": payload["zone"],
            "lat": payload["lat"],
            "lon": payload["lon"],
            "gpsLat": payload.get("gpsLat"),
            "gpsLon": payload.get("gpsLon"),
            "ad": payload.get("ad", 1),
            **day_switches,
            "timeAlg": time_alg,
        }
        liureng_options = _sanshi_liureng_options(payload)
        taiyi_options = dict(payload.get("taiyi_options") or {})
        # 上游三式合一太乙区的时间基准键名是 taiyiTimeBasis（SanShiUnitedMain.js:453 / :2219，缺省 direct，
        # 不随盘 timeAlg 串改）；skill 的 taiyi_options 用 taiyi 工具原名 timeBasis —— 两种写法都认，taiyi_options 优先。
        if payload.get("taiyiTimeBasis") not in (None, "") and taiyi_options.get("timeBasis") in (None, ""):
            taiyi_options["timeBasis"] = payload["taiyiTimeBasis"]
        # 同一改名规则（上游 SANSHI_TAIYI_RENAME）：年月计交界 / 日计积日。
        for page_key, own_key in (("taiyiYearBound", "yearBound"), ("taiyiDayConst", "dayConst")):
            if payload.get(page_key) not in (None, "") and taiyi_options.get(own_key) in (None, ""):
                taiyi_options[own_key] = payload[page_key]
        if gender is not None and taiyi_options.get("sex") in (None, ""):
            taiyi_options["sex"] = "女" if sex == 0 else "男"   # getKintaiyiPan：sex = options.sex === 0 ? '女' : '男'
        qimen_options = dict(payload.get("qimen_options") or {})
        if gender is not None and qimen_options.get("sex") in (None, ""):
            qimen_options["sex"] = sex

        nongli_request = {k: v for k, v in shared.items() if v is not None}
        nongli = self._call_remote("/nongli/time", nongli_request)
        if not isinstance(nongli, dict) or not nongli.get("dayGanZi"):
            raise ToolTransportError(
                bilingual("三式合一取三式农历失败（/nongli/time 未回日柱）。",
                          "sanshiunited could not get the 三式 nongli (/nongli/time returned no day pillar)."),
                code="tool.sanshiunited_nongli_unavailable",
                details={"request": nongli_request},
            )
        display_solar = self._display_solar_time(nongli_request, nongli, label="三式合一")
        chart_request = {
            key: value
            for key, value in {
                "date": payload["date"],
                "time": payload["time"],
                "zone": payload["zone"],
                "lat": payload["lat"],
                "lon": payload["lon"],
                "gpsLat": payload.get("gpsLat"),
                "gpsLon": payload.get("gpsLon"),
                "ad": payload.get("ad", 1),
                "hsys": 1 if payload.get("hsys") is None else payload["hsys"],
                "zodiacal": payload.get("zodiacal") or 0,
                "siderealAyanamsa": payload.get("siderealAyanamsa"),
                "tradition": 0,
                "predictive": 0,
            }.items()
            if value is not None
        }
        chart = self._call_remote("/chart", chart_request)
        astro_chart = chart.get("chart") if isinstance(chart, dict) else None
        if not isinstance(astro_chart, dict) or not astro_chart.get("objects"):
            raise ToolTransportError(
                bilingual("三式合一取星盘失败（/chart 未回 chart.objects）——六壬层月将 / 昼夜与外圈星盘都取自它。",
                          "sanshiunited could not get the astro chart (/chart returned no chart.objects); the 六壬 "
                          "layer's 月将 / day-night and the outer ring are read from it."),
                code="tool.sanshiunited_chart_unavailable",
                details={"request": chart_request},
            )
        is_diurnal = astro_chart.get("isDiurnal")

        qimen_payload = {
            **shared,
            "options": qimen_options,
            "nongli": nongli,
            "context": {"displaySolarTime": display_solar, "isDiurnal": is_diurnal},
        }
        taiyi_payload = {**shared, "options": taiyi_options, "nongli": nongli}
        qimen_result, taiyi_result = in_parallel([
            lambda: self.run_tool("qimen", qimen_payload, save_result=False, gate="checked"),
            lambda: self.run_tool("taiyi", taiyi_payload, save_result=False, gate="checked"),
        ])
        # 口径参数认不出（*_invalid_option）是调用方输入错误，不是引擎故障：直接报错，不出残盘。
        for _res in (qimen_result, taiyi_result):
            _err_info = _res.error
            if not _res.ok and _err_info is not None and str(getattr(_err_info, "code", "")).endswith("_invalid_option"):
                raise ToolValidationError(
                    str(getattr(_err_info, "message", "")),
                    code=str(getattr(_err_info, "code", "")),
                    details=dict(getattr(_err_info, "details", None) or {}),
                )
        if not qimen_result.ok:
            # 上游 builder 缺奇门盘即回空串（buildSanShiUnitedSnapshotText:1447）——没有「占位」形态可出。
            _err = qimen_result.error
            raise ToolTransportError(
                bilingual(f"三式合一子技法「奇门」计算失败，无法成盘：{(_err.message if _err else '') or '未知错误'}",
                          "sanshiunited: the 奇门 sub-chart failed, so no united chart can be built."),
                code="tool.sanshiunited_qimen_failed",
                details={"qimen_error": _err.model_dump(mode="json") if _err else None},
            )
        sub_warnings: list[str] = []
        taiyi_pan = taiyi_result.data.get("pan") if taiyi_result.ok and isinstance(taiyi_result.data, dict) else None
        taiyi_unavailable = ""
        if not taiyi_result.ok:
            _err = taiyi_result.error
            if _err is not None and getattr(_err, "code", "") == "tool.taiyi_accum_before_epoch":
                # 上游 v3.16.1 recalc：太乙所选计式在这一天没有积数 → 只是太乙这一块不排、写明原因，奇门 / 六壬照出（【太乙】段写「未排：原因」）
                taiyi_unavailable = f"{(getattr(_err, 'details', None) or {}).get('backend_reason') or ''}".strip() or "太乙这一天排不出"
            sub_warnings.append(
                f"三式合一子技法「太乙」计算失败，【太乙】【太乙十六宫】及太乙派生段缺席：{(_err.message if _err else '') or '未知错误'}"
            )

        # [紫微四化]：上游由紫微子页签上报的 UI 状态驱动（盘 + 选中的大运/流年下标），tab 未打开过就整段不产。
        # headless 把同一份选择开成 ziweiSihua 入参；紫微盘按**起课时间**另取一张（同上游 SanShiZiWeiSihua
        # buildZiweiParams：共享时间算法 + 性别）。不给该入参就不产该段。
        sihua_opts = payload.get("ziweiSihua") if isinstance(payload.get("ziweiSihua"), dict) else None
        ziwei_sihua: dict[str, Any] | None = None
        if sihua_opts is not None:
            try:
                zw = self._call_remote(
                    "/ziwei/birth",
                    {**{k: v for k, v in shared.items() if v is not None}, "gender": 1 if gender is None else gender},
                )
                zw_chart = zw.get("chart") if isinstance(zw, dict) else None
                if isinstance(zw_chart, dict):
                    ziwei_sihua = {
                        "chart": zw_chart,
                        "daxianIdx": sihua_opts.get("daxianIdx") or 0,
                        "liunianIdx": sihua_opts.get("liunianIdx") or 0,
                    }
                else:
                    _degrade("sanshi ziwei sihua: /ziwei/birth returned no chart")
            except Exception as exc:  # noqa: BLE001 — 富化失败不许带崩三式主盘
                _degrade("sanshi ziwei sihua fetch failed: %s", exc)

        js_result = self.js_client.run(
            "sanshiunited",
            {
                "date": payload["date"],
                "time": payload["time"],
                "zone": payload["zone"],
                "lat": payload["lat"],
                "lon": payload["lon"],
                "gpsLat": payload.get("gpsLat"),
                "gpsLon": payload.get("gpsLon"),
                "ad": payload.get("ad", 1),
                "options": {"timeAlg": time_alg, **day_switches, "sex": sex, "liureng": liureng_options},
                "nongli": nongli,
                "displaySolarTime": display_solar,
                "dunjia": qimen_result.data.get("pan", {}),
                "taiyi": taiyi_pan,
                "taiyiUnavailable": taiyi_unavailable,
                "chart": chart,
                "ziweiSihua": ziwei_sihua,
                "liurengYue": payload.get("liureng_yue"),
                "liurengIsDiurnal": payload.get("liureng_isDiurnal"),
                # 外圈分宫坐标 + 赤道分宫的上升取法（上游页面设置 SANSHI_PAGE_SETTINGS.outerCoord / ascRaMode，v3.14.0 加后者；
                # 缺省 ecliptic / improved）。JS 按 vendored schema 校验并交给 buildOuterData(chart, coord, ascRaMode)。
                "outerCoord": payload.get("outerCoord"),
                "ascRaMode": payload.get("ascRaMode"),
            },
        )
        data = js_result.get("data") if isinstance(js_result.get("data"), dict) else {}
        # 六壬层口径（贵人 / 换将 / 分昼夜 / 涉害 / 阴阳系 / 年神序 / 土旺衰）由 JS 按上游 SANSHI_PAGE_SETTINGS 词表校验；
        # 其余失败（缺输入 / 三传起不出 / 快照空）是构建失败，不是参数错。
        if isinstance(data.get("error"), dict) and data["error"].get("code") == "invalid_option":
            _raise_js_option_error("sanshiunited", js_result)
        snapshot_text = js_result.get("snapshot_text")
        if not data.get("ok") or not isinstance(snapshot_text, str) or not snapshot_text.strip():
            error = data.get("error") if isinstance(data.get("error"), dict) else {}
            raise ToolTransportError(
                bilingual(f"三式合一快照构建失败：{error.get('message') or '未知错误'}",
                          "sanshiunited: building the united snapshot failed (see details.error)."),
                code=engine_tool_code("sanshiunited", error.get("code"), "snapshot_failed"),
                details={"error": error},
            )
        for note in data.get("warnings") or []:
            sub_warnings.append(str(note))
        outer = data.get("outer") if isinstance(data.get("outer"), dict) else {}
        # ascRaMode=classic「给了但没起作用」说出来（外圈黄道分宫不读上升赤经 / 本盘没带东点黄经）。
        _warn_asc_ra_mode_inert(
            "三式合一", payload.get("ascRaMode"), effective=outer.get("ascRaMode"), east_point=outer.get("eastPointAvailable"),
            applies="outerCoord=equatorial（外圈赤道分宫）", why="黄道分宫不读上升赤经（上游 buildOuterData 同）",
        )
        subresults = {
            "qimen": _build_compact_subresult_contract(qimen_result),
            "taiyi": _build_compact_subresult_contract(taiyi_result),
        }
        return {
            "qimen": qimen_result.data.get("pan", {}),
            "taiyi": taiyi_pan or {},
            "liureng": data.get("liureng") or {},
            # 外圈实际口径 {outerCoord, ascRaMode, eastPointAvailable}（缺省 ecliptic / improved）。
            "outer": outer,
            "subresults": subresults,
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="sanshiunited", snapshot_text=snapshot_text),
            "prerequisites": {
                "nongli_request": nongli_request,
                "displaySolarTime": display_solar,
                "chart_request": chart_request,
                "isDiurnal": is_diurnal,
            },
            # 报告盘图（app 原版 SanshiUnitedBoard）外圈要起课时刻那张星盘（宫位 / 星曜按地支）——上面已取到的同一张，切片留存；
            # 直接时间取本次入参（页面 fmtDirect 读表单的日期 / 时间）
            "board_context": {
                "chart": {key: astro_chart.get(key) for key in ("objects", "houses")},
                "date": payload.get("date"),
                "time": payload.get("time"),
            },
            **({"_warnings": sub_warnings} if sub_warnings else {}),
        }


def _board_gender(value: Any) -> int:
    """app 盘面的性别格：1 男 / 0 女 / -1 未知（入参可能是 bool、1/0 或「男 / 女」）。"""
    if value is None or value == "":
        return -1
    if isinstance(value, str):
        return 1 if value.strip() in {"1", "男", "male", "m", "true"} else (0 if value.strip() in {"0", "女", "female", "f", "false"} else -1)
    return 1 if value else 0


def _liureng_board_context(chart: Any, payload: dict[str, Any], tool_name: str, time_alg: Any = None) -> dict[str, Any] | None:
    """六壬 / 金口诀报告盘图（app 原版 RengChart / JinKouPanChart）要的起课盘切片与本次实用口径——已取到的数据，原样留存。"""
    inner = chart.get("chart") if isinstance(chart, dict) else None
    if not isinstance(inner, dict) or not isinstance(inner.get("objects"), list):
        return None
    default_guireng = 0 if tool_name == "jinkou" else 2  # 两页的贵人缺省不同（金口诀页 0、六壬页 2）
    gender = payload.get("gender") if tool_name in {"liureng_runyear", "jinkou"} else None
    board = {key: inner.get(key) for key in ("objects", "nongli", "isDiurnal")}
    if tool_name == "jinkou" and payload.get("isDiurnal") is not None:
        board["isDiurnal"] = bool(payload["isDiurnal"])  # 金口诀调用方显式给了昼夜：盘与正文同一口径
    return {
        "chart": board,
        "guireng": payload.get("guirengType") if payload.get("guirengType") is not None else default_guireng,
        "gender": _board_gender(gender),
        **({"timeAlg": time_alg} if time_alg is not None else {}),   # 盘头写「真太阳时」还是「直接时间」
    }
