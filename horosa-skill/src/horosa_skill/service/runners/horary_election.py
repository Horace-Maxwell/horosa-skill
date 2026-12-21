"""卜卦与择时 runner（HoraryElectionRunners）：horary、election（本命附加、返照求解、主限命中）。"""
from __future__ import annotations

import re
from typing import Any

from horosa_skill.civil_calendar import _civil_date_str_of_jdn, _civil_jdn, _format_signed_date, _parse_date_parts
from horosa_skill.errors import ToolTransportError, ToolValidationError, bilingual, tool_code
from horosa_skill.service._common import (
    _chart_at_moment_date_fields,
    _chart_body_lon_speed,
    _civil_moment_of_wall_ms,
    _civil_wall_ms_of_moment,
    _date_part_of,
    _drop_none,
    _js_math_round,
    _to_slash_date,
)
from horosa_skill.service._context import _degrade


# 择日盘逐时 / 逐日择优的候选时刻：上游 v3.15.0 utils/aiTools/tools/scanElectionMoments.js electionScanCandidates 的逐式端口
# （那份文件拖着 AI 助手壳 _shared / storageutil / workspaceBridge，不能整份 vendor；排名与推荐语不在这里——走 vendored
# divination/election/workflow.js 的 rankResults / buildScanRecommendation，见 horosa-core-js/src/tools/election.js action=scan）。
_ELECTION_SCAN_BASE_RE = re.compile(r"^(-?\d{4,5})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?")
ELECTION_SCAN_MODES = ("hours", "days")
ELECTION_SCAN_LIMIT_MAX = 17  # 上游 inputSchema limit maximum（= hours 窗 6..22 的候选数）
ELECTION_SCAN_LIMIT_DEFAULT = 5
# 上游择日盘页弹窗标题（ElectionMain.js renderScanModal）
ELECTION_SCAN_TITLES = {"hours": "本日逐时择优（6:00–22:00）", "days": "未来 14 日同时刻择优"}


