"""MCP 请求的入参：各家客户端的参数形状归一（request 字符串 / 平铺 / 嵌套）、按输入模型生成工具签名（数值字段放宽）、horosa_tool_run 的公共字段。"""
from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from inspect import Parameter, Signature
from typing import Annotated, Any

from pydantic import BaseModel, Field, ValidationError, WithJsonSchema

from horosa_skill.engine.registry import TOOL_DEFINITIONS
from horosa_skill.errors import ToolValidationError, bilingual
from horosa_skill.input_normalization import normalize_request_payload, tool_error_from_validation
from horosa_skill.profiles import carries_profile
from horosa_skill.surfaces.mcp_fields import TECHNIQUE_MODELS, tool_fields

# 一次工具调用里 `request` 与顶层参数的冲突说明：合并发生在工具函数体里，警告要等结果出门时才有地方放，
# 所以由 `HorosaMCPServer.call_tool` 开作用域、把这张表并进 warnings。
_REQUEST_NOTES: ContextVar[list[str] | None] = ContextVar("horosa_mcp_request_notes", default=None)
# 客户端发来的原始参数（v0.50.0）：SDK 按签名生成的 arg model 会在函数体之前丢掉未声明的顶层键（`place`、`name`、别名键、
# 嵌套 `birth`…）。`call_tool` 把原始参数放在这里，`_merge_mcp_arguments` 把签名之外的键接回来，交给归一化去认或报「未知参数」。
_RAW_ARGUMENTS: ContextVar[dict[str, Any] | None] = ContextVar("horosa_mcp_raw_arguments", default=None)
# 错误文案里的技法名：一个模型只服务一个技法时用它的名字（神数 14 支共用一个模型，写不出具体哪支就写「technique」）。
# 放进函数里算（v0.52.0）：原先模块级推导式里的 `names := …` 会泄漏成模块全局 `names`，值取决于 frozenset 按对象地址的遍历顺序；
# 最后一个碰上多技法共用的模型（推运 6 个 / 神数 11 个 / 星盘 3 个）时，技法普查把它当成一张登记表，Windows ARM lane 因此随机红（tests/test_no_leaked_walrus.py）。
def _single_tool_models() -> dict[type[BaseModel], str]:
    by_model: dict[type[BaseModel], list[str]] = {}
    for name, definition in TOOL_DEFINITIONS.items():
        by_model.setdefault(definition.input_model, []).append(name)
    return {model: names[0] for model, names in by_model.items() if len(names) == 1}


_MODEL_TOOL_NAMES = _single_tool_models()


@contextmanager
def request_conflict_scope(arguments: dict[str, Any] | None = None) -> Iterator[list[str]]:
    notes: list[str] = []
    token = _REQUEST_NOTES.set(notes)
    raw_token = _RAW_ARGUMENTS.set(dict(arguments) if isinstance(arguments, dict) else None)
    try:
        yield notes
    finally:
        _RAW_ARGUMENTS.reset(raw_token)
        _REQUEST_NOTES.reset(token)


def _normalize_mcp_request(raw_request: Any, model: type[BaseModel], *, tool_name: str | None = None) -> dict[str, Any]:
    body = _request_object(raw_request)
    try:
        normalized = model.model_validate(normalize_request_payload(body, model=model))
    except ValidationError as exc:
        if model not in TECHNIQUE_MODELS:
            raise
        # 技法模型：与 run_tool 同一份逐字段错误（每个字段一条恢复条目），不是整份闸门问卷。
        raise tool_error_from_validation(exc, tool_name=tool_name or _MODEL_TOOL_NAMES.get(model, "technique"), payload=body) from exc
    # dispatch / hecan：只交调用方给了的字段（审计 S-11）——`birth` 联合选中分支的缺省值（ad / byLon / hsys …）一旦在这里
    # 写成显式值，就一路下发给子技法，CLI 与 MCP 的 normalized_inputs 也不一样。service 会再校验一遍，缺省值由它补。
    return normalized.model_dump(exclude_none=True, exclude_unset=model.__name__ in _GIVEN_FIELDS_ONLY)


_GIVEN_FIELDS_ONLY = frozenset({"DispatchInput", "HecanInput"})


