"""择日 runner（ZeriRunners）：天星择日、七政择日、奇门择日与其余七个择日扫描（本地 / 后端）。"""
from __future__ import annotations

import re
from typing import Any

from horosa_skill.astro_rulers import LIST_SIGNS
from horosa_skill.civil_calendar import _ad_of_date, _to_slash_date
from horosa_skill.engine.js_client import engine_timeout_at_least
from horosa_skill.errors import (
    HorosaSkillError,
    ToolTransportError,
    ToolValidationError,
    bilingual,
    classify_code,
    engine_tool_code,
    tool_code,
)
from horosa_skill.schemas.tools.election import CHART_ORB_KEYS
from horosa_skill.service._context import _degrade, _progress_tick
from horosa_skill.service.options_cn import _qimen_effective_options
from horosa_skill.service.text.chart_family import _india_chart_remote_payload
from horosa_skill.service.options_zeri import (
    _ELECTIONSCAN_OPTION_KEYS,
    _QIMENZERI_MAX_SPAN_DAYS,
    _TIANXING_MAX_SPAN_DAYS,
    _clamped_max_span,
    _day_span,
    _electionscan_options,
    _electionscan_zone,
    _require_sane_window,
    _zeri_explain_rows,
    _zeri_snapshot_row_opts,
    zeri_engine_input_error,
)

_HM_TAIL_RE = re.compile(r"\s\d{1,2}:\d{1,2}$")


def _note_reading(label: str, data: dict[str, Any]) -> None:
    """引擎把条件 / 参数读成了什么、哪些没用上 → warnings。"""
    for note in data.get("option_notes") or []:
        _degrade("zeri option note: %s", note, note=f"{label} options：{note}。")
    for note in data.get("condition_notes") or []:
        _degrade("zeri condition value normalized: %s", note, note=f"条件取值：{note}。")


def _note_open_ends(intervals: list[Any]) -> None:
    """第一段 / 末段顶到搜索范围的边：写出来的不是真起点 / 真终点。页面在时刻旁边标着（ZeriHitTable.js OPEN_START / OPEN_END），正文没写 → warnings。"""
    rows = [(n, row) for n, row in enumerate(intervals, 1) if isinstance(row, dict)]
    for n, row in rows:
        if row.get("openStart"):
            _degrade("interval %s starts at the window edge", n, note=f"第 {n} 段（{row.get('start')} 起）从所找时间的开头就已经符合，实际开始得更早。 / Interval {n} already holds at the start of the searched window; it really begins earlier.")
        if row.get("openEnd"):
            _degrade("interval %s ends at the window edge", n, note=f"第 {n} 段（到 {row.get('end')}）到所找时间的末尾还符合，实际结束得更晚。 / Interval {n} still holds at the end of the searched window; it really ends later.")


def _explain_at_text(value: Any) -> str:
    """explainAt → 判读端点的 t（'YYYY/MM/DD HH:mm:ss'）。日期段走 toSlashDate（上游 explainInterval：
    TianxingElectionMain.js:397 `toSlashDate(String(row.pick || `${row.start}:00`))`）——只换数字之间的 '-'，
    公元前前导负号保留；旧 replace('-', '/') 把 '-0500-03-21' 换成 '/0500/03/21'（后端 parse_civil_date 碰巧又读回
    公元前，但回显进 [单时判读] 段的 t 是坏串），旧 len == 16 判「缺秒」对公元前 / 五位年失灵。缺秒补 ':00'。"""
    text = _to_slash_date(str(value or "").strip())
    return f"{text}:00" if _HM_TAIL_RE.search(text) else text



def _declared_only(tool_name: str, payload: dict[str, Any]) -> dict[str, Any]:
    """展示盘载荷只带择日技法自己声明的键（+ 入口 / 闸门键）：调用方多给的、入口已说「没有哪个设置读它」的键
    （如 huanglizeri 的 `hour`）不许再流进基底技法——以前 hour=25 让展示盘（老黄历）在 JS 里崩成「铸盘失败，重试 / doctor」。"""
    from horosa_skill.engine.registry import TOOL_DEFINITIONS
    from horosa_skill.input_normalization import NON_TECHNIQUE_KEYS

    declared = set(getattr(TOOL_DEFINITIONS[tool_name].input_model, "model_fields", {}))
    return {k: v for k, v in payload.items() if k in declared or k in NON_TECHNIQUE_KEYS or k.startswith("_")}

