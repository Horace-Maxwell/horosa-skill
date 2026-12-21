"""工具的顶层字段表：输入模型 → {字段名: JSON schema}，给广告层整形、给注册登记收哪些键。

广告如实、校验宽松：每个字段在 MCP 这一层都可不传、任何类型都收，真正的校验在函数体里、归一化之后（service.run_tool）。
必填只体现为描述里的 `[required]`。

字段表只随源码变，所以开发时算好随包发（data/mcp_fields.json）：启动时不必把一百多个输入模型的校验器全建一遍。
改了输入模型就重跑 `uv run python scripts/gen_mcp_fields.py`；tests/test_mcp_fields.py 比对两者，字段名对不上时运行期现算。
"""
from __future__ import annotations

import functools
import json
import math
from importlib import resources
from typing import Any

from pydantic import BaseModel
from pydantic.json_schema import GenerateJsonSchema

from horosa_skill.engine.registry import TOOL_DEFINITIONS

TECHNIQUE_MODELS = frozenset(definition.input_model for definition in TOOL_DEFINITIONS.values())
PREBUILT = "mcp_fields.json"
REQUEST_FIELD = {"description": "整包载荷（对象或 JSON 串）；未声明的键放这里", "type": ["object", "string"]}
# 全技法通用的两个入口参数：`place` = 地名（service.resolve_place_fields 解析成坐标 + 时区），`name` = 当事人（存档按人查找）。
# 广告层只广告 place（预算）。
COMMON_TECHNIQUE_PARAMS: dict[str, str] = {
    "place": "地名（解析出坐标与时区，可代替 lat/lon/zone）",
    "name": "当事人姓名（存档按人查找）",
}


@functools.lru_cache(maxsize=None)
def tool_fields(model: type[BaseModel]) -> dict[str, dict[str, Any]]:
    """`request` + 模型字段 + 通用参数。结果按进程缓存、多个 server 共用：下游只读，要改就复制。"""
    fields = {"request": REQUEST_FIELD, **(_prebuilt(model) or model_field_schemas(model))}
    if model in TECHNIQUE_MODELS:
        for common, doc in COMMON_TECHNIQUE_PARAMS.items():
            if common not in fields and (common != "place" or _takes_location(model)):
                fields[common] = {"description": doc, "type": "string"}
    return fields


def _takes_location(model: type[BaseModel]) -> bool:
    return not {"lat", "lon", "inner"}.isdisjoint(model.model_fields)


def _prebuilt(model: type[BaseModel]) -> dict[str, dict[str, Any]] | None:
    schemas, models = _prebuilt_table()
    fields = {name: schemas[index] for name, index in models.get(model.__name__, ())}
    return fields if list(fields) == list(model.model_fields) else None


@functools.lru_cache(maxsize=1)
def _prebuilt_table() -> tuple[list[dict[str, Any]], dict[str, list[tuple[str, int]]]]:
    try:
        table = json.loads(resources.files("horosa_skill").joinpath("data", PREBUILT).read_text(encoding="utf-8"))
        return table["schemas"], table["models"]
    except (OSError, ValueError, KeyError):
        return [], {}


def model_field_schemas(model: type[BaseModel]) -> dict[str, dict[str, Any]]:
    """现算一个模型的字段表（生成器与兜底用）。"""
    schema = model.model_json_schema(schema_generator=_PlainDefaultsJsonSchema)
    defs, properties, required = schema.get("$defs", {}), schema.get("properties", {}), set(schema.get("required", []))
    fields: dict[str, dict[str, Any]] = {}
    for name in model.model_fields:
        inlined = _inline_refs(properties.get(name, {}), defs)
        field = _widen(name, dict(inlined) if isinstance(inlined, dict) else {})
        field.pop("default", None)
        if name in required:
            field["description"] = f"[required] {str(field.get('description') or '').strip()}".strip()
            field["x-horosa-required"] = True
        fields[name] = dict(sorted(field.items()))   # 键序固定：tools/list 逐字节稳定
    return fields


