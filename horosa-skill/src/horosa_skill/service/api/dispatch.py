"""跨技法 API（DispatchAPI）：hecan 合参、决策层各面（路由 / 性别 / 占类 / 忠实度）、dispatch。"""
from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from horosa_skill import __version__
from horosa_skill import profiles as birth_profiles
from horosa_skill.agent_guidance import build_validation_recovery
from horosa_skill.agent_guidance.base import GATE_FAILURE_CODE
from horosa_skill.decisions.layer import decision_records
from horosa_skill.decisions.redact import build_meta_state
from horosa_skill.decisions.surfaces.extract import (
    build_gender_question,
    gender_candidates,
    resolve_gender,
)
from horosa_skill.decisions.surfaces.faithfulness import (
    build_opinion_questions,
    build_opinion_state,
    summarize_opinion,
)
from horosa_skill.decisions.surfaces.routing import (
    build_routing_questions,
    resolve_routing,
)
from horosa_skill.decisions.surfaces.zhancat import build_zhan_question, resolve_zhan
from horosa_skill.engine import dispatch_plan, intents
from horosa_skill.engine.lookup_question import asks_meaning
from horosa_skill.engine.registry import TOOL_DEFINITIONS, resolve_tool_name
from horosa_skill.engine.router import route
from horosa_skill.errors import (
    DispatchResolutionError,
    HorosaSkillError,
    ToolValidationError,
    bilingual,
    lift_failures,
    one_error_per_field,
    validation_errors,
)
from horosa_skill.input_normalization import normalize_request_payload
from horosa_skill.knowledge import classics
from horosa_skill.knowledge import search as knowledge_search
from horosa_skill.reports.technique_card import build_technique_report
from horosa_skill.schemas.common import DispatchEnvelope, ErrorInfo, ToolEnvelope
from horosa_skill.schemas.tools import DispatchInput, HecanInput
from horosa_skill.service._context import (
    _degrade,
    logger,
    _memory_save_failed,
    _progress_tick,
    _RUN_QUERY_TEXT,
)
from horosa_skill.service.envelope import (
    _build_dispatch_export_contract,
    _extract_entities,
)

HECAN_SCHEMA = "horosa.skill.hecan.v1"


_DEGRADED_MARKERS = ("降级", "缺段", "不完整", "失败", "不可用", "超时", "degrad", "missing", "unavailable", "failed", "timeout")
_PLACE_MARKERS = ("地名", "地点", "坐标", "place", "城市库")


def _tool_notes_line(results: dict[str, ToolEnvelope]) -> str | None:
    """各技法 warnings 按类汇总（v0.49 前任何一条说明——连「地名已解析为某城」——都被说成「降级/缺段」）。"""
    parts: list[str] = []
    for name, result in results.items():
        if not result.ok or not result.warnings:
            continue
        kinds = {"degraded": 0, "place": 0, "note": 0}
        for warning in result.warnings:
            text = str(warning).lower()
            if any(marker in text for marker in _DEGRADED_MARKERS):
                kinds["degraded"] += 1
            elif any(marker in text for marker in _PLACE_MARKERS):
                kinds["place"] += 1
            else:
                kinds["note"] += 1
        labels = [label for key, label in (("degraded", "降级 / 缺段"), ("place", "地点解析"), ("note", "其他说明")) if kinds[key]]
        counts = [kinds[key] for key in ("degraded", "place", "note") if kinds[key]]
        parts.append(f"{name}：" + "、".join(f"{label} {count} 条" for label, count in zip(labels, counts)))
    if not parts:
        return None
    return "技法结果附带说明 — " + "；".join(parts) + "（原文见 results.<tool>.warnings；降级 / 缺段须如实转述）。"


def _child_failure(tool_name: str, payload: dict[str, Any], exc: ToolValidationError) -> ToolEnvelope:
    details = dict(exc.details or {})
    return ToolEnvelope(
        ok=False,
        tool=tool_name,
        version=__version__,
        input_normalized=payload,
        summary=[f"{tool_name} 的载荷不合法，没有起盘（{exc.code}）。"],
        error=ErrorInfo(code=exc.code, message=str(exc), details=details),
        code=exc.code,
        message=str(exc),
        details=details,
    )


def _validated(model: Any, payload: dict[str, Any]) -> Any:
    """校验 dispatch / hecan 的入参；严格校验不过（数字经纬度、数字时区）才归一化重来。

    MCP 面先归一化，CLI 直调这里，同一份载荷曾一边能跑一边被拒。合法载荷不动：每个技法在 run_tool 里本来就会归一化，
    这里全量归一化不改结果，只会改掉成功命令回显的 `normalized_inputs`。两次都不过时抛第二次的 ValidationError。
    """
    try:
        return model.model_validate(payload)
    except ValidationError:
        return model.model_validate(normalize_request_payload(payload))


