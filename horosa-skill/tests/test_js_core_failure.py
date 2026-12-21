"""正文整份出自 JS 引擎的技法：引擎超时 / 没给正文 = 这次没有结果，一律报错。

旧行为：塔罗、择时吞掉异常照回 ok=true，导出层给每段填「本次未返回…」，一份十几段的假报告存进记忆；年龄推进点 / 推运图族把超时说成
「没有时间线」，变换盘 / 黄道制说成入参问题。旧测试只喂得出正文的桩，从没让引擎失败过。
"""
from __future__ import annotations

from typing import Any

import pytest
from fakes import FakeClient, FakeJsClient

from horosa_skill.config import Settings
from horosa_skill.errors import ToolTransportError
from horosa_skill.memory.store import MemoryStore
from horosa_skill.service import HorosaSkillService

MOMENT = {"date": "2026-12-25", "time": "10:00", "zone": "+08:00", "lat": "31n13", "lon": "121e28",
          "defaults_accepted": True, "agent_confirmed_settings": True}
ENGINE_TOOL = {"tarot": "tarot", "horary": "horary", "election": "election", "agepoint": "progextra", "distributions": "progextra",
               "bezzafigure": "progextra", "balbillus": "progextra", "transformchart": "aux_labs", "zodiacsystems": "aux_labs"}


class _BrokenJs(FakeJsClient):
    def __init__(self, tool: str, *, empty: bool) -> None:
        super().__init__()
        self.tool, self.empty = tool, empty

    def run(self, tool_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        if tool_name != self.tool or "action" in payload:   # 起盘前的取口径（resolve_*）照常，只让出正文的那次失败
            return super().run(tool_name, payload)
        if self.empty:
            return {"tool": tool_name, "data": {}, "snapshot_text": "  "}
        raise ToolTransportError("本地 JS 引擎执行超时（horosa-core-js timed out）。", code="js_engine.timeout")


def _run(tmp_path, tool: str, *, empty: bool = False) -> Any:
    settings = Settings(server_root="http://127.0.0.1:9", db_path=tmp_path / "m.db", output_dir=tmp_path / "runs")
    service = HorosaSkillService(settings, client=FakeClient(), store=MemoryStore(settings), js_client=_BrokenJs(ENGINE_TOOL[tool], empty=empty))
    return service.run_tool(tool, {**MOMENT, **({"topicId": "marriage"} if tool == "election" else {})}, save_result=False)


@pytest.mark.parametrize("tool", sorted(ENGINE_TOOL))
def test_an_engine_timeout_is_reported_as_one(tmp_path, tool: str) -> None:
    result = _run(tmp_path, tool)
    assert result.ok is False and result.error.code == "js_engine.timeout"
    assert "export_snapshot" not in (result.data or {}), "no placeholder report"
    assert not any("其余结果仍可用" in warning for warning in result.warnings)


@pytest.mark.parametrize("tool", ["tarot", "horary", "election"])
def test_an_empty_text_is_not_a_result(tmp_path, tool: str) -> None:
    result = _run(tmp_path, tool, empty=True)
    assert result.ok is False and result.error.code == f"tool.{tool}_engine_failed"