# 输入归一化能吸收的字段：`input_normalization.normalize_request_payload` 会把这些键的数字/别名
# 形态转成引擎要的字符串（如 lat=39.9 → "39n54"）。但 FastMCP 在**进入函数体之前**就按 arg model
# 校验，纯 `"string"` 的广告类型会让 `{"lat": 39.9}`（模型极高频输出）在归一化之前就被拒，回一条裸
# pydantic 错误，绕过整套 agent_recovery 契约。故对这些键放宽广告类型。
_NUMERIC_TOLERANT_FIELDS = frozenset(
    {"lat", "lon", "dirLat", "dirLon", "gpsLat", "gpsLon", "zone", "dirZone", "gender", "date", "time", "datetime"}
)


def _inline_refs(node: Any, defs: dict[str, Any], seen: frozenset[str] = frozenset(), depth: int = 0) -> Any:
    """把 `#/$defs/X` 就地展开——单个 property 会被摘出来独立广告，`$ref` 在那里解析不到根。

    **不变量：返回值里绝不残留 `$ref`。** 模型之间存在自引用（如嵌套 BirthInput），一旦把带 `$ref`
    的片段塞进 `WithJsonSchema`，pydantic 生成 arg model 时会 `KeyError: '#/$defs/…'` 而整个服务器
    起不来。故遇环 / 超深 / 目标缺失时一律降级为「无约束对象」，宁可广告得宽松也不能构不出来。
    """
    if not isinstance(node, (dict, list)):
        return node
    if isinstance(node, list):
        return [_inline_refs(item, defs, seen, depth + 1) for item in node]

    ref = node.get("$ref")
    if isinstance(ref, str):
        name = ref.split("/")[-1]
        target = defs.get(name) if ref.startswith("#/$defs/") else None
        rest = {key: value for key, value in node.items() if key != "$ref"}
        if not isinstance(target, dict) or name in seen or depth > 6:
            return {**({"type": "object"} if not rest else {}), **rest}
        return {
            **_inline_refs(target, defs, seen | {name}, depth + 1),
            **{key: _inline_refs(value, defs, seen, depth + 1) for key, value in rest.items()},
        }
    return {key: _inline_refs(value, defs, seen, depth + 1) for key, value in node.items()}


def _widen(field_name: str, schema: dict[str, Any]) -> dict[str, Any]:
    if field_name not in _NUMERIC_TOLERANT_FIELDS:
        return schema
    widened = dict(schema)
    declared = widened.get("type")
    if declared == "string":
        widened["type"] = ["string", "number"]
    if declared is None and "anyOf" in widened:
        # 摘掉 anyOf 就必须补回 type。pydantic 给 `float | None` 的形状是 anyOf:[{number},{null}]，pop 完
        # 只剩 {"title": "Gpslat"}，再经 _own_property 的键白名单过滤后就是**空对象 {}**。
        # 实测 70 个属性（gpsLat/gpsLon×26、datetime/dirZone×6、dirLat/dirLon×3 …）广告成 {}，
        # 而 Gemini/Vertex 的 FunctionDeclaration 与 OpenAI strict 都要求每个属性有 type ——
        # 它们拒的不是这一个字段，是**整张工具表**。
        members = {
            str(entry.get("type"))
            for entry in widened.get("anyOf", [])
            if isinstance(entry, dict) and entry.get("type") and entry.get("type") != "null"
        }
        widened.pop("anyOf", None)
        # 这批字段的引擎口径都能吃字符串（normalize_request_payload 会把 "31.22" 归一成 "31n13"），
        # 所以多类型时统一广告成 string，是**无损**的收窄。
        widened["type"] = "string" if len(members) != 1 else members.pop()
    return widened


class _PlainDefaultsJsonSchema(GenerateJsonSchema):
    """与 pydantic 默认生成器逐字节同形，只把「编码一个 JSON 原生默认值」短路掉。

    默认实现为**每个**字段默认值新建一个 TypeAdapter 再 dump（114 个输入模型约 9500 次，占 create_mcp_server 的三成）；
    None / bool / int / str / 有限 float 的 JSON 形式就是它自己，结果相同。其余类型（Enum、容器、模型）照走父类。
    """

    def encode_default(self, dflt: Any) -> Any:
        kind = type(dflt)
        if dflt is None or kind in (bool, int, str) or (kind is float and math.isfinite(dflt)):
            return dflt
        return super().encode_default(dflt)