class ZeriRunners:
    @staticmethod
    def _tianxing_window(payload: dict[str, Any]) -> tuple[str, str, str, str]:
        start_date = str(payload.get("startDate") or payload.get("date") or "")
        end_date = str(payload.get("endDate") or start_date)
        return start_date, str(payload.get("startTime") or "00:00"), end_date, str(payload.get("endTime") or "23:59")

    def _compile_error(self, tool: str, label: str, error: dict[str, Any], *, window: dict[str, Any], types_path: str) -> ToolValidationError:
        """本地编译条件树被拒 → 入参错误；附带服务端**实现集**（运行时孪生），agent 不用猜哪些键合法。"""
        raised = zeri_engine_input_error(tool, label, error.get("code") or "invalid_conditions", error.get("message"), window=window, details=error.get("details"))
        if raised is None:
            raised = ToolValidationError(f"{label}条件树不合法：{error.get('message') or '未知错误'}", code=tool_code(tool, "invalid_conditions"), details={"error": error})
        if raised.code.endswith("_invalid_conditions"):
            try:
                served = self._call_remote(types_path, {})
                if isinstance(served, dict) and isinstance(served.get("types"), list):
                    raised.details["server_condition_types"] = served["types"]
            except Exception:  # noqa: BLE001 - 自省失败不该遮住原始校验错误
                pass
        return raised

    def _zeri_js(self, tool: str, label: str, runner: str, request: dict[str, Any], *, stage: str, window: dict[str, Any] | None = None) -> dict[str, Any]:
        """跑一个 JS 侧动作并**检查 data.ok**。

        🔴 JS 侧失败返回 {data:{ok:false,…}, snapshot_text:''}：只读 snapshot_text 会拿到 None，
        `_augment_export_payload` 回落成一份拿入参填出来的**伪造导出**；对区间则把失败变成「零命中」——看起来完全合理的空结果。
        """
        result = self.js_client.run(runner, request)
        data = result.get("data") or {}
        if not data.get("ok"):
            error = data.get("error") or {}
            input_error = window and zeri_engine_input_error(tool, label, error.get("code"), error.get("message"), window=window, details=error.get("details"))
            if input_error:
                raise input_error
            raise ToolTransportError(
                f"{label} JS 层 {stage} 失败：{error.get('message') or '未知错误'}",
                code=engine_tool_code(tool, error.get("code"), f"{stage}_failed"),
                details={"stage": stage, "error": error},
            )
        return {**data, "snapshot_text": result.get("snapshot_text")}

    def _zeri_backend_scan(self, tool: str, label: str, endpoint: str, cfg: dict[str, Any], base: dict[str, Any]) -> dict[str, Any]:
        """后端扫描三家（天星 / 七政 / 印度）：分几段、每段发什么、怎么拼，跑上游 scanOrchestrator（JS `zeri_segments`）；请求由这里发。

        后端单次最多 93 天，上游按自然月分段。命中满上限就停手（上游同），已扫到的照拼、标 truncated。
        """
        plan = self._zeri_js(tool, label, "zeri_segments", {"action": "plan", "technique": tool, "cfg": cfg}, stage="plan", window=cfg)
        segments, answers, hits = plan["segments"], [], 0
        for index, segment in enumerate(segments):
            _progress_tick(index, len(segments), f"{label}：扫描第 {index + 1}/{len(segments)} 段")
            raw = self._call_remote(endpoint, {**base, **segment})
            data = self._require_electionscan_ok(raw, endpoint=endpoint, tool=tool, label=label, window=cfg)
            answers.append({key: data.get(key) for key in ("intervals", "truncated", "stats")})
            hits += len(data.get("intervals") or [])
            if hits >= plan["max_hits"]:
                break
        _progress_tick(len(segments), len(segments), f"{label}：缝合区间")
        return self._zeri_js(tool, label, "zeri_segments",
                             {"action": "finish", "technique": tool, "cfg": cfg, "answers": answers}, stage="finish")

    def _zeri_moment(self, tool: str, label: str, request: dict[str, Any]) -> tuple[dict[str, Any], str]:
        """`explainAt` 那一刻对着条件树逐条看：({t, tree}, [单时判读] 段)。本地引擎七家直算，后端三家见 `_zeri_backend_moment`。"""
        js = self._zeri_js(tool, label, "zeri_moment", {"technique": tool, **request}, stage="explain", window={"explainAt": request["t"]})
        return {"t": js.get("t") or request["t"], "tree": js["tree"]}, js["snapshot_text"]

    def _zeri_backend_moment(self, tool: str, label: str, endpoint: str, payload: dict[str, Any], base: dict[str, Any],
                             ui_tree: Any) -> tuple[dict[str, Any], str]:
        """后端三家的 [单时判读]：/explain 判合不合；有几类条件它不说「这一刻到底是什么」，照上游 zeriProbes 逐值再问一次。"""
        t = _explain_at_text(payload.get("explainAt"))

        def ask(conditions: Any) -> dict[str, Any]:
            raw = self._call_remote(endpoint, {**base, "conditions": conditions, "t": t})
            return self._require_electionscan_ok(raw, endpoint=endpoint, tool=tool, label=label, window={"explainAt": payload.get("explainAt")})

        read = ask(base["conditions"])
        probes = self._zeri_js(tool, label, "zeri_moment", {"technique": tool, "action": "probes", "sent": base["conditions"]}, stage="probes")
        probed = None
        if probes.get("conditions"):
            try:
                probed = ask(probes["conditions"]).get("tree")
            except HorosaSkillError as exc:   # 补问不成不影响判读（上游同）：那几格「实际」空着，但要说一声
                _degrade("%s 单时判读补问失败：%s", label, exc)
        return self._zeri_moment(tool, label, {"action": "remote", "t": read.get("t") or t, "tree": ui_tree,
                                               "sent": base["conditions"], "explain": read.get("tree"), "probed": probed})

    def _run_tianxing_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        start_date, start_time, end_date, end_time = self._tianxing_window(payload)
        if not start_date or not end_date:
            raise ToolValidationError(
                "天星择日需要搜索时间窗（startDate/endDate）。",
                code="tool.tianxing_missing_window",
                details={"startDate": start_date, "endDate": end_date},
            )
        conditions = payload.get("conditions")
        if not conditions:
            raise ToolValidationError(
                "天星择日需要征象条件树（conditions）。",
                code="tool.tianxing_missing_conditions",
                details={"hint": "条件类键与参数见本工具的 agent_guidance。"},
            )
        # Compile through the vendored table so validation messages come from the same source the
        # backend uses — never re-encode 32 condition schemas here (they go stale on every upstream add).
        compiled_result = self.js_client.run("tianxing", {"action": "compile", "tree": conditions})
        compiled_data = compiled_result.get("data") or {}
        if not compiled_data.get("ok"):
            error = compiled_data.get("error") or {}
            raise self._compile_error("tianxing", "天星择日", error, types_path="/electionscan/conditiontypes",
                                      window={k: payload.get(k) for k in ("startDate", "endDate")})
        compiled = compiled_data.get("compiled")
        _note_reading("天星择日", compiled_data)

        # 窗口上限。每一段都是一次串行后端扫描，5 年窗口 = 60 次；而 splitByMonth 的 800 次 guard 一旦
        # 耗尽（约 66 年）会**不 push 最后一段**就退出——尾部被丢，结果却仍报成对整个窗口的完整搜索。
        # 绝不静默截断（AGENTS §5.9）。
        max_span = _clamped_max_span(payload, _TIANXING_MAX_SPAN_DAYS)
        _require_sane_window(start_date, end_date, max_span=max_span, tool="tianxing")

        cfg = {"startDate": start_date, "startTime": start_time, "endDate": end_date, "endTime": end_time}
        base = {
            "zone": _electionscan_zone(payload.get("zone")),
            # 搜索窗的纪元随窗口日期本身（前导负号 = 公元前，后端 parse_civil_date 认）；`ad` 是命主日期的纪元（入口已折进
            # `date` 的负号），不许拿来读窗口——否则公元前生人的 ad=-1 会把 2028 年的窗口读成公元前 2028 年（深审余项）。
            # 上游天星择日同样恒发 ad: 1（TianxingElectionMain.buildScanPayload）。
            "ad": 1,
            "gpsLat": payload.get("gpsLat"),
            "gpsLon": payload.get("gpsLon"),
            "lat": payload.get("lat"),
            "lon": payload.get("lon"),
            "hsys": payload.get("hsys"),
            "zodiacal": payload.get("zodiacal"),
            # 恒星黄道口径：ScanContext 会读它，缺失就回落 Lahiri —— 而 [起盘信息] 段照样把用户给的值
            # 印出来，等于输出主动声称了一个没被使用的设置。
            "siderealAyanamsa": payload.get("siderealAyanamsa"),
            "conditions": compiled,
            "precision": "second",   # 起止精确到秒（上游 buildScanBase）
        }
        # 古典口径既可走 `options` 字典，也可走 BirthInput 继承来的**顶层**同名字段（schema 里逐个带
        # 描述，agent 照着传是完全正确的用法）。此前只读 options → 顶层写法被静默丢弃、搜索结果不同
        # 却无任何报错。两处都收，options 优先。
        base.update(_electionscan_options(payload))
        base.update(_electionscan_options(payload.get("options")))

        scan = self._zeri_backend_scan("tianxing", "天星择日", "/electionscan/scan", cfg, base)
        intervals, truncated, stats = scan["intervals"], scan["truncated"], scan["stats"]

        fields = {
            "date": {"value": payload.get("date") or start_date},
            "time": {"value": payload.get("time") or start_time},
            "pos": {"value": payload.get("pos")},
            "lon": {"value": payload.get("lon")},
            "lat": {"value": payload.get("lat")},
            "zone": {"value": payload.get("zone")},
            "zodiacal": {"value": payload.get("zodiacal")},
            "siderealAyanamsa": {"value": payload.get("siderealAyanamsa")},
        }
        ctx = {
            # the snapshot renders the **UI** tree (chain joiners), not the compiled one
            # 🔴 zodiacal / siderealAyanamsa 必须进 cfg：快照的 [征象搜索配置] 段读 cfg.zodiacal
            # 决定打「回归黄道」还是「恒星黄道(ayanamsa)」（tianxingSnapshot.js:76）。此前没送 →
            # 恒星盘搜索也恒打「回归黄道」，而同一份输出里 [起盘信息] 的「黄道：」行读的是 fields
            # （已正确填充）→ 一份交付物里两行自相矛盾，且声称的口径不是真正跑的那个。
            # gpsLon/gpsLat 同理：pos 缺省时「搜索地点」行读它们（:74），不送就渲染成空。
            "cfg": {
                **cfg,
                "hsys": payload.get("hsys"),
                "pos": payload.get("pos"),
                # zone 不放这里：tianxingSnapshot.js 全文只读 startDate/startTime/endDate/endTime/
                # pos/gpsLon/gpsLat/hsys/zodiacal/siderealAyanamsa 十键，cfg.zone 无人消费。
                "zodiacal": payload.get("zodiacal"),
                "siderealAyanamsa": payload.get("siderealAyanamsa"),
                "gpsLon": payload.get("gpsLon"),
                "gpsLat": payload.get("gpsLat"),
            },
            "tree": conditions,
            "results": intervals,
            "truncated": truncated,
        }
        # [Q-453] 命中清单前 N 行附判读树：判读是服务端的，上游宿主扫描后预取（prefetchSnapshotExplains），
        # builder 经 ctx.explainAt 按行序读缓存。函数过不了 JSON 边界 → 预取结果按行序交 JS，由 JS 装 explainAt。
        _note_open_ends(intervals)
        explains = self._zeri_prefetch_explains("/electionscan/explain", base, intervals, payload, "天星择日")
        js_result = self._zeri_js(
            "tianxing", "天星择日", "tianxing", {"action": "snapshot", "chart": payload.get("chart"), "fields": fields, "ctx": ctx,
             "explains": explains, **_zeri_snapshot_row_opts(payload)},
            stage="snapshot",
        )
        raw_snapshot = js_result.get("snapshot_text")
        snapshot_text = raw_snapshot if isinstance(raw_snapshot, str) and raw_snapshot.strip() else None
        # [选中时刻星盘]（v3.9.2）：命中时刻的整张判读底盘。上游在 UI 里把选中命中的 chart 喂
        # buildAstroSnapshotContent(headerless)——headless 侧同语义：取首个命中的 pick 时刻补铸
        # /chart（走完整 chart 工具管线，享受同一套段构建），再把子段头 `[X]` 转 `· X` 并入本段
        # （上游 headerless 正则逐字同款，防子段被顶层拆走）。无命中/铸盘失败不产段（条件段，零回归）。
        if snapshot_text and intervals:
            moment_section = self._tianxing_selected_moment_section(payload, intervals[0])
            if moment_section:
                snapshot_text = f"{snapshot_text}\n\n{moment_section}"
        # [单时判读]：explainAt 时刻的逐叶判读，与扫描求值器绝对同源。条件段：未给 explainAt 不产段。
        explain, moment_text = None, ""
        if payload.get("explainAt"):
            explain, moment_text = self._zeri_backend_moment("tianxing", "天星择日", "/electionscan/explain", payload, base, conditions)
            if snapshot_text and moment_text:
                snapshot_text = f"{snapshot_text}\n\n{moment_text}"
        return {
            "intervals": intervals,
            "hit_count": len(intervals),
            "truncated": truncated,
            "stats": stats,
            "compiled_conditions": compiled,
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="tianxing", snapshot_text=snapshot_text),
            **({"explain": explain} if explain else {}),
        }

    def _qizhengelection_snapshot(self, kind: str, fields: dict[str, Any], data: dict[str, Any], options: dict[str, Any]) -> str:
        result = self.js_client.run(
            "qizhengelection", {"kind": kind, "fields": fields, "data": data, "options": options}
        )
        js_data = result.get("data") or {}
        if not js_data.get("ok"):
            error = js_data.get("error") or {}
            raise ToolTransportError(
                f"七政择日快照渲染失败：{error.get('message') or '未知错误'}",
                code=engine_tool_code("qizhengelection", error.get("code"), "snapshot_failed"),
                details={"error": error},
            )
        text = result.get("snapshot_text")
        return text if isinstance(text, str) else ""

    def _run_qizheng_election_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        action = str(payload.get("action") or "pan").strip().lower()
        if action not in {"pan", "eclipses", "azimuthsearch"}:
            raise ToolValidationError(
                f"未知动作 {action}（可选：pan / eclipses / azimuthsearch）。",
                code="tool.qizhengelection_unknown_action",
                details={"action": action},
            )
        zone = payload.get("zone") or "+08:00"
        fields = {
            "date": payload.get("date"),
            "time": payload.get("time"),
            "zone": zone,
            "pos": payload.get("pos"),
            "lat": payload.get("lat"),
            "lon": payload.get("lon"),
        }
        options: dict[str, Any] = {
            "plate": payload.get("plate") or "di",
            "ziZheng": payload.get("ziZheng") or "true",
            "declination": payload.get("declination") or 0,
            "eleLifeMode": payload.get("eleLifeMode") or "sunrise",
        }
        if action == "pan":
            if payload.get("gpsLat") is None or payload.get("gpsLon") is None:
                raise ToolValidationError(
                    "七政择日动盘需要经纬度（lat/lon 或 gpsLat/gpsLon）。",
                    code="tool.qizhengelection_missing_geo",
                    details={"lat": payload.get("lat"), "lon": payload.get("lon")},
                )
            remote: dict[str, Any] = {
                "date": payload.get("date"),
                "time": payload.get("time") or "12:00:00",
                "zone": zone,
                "gpsLat": payload.get("gpsLat"),
                "gpsLon": payload.get("gpsLon"),
            }
            for key in ("height", "nodeType", "lilithType", "ayanamsaDeg", "eleLifeMode", "eleLifeCustomTime", "extraBodies"):
                if payload.get(key) is not None:
                    remote[key] = payload.get(key)
            # 上游 v3.16.0：后端 /qizhengelection/pan 按 nodeMode 把升交点标成计或罗（缺省北计南罗；七政页同档透传）
            node_mode = payload.get("nodeMode") if payload.get("nodeMode") is not None else payload.get("guolaoNodeMode")
            if node_mode is not None:
                if node_mode not in ("northKetuSouthRahu", "northRahuSouthKetu"):
                    raise ToolValidationError(
                        bilingual("七政择日动盘的罗计南北 nodeMode 只接受 northKetuSouthRahu（北计南罗，缺省）或 northRahuSouthKetu（北罗南计）。",
                                  "qizhengelection nodeMode takes northKetuSouthRahu (default) or northRahuSouthKetu."),
                        code="tool.qizhengelection_bad_nodemode",
                        details={"nodeMode": node_mode, "allowed": ["northKetuSouthRahu", "northRahuSouthKetu"]},
                    )
                remote["nodeMode"] = node_mode
            data = self._require_qizhengelection_ok(
                self._call_remote("/qizhengelection/pan", remote), endpoint="/qizhengelection/pan", expect="dict"
            )
            snapshot_text = self._qizhengelection_snapshot("pan", fields, data, options)
            body: dict[str, Any] = {"pan": data}
        elif action == "eclipses":
            options["kind"] = "lunar" if str(payload.get("kind") or "").strip().lower() == "lunar" else "solar"
            remote = {"date": payload.get("date"), "zone": zone, "kind": options["kind"]}
            if payload.get("count") is not None:
                remote["count"] = payload.get("count")
            rows = self._require_qizhengelection_ok(
                self._call_remote("/qizhengelection/eclipses", remote), endpoint="/qizhengelection/eclipses", expect="list"
            )
            snapshot_text = self._qizhengelection_snapshot("eclipses", fields, {"rows": rows}, options)
            body = {"eclipses": rows}
        else:  # azimuthsearch
            if payload.get("targetAz") is None:
                raise ToolValidationError(
                    "方位搜索需要目标罗盘方位 targetAz（0-359.9，0=北顺时针）。",
                    code="tool.qizhengelection_missing_target",
                    details={},
                )
            if payload.get("gpsLat") is None or payload.get("gpsLon") is None:
                raise ToolValidationError(
                    "方位搜索需要经纬度（lat/lon 或 gpsLat/gpsLon）。",
                    code="tool.qizhengelection_missing_geo",
                    details={"lat": payload.get("lat"), "lon": payload.get("lon")},
                )
            options["body"] = str(payload.get("body") or "日")
            options["targetAz"] = payload.get("targetAz")
            options["days"] = payload.get("days") or 3
            remote = {
                "date": payload.get("date"),
                "time": payload.get("time") or "00:00:00",
                "zone": zone,
                "gpsLat": payload.get("gpsLat"),
                "gpsLon": payload.get("gpsLon"),
                "targetAz": payload.get("targetAz"),
                "days": options["days"],
                "body": options["body"],
            }
            rows = self._require_qizhengelection_ok(
                self._call_remote("/qizhengelection/azimuthsearch", remote), endpoint="/qizhengelection/azimuthsearch", expect="list"
            )
            snapshot_text = self._qizhengelection_snapshot("azimuthsearch", fields, {"rows": rows}, options)
            body = {"hits": rows}
        return {
            "action": action,
            **body,
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="qizhengelection", snapshot_text=snapshot_text),
        }

    def _tianxing_moment_payload(self, payload: dict[str, Any], hit: dict[str, Any]) -> dict[str, Any] | None:
        """选中命中那一刻的 chart 工具载荷（正文 [选中时刻星盘] 与报告的选中时刻盘图同一份）。"""
        pick = f"{(hit or {}).get('pick') or (hit or {}).get('start') or ''}".strip()
        if not pick:
            return None
        parts = pick.split(" ")
        moment_payload = {
            "date": parts[0],
            "time": (parts[1] if len(parts) > 1 else "12:00") + (":00" if len(parts) > 1 and parts[1].count(":") == 1 else ""),
            "zone": payload.get("zone"),
            "lat": payload.get("lat"),
            "lon": payload.get("lon"),
            "pos": payload.get("pos"),
            "hsys": payload.get("hsys"),
            "zodiacal": payload.get("zodiacal"),
            "siderealAyanamsa": payload.get("siderealAyanamsa"),
            # [Q-419/T-382][Q-268/T-254] 选中时刻盘与扫描同源构参（上游 previewChartParams 带全局古典口径 +
            # 'user' 档历元两键，TianxingElectionMain.js:393-395）：否则非缺省口径下命中判定与所见盘不同形。
            # 与扫描同一次双读合并（顶层 → options 覆盖）。
            **_electionscan_options(payload),
            **_electionscan_options(payload.get("options")),
            # 随盘容许度（上游 v3.14.0 previewChartParams `...chartOrbOverridesFromFields(this.props.fields)`）：选中时刻盘的相位表
            # 与宿主盘同一把尺。只进这张盘——扫描判定不读它（每条扫描条件自带容许度，判读类条件用固定星体表；
            # _ELECTIONSCAN_OPTION_KEYS 因此不收这两键）。值已由 TianxingInput 的校验归一（空表 / 1 = 不发）。
            **{key: payload[key] for key in CHART_ORB_KEYS if payload.get(key) is not None},
            # 择时盘沿用调用方已确认的设置；这里是同一次请求的内部子盘，不再过闸。
            "agent_confirmed_settings": True,
            "clarification_notes": "tianxing selected-moment sub-chart (same confirmed settings)",
        }
        return {k: v for k, v in moment_payload.items() if v is not None}

    def _tianxing_selected_moment_section(self, payload: dict[str, Any], hit: dict[str, Any]) -> str:
        try:
            moment_payload = self._tianxing_moment_payload(payload, hit)
            if moment_payload is None:
                return ""
            pick = f"{(hit or {}).get('pick') or (hit or {}).get('start') or ''}".strip()
            chart_env = self.run_tool("chart", moment_payload, save_result=False, gate="checked")
            if not chart_env.ok:
                _degrade("tianxing [选中时刻星盘] sub-chart failed: %s", chart_env.error.code if chart_env.error else "unknown")
                return ""
            body = f"{chart_env.data.get('snapshot_text') or ''}".strip()
            if not body:
                return ""
            headerless = re.sub(r"^\[(.+?)\]$", r"· \1", body, flags=re.MULTILINE)
            return f"[选中时刻星盘]\n选中命中：{pick}\n{headerless}"
        except Exception as exc:  # noqa: BLE001 - 星盘正文失败不阻断搜索段（上游同款 try 包裹），但要让调用方知道少了这一段
            _degrade("tianxing [选中时刻星盘] sub-chart failed: %s", exc)
            return ""

    def _aux_tianxing_moment_chart(self, payload: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
        """报告补算（reports/aux_charts.py）：天星择日页中栏的西占单轮 = 选中命中时刻的 /chart 整盘（页面点结果行即起此盘；
        正文 [选中时刻星盘] 取首个命中，图与它同一刻同一载荷）。不存档。"""
        intervals = data.get("intervals") if isinstance(data.get("intervals"), list) else []
        hit = intervals[0] if intervals and isinstance(intervals[0], dict) else None
        moment_payload = self._tianxing_moment_payload(payload, hit) if hit else None
        if moment_payload is None:
            raise ValueError(bilingual("没有命中区间，也就没有选中时刻", "no hit interval: there is no selected moment to chart"))
        env = self.run_tool("chart", moment_payload, save_result=False, gate="checked")
        if not env.ok or not isinstance(env.data, dict):
            raise ValueError(bilingual(f"选中时刻起盘失败：{env.error.code if env.error else 'unknown'}",
                                  f"selected-moment chart failed: {env.error.code if env.error else 'unknown'}"))
        return {"chart": env.data, "moment": f"{hit.get('pick') or hit.get('start')}"}

    def _run_qimenzeri_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        start_date, start_time, end_date, end_time = self._tianxing_window(payload)
        if not start_date or not end_date:
            raise ToolValidationError(
                "奇门择日需要搜索时间窗（startDate/endDate）。",
                code="tool.qimenzeri_missing_window",
                details={"startDate": start_date, "endDate": end_date},
            )
        conditions = payload.get("conditions")
        if not conditions:
            raise ToolValidationError(
                "奇门择日需要择日条件树（conditions）。",
                code="tool.qimenzeri_missing_conditions",
                details={"hint": "条件类键与参数见本工具的 agent_guidance。"},
            )
        # Skill-side span guard, tighter than the engine's own 1830-day cap: the JS subprocess has a
        # 60s wall clock (config.js_engine_timeout_seconds) and the scan costs ~2s per month-window,
        # so the engine limit would blow the timeout ~30x over. Never silently truncate (§5.9).
        # 🔴 用 _require_sane_window，不要写 `span is not None and span > max` —— 后者正是
        # 当初为 tianxing 杀掉的形状：解析不出来（`'2026-08-05 10:00'`）就跳过上限、倒置窗
        # 拿负数恒 False 也溜过去，而 JS 侧 wallToMs 照样能解析，于是超长窗一路跑到超时。
        # 这把帮手写出来就是为了根治它，此处此前漏改。
        max_span = _clamped_max_span(payload, _QIMENZERI_MAX_SPAN_DAYS)
        _require_sane_window(
            start_date, end_date, max_span=max_span, tool="qimenzeri", lunar_js=True,
            # 奇门择日的上限成因与 tianxing 不同：JS 子进程有 60s 墙钟（js_engine_timeout_seconds），
            # 扫描约 2s/月窗，所以引擎自带的 1830 天上限会把超时撑爆约 30 倍。提示保留这条成因。
            span_hint="把窗口拆成多段分别搜索；maxSpanDays 只能调低。"
                      "本上限来自 JS 引擎墙钟（HOROSA_JS_ENGINE_TIMEOUT_SECONDS），不是可协商的礼貌建议。",
        )

        cfg = {"startDate": start_date, "startTime": start_time, "endDate": end_date, "endTime": end_time}
        geo = {
            "zone": payload.get("zone"),
            "gpsLon": payload.get("gpsLon"),
            "gpsLat": payload.get("gpsLat"),
            "lon": payload.get("lon"),
            "lat": payload.get("lat"),
            "pos": payload.get("pos"),
        }
        # 🔴 起局三开关（timeAlg / after23NewDay / lateZiHourUseNextDay）是 QimenInput 继承来的
        # **顶层**字段（schemas/tools/cn_divination.py 的 QimenInput，各带描述），agent 照 schema 传顶层是正确用法。
        # 扫描引擎只从 `options` 读（qimenScanEngine.js:124-126），此前顶层写法被静默丢弃 →
        # 命中区间用默认起局算、而同一次调用里的**展示盘**走 _run_qimen_tool 是honor 顶层的，
        # 于是两者不同局；[奇门择日配置] 段还会打出一个根本没用上的设置标签。
        # 与 tianxing 同款双读合并（见上方 _electionscan_options 两连击），options 优先。
        # sanshi chunk F1/F3：扫描与展示盘吃**同一份**已校验口径（_qimen_effective_options：同款双读合并 +
        # 起局法缺省 zhirun 显式填入 + 认不出的值报错）。此前展示盘缺省拆补、扫描的 calcDunJia 缺省置闰，
        # 同一次调用里命中判定与所见盘不同局。
        options = _qimen_effective_options(payload)
        _progress_tick(0, 2, "奇门择日：本地区间扫描")
        scan = self.js_client.run(
            "qimenzeri",
            {
                "action": "scan", "cfg": cfg, "geo": geo, "options": options, "tree": conditions,
                "limits": {"maxHits": payload.get("maxHits")} if payload.get("maxHits") else None,
            },
        )
        _progress_tick(1, 2, "奇门择日：铸展示盘")
        scan_data = scan.get("data") or {}
        if not scan_data.get("ok"):
            error = scan_data.get("error") or {}
            input_error = zeri_engine_input_error("qimenzeri", "奇门择日", error.get("code"), error.get("message"), window=cfg, details=error.get("details"))
            if input_error is not None:
                raise input_error
            raise ToolValidationError(
                f"奇门择日搜索失败：{error.get('message') or '未知错误'}",
                code=engine_tool_code("qimenzeri", error.get("code"), "scan_failed"),
                details={"error": error},
            )
        intervals = scan_data.get("intervals") or []
        _note_reading("奇门择日", scan_data)
        _note_open_ends(intervals)

        # Cast the DISPLAYED pan through ken at the winning moment, so all 17 奇门 段 keep their normal
        # compute authority (`_require_ken_pan` inside `_run_qimen_tool`). Only the interval search is
        # local — ken exposes no range endpoint (see the tool's compute_sources disclosure below).
        # `pick` is upstream's boundary-safe instant (both ends pulled 1 minute inward); using `start`
        # lands the pan on the wrong side of a 时辰 boundary.
        pan_moment = intervals[0].get("pick") if intervals else f"{start_date} {start_time}"
        pan_date, _, pan_time = str(pan_moment).partition(" ")
        # ⚠️ 必须剔掉调用方可能传进来的农历/节气**预取**：QimenInput 声明 nongli / jieqi_year_prev /
        # jieqi_year_current 作为缓存，_run_qimen_tool 见到就跳过 HTTP。但展示盘的时刻已经换成 pick，
        # 沿用按原 date 预取的那份 → realSunTime/jiedelta 对不上 → 时柱/局错；窗口跨年时
        # jieqi_year_current 更是整年都错。本工具自己返回 prerequisites，正诱使 agent 回传它们。
        qimen_payload = {k: v for k, v in payload.items()
                         if k not in ("nongli", "jieqi_year_prev", "jieqi_year_current", "jieqi_year_next",
                                      "zeriSnapshotMaxRows", "zeriSnapshotExplainRows")}
        # 展示盘跟随扫描口径：上游 QimenZeriMain.onPickInterval（:309-322）把冻结的扫描 options 整包回写
        # 主盘。_run_qimen_tool 的起局三开关读**顶层**，此前 options 里给的 timeAlg/日界 只进了扫描 →
        # 命中区间与展示盘不同局。这里用同一份合并后的 options（options 优先）回填顶层，整包 options 同传。
        for key in ("timeAlg", "after23NewDay", "lateZiHourUseNextDay"):
            if options.get(key) is not None:
                qimen_payload[key] = options[key]
        qimen_payload["options"] = options
        qimen = self._run_qimen_tool({
            **qimen_payload,
            "date": pan_date or start_date,
            "time": pan_time or start_time or "00:00:00",
            # 派生盘的纪元随它自己的时刻（chartAtMoment / 后端 reset_ad_for_date）：沿用调用方的 ad=-1 会把公元后的命中时刻当公元前起盘。
            "ad": _ad_of_date(pan_date or start_date),
        })
        extra = self.js_client.run(
            "qimenzeri",
            {
                "action": "snapshot", "cfg": cfg, "geo": geo, "options": options, "tree": conditions,
                "results": intervals, "truncated": bool(scan_data.get("truncated")),
                # [Q-452/Q-453] 命中清单上限 + 前 N 行附判读树（JS 侧同步引擎直算，与扫描同源）。
                **_zeri_snapshot_row_opts(payload),
            },
        )
        extra_data = extra.get("data") if isinstance(extra.get("data"), dict) else {}
        if extra_data.get("explain_error"):
            _degrade("qimenzeri 命中行判读树不可得：%s", extra_data.get("explain_error"))
        explain, moment_text = None, ""
        if payload.get("explainAt"):
            explain, moment_text = self._zeri_moment("qimenzeri", "奇门择日", {"t": payload["explainAt"], "tree": conditions, "geo": geo, "options": options})
        parts = (qimen.get("snapshot_text"), extra.get("snapshot_text"), moment_text)
        snapshot_text = "\n\n".join(part.strip() for part in parts if isinstance(part, str) and part.strip()) or None
        return {
            "pan": qimen.get("pan"),
            "pan_moment": pan_moment,
            "intervals": intervals,
            "hit_count": len(intervals),
            "truncated": bool(scan_data.get("truncated")),
            "stats": scan_data.get("stats"),
            "compiled_conditions": scan_data.get("compiled_tree"),
            # Honest算权 disclosure: the pan is ken-computed (or local calcDunJia when the options take
            # upstream's isQimenLocalRoute path), the interval search is not. Upstream anchors the local
            # 排盘 against the backend on a 42,731-point 0-diff parity grid.
            "compute_sources": {
                "scan": "local_calcDunJia",
                "pan": ((qimen.get("compute_sources") or {}).get("pan")) or "kinqimen",
            },
            "route": qimen.get("route"),
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="qimenzeri", snapshot_text=snapshot_text),
            "prerequisites": qimen.get("prerequisites"),
            **({"explain": explain} if explain else {}),
        }

    # ── 择日十技法（上游 v3.10.0）：六个本地扫描成员 ──────────────────────────────────
    # 每个 <x>zeri = 「基底技法的完整快照」+「择时三段」，与上游 aiExport 的 preset 组成
    # 逐字同构（AI_EXPORT_PRESET_SECTIONS.bazizeri = [...bazi, '择时搜索配置', '择时条件', '命中时段']）。
    # 六个引擎共享 makeHourlyScanEngine，API 逐字同形，所以这里也只有一个 runner ——
    # 复制六份近似代码等于复制六份同样的坑（尤其是「编译树 vs UI 树」那条，qimenzeri 上踩过）。
    _ZERI_SCAN_TOOLS: dict[str, dict[str, Any]] = {
        "huanglizeri": {"label": "黄历择吉", "base_tool": "huangli", "hourly": False,
                        "sections": ("择吉搜索配置", "择吉条件", "命中日段")},
        "bazizeri": {"label": "八字择时", "base_tool": "bazi_birth", "hourly": True,
                     "sections": ("择时搜索配置", "择时条件", "命中时段")},
        "taiyizeri": {"label": "太乙择时", "base_tool": "taiyi", "hourly": True,
                      "sections": ("择时搜索配置", "择时条件", "命中时段")},
        "ziweizeri": {"label": "紫微择时", "base_tool": "ziwei_birth", "hourly": True,
                      "sections": ("择时搜索配置", "择时条件", "命中时段")},
        "liurengzeri": {"label": "六壬择时", "base_tool": "liureng_gods", "hourly": True,
                        "sections": ("择时搜索配置", "择时条件", "命中时段")},
        "sanshizeri": {"label": "三式合一择时", "base_tool": "sanshiunited", "hourly": True,
                       "sections": ("择时搜索配置", "择时条件", "命中时段")},
    }

    # 各择日成员的窗口上限（天）。都比引擎自带上限紧：扫描成本随窗口线性涨，客户端工具超时按 600 秒配。
    # 日粒度的黄历便宜得多，故放宽。绝不静默截断（AGENTS §5.9）。
    _ZERI_MAX_SPAN_DAYS = {"huanglizeri": 366}
    _ZERI_DEFAULT_MAX_SPAN_DAYS = 92
    # 区间扫描的墙钟按窗口给，不用全局 60 秒：92 天上限原先只是「60 秒内跑得完」的估计，实测越线——v0.48.0 在 Windows x64 上
    # 92 天窗口单扫描就要三式合一 82 秒、太乙 69 秒（六壬 / 紫微 / 八字 / 黄历都在 3 秒内），ARM 仿真再慢约 3 倍。每天给 4 秒
    # （最重的约 0.9 秒 / 天），封顶 540 秒：客户端工具超时按 600 秒配（client_config/audit），扫完还要铸展示盘。
    # 墙钟仍在，只是不再比上限承诺的窗口还短。
    _ZERI_SCAN_SECONDS_PER_DAY = 4.0
    _ZERI_SCAN_MAX_TIMEOUT_SECONDS = 540.0

    # 上游各择时宿主页的**出厂扫描口径**（组件 state.options 初值；日界两键=全局出厂值 1/1）。
    # skill 此前只把调用方显式给的键交给引擎，余下落到引擎内建缺省 —— 而引擎缺省与页面出厂档并不
    # 处处相同：六壬/三式扫描的贵人 guirengType 引擎缺省 0、页面出厂 2（liureng_gods 展示盘也是 2），
    # 同一窗口因此扫出与桌面不同的命中集。现以此表打底，顶层与 options 依次覆盖。
    _ZERI_PAGE_DEFAULT_OPTIONS: dict[str, dict[str, Any]] = {
        "huanglizeri": {},                                                        # HuangliZeriMain：无扫描口径
        "bazizeri": {"timeAlg": 0, "after23NewDay": 1, "lateZiHourUseNextDay": 1,
                     "godKeyPos": "年", "phaseType": 0},                           # BaziZeriMain.js:80
        "taiyizeri": {"tn": 0},                                                   # TaiyiZeriMain.js:47
        "ziweizeri": {"timeAlg": 1, "gender": 1},                                 # ZiweiZeriMain.js:72
        "liurengzeri": {"guirengType": 2, "yueMode": "zhongqi",
                        "after23NewDay": 1, "lateZiHourUseNextDay": 1},            # LiurengZeriMain.js:79
        "sanshizeri": {"guirengType": 2, "yueMode": "zhongqi", "taiyiAccum": 0,
                       "after23NewDay": 1, "lateZiHourUseNextDay": 1, "timeAlg": 0},  # SanshiZeriMain.js:80
    }

    @staticmethod
    def _zeri_display_overrides(
        tool_name: str, options: dict[str, Any], option_split: dict[str, Any] | None = None,
        page_options: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """展示盘跟随扫描口径（上游 v3.11 [挂载自检 F-37]「所见行=所判口径」）。

        按各宿主 buildFields / applyWorkbenchCalibre 的键映射，把**扫描实际生效**的口径（页面出厂档 ⊕ 顶层
        ⊕ options；键缺席时取扫描引擎自身缺省）写进基底工具的入参。六壬择时的 yueMode(节气换将) / 阴阳系、
        三式择时的六壬层（贵人 / 换将 / 阴阳系）与奇门播种键，自 liureng_gods options / sanshiunited liureng_options
        可达（v3.11.x sanshi chunk）起一并回写。三式的三家拆分取 JS 扫描回传的 vendored splitSanshiOptions 结果
        （option_split），不在这里手抄键表。
        """
        def eff(key: str, engine_default: Any) -> Any:
            value = options.get(key)
            return engine_default if value is None else value

        if tool_name == "bazizeri":
            # BaziZeriMain.buildFields（:323-345）：timeAlg/phaseType/godKeyPos/日界/晚子时 取冻结扫描 options。
            out = {"timeAlg": eff("timeAlg", 0), "after23NewDay": eff("after23NewDay", 1),
                   "lateZiHourUseNextDay": eff("lateZiHourUseNextDay", 1)}
            for key in ("godKeyPos", "phaseType"):
                if options.get(key) is not None:
                    out[key] = options[key]
            # v3.13.1：内嵌八字页键（南半球月令 / 命宫起法 / 天医口径；zeriPageCalibre.js:82-85 BAZI_PAGE_SCAN_KEYS）
            # 扫描按其冻结值起盘、点结果行按冻结值回写八字页（BaziZeriMain.js:243-251）→ 展示盘同口径。
            # 键表与出厂值由 JS 扫描回传的 page_options 单源给（tools/zeriScan.js baziPageOptions），不在此手抄。
            # 此前 skill 不回写 → options 里给的 southMonth / minggongMethod 只改扫描、展示盘仍按缺省。
            if isinstance(option_split, dict):
                out.update({k: v for k, v in option_split.items() if v not in (None, "")})
            return out
        if tool_name == "ziweizeri":
            # ZiweiZeriMain.buildFields（:318-332）：gender/timeAlg 取扫描 options，缺省 1/1 = 扫描引擎缺省
            # （computeZiweiScanPan：timeAlg 缺省钟表时、gender 缺省男）。
            # 排盘口径（zeriPageCalibre.ZIWEI_PAGE_SCAN_KEYS：定年界线 / 晚子时 / 三盘 / 三盘命主 / …）扫描按 options 里的值起盘
            # → 展示盘同口径；键表由 JS 扫描回传 page_options 给，不在此手抄。此前只回写时间算法与性别，options 里给了
            # 传本键时「扫的」与「看到的」不是同一张盘。
            out = {"timeAlg": eff("timeAlg", 1), "gender": eff("gender", 1)}
            out.update(option_split or {})
            return out
        if tool_name == "liurengzeri":
            # LiurengZeriMain.requestChartAndPlot（:146-148 日界/晚子时）+ applyWorkbenchCalibre（:306-313：
            # guirengType→guireng、yueMode→yueJiangMethod（'jieqi' 否则 'zhongqi'）、yinyangSystem 原名）。
            out = {"guirengType": eff("guirengType", 0), "after23NewDay": eff("after23NewDay", 1),
                   "lateZiHourUseNextDay": eff("lateZiHourUseNextDay", 1)}
            cast: dict[str, Any] = {}
            if options.get("yueMode") is not None:
                cast["yueJiangMethod"] = "jieqi" if options["yueMode"] == "jieqi" else "zhongqi"
            if options.get("yinyangSystem") not in (None, ""):
                cast["yinyangSystem"] = options["yinyangSystem"]
            cast.update(option_split or {})   # 分昼夜 / 涉害 / 始入课（LIURENG_PAGE_SCAN_KEYS，JS 回传）
            if cast:
                out["options"] = cast
            return out
        if tool_name == "taiyizeri":
            # TaiyiZeriMain.buildFields（v3.13.0 :372-389：性别←options.sex、日界 / 晚子时缺省 = 全局出厂
            # defaultAfter23NewDay() / defaultLateZiHourUseNextDay() = 1/1，与 computeTaiyiScanPan 同缺省；v3.11 时日界缺省
            # 是 0，v3.13.0 两侧一起改成全局值——仍写 0 则展示盘「24点算第二天」而扫描按 23 点换日）
            # + applyWorkbenchCalibre（tn 进太乙页 options）。
            taiyi_options = {"tn": eff("tn", 0)}
            if options.get("sex") is not None:
                taiyi_options["sex"] = options["sex"]
            if isinstance(options.get("school"), dict):
                # 流派六轴对象（扫描引擎 applyTaiyiSchool(pan, o.school) 按对象展开；字符串档在扫描侧即无效）。
                taiyi_options["school"] = options["school"]
            if (option_split or {}).get("yearBound") not in (None, ""):
                taiyi_options["yearBound"] = option_split["yearBound"]   # 年月计交界：扫描的五福 / 游神 / 阳九 / 百六随它取年
            return {"after23NewDay": eff("after23NewDay", 1), "lateZiHourUseNextDay": eff("lateZiHourUseNextDay", 1),
                    "options": taiyi_options}
        if tool_name == "sanshizeri":
            # SanshiZeriMain.onPickInterval → applyWorkbenchCalibre（:319-335）：工作台 13 键回写三式页 options
            # （guirengType→guireng、yueMode→yueJiangMethod、其余原名）；奇门播种键（QM_SEED_KEYS，startScan
            # 取自内嵌三式页）本就是三式页的值。扫描实际吃的三家口径 = vendored splitSanshiOptions 的拆分
            # （JS 扫描回传 option_split）——逐家原样写进 sanshiunited 的三个子口径。
            if not isinstance(option_split, dict):
                raise ToolTransportError(
                    bilingual("三式择时扫描未回传口径拆分（option_split），无法让展示盘跟随扫描口径。",
                              "sanshizeri: the scan returned no option_split, so the display chart cannot follow the scan settings."),
                    code="tool.sanshizeri_option_split_missing",
                    details={"hint": "tools/zeriScan.js 的 sanshizeri scan 应回 data.option_split（splitSanshiOptions）。"},
                )
            out = {"timeAlg": eff("timeAlg", 0), "after23NewDay": eff("after23NewDay", 1),
                   "lateZiHourUseNextDay": eff("lateZiHourUseNextDay", 1)}
            time_keys = ("timeAlg", "after23NewDay", "lateZiHourUseNextDay")   # 三式共享时间键走顶层
            qimen = {k: v for k, v in (option_split.get("qimen") or {}).items() if k not in time_keys and v is not None}
            if qimen:
                out["qimen_options"] = qimen
            split_lr = option_split.get("liureng") or {}
            liureng: dict[str, Any] = {}
            if split_lr.get("guirengType") not in (None, ""):
                liureng["guirengType"] = split_lr["guirengType"]
            if split_lr.get("yueMode") is not None:
                liureng["yueJiangMethod"] = "jieqi" if split_lr["yueMode"] == "jieqi" else "zhongqi"
            if split_lr.get("yinyangSystem") not in (None, ""):
                liureng["yinyangSystem"] = split_lr["yinyangSystem"]
            liureng.update({k: v for k, v in (page_options or {}).items() if v not in (None, "")})
            if liureng:
                out["liureng_options"] = liureng
            split_ty = option_split.get("taiyi") or {}
            # 古法公式 / 流派表 / 年月计交界：扫描三项都吃（SANSHI_TAIYI_RENAME_BACK 改回太乙页键名）→ 展示盘照写。
            taiyi = {k: split_ty[k] for k in ("tn", "school", "yearBound") if split_ty.get(k) not in (None, "")}
            if taiyi:
                out["taiyi_options"] = taiyi
            return out
        return {}

    def _zeri_prefetch_explains(
        self, endpoint: str, base: dict[str, Any], intervals: list[dict[str, Any]], payload: dict[str, Any], label: str
    ) -> list[Any]:
        """[Q-453] 后端扫描家族（天星/七政/印度）命中清单前 N 行的判读树。

        与上游宿主 prefetchSnapshotExplains（TianxingElectionMain.js:383-399 等三处）同式：扫描完成后对前
        N 行（zeriSnapshotExplainRows，缺省 3）逐行打 /explain，t = row.pick 或 start+':00'、'-'→'/'；结果按
        行序交给 builder 的 explainAt。单行失败按上游置 null（该行只列清单、不附判读），但失败本身进
        envelope.warnings，不静默。
        """
        count = min(_zeri_explain_rows(payload), len(intervals))
        explains: list[Any] = []
        for index in range(count):
            row = intervals[index] if isinstance(intervals[index], dict) else {}
            t = _to_slash_date(str(row.get("pick") or f"{row.get('start')}:00"))
            try:
                raw = self._call_remote(endpoint, {**base, "t": t})
                data = self._require_electionscan_ok(raw, endpoint=endpoint)
            except HorosaSkillError as exc:
                _degrade("%s 第 %d 行判读树预取失败（%s）：%s", label, index + 1, endpoint, exc)
                explains.append(None)
                continue
            explains.append(data if isinstance(data, dict) else None)
        return explains

    def _run_zeri_scan_tool(self, tool_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        spec = self._ZERI_SCAN_TOOLS[tool_name]
        label = spec["label"]
        start_date, start_time, end_date, end_time = self._tianxing_window(payload)
        if not start_date or not end_date:
            raise ToolValidationError(
                f"{label}需要搜索时间窗（startDate/endDate）。",
                code=tool_code(tool_name, "missing_window"),
                details={"startDate": start_date, "endDate": end_date},
            )
        conditions = payload.get("conditions")
        if not conditions:
            raise ToolValidationError(
                f"{label}需要择日条件树（conditions）。",
                code=tool_code(tool_name, "missing_conditions"),
                details={"hint": "条件类键与参数见本工具的 agent_guidance。"},
            )
        max_span = _clamped_max_span(
            payload, self._ZERI_MAX_SPAN_DAYS.get(tool_name, self._ZERI_DEFAULT_MAX_SPAN_DAYS)
        )
        _require_sane_window(start_date, end_date, max_span=max_span, tool=tool_name, lunar_js=True)

        cfg = {"startDate": start_date, "startTime": start_time, "endDate": end_date, "endTime": end_time}
        geo = {k: payload.get(k) for k in ("zone", "gpsLon", "gpsLat", "lon", "lat", "pos")
               if payload.get(k) is not None}
        # 起局开关既可走顶层（schema 逐个带描述，agent 照传是正确用法）也可走 options，options 优先
        # —— 与 tianxing / qimenzeri 同款双读合并。只读 options 会让顶层写法被静默丢弃，
        # 于是命中区间与展示盘不同局，而配置段还打出一个没用上的设置（v0.33.1 教训）。
        # 底层先铺**上游宿主页出厂扫描口径**（_ZERI_PAGE_DEFAULT_OPTIONS）：只把调用方给的键交给
        # 引擎时，余下落到引擎内建缺省，而它与桌面页出厂档并不处处相同。
        top_keys = ("timeAlg", "after23NewDay", "lateZiHourUseNextDay", "godKeyPos", "phaseType", "guirengType", "school")
        if tool_name == "ziweizeri":
            # 紫微扫描按 options.gender 起盘（ziweiZeriScanEngine.computeZiweiScanPan），上游工作台常驻该键；
            # 此前 skill 既不声明也不合并顶层 gender → 女命恒按男命扫描，展示盘却按顶层性别出。
            top_keys = (*top_keys, "gender")
        if tool_name == "bazizeri":
            # 内嵌八字页键（zeriPageCalibre.js:84 BAZI_PAGE_SCAN_KEYS）：顶层写法同 bazi_birth 同名键，双读合并进扫描 options
            # —— 否则顶层 tianyiSchool / southMonth 只改展示盘（base_payload 透传）、扫描仍按出厂口径。
            top_keys = (*top_keys, "southMonth", "minggongMethod", "tianyiSchool", "jieqiFrame")
        options = {
            **self._ZERI_PAGE_DEFAULT_OPTIONS.get(tool_name, {}),
            **{k: payload[k] for k in top_keys if payload.get(k) is not None},
            **(payload.get("options") or {}),
        }
        if tool_name == "ziweizeri" and options.get("gender") is not None:
            # 上游 ZiweiZeriMain.buildGeoParams 同把工作台性别放进 geoParams（:193）。
            geo["gender"] = options["gender"]
        natal = payload.get("natal") if isinstance(payload.get("natal"), dict) else None

        given = [*(k for k in top_keys if payload.get(k) is not None), *(payload.get("options") or {})]
        request = {"technique": tool_name, "action": "scan", "cfg": cfg, "geo": geo,
                   "options": options, "given_options": given, "tree": conditions}
        if natal:
            request["natal"] = natal
        if payload.get("maxHits"):
            request["limits"] = {"maxHits": payload.get("maxHits")}
        _progress_tick(0, 2, f"{label}：本地区间扫描")
        span_days = (_day_span(start_date, end_date) or 0) + 1  # _require_sane_window 已保证可解析；两端都算
        budget = min(self._ZERI_SCAN_MAX_TIMEOUT_SECONDS, span_days * self._ZERI_SCAN_SECONDS_PER_DAY)
        with engine_timeout_at_least(budget):
            scan = self.js_client.run("zeri_scan", request)
        _progress_tick(1, 2, f"{label}：铸展示盘")
        scan_data = scan.get("data") or {}
        if not scan_data.get("ok"):
            error = scan_data.get("error") or {}
            input_error = zeri_engine_input_error(tool_name, label, error.get("code"), error.get("message"), window=cfg, details=error.get("details"))
            if input_error is not None:
                raise input_error
            raise ToolValidationError(
                f"{label}搜索失败：{error.get('message') or '未知错误'}",
                code=engine_tool_code(tool_name, error.get("code"), "scan_failed"),
                details={"error": error},
            )
        intervals = scan_data.get("intervals") or []
        # 出生日期时间已解析成本命、参数已读成引擎的值：展示盘、快照与单时判读用同一份
        natal, options = scan_data.get("natal"), scan_data.get("options") or options
        _note_reading(label, scan_data)
        _note_open_ends(intervals)

        # 展示盘走**基底技法自己的 runner**，所有段保持它原本的算权（ken/后端/本地各按其旧）。
        # 只有区间搜索在本地跑。`pick` 是上游的边界安全时刻（两端各内缩），用 `start` 会把盘
        # 落到时辰边界的另一侧 —— qimenzeri 上已验证过这一条。
        pan_moment = intervals[0].get("pick") if intervals else f"{start_date} {start_time}"
        pan_date, _, pan_time = str(pan_moment).partition(" ")
        base_payload = {k: v for k, v in payload.items()
                        if k not in ("conditions", "options", "natal", "maxHits", "maxSpanDays", "datetime",
                                     "startDate", "startTime", "endDate", "endTime",
                                     "zeriSnapshotMaxRows", "zeriSnapshotExplainRows",
                                     "nongli", "jieqi_year_prev", "jieqi_year_current")}
        base_payload = _declared_only(tool_name, base_payload)
        base_payload["date"] = pan_date or start_date
        base_payload["time"] = pan_time or start_time or "00:00:00"
        # 派生盘的纪元随它自己的时刻（chartAtMoment / 后端 reset_ad_for_date）：调用方的 ad 不跟到命中时刻上——入口会把
        # ad=-1 + 不带负号的日期改写成公元前，公元后的命中时刻就被当成公元前（老黄历择日因此铸盘失败）。
        base_payload["ad"] = _ad_of_date(base_payload["date"])
        # 展示盘跟随**扫描口径**（上游 v3.11「所见行=所判口径」：各宿主 buildFields/applyWorkbenchCalibre
        # 把冻结的扫描 options 回写进 pick 后的显示盘）。此前 base_payload 丢掉 options、只剩顶层 →
        # options 里给的时间算法/贵人/日界对展示盘全无效，且缺省时展示盘走基底工具自己的缺省
        # （紫微扫描恒钟表时、展示盘却按 ziwei_birth 的真太阳时出），同一次结果里两套口径。
        # 三式回传 option_split（三家口径拆分）+ page_options（六壬那一家的页面键），其余择日只回传 page_options。
        base_payload.update(self._zeri_display_overrides(
            tool_name, options,
            scan_data.get("option_split") if tool_name == "sanshizeri" else scan_data.get("page_options"),
            scan_data.get("page_options"),
        ))
        # 走公共 run_tool 而非各自的私有 runner：六个基底技法的内部调用形状并不统一
        # （qimen 是 _run_qimen_tool(payload)、liureng 是 _run_liureng_tool(name, payload)、
        # bazi/ziwei 干脆没有私有 runner 而走通用远端路径）。run_tool 对四种都一致，
        # 且顺带跑完各自 runner 的富化，展示盘因此与直接调该技法**逐字同段**。
        # agent_confirmed_settings：这是同一次请求内部的子盘，设置已在外层过闸，
        # 不再重复拦（与 _tianxing_selected_moment_section 同款）。
        base_payload["agent_confirmed_settings"] = True
        base_payload.setdefault("clarification_notes", f"{tool_name} selected-moment sub-chart")
        base_env = self.run_tool(spec["base_tool"], base_payload, save_result=False, gate="checked")
        if not base_env.ok:
            # 🔴 把基底工具的**原始报错**带出来。只说「铸盘失败」时，无 Mongo 机器上的
            # Java 9999 与真正的接线错误长得一模一样 —— 本轮 live 验证为区分这两者做了整轮排查，
            # 而那轮排查本可以由这一行错误信息省掉。
            base_err = base_env.error
            if base_err is not None and classify_code(base_err.code)[0] == "input":
                # 展示盘因入参被拒（时区 / 坐标 / 设置值…）：这是调用方要改的输入，原样带出它的逐字段错误，不是「重试 / doctor」。
                raise ToolValidationError(
                    bilingual(f"{label}的展示盘（{spec['base_tool']}）不收这份输入：{base_err.message}",
                              f"{label}: the display chart ({spec['base_tool']}) rejected the input: {base_err.message}"),
                    code=base_err.code,
                    details={**(base_err.details or {}), "base_tool": spec["base_tool"], "pan_moment": pan_moment},
                )
            raise ToolTransportError(
                f"{label}的展示盘（{spec['base_tool']}）铸盘失败，命中区间已算出但无法出盘："
                f"{(base_err.message if base_err else '') or '未知错误'}",
                code=tool_code(tool_name, "base_chart_failed"),
                details={"base_tool": spec["base_tool"], "pan_moment": pan_moment,
                         "base_error": {"code": base_err.code, "message": base_err.message} if base_err else None,
                         "hint": f"先单独调 {spec['base_tool']} 同刻复现：它也红 = 基底技法/环境问题"
                                 f"（Java 族回 9999 时先读 Result 原文；裸 -jar 起的实例连不上 Mongo 就是这样），"
                                 f"只有择日这条红才是接线问题。"},
            )
        base = base_env.data if isinstance(base_env.data, dict) else {}

        extra = self.js_client.run(
            "zeri_scan",
            {"technique": tool_name, "action": "snapshot", "cfg": cfg, "geo": geo, "options": options,
             **({"natal": natal} if natal else {}),
             "tree": conditions, "results": intervals, "truncated": bool(scan_data.get("truncated")),
             # [Q-452/Q-453] 命中清单上限 + 前 N 行附判读树（JS 侧同步引擎直算 explainAt，与扫描同源）。
             **_zeri_snapshot_row_opts(payload)},
        )
        extra_data = extra.get("data") if isinstance(extra.get("data"), dict) else {}
        if extra_data.get("explain_error"):
            _degrade("%s 命中行判读树不可得：%s", tool_name, extra_data.get("explain_error"))
        explain, moment_text = None, ""
        if payload.get("explainAt"):
            explain, moment_text = self._zeri_moment(tool_name, label, {
                "t": payload["explainAt"], "tree": conditions, "geo": geo, "options": options, "natal": natal})
        base_text = base.get("snapshot_text") if isinstance(base, dict) else None
        extra_text = extra.get("snapshot_text")
        snapshot_text = "\n\n".join(
            part.strip() for part in (base_text, extra_text, moment_text) if isinstance(part, str) and part.strip()
        ) or None
        return {
            "pan_moment": pan_moment,
            "pan": base.get("pan") if isinstance(base, dict) else None,
            "base": base,
            "intervals": intervals,
            "hit_count": len(intervals),
            "truncated": bool(scan_data.get("truncated")),
            "stats": scan_data.get("stats"),
            "compiled_conditions": scan_data.get("compiled_tree"),
            "limits": scan_data.get("limits"),
            **({"explain": explain} if explain else {}),
            **({"natal": natal} if natal else {}),
            # 算权如实披露：展示盘按基底技法的原算源，区间搜索是本地 vendored 引擎
            # （上游对每个成员都有跨引擎一致性金标与压力网看守，见 v3.10.0 发行说明）。
            "compute_sources": {"scan": f"local_{tool_name}_engine", "pan": spec["base_tool"]},
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique=tool_name, snapshot_text=snapshot_text),
        }

    # ── 择日十技法：两个**后端扫描**成员（七政 / 印度）───────────────────────────────
    # 与上面六个的分工不同：判定跑在 astropy（swisseph 直连分钟粒度），skill 只发请求 ——
    # 与 tianxing 走 /electionscan/* 是同一条路，端点三件套 scan/conditiontypes/explain 也同形。
    # 端点写**完整字面量**而不是 f"{prefix}/scan" 拼出来：`test_registered_endpoints_have_call_sites`
    # 靠在源码里搜字面量确认「登记的端点真有人调」，拼接会让它看不见 —— 那条守卫的价值恰恰在于
    # 抓「登记了却没接线」和「拼写漂移」，为省几个字符把它弄瞎不划算。
    _ZERI_BACKEND_TOOLS: dict[str, dict[str, Any]] = {
        "qizhengzeri": {
            "label": "七政择时", "base_tool": "guolao_chart",
            "scan": "/qizhengelectionscan/scan",
            "explain": "/qizhengelectionscan/explain",
            "conditiontypes": "/qizhengelectionscan/conditiontypes",
        },
        "indiazeri": {
            # 上游 v3.14.0：择日页内嵌的印占页以宿主槽写「印占全文 + 择时三段」（IndiaChart.persistSnapshot 的 snapshotScope 分支、
            # IndiaZeriMain.composeAiSnapshot；preset = [...indiachart, 择时三段]）。此前（≤ v3.13）preset 只有择时三段、不铸展示盘。
            "label": "印度择时（Muhurta）", "base_tool": "india_chart",
            "scan": "/indiaelectionscan/scan",
            "explain": "/indiaelectionscan/explain",
            "conditiontypes": "/indiaelectionscan/conditiontypes",
        },
    }
    # 后端单请求硬上限 93 天（election_scan 家族共用），上游用按月分段绕开。
    _ZERI_BACKEND_MAX_SPAN_DAYS = 731

    # 后端扫描上下文**实读**的口径键 + 上游宿主页出厂档（buildScanPayload 同键同缺省）：
    #   七政 QizhengScanContext（qizheng_election_scan.py:72-81）读 su28Mode（仅 2 回归今宿 / 3 开禧宿度，其余
    #     ValueError）、nodeType、lilithType（mean|true）、fuOrb；页面出厂 {su28Mode:2, nodeType:'mean',
    #     lilithType:'mean'}（QizhengZeriMain.js:56,201-219）。
    #   印度 IndiaScanContext（india_election_scan.py:71-72）读 ayanamsa（缺省 lahiri）、nodeType；页面出厂
    #     {ayanamsa:'lahiri', nodeType:'mean'}（IndiaZeriMain.js:57,170-193）。
    _ZERI_BACKEND_SCAN_KEYS: dict[str, tuple[str, ...]] = {
        "qizhengzeri": ("su28Mode", "nodeType", "nodeMode", "lilithType", "fuOrb"),
        "indiazeri": ("ayanamsa", "nodeType"),
    }
    _ZERI_BACKEND_SCAN_DEFAULTS: dict[str, dict[str, Any]] = {
        # 上游 v3.16.0 七政择日补「罗计南北」nodeMode（与七政页同值同义），页面出厂北计南罗（QizhengZeriMain.js:35,239）。
        "qizhengzeri": {"su28Mode": 2, "nodeType": "mean", "nodeMode": "northKetuSouthRahu", "lilithType": "mean"},
        "indiazeri": {"ayanamsa": "lahiri", "nodeType": "mean"},
    }

    def _zeri_backend_base_payload(
        self, tool_name: str, payload: dict[str, Any], pan_moment: Any, scan_opts: dict[str, Any]
    ) -> dict[str, Any]:
        """展示盘（选中时刻那一盘）的基底技法载荷：择日正文的基底段与报告补算的 Moira 盘同一份。"""
        start_date, start_time, _end_date, _end_time = self._tianxing_window(payload)
        pan_date, _, pan_time = str(pan_moment or "").partition(" ")
        base_payload = {k: v for k, v in payload.items()
                        if k not in ("conditions", "options", "natal", "maxHits", "maxSpanDays", "datetime",
                                     "startDate", "startTime", "endDate", "endTime",
                                     "zeriSnapshotMaxRows", "zeriSnapshotExplainRows",
                                     "su28Mode", "nodeType", "nodeMode", "lilithType", "fuOrb")}
        base_payload = _declared_only(tool_name, base_payload)
        base_payload.update({"date": pan_date or start_date,
                             "ad": _ad_of_date(pan_date or start_date),  # 派生盘纪元随自己的时刻
                             "time": pan_time or start_time or "00:00:00",
                             "agent_confirmed_settings": True,
                             "clarification_notes": f"{tool_name} selected-moment sub-chart"})
        if tool_name == "qizhengzeri":
            # 展示盘跟随扫描口径（上游 QizhengZeriMain.buildFields :365-402 [挂载自检 F-37]）：罗计交点 / 月孛
            # 走 guolao 键名（perchart.applyGuolaoSiyu 读 guolaoNodeType/guolaoLilithType）；宿度制
            # su28Mode → doubingSu28（:390 `doubingSu28: Number(o.su28Mode)`，缺省 2 回归今宿）。
            base_payload["guolaoNodeType"] = scan_opts.get("nodeType", "mean")
            # 罗计南北随扫描口径（上游 zeriPageCalibre.qizhengWorkbenchToRecord：guolaoNodeMode = 扫描 nodeMode）
            base_payload["guolaoNodeMode"] = scan_opts.get("nodeMode", "northKetuSouthRahu")
            base_payload["guolaoLilithType"] = scan_opts.get("lilithType", "mean")
            base_payload["doubingSu28"] = int(scan_opts.get("su28Mode", 2))
        if tool_name == "indiazeri":
            # 展示盘跟随扫描口径（上游 IndiaZeriMain.buildFields :379-401）：工作台岁差制 → indiaAyanamsa，罗计交点 → indiaNodeType
            # （fieldsToParams 只在 'true' 时下发 nodeType）。分宫制 / 黄道是内嵌印占页自己的口径（缺省整宫 · 恒星黄道）：
            # 本工具继承来的西占 hsys / zodiacal / siderealAyanamsa 不带过去（印占后端在没有 indiaHsys 时会按印占表读 hsys）。
            for key in ("hsys", "zodiacal", "siderealAyanamsa", "explainAt"):
                base_payload.pop(key, None)
            base_payload["indiaAyanamsa"] = scan_opts.get("ayanamsa", "lahiri")
            if scan_opts.get("nodeType") == "true":
                base_payload["nodeType"] = "true"
        return base_payload

    def _aux_qizhengzeri_moira(self, payload: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
        """报告补算（reports/aux_charts.py）：七政择日页内嵌的七政页（GuoLaoChartMain，引擎锁星阙七政、盘式缺省 Moira）在选中
        时刻画 GuoLaoMoiraWheel —— 选中时刻那一盘的基底载荷交 `_aux_guolao_moira`（七政页本身同一套）。"""
        pan_moment, stored = data.get("pan_moment"), data.get("base")
        if not pan_moment or not isinstance(stored, dict):
            raise ValueError(bilingual("存档结果里没有选中时刻那一盘", "stored result has no selected-moment chart"))
        base_payload = self._zeri_backend_base_payload(
            "qizhengzeri", payload, pan_moment, self._zeri_backend_scan_options("qizhengzeri", payload)
        )
        return {**self._aux_guolao_moira(base_payload, stored), "moment": f"{pan_moment}"}

    def _zeri_backend_scan_options(self, tool_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        """后端扫描口径：页面出厂档 → 顶层 → options 依次覆盖（与 tianxing 同款双读，options 优先）。

        取值越界一律结构化报错，不交后端去静默回落（nodeType 写错会被后端当 mean、su28Mode 越界会 500）。
        """
        keys = self._ZERI_BACKEND_SCAN_KEYS.get(tool_name, ())
        options = payload.get("options") if isinstance(payload.get("options"), dict) else {}
        merged: dict[str, Any] = dict(self._ZERI_BACKEND_SCAN_DEFAULTS.get(tool_name, {}))
        if tool_name == "indiazeri" and payload.get("indiaAyanamsa") is not None:
            # 与 india_chart 同词表的 indiaAyanamsa 作 ayanamsa 的别名（上游印度择时页把扫描岁差回写
            # 显示盘的 indiaAyanamsa 字段，IndiaZeriMain.js:397 —— 两名同一值）；显式 ayanamsa 优先。
            merged["ayanamsa"] = payload["indiaAyanamsa"]
        if tool_name == "qizhengzeri" and payload.get("guolaoNodeMode") is not None:
            merged["nodeMode"] = payload["guolaoNodeMode"]   # 与七政页同名键作别名；显式 nodeMode 优先
        for source in (payload, options):
            for key in keys:
                if source.get(key) is not None:
                    merged[key] = source[key]
        if tool_name == "qizhengzeri":
            try:
                su28 = int(merged.get("su28Mode"))
            except (TypeError, ValueError):
                su28 = None
            if su28 not in (2, 3):
                raise ToolValidationError(
                    "七政择时的宿度制只支持 su28Mode=2（回归今宿，缺省）或 3（开禧宿度）。",
                    code="tool.qizhengzeri_bad_su28mode",
                    details={"su28Mode": merged.get("su28Mode"), "allowed": [2, 3],
                             "why": "后端 QizhengScanContext 只实现这两档（qizheng_election_scan.py:74-76）。"},
                )
            merged["su28Mode"] = su28
            if merged.get("nodeMode") not in ("northKetuSouthRahu", "northRahuSouthKetu"):
                raise ToolValidationError(
                    bilingual("七政择时的罗计南北 nodeMode 只接受 northKetuSouthRahu（北计南罗，缺省）或 northRahuSouthKetu（北罗南计）。",
                              "qizhengzeri nodeMode takes northKetuSouthRahu (default) or northRahuSouthKetu."),
                    code="tool.qizhengzeri_bad_nodemode",
                    details={"nodeMode": merged.get("nodeMode"), "allowed": ["northKetuSouthRahu", "northRahuSouthKetu"]},
                )
        for key in ("nodeType", "lilithType"):
            if key not in merged:
                continue
            value = str(merged[key]).strip().lower()
            if value not in ("mean", "true"):
                raise ToolValidationError(
                    f"{tool_name} 的 {key} 只接受 mean（平，缺省）或 true（真）。",
                    code=tool_code(tool_name, f"bad_{key.lower()}"),
                    details={key: merged[key], "allowed": ["mean", "true"]},
                )
            merged[key] = value
        return merged

    def _india_natal_moon(self, payload: dict[str, Any]) -> dict[str, Any] | None:
        """印度择日「用事人本命」只用月宿 / 月座：给的是出生日期时间，就按本次扫描的岁差起一张印度盘取这两项。"""
        natal = payload.get("natal")
        if not isinstance(natal, dict) or not natal.get("date"):
            return natal if isinstance(natal, dict) else None
        birth = {**{k: payload[k] for k in ("zone", "lat", "lon", "gpsLat", "gpsLon") if payload.get(k) is not None}, "time": "12:00:00",
                 **{k: v for k, v in natal.items() if v is not None},
                 "indiaAyanamsa": self._zeri_backend_scan_options("indiazeri", payload)["ayanamsa"]}
        chart = self._call_remote("/india/chart", _india_chart_remote_payload(birth))
        moon = next(o for o in chart["chart"]["objects"] if o.get("id") == "Moon")
        return {"moonNak": chart["jyotish"]["panchanga"]["nakshatra"]["index"], "moonSign": LIST_SIGNS.index(moon["sign"]) + 1}

    def _run_zeri_backend_tool(self, tool_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        spec = self._ZERI_BACKEND_TOOLS[tool_name]
        label = spec["label"]
        start_date, start_time, end_date, end_time = self._tianxing_window(payload)
        if not start_date or not end_date:
            raise ToolValidationError(
                f"{label}需要搜索时间窗（startDate/endDate）。",
                code=tool_code(tool_name, "missing_window"),
                details={"startDate": start_date, "endDate": end_date},
            )
        conditions = payload.get("conditions")
        if not conditions:
            raise ToolValidationError(
                f"{label}需要择时条件树（conditions）。",
                code=tool_code(tool_name, "missing_conditions"),
                details={"hint": "条件类键与参数见本工具的 agent_guidance。"},
            )
        max_span = _clamped_max_span(payload, self._ZERI_BACKEND_MAX_SPAN_DAYS)
        _require_sane_window(start_date, end_date, max_span=max_span, tool=tool_name)

        # 🔴 后端吃的是**编译树**，不是 UI 树。直接发 UI 树的后果不是报「形状不对」，而是
        # `unknown condition type: None`——它按编译树的键去读 type，读到 None。这与
        # zeriScan.js 里那条注释是同一个坑，只不过发生在 HTTP 边界上。tianxing 一直是先 compile
        # 再发（service.py:7126），此处照办；本地先编译还能把条件错误挡在一次远端往返之前。
        compile_result = self.js_client.run(
            "zeri_scan_remote", {"technique": tool_name, "action": "compile", "tree": conditions, "natal": self._india_natal_moon(payload),
                                 "options": payload.get("options") or {}, "given_options": list(payload.get("options") or {}),
                                 "also_options": [*_ELECTIONSCAN_OPTION_KEYS, *self._ZERI_BACKEND_SCAN_KEYS[tool_name]]}
        )
        compile_data = compile_result.get("data") or {}
        if not compile_data.get("ok"):
            error = compile_data.get("error") or {}
            raise self._compile_error(tool_name, label, error, types_path=spec["conditiontypes"],
                                      window={k: payload.get(k) for k in ("startDate", "endDate", "natal", "options")})
        compiled = compile_data.get("compiled")
        _note_reading(label, compile_data)

        cfg = {"startDate": start_date, "startTime": start_time, "endDate": end_date, "endTime": end_time}
        base_request: dict[str, Any] = {
            **cfg,
            "zone": _electionscan_zone(payload.get("zone")),
            "ad": 1,  # 窗口日期自带纪元（见 tianxing 同处说明）；命主的 ad 不读窗口
            "conditions": compiled,
            "precision": "second",
        }
        if compile_data.get("natal"):
            base_request["natal"] = compile_data["natal"]
        for key in ("lat", "lon", "gpsLat", "gpsLon", "pos", "hsys", "zodiacal", "siderealAyanamsa", "height"):
            if payload.get(key) is not None:
                base_request[key] = payload[key]
        base_request.update(_electionscan_options(payload))
        base_request.update(_electionscan_options(payload.get("options")))
        # 后端扫描上下文**实读**的口径键（与上游宿主 buildScanPayload 同键同缺省）。此前 skill 发的是
        # indiaAyanamsa（IndiaScanContext 不读 → 印度择时恒按 Lahiri）与 ayanamsaDeg/indiaHsys（两个扫描都不读），
        # 七政三键一个不发、options 白名单也滤掉了它们 —— 口径看似可调，搜索结果从不变。
        scan_opts = self._zeri_backend_scan_options(tool_name, payload)
        base_request.update(scan_opts)

        scan = self._zeri_backend_scan(tool_name, label, spec["scan"], cfg, base_request)
        intervals, truncated = scan["intervals"], scan["truncated"]

        # [Q-453] 命中清单前 N 行附判读树：服务端判读，上游宿主扫描后预取（QizhengZeriMain.js:327-340 /
        # IndiaZeriMain.js:295-308），builder 经 explainAt 按行序读缓存。
        _note_open_ends(intervals)
        explains = self._zeri_prefetch_explains(spec["explain"], base_request, intervals, payload, label)
        extra = self.js_client.run(
            "zeri_scan_remote",
            {"technique": tool_name, "action": "snapshot",
             "cfg": {**cfg, **{k: payload.get(k) for k in ("pos", "hsys", "zodiacal", "siderealAyanamsa",
                                                           "gpsLon", "gpsLat") if payload.get(k) is not None}},
             "geo": {k: payload.get(k) for k in ("zone", "lat", "lon", "gpsLat", "gpsLon", "pos")
                     if payload.get(k) is not None},
             "tree": conditions, "results": intervals, "truncated": truncated,
             "explains": explains, **_zeri_snapshot_row_opts(payload)},
        )
        extra_text = extra.get("snapshot_text")

        base_text = None
        base: dict[str, Any] = {}
        if spec["base_tool"]:
            pan_moment = intervals[0].get("pick") if intervals else f"{start_date} {start_time}"
            base_payload = self._zeri_backend_base_payload(tool_name, payload, pan_moment, scan_opts)
            base_env = self.run_tool(spec["base_tool"], base_payload, save_result=False, gate="checked")
            if base_env.ok and isinstance(base_env.data, dict):
                base = base_env.data
                base_text = base.get("snapshot_text")
            else:
                # 命中区间照常交付，但展示盘缺席必须可见。
                base_err = base_env.error
                _degrade("%s 展示盘（%s）铸盘失败：%s", tool_name, spec["base_tool"],
                         (base_err.message if base_err else "") or "未知错误")
        else:
            pan_moment = intervals[0].get("pick") if intervals else f"{start_date} {start_time}"

        explain, moment_text = None, ""
        if payload.get("explainAt"):
            explain, moment_text = self._zeri_backend_moment(tool_name, label, spec["explain"], payload, base_request, conditions)

        snapshot_text = "\n\n".join(
            part.strip() for part in (base_text, extra_text, moment_text) if isinstance(part, str) and part.strip()
        ) or None
        return {
            "pan_moment": pan_moment,
            "base": base or None,
            **({"explain": explain} if explain else {}),
            "intervals": intervals,
            "hit_count": len(intervals),
            "truncated": truncated,
            "stats": scan["stats"],
            "compiled_conditions": compiled,
            # 算权如实披露：判定与区间搜索都在后端 astropy（swisseph 直连），不是本地重算。
            "compute_sources": {"scan": f"astropy{spec['scan']}", "pan": spec["base_tool"] or "none"},
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique=tool_name, snapshot_text=snapshot_text),
        }
