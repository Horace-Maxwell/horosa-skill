"""启动快路的两个等价性：预生成字段表 = 现算；`LooseArguments` = SDK 的参数模型。"""
from __future__ import annotations

import importlib.util
from inspect import Signature
from pathlib import Path
from typing import Any

import pytest
from mcp.server.mcpserver.utilities.func_metadata import ArgModelBase, func_metadata

from horosa_skill.engine.registry import TOOL_DEFINITIONS
from horosa_skill.schemas.tools import facades
from horosa_skill.surfaces import mcp_fields
from horosa_skill.surfaces.mcp_register import LooseArguments
from horosa_skill.surfaces.mcp_requests import _signature_for_input_model

GENERATOR = Path(__file__).resolve().parents[1] / "scripts" / "gen_mcp_fields.py"


def test_the_shipped_field_table_is_what_the_models_say_today() -> None:
    spec = importlib.util.spec_from_file_location("gen_mcp_fields", GENERATOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.TARGET.read_text(encoding="utf-8") == module.build(), "run: uv run python scripts/gen_mcp_fields.py"


def test_every_tool_model_starts_from_the_table() -> None:
    """漏收一个模型不会出错，只会悄悄变慢。"""
    models = [*mcp_fields.TECHNIQUE_MODELS, facades.DispatchInput, facades.AgentGuidanceInput, facades.ReportFromToolInput]
    assert [model.__name__ for model in models if mcp_fields._prebuilt(model) is None] == []


def test_a_model_the_table_does_not_match_is_computed_live() -> None:
    class AstroChartInput(TOOL_DEFINITIONS["chart"].input_model):  # type: ignore[misc, valid-type]
        brandNewKnob: int | None = None

    assert mcp_fields._prebuilt(AstroChartInput) is None
    assert "brandNewKnob" in mcp_fields.tool_fields(AstroChartInput)


ARGUMENTS: dict[str, Any] = {
    "date": "1990-05-05", "time": "10:00", "lat": 31.2, "zone": "8", "name": "null", "gender": "true", "request": '{"hsys": 1}',
    "knowledge": '["a", "b"]', "profile": '"quoted"', "options": "{broken", "tools": "[1, 2]", "query": "1990", "birth": {"date": "x"},
    "not_a_field": 1, "lon": None,
}


@pytest.mark.parametrize("name", ["chart", "horary", "tarot", "relative", "gua_desc", "bazi_birth", "geomancy"])
def test_arguments_are_read_the_way_the_sdk_reads_them(name: str) -> None:
    model = TOOL_DEFINITIONS[name].input_model

    async def tool(**kwargs: Any) -> Any:
        return kwargs

    tool.__signature__ = _signature_for_input_model(model, return_type=Signature.empty)  # type: ignore[attr-defined]
    ours = LooseArguments(arg_model=ArgModelBase, names=tuple(mcp_fields.tool_fields(model)))
    expected = func_metadata(tool).validate_arguments(ARGUMENTS)
    assert ours.validate_arguments(ARGUMENTS) == expected
    assert expected["request"] == {"hsys": 1} and "not_a_field" not in expected