def _mcp_payload(raw_request: Any, model: type[BaseModel]) -> dict[str, Any]:
    """MCP 参数 → 交给 service 的载荷。带命主档案名的载荷**不在这一层校验**，原样交下去：

    这一层的 `model_dump` 会把模型缺省值写成显式值（ad=1、紫微 gender=true），档案里存的同名字段就被缺省值压掉了；
    run_tool / dispatch 先并档案、再归一化与校验（错误照样是带 agent_recovery 的 tool.invalid_payload）。

    技法模型（v0.50.0）：这一层只做校验（坏入参在这里就是结构化错误），交下去的是**原载荷**——run_tool 自己归一化，
    「东八区 → +08:00」这类解读说明才进得了结果的 warnings（归一化过的值再归一化一次不会再产生说明）。"""
    body = _request_object(raw_request)
    if carries_profile(body, model):
        return body
    validated = _normalize_mcp_request(body, model)
    return body if model in TECHNIQUE_MODELS else validated


_CONFIRMATION_FLAGS = ("agent_confirmed_settings", "defaults_accepted")


def precheck_arguments(gate: str | None, payload: Any) -> ToolValidationError | None:
    """闸门之前的两道检查（v0.50.0，`_gated_run` 第一步）：

    1. 确认位必须是 JSON 布尔：`"true"` / 1 / `"yes"` 以前会被闸门当成「没确认」反复追问，模型不知道错在哪（闸门读 `is True`）。
    2. 技法载荷的逐字段校验先于闸门：「东八区」读不懂、`zone=480`、`time=辰时` 这类错误直接回逐字段的恢复条目，
       不先走一轮「请确认设置」的问卷。带命主档案名的载荷跳过（档案并进来之后 run_tool 再校验）。"""
    if not isinstance(payload, dict):
        return None
    for key in _CONFIRMATION_FLAGS:
        value = payload.get(key)
        if value is not None and not isinstance(value, bool):
            return ToolValidationError(
                bilingual(f"`{key}` 必须是 JSON 布尔值 true（收到 {value!r}）：只在用户真的确认之后传 true。",
                          f"`{key}` must be the JSON boolean true (got {value!r}); pass true only after the user really confirmed."),
                code="tool.confirmation_flag_not_boolean",
                details={"field": key, "got": value if isinstance(value, (str, int, float)) else repr(value), "expected": "true", "example": True,
                         "agent_recovery": {"kind": "input", "must_ask_user": False, "reason": "invalid_field", "next_action": "fix_field_and_retry",
                                            "fix_fields": [{"field": key, "got": value if isinstance(value, (str, int, float)) else repr(value),
                                                            "expected": "JSON boolean true", "example": True}]}},
            )
    definition = TOOL_DEFINITIONS.get(gate or "")
    if definition is not None:
        model: Any = definition.input_model
    elif gate in ("dispatch", "hecan"):
        from horosa_skill.schemas.tools.facades import DispatchInput

        model = DispatchInput
    else:
        return None
    if carries_profile(payload, model):
        return None
    try:
        # dispatch / hecan：只判当事人位置上的字段（birth / subject / context），不按门面模型报「未知参数」。
        normalize_request_payload(payload, model=model if definition is not None else None, tool_name=gate if definition is not None else None)
    except ToolValidationError as exc:
        return exc
    return None


def gate_view_arguments(gate: str | None, payload: Any) -> Any:
    """闸门要看的载荷 = 执行时真正会用的载荷（别名改名、嵌套 `birth` / `subject` 提到顶层之后）。

    🔴 合并深审两批时踩到：闸门（agent_guidance.questions）只认规范字段名，入参批的别名 / 嵌套提升却在 run_tool 里才做，
    于是 `sex: "女"`、`{"birth": {...}}` 在闸门眼里是「没给性别」，一次本该通过的调用被要求再问用户。这里用同一个归一化
    （不抛、不留解读说明——说明由 run_tool 那一次产出）给闸门一份视图；读不懂的值已由 precheck_arguments 拦下，这里有问题就原样返回。
    带命主档案名的载荷交给档案视图（_profile_gate_view）。"""
    if not isinstance(payload, dict):
        return payload
    definition = TOOL_DEFINITIONS.get(gate or "")
    if definition is None or carries_profile(payload, definition.input_model):
        return payload
    from horosa_skill.input_fields import input_notes_scope
    from horosa_skill.input_normalization import normalize_collecting_issues

    with input_notes_scope(fresh=True):
        normalized, issues = normalize_collecting_issues(payload, model=definition.input_model)
    return payload if issues or not isinstance(normalized, dict) else normalized