def _number(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _with_chart_latitude(chart: Any, payload: dict[str, Any]) -> Any:
    """择时盘的恒星交映要十进制纬度（v0.57.1）。

    vendored `election/modules.js` 的 paransModule 从 `chart.params.gpsLat` 取纬度，而 /chart 回显的 params 只有
    `lat` / `lon`（webchartsrv 白名单；上游 Java /chart 也先摘掉 gpsLat 再算），于是给了地点也写「缺地理纬度，无法计算恒星交映」。
    这里把本次起盘用的纬度补进 params：先取请求里的 gpsLat，没有再取盘面 `chart.geo.lat`；params 里已有就不动。"""
    if not isinstance(chart, dict) or not isinstance(chart.get("params"), dict):
        return chart
    params = chart["params"]
    if params.get("gpsLat") not in (None, ""):
        return chart
    geo = chart.get("chart", {}).get("geo") if isinstance(chart.get("chart"), dict) else None
    lat = _number(payload.get("gpsLat"))
    if lat is None and isinstance(geo, dict):
        lat = _number(geo.get("lat"))
    if lat is None or not -90 <= lat <= 90:
        return chart
    filled = {**params, "gpsLat": lat}
    lon = _number(payload.get("gpsLon"))
    if params.get("gpsLon") in (None, "") and lon is not None:
        filled["gpsLon"] = lon
    return {**chart, "params": filled}


def _election_scan_candidates(base: str, mode: str) -> list[dict[str, Any]]:
    """hours = 同日 6..22 整点（label 'HH:00'）；days = 起点起 14 日同一时刻（民用历加天，label 'MM/DD HH:mm'）。"""
    m = _ELECTION_SCAN_BASE_RE.match(f"{base or ''}")
    if not m:
        return []
    y, mo, d, hh, mi, ss = m.groups()
    out: list[dict[str, Any]] = []
    if mode == "days":
        # 民用历加天（1582 以前按儒略历、公元前同样成立）：civilJdnOfDateStr / civilDateStrOfJdn 同口径。
        parts = _parse_date_parts(f"{y}-{mo}-{d}")
        if parts is None:
            return []
        jdn0 = _civil_jdn(*parts)
        for i in range(14):
            ds = _civil_date_str_of_jdn(jdn0 + i)
            md = ds[-5:].replace("-", "/", 1)
            out.append({"time": f"{ds} {hh}:{mi}:{ss or '00'}", "label": f"{md} {hh}:{mi}", "idx": i})
    else:
        for i, h in enumerate(range(6, 23)):
            out.append({"time": f"{y}-{mo}-{d} {h:02d}:00:00", "label": f"{h:02d}:00", "idx": i})
    return out


class HoraryElectionRunners:
    # 卜卦 / 择日 JS 引擎的「请求顶层」转交：判读全局层（judgeLayerOverrides 同形）与页面覆盖都从这里取。
    # 只收标量（dict/list 形的 orbs/customTerms*/natal 与判读无关，且会把 JS 管道撑大）。
    _DIVINATION_PARAM_SKIP = frozenset({"options", "natal", "chart", "datetime", "dirZone", "dirLat", "dirLon"})

    @classmethod
    def _divination_params(cls, payload: dict[str, Any]) -> dict[str, Any]:
        return {
            k: v for k, v in payload.items()
            if k not in cls._DIVINATION_PARAM_SKIP and not isinstance(v, (dict, list, tuple))
        }

    @staticmethod
    def _raise_invalid_divination_inputs(tool: str, invalid: Any) -> None:
        if not isinstance(invalid, list) or not invalid:
            return
        parts = [
            f"{item.get('key')}={item.get('value')!r}（可选：{item.get('allowed')}）"
            for item in invalid if isinstance(item, dict)
        ]
        raise ToolValidationError(
            bilingual(
                f"{tool} 设置取值无效：{'；'.join(parts)}。",
                f"{tool} setting(s) invalid: {'; '.join(parts)}.",
            ),
            code=tool_code(tool, "invalid_setting"),
            details={"invalid": invalid},
        )

    @staticmethod
    def _note_unused_orb_ids(tool: str, payload: dict[str, Any], response: Any) -> None:
        """随盘容许度 orbs（上游 v3.14.0 起卜卦 / 择日盘随盘下发）：后端按 `obj.id in orbs` 逐星取值，表里不是本盘星体 id 的键
        不报错、只是没用上（如把 `Sun` 写成 `sun` / `太阳`）——说出来，不让调用方以为改了容许度。"""
        orbs = payload.get("orbs")
        objects = ((response or {}).get("chart") or {}).get("objects") if isinstance(response, dict) else None
        if not isinstance(orbs, dict) or not orbs or not isinstance(objects, list):
            return
        ids = [f"{obj.get('id')}" for obj in objects if isinstance(obj, dict) and obj.get("id")]
        unused = [key for key in orbs if key not in ids]
        if unused and ids:
            _degrade(
                "%s: orbs keys not matching any chart object id: %s", tool, unused,
                note=f"{tool}：orbs 里的 {'、'.join(unused)} 不是本盘的星体 id，这几项容许度没有作用；本盘星体 id：{'、'.join(ids)}。",
            )

    def _horary_backend_fields(self, payload: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
        """流派档 → /chart 字段补丁（JS horary action=backend_fields，即上游 horaryBackendFields(school, overrides)）。

        上游页面 `{ zodiacal: 0, ...horaryBackendFields(school) }`（HoraryMain.js:543）、挂载再生 aiAnalysisContext.js:2264：
        宫制 / 界系 / 星群 / 福点反转 / 三分集随流派下发；显式覆盖（options 或卜卦自己的 hsys/termsVariant/
        geminiBoundEmended/tradition/tripSystem）压过流派。取不到就不能起盘——宫头、宫主、尊贵全随它变。"""
        js = self.js_client.run(
            "horary",
            {"action": "backend_fields", "school": payload.get("school") or "classical", "options": payload.get("options"), "params": params},
        )
        data = js.get("data") if isinstance(js, dict) else None
        # 判读层覆写值认不出（options.vocMode='bogus' 之类）→ 起盘之前就报（JS specOptions，v0.50.0）。
        self._raise_invalid_divination_inputs("horary", data.get("invalid_inputs") if isinstance(data, dict) else None)
        fields = data.get("backendFields") if isinstance(data, dict) else None
        if not isinstance(fields, dict) or fields.get("hsys") is None:
            raise ToolTransportError(
                "卜卦流派起盘字段取不到（JS horary backend_fields 返回形状异常）。",
                code="tool.horary_backend_fields_failed",
                details={"school": payload.get("school") or "classical", "response_keys": sorted(js) if isinstance(js, dict) else None},
            )
        return data

    def _run_horary_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 卜卦 (horary): cast the traditional chart at the question moment, then run the vendored 星阙
        # horary engine (runHorary + buildHorarySnapshot) over it. category drives the quesited house.
        category = f"{payload.get('category') or 'general'}".strip() or "general"
        params = self._divination_params(payload)
        backend = self._horary_backend_fields(payload, params)
        backend_fields: dict[str, Any] = dict(backend["backendFields"])
        school = f"{backend.get('school') or payload.get('school') or 'classical'}"
        # 流派学理绑定键（界系/双子界序/福点反转/宫制/星群/三分集）恒以流派为准（上游 HoraryMain.js:563 globalSyncKeys
        # 注释）：顶层的 triplicity / lotReversal 是**全局**古典设置，卜卦盘不跟 —— 与流派不同就说出来，不静默吞。
        for key in ("triplicity", "lotReversal"):
            given = payload.get(key)
            if given is not None and f"{given}" != f"{backend_fields.get(key)}":
                _degrade(
                    "horary: top-level %s=%r overridden by school %s (%r)", key, given, school, backend_fields.get(key),
                    note=(
                        f"卜卦盘的 {key} 随流派档（{school} → {backend_fields.get(key)}），顶层全局设置 {key}={given!r} 不作用于卜卦盘"
                        "（上游同口径）；要改三分集请用 tripSystem（ptolemaic/dorothean）或换流派。"
                    ),
                )
        chart_payload = {**payload, "predictive": 0, "zodiacal": payload.get("zodiacal", 0), **backend_fields}
        for stale in ("datetime", "dirZone", "dirLat", "dirLon", "category", "school", "options",
                      "sincerityConfirmed", "confirmYouthMatch", "isEventChart", "questionText", "castingCamp"):
            chart_payload.pop(stale, None)
        # 随盘容许度 orbs / orbScale 随 **payload 进 /chart（上游 v3.14.0 buildChartParams `...chartOrbOverridesFromFields(fields)`；
        # 值由 HoraryInput 的校验归一：空表 / 1 = 不发）——相位全览、成相、月亮的故事都读这张盘的相位。
        response = self._call_remote("/chart", chart_payload)
        self._note_unused_orb_ids("horary", payload, response)
        snapshot_text, data, snapshot_error = "", {}, None
        try:
            js = self.js_client.run(
                "horary",
                {
                    "chart": response,
                    "category": category,
                    "school": school,
                    # 判读层覆写（第 4 层）：JS 侧按引擎自带词表 HORARY_PARAM_BY_KEY 过滤，认不出的键
                    # 原样回执在 data.params_ignored（不静默吞）。顶层古典键 → 全局层（第 2 层）。
                    "options": payload.get("options"),
                    "params": params,
                    # 定盘自评（上游页面左栏三勾选，HoraryMain.js:487-497）+ 问句/阵营（→ [定盘考量]）。
                    **{k: payload[k] for k in ("sincerityConfirmed", "confirmYouthMatch", "isEventChart", "questionText", "castingCamp")
                       if payload.get(k) is not None},
                },
            )
            if isinstance(js, dict):
                data = js.get("data") if isinstance(js.get("data"), dict) else {}
                self._raise_invalid_divination_inputs("horary", data.get("invalid_inputs"))
                snapshot_text = f"{js.get('snapshot_text') or ''}".strip()
                # the JS engine resolves an unknown category back to 'general'; reflect that.
                category = f"{js.get('category') or category}".strip() or category
        except ToolValidationError:
            raise
        except Exception as exc:  # don't fail the chart, but don't hide the empty snapshot either
            snapshot_error = str(exc)
            _degrade("horary JS engine failed (category=%s): %s", category, exc)
        result = {
            "chart": response.get("chart"),
            "category": category,
            "school": school,
            # 起盘口径回执：流派档实际下发给 /chart 的字段（宫制/界系/三分集/福点反转/星群）。
            "backendFields": backend_fields,
            "judgment": data,
            "raw": response,
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="horary", snapshot_text=snapshot_text),
        }
        if snapshot_error:
            result["snapshot_error"] = snapshot_error
        return result

    _ELECTION_TOPIC_INPUTS = ("tradeSide", "talismanStar", "surgeryPart", "surgeryPartOpposite")

    def _election_resolve(self, payload: dict[str, Any], params: dict[str, Any]) -> dict[str, Any] | None:
        """JS election action=resolve_params：四层有效口径 eff（含 pdTimeKey）+ 流派宫制联动 schoolHsys。

        引擎自己的 resolveElectionParams / westernSchools 给值，Python 不手抄流派表。取不到 → None（调用方降级并说出来）；
        认不出的全局判读键值 → ToolValidationError（同判读路径）。"""
        try:
            js = self.js_client.run(
                "election",
                {"action": "resolve_params", "school": payload.get("school"), "options": payload.get("options"), "params": params},
            )
        except Exception as exc:  # noqa: BLE001
            _degrade("election resolve_params failed: %s", exc)
            return None
        data = (js or {}).get("data") if isinstance(js, dict) else None
        if not isinstance(data, dict):
            _degrade("election resolve_params: JS 工具返回形状异常（缺 data）")
            return None
        self._raise_invalid_divination_inputs("election", data.get("invalid_inputs"))
        return data

    def _election_crisis(self, payload: dict[str, Any], js_payload: dict[str, Any]) -> None:
        """危象日参照（WP-8）：病始日期 → 上游 fetchCrisisBase（ElectionMain.js:159-171）同口径——该日正午、择日地点与盘式
        起盘，JS 侧 buildFacts 取月黄经成 crisisBase={date, moonLon}。也收上游存档形状 {date, moonLon} 直通。"""
        raw = payload.get("crisisBase")
        if raw is None or raw == "":
            return
        if isinstance(raw, dict):
            js_payload["crisisBase"] = raw
            return
        date = f"{raw}".strip()
        # 上游 fetchCrisisBase（ElectionMain.js:160）`/^-?\d{4,5}-\d{2}-\d{2}$/`：公元前 / 五位年照收（旧 `^\d{4}…` 全拒）。
        if not re.match(r"^-?\d{4,5}-\d{2}-\d{2}$", date):
            raise ToolValidationError(
                bilingual(f"crisisBase（病始日期）须为 YYYY-MM-DD：{raw!r}", f"crisisBase (illness onset date) must be YYYY-MM-DD: {raw!r}"),
                code="tool.election_invalid_setting",
                details={"invalid": [{"key": "crisisBase", "value": raw, "allowed": "YYYY-MM-DD 或 {date, moonLon}"}]},
            )
        fields_like = {k: payload.get(k) for k in ("zone", "lon", "lat", "gpsLat", "gpsLon", "hsys", "zodiacal", "siderealAyanamsa", "tradition")}
        try:
            crisis_chart = self._chart_at_moment(f"{date} 12:00:00", fields_like)
        except Exception as exc:  # noqa: BLE001 — 病始盘起不来：[危象日参照] 缺席并说出来
            _degrade("election crisis chart failed: %s", exc, note=f"择日 [危象日参照] 未产出：病始日 {date} 正午起盘失败（{exc}）。")
            return
        if crisis_chart is None:
            _degrade("election crisis chart empty", note=f"择日 [危象日参照] 未产出：病始日 {date} 正午起盘返回异常形状。")
            return
        js_payload["crisisChart"] = crisis_chart
        js_payload["crisisDate"] = date

    def _election_setup(self, payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any] | None, dict[str, Any], dict[str, Any]]:
        """单刻判读与择优扫描共用的起盘前准备 → (payload（已定宫制）, natal_spec, resolved, chart_payload, js_payload 底)。"""
        topic_id = f"{payload.get('topicId') or 'marriage'}".strip() or "marriage"  # `topic` 在入口按别名读成 topicId（经词表）
        # natal（可选，本命出生资料）：先验全再起任何盘——缺字段是输入错，不许半途静默少段。
        natal_spec = self._election_natal_spec(payload)
        params = self._divination_params(payload)
        # 流派宫制联动（westernSchools.js hsys）：切档即 patchFields({hsys})（ElectionMain.js:348-353）、挂载再生
        # chartRecord.hsys = sc.hsys（aiAnalysisContext.js:2316-2327）；现代主流档 hsys=null 不联动、页面缺省 0（:100）。
        # 显式 hsys 压过流派（同卜卦）。只在有流派档或要拉主限（natal）时才问 JS，缺省路径零额外进程。
        resolved = self._election_resolve(payload, params) if (payload.get("school") or natal_spec is not None) else None
        if payload.get("hsys") is None:
            school_hsys = (resolved or {}).get("schoolHsys")
            if payload.get("school") and resolved is None:
                _degrade("election school hsys unresolved", note="择日流派宫制联动未取到（JS 口径解析失败），本盘按整宫制 0 起。")
            payload = {**payload, "hsys": school_hsys if school_hsys is not None else 0}
        chart_payload = {**payload, "predictive": 0, "tradition": payload.get("tradition", 1)}
        for stale in ("datetime", "dirZone", "dirLat", "dirLon", "topicId", "topic", "school", "options", "natal",
                      "crisisBase", *self._ELECTION_TOPIC_INPUTS):
            chart_payload.pop(stale, None)
        js_base: dict[str, Any] = {
            "topicId": topic_id,
            # 流派档 + 13 个判读层参数：JS 侧按 ELECTION_PARAM_BY_KEY 过滤并回执。
            "school": payload.get("school"),
            "options": payload.get("options"),
            # 请求顶层 → 判读全局层（judgeLayerOverrides 同形，第 2 层）。
            "params": params,
            # 用事专属四键（上游左栏按用事显示：买卖方向 / 护符主星 / 手术部位 / 部位延及对宫）。
            **{k: payload[k] for k in self._ELECTION_TOPIC_INPUTS if payload.get(k) is not None},
        }
        return payload, natal_spec, resolved, chart_payload, js_base

    def _run_election_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        # 择日 (electional): cast the traditional chart at a candidate moment, then run the vendored 星阙
        # election engine (runElection + buildElectionSnapshot). topicId drives the rule pack + hard flags.
        if payload.get("scanMode") is not None or payload.get("scanLimit") is not None:
            return self._run_election_scan(payload)
        payload, natal_spec, resolved, chart_payload, js_base = self._election_setup(payload)
        topic_id = js_base["topicId"]
        # 随盘容许度 orbs / orbScale 同卜卦：随 **payload 进择日盘的 /chart（上游 v3.14.0 buildChartParams）。本命盘 / 病始盘 /
        # 返照盘不带（上游 selectNatal / fetchCrisisBase / fetchReturnSet 的请求体没有这一对）。
        response = _with_chart_latitude(self._call_remote("/chart", chart_payload), chart_payload)
        self._note_unused_orb_ids("election", payload, response)
        js_payload: dict[str, Any] = {"chart": response, **js_base}
        self._election_crisis(payload, js_payload)
        natal_returns: dict[str, Any] | None = None
        if natal_spec is not None:
            natal_returns = self._attach_election_natal(payload, natal_spec, js_payload, resolved=resolved)
        snapshot_text, data, snapshot_error = "", {}, None
        try:
            js = self.js_client.run("election", js_payload)
            if isinstance(js, dict):
                data = js.get("data") if isinstance(js.get("data"), dict) else {}
                self._raise_invalid_divination_inputs("election", data.get("invalid_inputs"))
                snapshot_text = f"{js.get('snapshot_text') or ''}".strip()
                # the JS engine resolves an unknown topicId back to 'marriage'; reflect that.
                topic_id = f"{js.get('topicId') or topic_id}".strip() or topic_id
                natal_echo = data.get("natal") if isinstance(data.get("natal"), dict) else None
                if natal_spec is not None and natal_echo is not None and not natal_echo.get("integrated"):
                    _degrade("election natal chart not integrated: %s", natal_echo.get("error"))
                returns_echo = data.get("returns") if isinstance(data.get("returns"), dict) else None
                for err in (returns_echo or {}).get("errors") or []:
                    _degrade("election return chart facts failed: %s", err)
                for err in data.get("extra_errors") or []:
                    _degrade("election extra input failed: %s", err, note=f"择日：{err}")
                for key in data.get("unused_inputs") or []:
                    _degrade(
                        "election: %s given but unused by topic %s", key, topic_id,
                        note=f"择日：{key} 只作用于对应用事的规则包（买卖 trade / 护符 talisman / 手术 surgery；病始日 surgery·medication），本次用事 {topic_id} 不读它，未参与判读。",
                    )
        except ToolValidationError:
            raise
        except Exception as exc:  # don't fail the chart, but don't hide the empty snapshot either
            snapshot_error = str(exc)
            _degrade("election JS engine failed (topicId=%s): %s", topic_id, exc)
        result = {
            "chart": response.get("chart"),
            "topicId": topic_id,
            "judgment": data,
            "raw": response,
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="election", snapshot_text=snapshot_text),
        }
        if natal_returns is not None:
            result["natalReturns"] = natal_returns
        if snapshot_error:
            result["snapshot_error"] = snapshot_error
        return result

    # ── 择日·逐时 / 逐日择优（上游 v3.15.0 scan_election_moments）────────────────────────────────────
    # 与择日盘页「本日逐时择优（6:00–22:00）/ 未来 14 日同时刻」同一候选窗与排名；每个候选按同一口径重算同一个核
    # （宫制 / 流派 / 判读层 / 本命合参 / 危象日都与单刻判读同 opts，runElectionForRecord 同语义）。skill 多做一步：
    # 第 1 名时刻再出完整判读（上游让 AI 另调 cast_technique），排名表成快照末尾的 skill 段 [择优扫描]。
    _ELECTION_SCAN_KEYS = ("scanMode", "scanLimit")

    @staticmethod
    def _election_scan_settings(payload: dict[str, Any]) -> tuple[str, int]:
        mode, limit = payload.get("scanMode"), payload.get("scanLimit")
        invalid: list[dict[str, Any]] = []
        if mode is None:
            invalid.append({"key": "scanLimit", "value": limit, "allowed": "只在给了 scanMode（hours | days）时生效"})
        elif f"{mode}".strip() not in ELECTION_SCAN_MODES:
            invalid.append({"key": "scanMode", "value": mode, "allowed": list(ELECTION_SCAN_MODES)})
        if limit is None:
            limit_value = ELECTION_SCAN_LIMIT_DEFAULT
        else:
            limit_value = limit if isinstance(limit, int) and not isinstance(limit, bool) else None
            if limit_value is None and isinstance(limit, str) and limit.strip().isdigit():
                limit_value = int(limit.strip())
            if limit_value is None or not 1 <= limit_value <= ELECTION_SCAN_LIMIT_MAX:
                invalid.append({"key": "scanLimit", "value": limit, "allowed": f"1–{ELECTION_SCAN_LIMIT_MAX} 的整数（缺省 {ELECTION_SCAN_LIMIT_DEFAULT}）"})
        if invalid:
            raise ToolValidationError(
                bilingual("择日择优扫描设置无效：" + "；".join(f"{i['key']}={i['value']!r}（{i['allowed']}）" for i in invalid),
                          "invalid election scan setting(s): " + ", ".join(i["key"] for i in invalid)),
                code="tool.election_invalid_setting",
                details={"invalid": invalid},
            )
        return f"{mode}".strip(), int(limit_value)

    @staticmethod
    def _election_scan_base(payload: dict[str, Any]) -> str:
        """起点时刻串（上游 record.divTime 同形 'YYYY-MM-DD HH:mm:ss'，公元前年带前导负号）。"""
        parts = _parse_date_parts(payload.get("date"))
        tm = re.match(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?", f"{payload.get('time') or ''}".strip())
        if parts is None or tm is None:
            return ""
        year, month, day = parts
        if payload.get("ad") == -1 and year > 0:
            year = -year
        return f"{_format_signed_date(year, month, day)} {int(tm.group(1)):02d}:{tm.group(2)}:{tm.group(3) or '00'}"

    @staticmethod
    def _election_moment_fields(moment: Any) -> dict[str, Any]:
        """候选时刻串 → 入参同形 {ad, date: 'YYYY-MM-DD'（不带符号）, time}：前导 '-' = 公元前（纪元随时刻本身）。"""
        date_part, _, time_part = f"{moment or ''}".strip().partition(" ")
        return {"ad": -1 if date_part.startswith("-") else 1, "date": date_part.lstrip("-"), "time": time_part or "12:00:00"}

    def _run_election_scan(self, payload: dict[str, Any]) -> dict[str, Any]:
        mode, limit = self._election_scan_settings(payload)
        base_payload = {k: v for k, v in payload.items() if k not in self._ELECTION_SCAN_KEYS}
        cands = _election_scan_candidates(self._election_scan_base(base_payload), mode)
        if not cands:
            raise ToolValidationError(
                bilingual("择优扫描的起点时刻没取到（date 须 YYYY-MM-DD、time 须 HH:mm[:ss]）",
                          "election scan: could not read the starting moment from date/time"),
                code="tool.election_invalid_setting",
                details={"invalid": [{"key": "date/time", "value": f"{payload.get('date')} {payload.get('time')}", "allowed": "YYYY-MM-DD + HH:mm[:ss]"}]},
            )
        setup_payload, natal_spec, _resolved, chart_payload, js_base = self._election_setup(base_payload)
        js_payload: dict[str, Any] = {**js_base, "action": "scan", "mode": mode, "limit": limit}
        self._election_crisis(setup_payload, js_payload)
        if natal_spec is not None:
            try:
                js_payload["natalChart"] = self._election_natal_chart(setup_payload, natal_spec)
            except Exception as exc:  # noqa: BLE001 — 本命盘起不来：各候选按无本命评分，并说出来
                _degrade("election scan natal chart failed: %s", exc, note=f"择优扫描：本命盘起盘失败（{exc}），各候选未并入本命合参。")
        failed: list[str] = []
        rows: list[dict[str, Any]] = []
        for cand in cands:
            chart = None
            try:
                rsp = _with_chart_latitude(self._call_remote("/chart", {**chart_payload, **self._election_moment_fields(cand["time"])}), chart_payload)
                chart = rsp if isinstance(rsp, dict) and isinstance(rsp.get("chart"), dict) else None
            except ToolValidationError:
                raise
            except Exception as exc:  # noqa: BLE001 — 上游同：起不来的候选记作失败、不参与排名（下面统一说出来）
                failed.append(f"{cand['time']}（{exc}）")
            rows.append({**cand, "chart": chart})
        if failed:
            _degrade("election scan: %d candidate chart(s) failed", len(failed),
                     note=f"择优扫描：{len(failed)} 个候选时刻起盘失败、未参与排名：{'；'.join(failed[:3])}{' …' if len(failed) > 3 else ''}")
        js = self.js_client.run("election", {**js_payload, "candidates": rows})
        data = js.get("data") if isinstance(js, dict) and isinstance(js.get("data"), dict) else {}
        self._raise_invalid_divination_inputs("election", data.get("invalid_inputs"))
        natal_echo = data.get("natal") if isinstance(data.get("natal"), dict) else None
        if natal_spec is not None and natal_echo is not None and not natal_echo.get("integrated"):
            _degrade("election scan natal chart not integrated: %s", natal_echo.get("error"))
        for err in data.get("extra_errors") or []:
            _degrade("election scan extra input failed: %s", err, note=f"择优扫描：{err}")
        ranked = data.get("ranked") if isinstance(data.get("ranked"), list) else []
        if not ranked:
            raise ToolTransportError(
                bilingual("择优扫描：候选时刻一个也没排出来（需本机计算服务在线）", "election scan: no candidate moment could be scored"),
                code="tool.election_scan_failed",
                details={"mode": mode, "candidates": len(cands), "failed": failed[:5]},
            )
        scan = {
            "mode": data.get("mode") or mode,
            "total": data.get("total"),
            "failed": data.get("failed"),
            "ranked": [{k: row.get(k) for k in ("time", "score", "grade", "crit", "high", "vetoed")} for row in ranked],
            "recommendation": data.get("recommendation") or "",
        }
        best = ranked[0]
        # 第 1 名时刻的完整判读：同一 payload 只换时刻（与候选盘同一写法，分数对得上 [总评]）。
        result = self._run_election_tool({**base_payload, **self._election_moment_fields(best.get("time"))})
        section = self._election_scan_section(scan, ranked, mode)
        snapshot_text = f"{result.get('snapshot_text') or ''}".rstrip()
        snapshot_text = f"{snapshot_text}\n\n{section}" if snapshot_text else section
        result["snapshot_text"] = snapshot_text
        result["export_snapshot"] = self._augment_export_payload(technique="election", snapshot_text=snapshot_text)
        result["scan"] = scan
        return result

    @classmethod
    def _election_scan_section(cls, scan: dict[str, Any], ranked: list[dict[str, Any]], mode: str) -> str:
        """[择优扫描]：上游弹窗的推荐语 + 消去法说明 + 排名行（名次 / 时刻 / 分 / 等级 / 红线数），末行指明下文判读是哪一刻。"""
        lines = ["[择优扫描]", f"窗口：{ELECTION_SCAN_TITLES.get(mode, mode)}"]
        failed = scan.get("failed") or 0
        lines.append(f"已评 {scan.get('total')} 个候选时刻" + (f"（{failed} 个未能起盘评分）" if failed else "") + "。")
        # 上游弹窗首行：buildScanRecommendation(r) + 「没有完美的择日盘」——以下为窗口内消去法排名，分高者先。
        lines.append(f"{scan.get('recommendation') or ''}「没有完美的择日盘」——以下为窗口内消去法排名，分高者先。")
        for i, row in enumerate(ranked, 1):
            # 上游 v3.16.0 ElectionMain 扫描列表：被本用事红线一票否决的标「一票否决」（排名已压到可用时刻之后）
            flags = (" · 一票否决" if row.get("vetoed") else "") + (f" · 严重红线 {row.get('crit')}" if row.get("crit") else "") + (f" · 较重红线 {row.get('high')}" if row.get("high") else "")
            lines.append(f"{i}. {row.get('time')}（{row.get('label')}）· {row.get('score')} 分 · {row.get('grade')}{flags}")
        lines.append(f"本快照其余各段为第 1 名 {ranked[0].get('time')} 的完整判读；要看别的时刻，换 date/time 单刻再起。")
        return "\n".join(lines)

    # ── 择日·本命合参 + 回归与主限（上游 v3.11 [Q-445]）─────────────────────────────────────────
    # 上游页面：左栏「选本命盘」（ElectionMain.js:173 selectNatal）→ natalFacts 进 runElection（[本命合参]）；
    # 其下两颗按钮「拉日/月返盘」（:204 fetchReturns → returnCharts.fetchReturnSet）与「拉主限命中」
    # （:218 fetchPdHits → returnCharts.fetchPdHitsNearElection）的结果经 extra 进快照 [回归与主限]
    # （ElectionJudgment.js:289 → electionSnapshot.js:120-135）。三者全是 HTTP 编排，按 AGENTS §5 归 Python；
    # JS 只做 buildFacts + 上游 builder 排版（tools/election.js）。
    _ELECTION_NATAL_REQUIRED = ("date", "time", "zone", "lat", "lon")
    # 上游 divination/engine/timeLords.js:209-210（returnCharts.js 的回归周期与平均速率 RATE 都取它）。
    _SOLAR_RETURN_DAYS = 365.25
    _LUNAR_RETURN_DAYS = 27.321661
    # fetchPdHitsNearElection（returnCharts.js:100）：±windowDays（缺省 240）、按 |Δ日| 升序取前 limit（缺省 8）。
    _ELECTION_PD_WINDOW_DAYS = 240
    _ELECTION_PD_LIMIT = 8
    _ELECTION_PD_TIME_KEY_COMPAT = {"Cardan": "Cardano", "Placidus": "Ptolemy"}  # returnCharts.js:106 旧存档值兼容

    def _election_natal_spec(self, payload: dict[str, Any]) -> dict[str, Any] | None:
        natal = payload.get("natal")
        if natal is None:
            return None
        if not isinstance(natal, dict):
            raise ToolValidationError(
                bilingual("natal 必须是本命出生资料对象 {date,time,zone,lat,lon}", "natal must be an object {date,time,zone,lat,lon}"),
                code="tool.election_natal_invalid",
                details={"natal_type": type(natal).__name__},
            )
        missing = [k for k in self._ELECTION_NATAL_REQUIRED if not f"{natal.get(k) or ''}".strip()]
        if missing:
            raise ToolValidationError(
                bilingual(
                    f"本命出生资料不全，缺 {'/'.join(missing)}（本命合参与回归/主限都要完整的出生时刻与地点）",
                    f"natal birth data incomplete: missing {', '.join(missing)}",
                ),
                code="tool.election_natal_missing_fields",
                details={"missing": missing},
            )
        return natal

    def _attach_election_natal(
        self, payload: dict[str, Any], natal: dict[str, Any], js_payload: dict[str, Any], *, resolved: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """起本命盘 + 求日/月返 + 取主限命中，挂到 js_payload（natalChart / extra）。返回回执（时刻与命中）。"""
        hsys = payload.get("hsys") if payload.get("hsys") is not None else 0
        zodiacal = payload.get("zodiacal") if payload.get("zodiacal") is not None else 0
        ayanamsa = payload.get("siderealAyanamsa") or ""
        natal_ad = natal.get("ad") if natal.get("ad") is not None else 1
        natal_date = f"{natal.get('date')}".strip()
        natal_time = f"{natal.get('time')}".strip() or "12:00:00"
        try:
            natal_chart = self._election_natal_chart(payload, natal)
        except Exception as exc:  # noqa: BLE001 — 本命盘起不来：择日盘照出，合参两段缺席并说出来
            _degrade("election natal chart failed: %s", exc)
            return {"solarReturn": None, "lunarReturn": None, "pdTimeKey": None, "pdHits": [], "error": str(exc)}
        js_payload["natalChart"] = natal_chart

        # fetchReturns（:204）：fieldsLike = 电盘页的地点与盘式（geoFromFields :113）。
        fields_like = {
            "zone": payload.get("zone"), "lon": payload.get("lon"), "lat": payload.get("lat"),
            "gpsLat": payload.get("gpsLat"), "gpsLon": payload.get("gpsLon"),
            "hsys": hsys, "zodiacal": zodiacal, "siderealAyanamsa": ayanamsa,
            "tradition": payload.get("tradition") if payload.get("tradition") is not None else 1,
        }
        election_moment = f"{payload.get('date')} {payload.get('time') or '12:00:00'}"
        solar = lunar = None
        for kind in ("sun", "moon"):
            natal_lon, _ = _chart_body_lon_speed(natal_chart, kind)
            try:
                ret = self._solve_return_before(kind, natal_lon, election_moment, fields_like)
                if ret is None:
                    _degrade("election %s return: 未求得（本命黄经缺失或回归起盘失败）", kind)
            except Exception as exc:  # noqa: BLE001 — 上游 solveReturnBefore 失败 = 该返为 null；这里说出来
                _degrade("election %s return solve failed: %s", kind, exc)
                ret = None
            if kind == "sun":
                solar = ret
            else:
                lunar = ret

        # fetchPdHits（:218-240）：本命参数（日期用 /）+ 页面宫制/黄道 + tradition 1；时间钥匙 = 有效口径 eff.pdTimeKey。
        pd_time_key = self._election_effective_pd_time_key(payload, resolved=resolved)
        natal_params = _drop_none({
            # toSlashDate：只换数字之间的 '-'（旧 replace('-', '/') 连公元前前导负号一起换成 '/0500/03/21'）。
            "ad": natal_ad, "date": _to_slash_date(natal_date), "time": natal_time,
            "zone": natal.get("zone"), "lat": natal.get("lat"), "lon": natal.get("lon"),
            "gpsLat": natal.get("gpsLat"), "gpsLon": natal.get("gpsLon"),
            "hsys": hsys, "zodiacal": zodiacal, "siderealAyanamsa": ayanamsa, "tradition": 1,
        })
        pd_hits = self._election_pd_hits(natal_params, f"{payload.get('date')}", pd_time_key)
        js_payload["extra"] = {"returnSet": {"solar": solar, "lunar": lunar}, "pdHits": pd_hits}
        return {
            "solarReturn": solar.get("momentStr") if solar else None,
            "lunarReturn": lunar.get("momentStr") if lunar else None,
            "pdTimeKey": pd_time_key,
            "pdHits": pd_hits,
        }

    def _election_natal_chart(self, payload: dict[str, Any], natal: dict[str, Any]) -> Any:
        """selectNatal（ElectionMain.js:173-181）：本命参数 + 择日盘宫制/黄道 + tradition 1 / predictive 0 / pdaspects 起本命盘。"""
        natal_chart_payload = _drop_none({
            "ad": natal.get("ad") if natal.get("ad") is not None else 1,
            "date": f"{natal.get('date')}".strip(), "time": f"{natal.get('time')}".strip() or "12:00:00",
            "zone": natal.get("zone"), "lat": natal.get("lat"), "lon": natal.get("lon"),
            "gpsLat": natal.get("gpsLat"), "gpsLon": natal.get("gpsLon"),
            "hsys": payload.get("hsys") if payload.get("hsys") is not None else 0,
            "zodiacal": payload.get("zodiacal") if payload.get("zodiacal") is not None else 0,
            "siderealAyanamsa": payload.get("siderealAyanamsa") or "",
            "tradition": 1, "predictive": 0, "pdaspects": [0, 60, 90, 120, 180],
        })
        return self._call_remote("/chart", natal_chart_payload)

    def _election_effective_pd_time_key(self, payload: dict[str, Any], *, resolved: dict[str, Any] | None = None) -> str | None:
        """eff.pdTimeKey 由引擎自己的 resolveElectionParams 给（流派档 × 覆写四层合并），Python 不手抄默认表。"""
        data = resolved if resolved is not None else self._election_resolve(payload, self._divination_params(payload))
        if data is None:
            _degrade("election resolve_params unavailable (主限时间钥匙回落 Ptolemy)")
            return None
        effective = data.get("effective")
        value = effective.get("pdTimeKey") if isinstance(effective, dict) else None
        return f"{value}" if value else None

    def _chart_at_moment(self, moment: str, fields_like: dict[str, Any]) -> dict[str, Any] | None:
        """上游 divination/mundane/momentPipeline.chartAtMoment（:157）的 Python 端口：任意时刻 + 给定地点独立起盘。
        {ad, date, time} = DateTime.parse(串, 'YYYY-MM-DD HH:mm:ss') 再 format（_chart_at_moment_date_fields 同式）：
        前导 '-' = 公元前（ad=-1，纪元随时刻本身）、缺时刻 = 12:00:00。旧实现 ad 恒 1、日期 replace('-', '/')、缺时刻 00:00:00。"""
        params = {
            **_chart_at_moment_date_fields(moment),
            "zone": fields_like.get("zone") or "+08:00",
            "lat": fields_like.get("lat") or "0n00",
            "lon": fields_like.get("lon") or "0e00",
            "gpsLat": fields_like.get("gpsLat") if fields_like.get("gpsLat") is not None else 0,
            "gpsLon": fields_like.get("gpsLon") if fields_like.get("gpsLon") is not None else 0,
            "hsys": fields_like.get("hsys") if fields_like.get("hsys") is not None else 0,
            "zodiacal": fields_like.get("zodiacal") if fields_like.get("zodiacal") is not None else 0,
            "siderealAyanamsa": fields_like.get("siderealAyanamsa") if fields_like.get("siderealAyanamsa") is not None else "",
            "tradition": fields_like.get("tradition") if fields_like.get("tradition") is not None else 1,
            "predictive": 0,
            "pdaspects": [0, 60, 90, 120, 180],
        }
        rsp = self._call_remote("/chart", params)
        return rsp if isinstance(rsp, dict) and isinstance(rsp.get("chart"), dict) else None

    def _solve_return_before(
        self, kind: str, natal_lon: float | None, election_moment: str, fields_like: dict[str, Any]
    ) -> dict[str, Any] | None:
        """上游 returnCharts.solveReturnBefore（:23-58）的逐步端口：择日时刻之前最近一次精确日返/月返。

        逐条照搬：种子 = 电盘时刻按「该体已行过的角距 / 平均速率」回推；牛顿迭代 ≤6 次，|Δ| < 0.005° 停；
        速率取该时刻盘的 lonspeed（|v| > 0.05 才用，否则平均速率）；**时间一律换算成整秒**（上游 daysToSec =
        Math.round(d·86400)，Math.round 是 half-up → _js_math_round）；收敛点落在电盘之后则回退一整周期、
        只重起一次盘（上游不再精化）。返回 {momentStr, chart}：chart 是**产出 facts 的那张盘**——上游循环
        未 break 时 t 在最后一次 facts 之后又前推了一步，momentStr 与 facts 来源盘因此可以不同刻，照搬。
        时刻算术为墙钟（无 DST）：等同上游在无夏令时的机器时区（如 Asia/Shanghai）下 moment.js 的行为。
        v3.13.0：电盘时刻按民用历读（momentOfCivilDateTimeStr，1582 以前儒略历、公元前历史纪年）、回写按民用历标签
        （fmt = civilDateOfMoment + 钟面）——这里在同一条民用历墙钟轴（_civil_wall_ms_of_moment）上算秒。
        """
        if natal_lon is None:
            return None
        cycle = self._SOLAR_RETURN_DAYS if kind == "sun" else self._LUNAR_RETURN_DAYS
        rate = 360 / cycle
        elec = _civil_wall_ms_of_moment(f"{election_moment or ''}".strip(), strict=False)
        if elec is None:
            return None
        r0 = self._chart_at_moment(election_moment, fields_like)
        if r0 is None:
            return None
        lon0, _ = _chart_body_lon_speed(r0, kind)
        if lon0 is None:
            return None
        elapsed = ((lon0 - natal_lon) % 360 + 360) % 360
        t = elec - _js_math_round(elapsed / rate * 86400) * 1000
        facts_chart: dict[str, Any] | None = None
        for _ in range(6):
            chart = self._chart_at_moment(_civil_moment_of_wall_ms(t), fields_like)
            if chart is None:
                return None
            facts_chart = chart
            lon, speed = _chart_body_lon_speed(chart, kind)
            if lon is None:
                return None
            d = ((natal_lon - lon + 540) % 360) - 180
            if abs(d) < 0.005:
                break
            v = abs(speed) if isinstance(speed, (int, float)) and not isinstance(speed, bool) and abs(speed) > 0.05 else rate
            t = t + _js_math_round(d / v * 86400) * 1000
        if t > elec:
            t = t - _js_math_round(cycle * 86400) * 1000
            chart = self._chart_at_moment(_civil_moment_of_wall_ms(t), fields_like)
            if chart is not None:
                facts_chart = chart
        return {"momentStr": _civil_moment_of_wall_ms(t), "chart": facts_chart} if facts_chart is not None else None

    def _election_pd_hits(self, natal_params: dict[str, Any], election_date: str, pd_time_key: str | None) -> list[dict[str, Any]]:
        """上游 returnCharts.fetchPdHitsNearElection（:98-128）端口：本命带主限法补拉一盘，取
        predictives.primaryDirection，过滤择日日期 ±240 日，按 |Δ日| 升序取前 8。行 = [弧, 迫星, 应星, 法, 日期]。
        上游失败回 []（静默）；这里同样回 [] 但记降级。"""
        params = {
            **natal_params,
            "predictive": 1,
            "includePrimaryDirection": True,
            "pdtype": 0,
            "showPdBounds": 0,
            "pdMethod": "core_alchabitius",
            "pdTimeKey": self._ELECTION_PD_TIME_KEY_COMPAT.get(pd_time_key or "") or pd_time_key or "Ptolemy",
            "pdDirect": 1,
            "pdConverse": 0,
            "pdAntiscia": 0,
            "pdTerms": 0,
            "pdaspects": [0, 60, 90, 120, 180],
        }
        try:
            rsp = self._call_remote("/chart", params)
        except Exception as exc:  # noqa: BLE001
            _degrade("election primary-direction hits failed: %s", exc)
            return []
        predictives = rsp.get("predictives") if isinstance(rsp, dict) else None
        rows = predictives.get("primaryDirection") if isinstance(predictives, dict) else None
        # v3.13.0：日期段走 datePartOf、日差按民用历日序（momentOfCivilDateTimeStr(...).diff(elec, 'days')；
        # 1582 以前儒略历、公元前不被 [:10] 截错位）。
        elec = _civil_wall_ms_of_moment(_date_part_of(f"{election_date or ''}"), strict=False)
        if elec is None:
            return []
        out: list[dict[str, Any]] = []
        for row in rows if isinstance(rows, list) else []:
            if not isinstance(row, list) or len(row) < 5 or not row[4]:
                continue
            day = _date_part_of(f"{row[4]}")
            hit = _civil_wall_ms_of_moment(day, strict=False)
            if hit is None:
                continue
            delta = (hit - elec) // 86400000
            if abs(delta) > self._ELECTION_PD_WINDOW_DAYS:
                continue
            out.append({"promissor": row[1], "significator": row[2], "method": row[3], "date": day, "deltaDays": delta})
        out.sort(key=lambda h: abs(h["deltaDays"]))  # 稳定排序，同上游 Array.prototype.sort
        return out[: self._ELECTION_PD_LIMIT]