class DispatchAPI:
    def hecan(self, payload: dict[str, Any], *, include_results: bool = False, gate: str | None = None) -> dict[str, Any]:
        """合参（v0.28.0 B3；v0.50.0 深审重做）：一问多技法交叉印证。

        传统方法论（三式互参、八字紫微互证）+ orchestrator-workers 编排：显式 `tools`（技法名与此前运行的 run_id 可混写，
        run_id 复用存档结果、不重算）或按问题领域缺省配一对（engine/hecan_select.py）→ 新算的技法在合参自己的 run / group 里起盘
        （复用 dispatch 全部载荷管线：时间角色、原话与偏好转发；澄清闸在表面入口过）→ 产出**合参模板**
        （service/hecan_template.py）：逐技法正文节选 + 口径一致性 + ai_fillable 综合槽；少于两个技法算成即明说「不是交叉印证」。
        合参结果本身存成该 run 的 `hecan_result` 产物（child_runs 列出每个技法的 run_id），memory_show 打开它时带上子结果。

        `include_results=True`（MCP 面）：另附 `results.<tool>` = 各技法的完整信封，由 MCP 的阅读视图逐个整形成正文。CLI 不传。
        """
        from horosa_skill.engine import hecan_select
        from horosa_skill.service import hecan_template as tpl
        from horosa_skill.service.api import gate as _gate

        with self.tracer.span(
            workflow_name="hecan.run",
            metadata={"entrypoint": "hecan", "payload": payload},
        ) as trace:
            # 命主档案（birth.profile / subject.profile / subject.inner|outer.profile）先并进来才过得了校验；交给 dispatch 前摘回去，
            # 由 dispatch → run_tool 按选中的技法重新并、记出处。认不出的档案名在这里就拒。
            payload, profile_uses = birth_profiles.expand_dispatch_payload(self.profiles, payload)
            _gate.enforce("hecan", payload, gate)   # service 层也判闸（入口已过闸的传 gate="checked"）
            try:
                # 地名在校验之前换成坐标（birth / context / subject 里的 place；有歧义即结构化拒绝）。
                request = _validated(HecanInput, self.resolve_place_fields(payload, tool_name="hecan"))
            except ValidationError as exc:
                errors = one_error_per_field(validation_errors(exc))
                raise ToolValidationError(
                    "Invalid payload for horosa_hecan.",
                    code="hecan.invalid_payload",
                    details={
                        "errors": errors,
                        "agent_recovery": build_validation_recovery(
                            operation_name="horosa_hecan", tool_name="hecan", errors=errors
                        ),
                    },
                ) from exc

            max_tools = max(1, min(int(request.max_tools or 5), 8))
            names, run_ids = hecan_select.split_tools(request.tools)
            names = [resolve_tool_name(name) or name for name in names]
            reused = self._hecan_reused_results(run_ids)
            selection_warnings: list[str] = []
            if not names and not run_ids:
                try:
                    selection = hecan_select.select(request, max_tools=max_tools)
                except DispatchResolutionError as exc:
                    return self._hecan_refusal(request, trace, code=exc.code, message=str(exc), details=exc.details)
                names, selection_warnings = selection.tools, list(selection.warnings)
            reused_names = [name for name, _run, _envelope in reused]
            fresh = [name for name in names if name not in reused_names]
            # 上限按「复用 + 新算」一起数；复用的排前（用户点名要沿用的结果不该被截掉）。
            fresh = fresh[: max(0, max_tools - len(reused))]
            reused = reused[:max_tools]
            selection_warnings.extend(self._hecan_reuse_mismatch(request, reused))

            hecan_run_id: str | None = None
            group_id = self.tracer.new_group_id()
            if request.save_result:
                try:
                    hecan_run_id = self.store.create_run(
                        entrypoint="hecan", query_text=request.query, subject=request.model_dump(exclude_none=True), group_id=group_id,
                    )
                except Exception as exc:  # noqa: BLE001 - 存档是旁路
                    selection_warnings.append(_memory_save_failed(exc))

            fresh_results: dict[str, ToolEnvelope] = {}
            dispatch_warnings: list[str] = []
            if fresh:
                dispatch_payload = birth_profiles.restore_dispatch_refs(request.model_dump(exclude_none=True), profile_uses)
                dispatch_payload.pop("tools", None)
                dispatch_payload.pop("max_tools", None)
                envelope = self.dispatch(dispatch_payload, preselected_tools=fresh, run_id=hecan_run_id, group_id=group_id, gate="checked")
                if not envelope.ok and not envelope.results:
                    # 载荷规划缺事实（起课时刻、第二个人……）：原样透出（含 agent_recovery），不包一层假成功。
                    return self._hecan_refusal(request, trace, code=envelope.code, message=envelope.message, details=envelope.details,
                                               error=envelope.error.model_dump(mode="json") if envelope.error else None,
                                               group_id=envelope.group_id)
                fresh_results = {name: envelope.results[name] for name in envelope.selected_tools if name in envelope.results}
                dispatch_warnings = list(envelope.warnings)

            selected = [*reused_names, *[name for name in fresh if name in fresh_results]]
            envelopes: dict[str, dict[str, Any]] = {name: env for name, _run, env in reused}
            envelopes.update({name: result.model_dump(mode="json") for name, result in fresh_results.items()})
            child_runs = [{"tool": name, "run_id": run, "reused": True} for name, run, _env in reused]
            child_runs += [{"tool": name, "run_id": hecan_run_id, "reused": False} for name in fresh if name in fresh_results]
            run_of = {row["tool"]: row["run_id"] for row in child_runs}
            intent_key, focus = tpl.focus_for(request.query)
            requested = tuple(str(name).strip() for name in (request.evidence_sections or []) if str(name).strip())
            techniques = [
                tpl.technique_row(name, envelopes[name], run_id=run_of.get(name), reused=name in reused_names, focus=focus, requested=requested)
                for name in selected
            ]
            cards = [card for name in selected
                     if isinstance(card := (envelopes[name].get("data") or {}).get("technique_card"), dict)]
            succeeded = [row["tool"] for row in techniques if row["ok"]]
            failed = [row["tool"] for row in techniques if not row["ok"]]
            systems = {name: tpl.systems_of(name, envelopes[name]) for name in succeeded}
            cross_validation = sum(len(names) for names in systems.values()) >= tpl.MIN_TECHNIQUES
            if cards and cross_validation:
                consistency = build_technique_report(cards=cards, scope="group", scope_id=group_id)["consistency"]
            else:
                consistency = {"setting_conflicts": [], "export_contract_unclean": [], "compute_mismatched": [], "all_clear": None}
            warnings = [*selection_warnings, *dispatch_warnings]
            if not cross_validation:
                warnings.append(tpl.not_cross_validated_warning(succeeded))

            template: dict[str, Any] = {
                "ok": True,
                "schema": tpl.HECAN_SCHEMA,
                "question": request.query,
                "selected_tools": selected,
                "cross_validation": cross_validation,
                "techniques": techniques,
                "child_runs": child_runs,
                "consistency": consistency,
                "synthesis_contract": {
                    "instructions": tpl.instructions(),
                    "ai_fillable": {
                        "cross_validation": [
                            {"tool": row["tool"], "label": system if len(systems[row["tool"]]) > 1 else (row["technique"] or {}).get("label"),
                             "conclusion": "", "evidence_lines": []}
                            for row in techniques if row["ok"] for system in systems[row["tool"]]
                        ],
                        "convergence": "",
                        "divergence": "",
                        "final_answer": "",
                    },
                },
                "memory_ref": None,
                "summary": tpl.summary_lines(selected, reused=reused_names, cross_validation=cross_validation, failed=failed),
                "warnings": warnings,
                "trace_id": trace["trace_id"],
                "group_id": group_id,
            }
            if hecan_run_id is not None:
                try:
                    ref = self.store.record_facade_result(
                        run_id=hecan_run_id, payload=template, tool_name="horosa_hecan", kind="hecan_result",
                        trace_id=trace["trace_id"], group_id=group_id,
                    )
                    template["memory_ref"] = ref.model_dump(mode="json")
                except Exception as exc:  # noqa: BLE001 - 存档是旁路
                    template["warnings"].append(_memory_save_failed(exc))
            if include_results:
                template["results"] = {name: envelopes[name] for name in selected}
                template = tpl.results_view_without_duplicates(template)
            trace["success"] = True
            trace["selected_tools"] = selected
            trace["run_id"] = hecan_run_id
            return template

    def _hecan_refusal(self, request: Any, trace: dict[str, Any], *, code: str | None, message: str | None,
                       details: dict[str, Any] | None, error: dict[str, Any] | None = None, group_id: str | None = None) -> dict[str, Any]:
        """路由 / 载荷规划拒绝：原样透出（含 agent_recovery），不包一层假成功。"""
        return {
            "ok": False,
            "schema": HECAN_SCHEMA,
            "question": request.query,
            "error": error or {"code": code, "message": message, "details": details},
            "code": code,
            "message": message,
            "details": details,
            "trace_id": trace["trace_id"],
            "group_id": group_id,
        }

    def _hecan_reused_results(self, run_ids: list[str]) -> list[tuple[str, str, dict[str, Any]]]:
        """`tools` 里的 run_id → (技法名, run_id, 存档里的技法信封)。一个 run 里有几个技法结果（dispatch / 合参）就都取。"""
        out: list[tuple[str, str, dict[str, Any]]] = []
        for run_id in run_ids:
            rows = self.store.query_runs(run_id=run_id, limit=1, include_payload=True)
            if not rows:
                raise ToolValidationError(
                    bilingual(f"tools 里的 run_id 没有这条记录：{run_id}。", f"No stored run for the run_id in tools: {run_id}."),
                    code="memory.run.not_found",
                    details={"run_id": run_id, "field": "tools"},
                )
            found = [
                (str(artifact.get("tool_name")), run_id, artifact["payload"])
                for artifact in rows[0].get("artifacts") or []
                if artifact.get("kind") == "tool_result" and isinstance(artifact.get("payload"), dict) and artifact["payload"].get("ok")
            ]
            if not found:
                raise ToolValidationError(
                    bilingual(
                        f"run {run_id} 里没有算成的技法结果（只有报告 / 调度记录，或技法失败了），不能拿来合参；换一个 run_id，或写技法名重新起盘。",
                        f"Run {run_id} holds no successful technique result (only reports / a dispatch record, or the technique failed); "
                        "use another run_id or name the technique to compute it.",
                    ),
                    code="hecan.run_not_reusable",
                    details={"run_id": run_id, "field": "tools",
                             "artifact_kinds": sorted({str(a.get("kind")) for a in rows[0].get("artifacts") or []})},
                )
            for item in found:
                if item[0] not in [name for name, _run, _env in out]:
                    out.append(item)
        return out

    @staticmethod
    def _hecan_reuse_mismatch(request: Any, reused: list[tuple[str, str, dict[str, Any]]]) -> list[str]:
        """复用的本命类结果与这次给的出生数据不是同一个时刻 → 提醒（可能是另一个人的盘）。"""
        birth = request.birth or (request.subject.birth if request.subject else None)
        if birth is None or not reused:
            return []
        given = birth.model_dump(exclude_none=True)
        notes: list[str] = []
        for name, run_id, envelope in reused:
            stored = envelope.get("input_normalized") if isinstance(envelope.get("input_normalized"), dict) else {}
            if dispatch_plan.time_role(name) not in (dispatch_plan.NATAL, dispatch_plan.NATAL_TARGET, dispatch_plan.NATAL_MOMENT):
                continue
            diff = [key for key in ("date", "time") if key in given and key in stored and str(given[key]) != str(stored[key])]
            if diff:
                notes.append(bilingual(
                    f"复用的 {name}（run {run_id}）出生{'/'.join(diff)}与这次给的不同（{', '.join(f'{k}: {stored[k]} ≠ {given[k]}' for k in diff)}）——"
                    "可能不是同一个人或同一张盘，先与用户确认。",
                    f"The reused {name} (run {run_id}) has a different birth {'/'.join(diff)} from this request "
                    f"({', '.join(f'{k}: {stored[k]} != {given[k]}' for k in diff)}); it may be another person or chart, confirm with the user.",
                ))
        return notes

    # ---- 可选云端决策层：三个面的采纳逻辑都在这里，代码持有权限、模型只供证据 ----
    def _decision_layer_view(self, records: list[dict[str, Any]]) -> dict[str, Any] | None:
        layer = self.decision_layer
        if layer is None:
            return None
        return {**layer.summary(), "records": list(records)}

    @staticmethod
    def _decision_guard(surface: str, fallback: Any, fn: Any) -> Any:
        """决策层的任何异常（问题规格、解析、编排 bug）都不许拖垮技法/调度：降级可见，返回确定性结果。

        `layer.ask` 只包住 provider；问题构造与采纳逻辑在它外面——v0.39.0 开发期一次 QuestionSpecError
        曾把整个 liureng_gods 打成 tool.internal_error，正是这一层要堵的形状。
        """
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - 决策层是可选增强，失败只能降级
            logger.debug("decision surface %s failed", surface, exc_info=True)
            _degrade("决策层（%s 面）内部错误 %s，已回落确定性路径。", surface, exc.__class__.__name__)
            return fallback

    def _attach_classics(self, error: DispatchResolutionError, query: str) -> bool:
        """「三命通会怎么讲七杀」「古籍里怎么说空亡」：带上典籍原文的前几段。没直接说古籍的，引擎开着且点名了一本有的书才算。"""
        try:
            if not classics.asked_for(query) and not (
                self.chart_client.probe("/healthz") and classics.books_named(classics.catalog(self._call_remote), query)[0]
            ):
                return False
        except HorosaSkillError as exc:   # 只是在认书名：书库没答就当没点名，照常让用户选技法
            logger.info("classics titles not checked: %s", exc)
            return False
        found = classics.aside(self._call_remote, query)
        error.details["classics"] = found
        if not found["matches"]:
            return False
        error.details["hint"] = bilingual(
            "这句话在问古籍：按 details.classics.matches 的原文回答，写明书名与卷次；更多用 horosa_knowledge_search(query, domain=\"classics\")，整卷用 horosa_knowledge_read(read)。",
            "The request asks what a classic text says: answer from details.classics.matches and cite book and chapter. More: horosa_knowledge_search with "
            "domain=\"classics\"; whole chapters: horosa_knowledge_read with the match's read object.",
        )
        error.details["agent_recovery"] = {
            "must_ask_user": False, "kind": "knowledge", "reason": "classics_question", "next_action": "answer_from_classics_passages",
        }
        return True

    def _attach_term_passages(self, error: DispatchResolutionError, query: str) -> None:
        """问的是名词解释（「什么是空亡」）而不是起盘：带上知识库里的段落。以前只列几种排盘让用户挑，模型只好凭记忆讲。"""
        if self._attach_classics(error, query) or not asks_meaning(query):
            return
        found = knowledge_search.search_all(self.settings, {"query": query, "limit": 3})
        if not found["matches"]:
            return
        error.details["knowledge"] = {
            key: found[key] for key in ("query", "expanded_query", "total_matched", "untrusted_notice", "matches") if key in found
        }
        error.details["hint"] = bilingual(
            "这句话在问名词的意思：按 details.knowledge.matches 里的段落回答并注明出处，全文用 horosa_knowledge_read(read) 取；要排盘再从 candidates 里选。",
            "The request asks what a term means: answer from details.knowledge.matches and cite it (full text: horosa_knowledge_read with the match's read "
            "object). Pick from candidates only if a chart is wanted.",
        )
        error.details["agent_recovery"] = {
            "must_ask_user": False, "kind": "knowledge", "reason": "term_question", "next_action": "answer_from_knowledge_passages",
        }

    def _decide_routing(
        self,
        request: DispatchInput,
        deterministic: list[str],
        error: DispatchResolutionError | None,
    ) -> list[str]:
        return self._decision_guard("dispatch", deterministic, lambda: self._decide_routing_inner(request, deterministic, error))

    def _decide_routing_inner(
        self,
        request: DispatchInput,
        deterministic: list[str],
        error: DispatchResolutionError | None,
    ) -> list[str]:
        """S1：两级 Choice。确定性路由命中 → 只记一致性；无解且 enforce 且 conf≥τ → 采纳兜底；其余原样。"""
        layer = self.decision_layer
        if layer is None or not layer.policy.surface_enabled("dispatch"):
            return deterministic
        if error is None and layer.effective_mode("dispatch")[0] == "enforce":
            # 确定性路由命中时决策层的答案永远不会被采纳；只有影子模式要拿它做一致性对照。enforce 下不发这次请求
            # （每次约 18.5 KB 的问题规格出本机，换来一条注定 adopted=false 的记录）。
            return deterministic
        state, redaction = build_meta_state(request.query, private_terms=self._private_terms())
        outcome = layer.ask(
            "dispatch",
            state=state,
            questions=build_routing_questions(),
            redaction=redaction,
            intent="route a natural-language request to one technique tool",
        )
        if not outcome.ok or outcome.answers is None:
            return deterministic
        decision = resolve_routing(outcome.answers.answers, tau=outcome.tau)
        info = {**decision.as_dict(), "deterministic": list(deterministic), "agree": bool(deterministic) and decision.tool in deterministic}
        if error is None:
            layer.finalize(outcome, adopted=False, reason="deterministic router matched; recorded for shadow comparison", decision=info)
            return deterministic
        if outcome.enforced and decision.tool:
            layer.finalize(outcome, adopted=True, reason="deterministic router had no match; decision-layer fallback", decision=info)
            return [decision.tool]
        layer.finalize(outcome, adopted=False, reason=("shadow" if not outcome.enforced else decision.reason), decision=info)
        return deterministic

    def _private_terms(self) -> list[str]:
        """决策层脱敏用的本机专有词：命主档案名 / 别名 / 地点标签（读不了档案库就抛，_decision_guard 关闭式回落确定性路径、不发请求）。"""
        return self.profiles.private_terms()

    @staticmethod
    def _tool_asks_gender(tool_name: str) -> bool:
        from horosa_skill.agent_guidance import TOOL_GUIDANCE

        policy = TOOL_GUIDANCE.get(tool_name) or {}
        for item in policy.get("ask_if_missing") or []:
            fields = [part.strip() for part in str((item or {}).get("field") or "").split("/")]
            if "gender" in fields:
                return True
        return False

    def _decide_gender(
        self,
        request: DispatchInput,
        tool_name: str,
        payload: dict[str, Any],
        shared: dict[str, Any],
    ) -> None:
        self._decision_guard("extract", None, lambda: self._decide_gender_inner(request, tool_name, payload, shared))

    def _decide_gender_inner(
        self,
        request: DispatchInput,
        tool_name: str,
        payload: dict[str, Any],
        shared: dict[str, Any],
    ) -> None:
        """S2：只在工具会问性别、载荷没给、原话有性别词表命中时才问一次（同一 dispatch 共享一次调用）。"""
        layer = self.decision_layer
        if layer is None or not layer.policy.surface_enabled("extract"):
            return
        if payload.get("gender") not in (None, "") or not self._tool_asks_gender(tool_name):
            return
        candidates = gender_candidates(request.query)
        if not candidates.any:
            return
        if "gender" not in shared:
            state, redaction = build_meta_state(request.query, private_terms=self._private_terms())
            shared["gender"] = layer.ask(
                "extract",
                state=state,
                questions={"subject_gender": build_gender_question()},
                redaction=redaction,
                intent="extract the chart subject's gender only when the request states it",
            )
        outcome = shared["gender"]
        if not outcome.ok or outcome.answers is None:
            return
        decision = resolve_gender(outcome.answers.answers.get("subject_gender"), candidates, tau=outcome.tau)
        info = {**decision.as_dict(), "tool": tool_name}
        if decision.value is not None and outcome.enforced:
            payload["gender"] = decision.value
            note = f"gender={decision.value}（决策层自用户原话抽取：{'/'.join(decision.evidence)}；conf {decision.confidence:.2f}）"
            existing = payload.get("clarification_notes")
            payload["clarification_notes"] = f"{existing}；{note}" if existing else note
            layer.finalize(outcome, adopted=True, reason="explicitly stated in the request (lexicon + Jev agree)", decision=info)
            return
        layer.finalize(outcome, adopted=False, reason=("shadow" if not outcome.enforced else decision.reason), decision=info)

    def faithfulness_opinion(self, report: dict[str, Any], export_text: str | None) -> dict[str, Any] | None:
        """S4（二档 snapshot 才开）：对确定性忠实性报告的每条 claim 追加只读的模型意见；不改 report 本身。"""
        return self._decision_guard("faithfulness", None, lambda: self._faithfulness_opinion_inner(report, export_text))

    def _faithfulness_opinion_inner(self, report: dict[str, Any], export_text: str | None) -> dict[str, Any] | None:
        layer = self.decision_layer
        if layer is None or not layer.policy.surface_enabled("faithfulness"):
            return None
        claims = [claim for claim in (report.get("claims") or []) if isinstance(claim, dict)]
        if not claims or not str(export_text or "").strip():
            return None
        questions = build_opinion_questions(claims)
        if not questions:
            return None
        outcome = layer.ask(
            "faithfulness",
            state=build_opinion_state(str(export_text)),
            questions=questions,
            intent="second opinion on whether each extracted claim is supported by the chart export",
        )
        if not outcome.ok or outcome.answers is None:
            return None
        summary = summarize_opinion(claims, outcome.answers.answers, tau=outcome.tau)
        layer.finalize(outcome, adopted=False, reason="read-only second opinion (never affects report.ok)", decision={"agreement_rate": summary["agreement_rate"], "n_judged": summary["n_judged"]})
        return {"provider": "typesafe_jev", "model": outcome.answers.model, "mode": outcome.mode, "tau": outcome.tau, "latency_ms": outcome.latency_ms, **summary}

    def _decide_zhan_category(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._decision_guard("zhancat", payload, lambda: self._decide_zhan_category_inner(payload))

    def _decide_zhan_category_inner(self, payload: dict[str, Any]) -> dict[str, Any]:
        """S3：六壬占断门类（闭集 + general）；分错只多一段向导、盘面不变，conf≥τ 即填。"""
        layer = self.decision_layer
        if layer is None or not layer.policy.surface_enabled("zhancat"):
            return payload
        if payload.get("zhanCategory"):
            return payload
        text = payload.get("question") or _RUN_QUERY_TEXT.get() or ""
        if not str(text).strip():
            return payload
        state, redaction = build_meta_state(str(text), private_terms=self._private_terms())
        outcome = layer.ask(
            "zhancat",
            state=state,
            questions={"zhan_category": build_zhan_question()},
            redaction=redaction,
            intent="classify the topic of a 大六壬 question",
        )
        if not outcome.ok or outcome.answers is None:
            return payload
        decision = resolve_zhan(outcome.answers.answers.get("zhan_category"), tau=outcome.tau)
        if decision.category is not None and outcome.enforced:
            layer.finalize(outcome, adopted=True, reason="topic classified above tau", decision=decision.as_dict())
            return {**payload, "zhanCategory": decision.category}
        layer.finalize(outcome, adopted=False, reason=("shadow" if not outcome.enforced else decision.reason), decision=decision.as_dict())
        return payload

    def dispatch(
        self,
        payload: dict[str, Any],
        *,
        evaluation_case_id: str | None = None,
        preselected_tools: list[str] | None = None,
        run_id: str | None = None,
        group_id: str | None = None,
        gate: str | None = None,
    ) -> DispatchEnvelope:
        """`run_id` / `group_id`（合参内部用）：子技法记进合参自己的 run 与 group，不另开一条。
        `gate`：缺省在 service 层判闸（审计 A-4，档案并进来之后判）；入口已过闸 / 合参内部传 "checked"。"""
        from horosa_skill.service.api import gate as _gate

        # 命主档案先并进来（只为过 DispatchInput 校验；认不出的档案名在这里就拒）。交给各技法前摘回去：run_tool 按那个技法重新并
        # （性别只进读性别的技法）、在技法卡记出处。
        payload, profile_uses = birth_profiles.expand_dispatch_payload(self.profiles, payload)
        _gate.enforce("dispatch", payload, gate)
        try:
            # 地名在校验之前换成坐标（birth / context / subject 里的 place；BirthInput 要 lat / lon / zone）。幂等：合参已解析过的原样过。
            request = _validated(DispatchInput, self.resolve_place_fields(payload, tool_name="dispatch"))
        except ValidationError as exc:
            errors = one_error_per_field(validation_errors(exc))
            raise ToolValidationError(
                "Invalid payload for horosa_dispatch.",
                code="dispatch.invalid_payload",
                details={
                    "errors": errors,
                    "agent_recovery": build_validation_recovery(
                        operation_name="horosa_dispatch",
                        tool_name="dispatch",
                        errors=errors,
                    ),
                },
            ) from exc

        routing_error: DispatchResolutionError | None = None
        routing_warnings: list[str] = []
        decision_records_out: list[dict[str, Any]] = []
        try:
            # 合参等上层可显式点名技法（跳过关键词路由）；未知名照常走 run_tool 的 tool.unknown。
            if preselected_tools:
                selected_tools = list(preselected_tools)
            else:
                routed = route(request)
                selected_tools, routing_warnings = list(routed.tools), list(routed.warnings)
        except DispatchResolutionError as exc:
            routing_error = exc
            selected_tools = []
        # 决策层 S1（可选，缺省关）：确定性路由是权威；只有它真·无解（没认出意图）时才可能采纳 Jev 的兜底，命中时只记一致性。
        # 「需要用户挑技法」「超出范围」「目录里没有」是确定性的回答，不许模型替用户选。
        routable_miss = routing_error is None or (
            routing_error.code == "dispatch.no_matching_tool" and (routing_error.details or {}).get("reason") != "not_in_catalogue"
        )
        if self.decision_layer is not None and not preselected_tools and routable_miss:
            with decision_records() as routing_records:
                selected_tools = self._decide_routing(request, selected_tools, routing_error)
            decision_records_out.extend(routing_records)
            if selected_tools:
                routing_error = None
        if routing_error is not None:
            exc = routing_error
            if exc.code == intents.CODE_NO_MATCH:
                self._attach_term_passages(exc, request.query)
            return DispatchEnvelope(
                ok=False,
                version=__version__,
                selected_tools=[],
                normalized_inputs={},
                results={},
                summary=[str(exc)],
                warnings=[],
                memory_ref=None,
                error=ErrorInfo(code=exc.code, message=str(exc), details=exc.details),
                code=exc.code,
                message=str(exc),
                details=exc.details,
                decision_layer=self._decision_layer_view(decision_records_out),
            )

        def birth_payload() -> tuple[dict[str, Any], birth_profiles.ProfileUse | None]:
            # exclude_unset：联合分支的缺省值不下发（见 dispatch_plan.inputs_from_request）。
            if request.birth is not None:
                return request.birth.model_dump(exclude_none=True, exclude_unset=True), birth_profiles.use_for(profile_uses, "birth")
            if request.subject and request.subject.birth is not None:
                return request.subject.birth.model_dump(exclude_none=True, exclude_unset=True), birth_profiles.use_for(profile_uses, "subject.birth")
            return {}, None

        expanded_birth, birth_use = birth_payload()
        # 交给技法的是「显式字段 + 档案名」：档案字段由 run_tool 按选中的技法重新并。

        def party(name: str) -> dict[str, Any] | None:
            model = getattr(request.subject, name, None) if request.subject else None
            if model is None:
                return None
            dumped = model.model_dump(exclude_none=True)
            return birth_profiles.restore_refs(dumped, birth_profiles.use_for(profile_uses, f"subject.{name}"))

        # 逐技法规划载荷（engine/dispatch_plan.py）：按时间角色取时刻，出生数据不顶替起课时刻；偏好与原话按技法声明转发。
        plan_inputs = dispatch_plan.inputs_from_request(
            request,
            birth_for_run=birth_profiles.restore_refs(expanded_birth, birth_use),
            inner=party("inner"),
            outer=party("outer"),
        )
        plans, plan_warnings = dispatch_plan.plan_all(selected_tools, plan_inputs)
        missing = dispatch_plan.missing_facts_recovery(plans)
        if missing is not None:
            # 缺的是只有用户知道的事实（起课时刻、第二个人、要推的年份……）：一个技法都不跑，一次问全。确认标记代替不了事实。
            details = {
                "missing_facts": missing["missing_facts"],
                "ask_if_missing": missing["ask_if_missing"],
                "selected_tools": selected_tools,
                "agent_recovery": missing,
            }
            message = bilingual(
                "缺少只有用户知道的信息：" + "；".join(f"{item['fact']}（{', '.join(item['fields'])}）" for item in missing["missing_facts"]),
                "Missing facts only the user knows: " + "; ".join(f"{item['fact']} ({', '.join(item['fields'])})" for item in missing["missing_facts"]),
            )
            return DispatchEnvelope(
                ok=False,
                version=__version__,
                selected_tools=selected_tools,
                normalized_inputs={plan.tool: plan.payload for plan in plans},
                results={},
                summary=[message],
                warnings=[*routing_warnings, *plan_warnings],
                time_basis={plan.tool: plan.time_basis for plan in plans if plan.time_basis},
                memory_ref=None,
                error=ErrorInfo(code=GATE_FAILURE_CODE, message=message, details=details),
                code=GATE_FAILURE_CODE,
                message=message,
                details=details,
                decision_layer=self._decision_layer_view(decision_records_out),
            )

        normalized_inputs: dict[str, dict[str, Any]] = {}
        results: dict[str, ToolEnvelope] = {}
        result_export_contracts: dict[str, dict[str, Any]] = {}
        dispatch_warnings: list[str] = [*routing_warnings, *plan_warnings]
        extraction_shared: dict[str, Any] = {}

        workflow_group_id = group_id or self.tracer.new_group_id()
        parent_run_id = run_id
        with self.tracer.span(
            workflow_name="dispatch.run",
            group_id=workflow_group_id,
            metadata={
                "entrypoint": "dispatch",
                "payload": request.model_dump(exclude_none=True),
                "query_text": request.query,
                "selected_tools": selected_tools,
                "evaluation_case_id": evaluation_case_id,
            },
        ) as trace:
            run_id = parent_run_id
            if request.save_result and run_id is None:
                try:
                    run_id = self.store.create_run(
                        entrypoint="dispatch",
                        query_text=request.query,
                        subject=request.model_dump(exclude_none=True),
                        group_id=trace["group_id"],
                    )
                except Exception as exc:  # noqa: BLE001 - 存档是旁路：开不了 run 也要把技法算完
                    dispatch_warnings.append(_memory_save_failed(exc))

            total_tools = len(selected_tools)
            for tool_index, plan in enumerate(plans, start=1):
                tool_name = plan.tool
                _progress_tick(tool_index - 1, total_tools, f"调度：{tool_name}（{tool_index}/{total_tools}）")
                payload_for_tool = plan.payload
                if birth_use is not None and birth_profiles.PROFILE_KEY in payload_for_tool and birth_profiles.owns_profile_key(
                    getattr(TOOL_DEFINITIONS.get(tool_name), "input_model", None)
                ):
                    # 自己声明了 `profile` 的技法（天文地占的传本流派）：档案名在那里不是档案名，直接给展开后的出生信息。
                    payload_for_tool = {**{k: v for k, v in expanded_birth.items() if k != birth_profiles.PROFILE_KEY},
                                        **{k: v for k, v in payload_for_tool.items() if k != birth_profiles.PROFILE_KEY}}
                # 决策层 S2（可选，缺省关）：只把原话里**明说**的性别变成「已提供」（词表 + Jev 双钥）。档案里存了性别就不问：
                # 那是用户存档时给的（显式），也省一次出本机的调用。
                if self.decision_layer is not None and not (birth_use is not None and "gender" in birth_use.stored):
                    with decision_records() as extract_records:
                        self._decide_gender(request, tool_name, payload_for_tool, extraction_shared)
                    decision_records_out.extend(extract_records)
                normalized_inputs[tool_name] = payload_for_tool
                try:
                    results[tool_name] = self.run_tool(
                        tool_name,
                        payload_for_tool,
                        save_result=request.save_result,
                        run_id=run_id,
                        query_text=request.query,
                        group_id=trace["group_id"],
                        evaluation_case_id=evaluation_case_id,
                        gate="checked",
                    )
                except ToolValidationError as exc:
                    # 决策层兜底选中的工具随后因缺参被拒时，调用方必须能看到「这个工具是谁选的」——否则一个
                    # 无匹配请求会以「huanglizeri 缺 startDate」的面目出现，而路由这一步的自陈全丢。
                    if decision_records_out and "decision_layer" not in exc.details:
                        exc.details["decision_layer"] = self._decision_layer_view(decision_records_out)
                    if total_tools == 1:
                        raise
                    # 多技法时一个技法的载荷不合法只记在它自己名下，其余照算（v0.50：载荷逐技法规划后，一个技法缺参不该拖垮整次调度）。
                    results[tool_name] = _child_failure(tool_name, payload_for_tool, exc)
                    continue
                result_export_contracts[tool_name] = _build_dispatch_export_contract(results[tool_name])
            _progress_tick(total_tools, total_tools, "调度：汇总结果")

            notes_line = _tool_notes_line(results)
            if notes_line:
                dispatch_warnings.append(notes_line)
            failed_children = [name for name, result in results.items() if not result.ok]
            summary = [f"horosa_dispatch 选择了 {len(selected_tools)} 个工具：{', '.join(selected_tools)}。"]
            if failed_children:
                summary.append(f"{len(failed_children)} 个技法没有算成：{', '.join(failed_children)}（见 results.<tool>.error）。")
            summary.extend(line for line in (dispatch_plan.basis_line(plan) for plan in plans) if line)
            summary.extend([line for result in results.values() for line in result.summary[:1]])

            envelope = DispatchEnvelope(
                ok=all(result.ok for result in results.values()),
                version=__version__,
                selected_tools=selected_tools,
                normalized_inputs=normalized_inputs,
                results=results,
                result_export_contracts=result_export_contracts,
                summary=summary[:8],
                warnings=dispatch_warnings,
                time_basis={plan.tool: plan.time_basis for plan in plans if plan.time_basis},
                memory_ref=None,
                error=None,
                trace_id=trace["trace_id"],
                group_id=trace["group_id"],
                decision_layer=self._decision_layer_view(decision_records_out),
            )
            # MCP-08（surface 批）：有技法失败时把码 / 消息 / 恢复说明抬到顶层（ok:false 必有 code、message、agent_recovery）。
            lifted = lift_failures({
                name: (result.code or (result.error.code if result.error else "tool.internal_error"),
                       result.message or (result.error.message if result.error else ""),
                       result.details if result.details is not None else (result.error.details if result.error else None))
                for name, result in results.items() if not result.ok
            })
            if lifted is not None:
                envelope.code, envelope.message, envelope.details = lifted
                envelope.error = ErrorInfo(code=lifted[0], message=lifted[1], details=lifted[2])

            if request.save_result and run_id is not None:
                try:
                    self.store.record_entities(run_id, _extract_entities(request.model_dump(exclude_none=True), request.query))
                    envelope.memory_ref = self.store.record_dispatch_result(
                        run_id=run_id,
                        payload=envelope.model_dump(mode="json"),
                        trace_id=trace["trace_id"],
                        group_id=trace["group_id"],
                    )
                    trace["run_id"] = run_id
                    trace["artifact_path"] = envelope.memory_ref.artifact_path if envelope.memory_ref else None
                except Exception as exc:  # noqa: BLE001 - 存档是旁路：写不进去不许丢掉已经算好的结果
                    envelope.memory_ref = None
                    envelope.warnings.append(_memory_save_failed(exc))

            trace["success"] = envelope.ok
            return envelope