def _request_object(raw_request: Any) -> dict[str, Any]:
    """整包载荷（`request` 或合并后的参数）→ dict：BaseModel / None / JSON 对象字符串都收，其余 → tool.invalid_payload。"""
    # 与 service.run_tool / 各门面的归一化 + 校验是**有意重复**：两步都幂等，但这一层产出 MCP 形状的
    # 校验错误（_validation_error），那一层产出带 agent_recovery 的 tool.invalid_payload；两种形状都被
    # MCP 健壮性测试钉住。合并之前先审测试，别顺手删。
    payload = raw_request
    if isinstance(payload, BaseModel):
        payload = payload.model_dump(exclude_none=True)

    if payload is None:
        payload = {}

    if isinstance(payload, str):
        text = payload.strip()
        try:
            payload = {} if not text else json.loads(text)
        except json.JSONDecodeError as exc:
            # 🔴 这两条以前抛 JSONDecodeError / ValueError，而它们发生在**每个工具的 try 之前** ——
            # lowlevel server 把裸异常转成 `isError: true` + 原始字符串，绕过整个 agent_recovery 契约。
            # 影响面是全部工具：任何把参数字符串化的客户端（Gemini CLI、旧版 Cursor、
            # n8n/Dify 的模板渲染）传坏一次 JSON，拿到的就是一条模型无从恢复的裸报错。
            raise ToolValidationError(
                "request 不是合法的 JSON 对象字符串。",
                code="tool.invalid_payload",
                details={
                    "request_preview": text[:120],
                    "json_error": str(exc),
                    "next_action": "把参数按 inputSchema 直接作为对象传；确需整包时 request 必须是合法 JSON 对象。",
                },
            ) from exc

    if not isinstance(payload, dict):
        raise ToolValidationError(
            "request 必须是对象或 JSON 对象字符串。",
            code="tool.invalid_payload",
            details={
                "received_type": type(payload).__name__,
                "next_action": "把参数按 inputSchema 直接作为对象传。",
            },
        )

    return payload


def _signature_for_input_model(model: type[BaseModel], *, return_type: Any = Signature.empty) -> Signature:
    """工具字段表 → 函数签名（只有声明了 outputSchema、要交给 SDK 注册的工具才用得上）。"""
    return Signature(
        parameters=[Parameter(name, kind=Parameter.KEYWORD_ONLY, default=None, annotation=Annotated[Any, WithJsonSchema(schema)])
                    for name, schema in tool_fields(model).items()],
        return_annotation=return_type,
    )


def _merge_mcp_arguments(kwargs: dict[str, Any]) -> dict[str, Any] | str | None:
    """顶层参数 + `request` → 一份载荷：`{**flat, **request}`，同名不同值时 `request` 优先并留一条警告。

    `horosa_tool_run` 的描述就教这种写法（公共字段放顶层、技法专属字段进 `request`）。曾经 `request` 一出现就整体替换，
    `horosa_astro_chart(hsys=3, request={…})` 回 ok=True 而盘按 hsys=1 起，没有一句话。
    """
    declared = set(kwargs)
    request = kwargs.pop("request", None)
    # 每个参数现在都以 None 为默认值出现在 kwargs 里；把它们喂进 extra="allow" 的模型会凭空造出
    # 几十个 None 字段，也会让澄清闸误判「用户已提供该设置」。未显式给出的一律剔除。
    flat = {key: value for key, value in kwargs.items() if value is not None}
    # 签名之外的顶层键（SDK 已经丢了）从原始参数里接回来：顶层与 `request` 同等对待（schema 写的就是
    # additionalProperties: true）。认得的由归一化接住（place / name / 别名键），认不得的进 warnings。
    raw = _RAW_ARGUMENTS.get() or {}
    for key, value in raw.items():
        if key not in declared and key != "tool_name" and value is not None:
            flat.setdefault(key, value)
    flat = _unwrap(flat, declared)
    if request is None:
        return flat
    if not flat:
        return _unwrap(request, declared)
    try:
        body = _unwrap(_request_object(request), declared)
    except ToolValidationError:
        # 调用点都在各工具的 try 之外：这里不抛，坏 request 原样往下走，由 _normalize_mcp_request 报 tool.invalid_payload。
        return request
    conflicts = sorted(key for key, value in flat.items() if key in body and body[key] != value)
    notes = _REQUEST_NOTES.get()
    if conflicts and notes is not None:
        names = "、".join(conflicts)
        notes.append(bilingual(f"`request` 与顶层参数同名不同值（{names}），已按 `request` 的值起盘。",
                               f"`request` and top-level arguments disagree on {', '.join(conflicts)}; the `request` value was used."))
    return {**flat, **body}


