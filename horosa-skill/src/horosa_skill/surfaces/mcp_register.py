"""工具注册的快路：直接构造 SDK 的 `Tool`，不替每个工具另建一个参数模型。

SDK 的 `mcp.tool` 按签名 `create_model` 出一个字段全是 `Any` 的模型，再为它生成一份 JSON schema——本仓的签名一律宽松（真正的校验在
函数体里），那份 schema 随后又被广告层整份替换。133 个工具白做一遍，占建 server 的一半时间。这里的 `LooseArguments` 对入参的处理与
SDK 的模型相同（tests/test_mcp_register.py 逐工具比对）。声明了 outputSchema 的工具照走 SDK。
"""
from __future__ import annotations

import json
from collections.abc import Callable
from inspect import Signature
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.tools import Tool
from mcp.server.mcpserver.utilities.func_metadata import ArgModelBase, FuncMetadata
from pydantic import BaseModel

from horosa_skill.surfaces.mcp_fields import tool_fields
from horosa_skill.surfaces.mcp_requests import _signature_for_input_model


class LooseArguments(FuncMetadata):
    names: tuple[str, ...]

    def validate_arguments(self, arguments_to_validate: dict[str, Any]) -> dict[str, Any]:
        return {name: _parsed(arguments_to_validate.get(name)) for name in self.names}


def _parsed(value: Any) -> Any:
    """客户端把对象 / 数组写成 JSON 字符串时拆开；标量照旧是字符串（"1990" 不变成数字）——与 SDK 的 pre_parse_json 同一规则。"""
    if not isinstance(value, str):
        return value
    try:
        parsed = json.loads(value)
    except (ValueError, RecursionError):
        return value
    return value if isinstance(parsed, (str, int, float)) else parsed


def register_tool(mcp: MCPServer, fn: Callable[..., Any], model: type[BaseModel], *, name: str, title: str, annotations: Any,
                  meta: dict[str, Any] | None = None, return_type: Any = Signature.empty) -> None:
    fields = tool_fields(model)
    registry = getattr(getattr(mcp, "_tool_manager", None), "_tools", None)
    if registry is None or name in registry or return_type is not Signature.empty:
        fn.__signature__ = _signature_for_input_model(model, return_type=return_type)  # type: ignore[attr-defined]
        mcp.tool(name=name, title=title, annotations=annotations, meta=meta)(fn)
        return
    registry[name] = Tool(
        fn=fn, name=name, title=title, description=fn.__doc__ or "", annotations=annotations, meta=meta, is_async=True,
        parameters={"type": "object", "properties": fields},
        fn_metadata=LooseArguments(arg_model=ArgModelBase, names=tuple(fields)),
    )