_WRAPPER_KEYS = ("payload", "arguments", "params", "input")


def _unwrap(body: Any, declared: set[str]) -> Any:
    """`{"payload": {...}}` / `{"arguments": {...}}` 这类客户端包装层（工具没声明这个键时）→ 拆开，里层键优先级低于外层显式键。"""
    if not isinstance(body, dict):
        return body
    for key in _WRAPPER_KEYS:
        inner = body.get(key)
        if key in declared or not isinstance(inner, dict):
            continue
        rest = {k: v for k, v in body.items() if k != key}
        body = {**inner, **rest}
        notes = _REQUEST_NOTES.get()
        if notes is not None:
            notes.append(bilingual(f"`{key}` 包装层已拆开，里面的字段按顶层参数读。", f"The `{key}` wrapper was unpacked; its fields were read as top-level arguments."))
    return body


# `horosa_tool_run` 的公共字段：覆盖绝大多数技法的起盘输入 + 闸门确认位。
# 其余技法专属字段走 `request`（arg model 是 extra=ignore，未声明的顶层键会被静默吞）。
# 第三列是广告层描述（v0.48.0 起真的发出去：`mcp_schema.apply_advertised_schemas` 按 `tool_run_field_docs()` 补进
# tools/list——此前这一列从没广告过，精简面唯一的技法通道连闸门三键都没说明）。同一字段与技法广告层同一句（`mcp_schema.CORE_DOC`）；
# tool_run 没有 enum，ad / response_view 把取值写进描述。签名（校验层）只用前两列。
_TOOL_RUN_COMMON_FIELDS: tuple[tuple[str, Any, str], ...] = (
    ("date", str | None, "公历 YYYY-MM-DD"),
    ("time", str | None, "HH:mm:ss"),
    ("zone", str | None, "偏移，如 +08:00"),
    ("lat", str | float | None, "31n13 / 31.22"),
    ("lon", str | float | None, "121e28 / 121.47"),
    ("gpsLat", float | None, "十进制纬度"),
    ("gpsLon", float | None, "十进制经度"),
    ("ad", int | None, "1=公元 -1=公元前"),
    ("gender", str | int | None, "1/男 0/女"),
    ("name", str | None, "当事人姓名（透传盘头）"),
    ("pos", str | None, "地点显示名（只显示；要解析坐标传 place）"),
    ("place", str | None, "地名（解析出坐标与时区，可代替 lat/lon/zone）"),
    ("datetime", str | None, "推运目标时刻"),
    ("dirZone", str | None, "推运目标地时区"),
    ("dirLat", str | float | None, "推运目标地纬度"),
    ("dirLon", str | float | None, "推运目标地经度"),
    ("question", str | None, "所问事项"),
    ("response_view", str | None, "reading（缺省）/ sections / titles / full（带原始树）"),
    ("agent_confirmed_settings", bool | None, "用户已确认设置→true"),
    ("defaults_accepted", bool | None, "用户接受默认→true"),
    ("clarification_notes", str | None, "确认摘要"),
    # 签名上也带描述的唯一一个：它是新概念（自备知识库），在别处的门面 schema 上同样有说明。
    ("knowledge", Annotated[list[str] | str | None, Field(description="自备知识库：条目名,#标签,auto")], "自备知识库：条目名 / #标签 / auto"),
    # 命主档案名（精简面是多数客户端的缺省面，这里是它唯一的起盘入口）：同样是新概念，带描述。
    ("profile", Annotated[str | None, Field(description="命主档案名（horosa_profile 存的）")], "命主档案名"),
)


def tool_run_field_docs() -> dict[str, str]:
    """`horosa_tool_run` 公共字段 → 广告层描述（广告层只补缺：签名里已带描述的键保持原样）。"""
    return {name: doc for name, _annotation, doc in _TOOL_RUN_COMMON_FIELDS}


def _tool_run_signature(*, return_type: Any = Signature.empty) -> Signature:
    parameters = [
        Parameter("tool_name", kind=Parameter.KEYWORD_ONLY, default=None, annotation=str | None),
        Parameter(
            "request",
            kind=Parameter.KEYWORD_ONLY,
            default=None,
            annotation=dict[str, Any] | str | None,
        ),
    ]
    parameters.extend(
        Parameter(field_name, kind=Parameter.KEYWORD_ONLY, default=None, annotation=annotation)
        for field_name, annotation, _doc in _TOOL_RUN_COMMON_FIELDS
    )
    return Signature(parameters=parameters)
