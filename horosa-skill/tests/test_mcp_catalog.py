"""MCP 资源与提示词挪出 `create_mcp_server` 之后，两种工具面都要照常注册。提示词原先没有任何测试：不注册全仓照绿。"""
from __future__ import annotations

from pathlib import Path

import anyio
import pytest

from horosa_skill.config import Settings
from horosa_skill.memory.store import MemoryStore
from horosa_skill.service import HorosaSkillService
from horosa_skill.surfaces import mcp_apps
from horosa_skill.surfaces import mcp_server as M


def _server(tmp_path: Path, *, compact: bool):
    settings = Settings(server_root="http://127.0.0.1:9", chart_server_root="http://127.0.0.1:9",
                        db_path=tmp_path / "memory.db", output_dir=tmp_path / "runs", mcp_compact=compact)
    return M.create_mcp_server(HorosaSkillService(settings, store=MemoryStore(settings)), settings)


@pytest.mark.parametrize("compact", [False, True], ids=["full", "compact"])
def test_both_surfaces_register_the_prompts(tmp_path: Path, compact: bool) -> None:
    async def _names() -> list[str]:
        listed = await _server(tmp_path, compact=compact).list_prompts()
        return sorted(prompt.name for prompt in getattr(listed, "prompts", listed))

    assert anyio.run(_names) == ["annual_fortune", "ask_classics", "choose_date", "export_report", "natal_overview", "period_digest", "quick_cast", "single_question", "synastry"]


@pytest.mark.parametrize("compact", [False, True], ids=["full", "compact"])
def test_both_surfaces_register_the_resources(tmp_path: Path, compact: bool) -> None:
    async def _uris() -> list[str]:
        listed = await _server(tmp_path, compact=compact).list_resources()
        return sorted(str(resource.uri) for resource in getattr(listed, "resources", listed))

    # 全量面另有交互盘面卡片的查看器（MCP Apps，surfaces/mcp_apps.py）；精简面没有绑卡片的技法工具，不声明。
    card = [] if compact else [mcp_apps.LEGACY_CARD_URI, mcp_apps.card_uri()]
    assert anyio.run(_uris) == ["horosa://catalog/export-registry", "horosa://catalog/techniques", "horosa://runtime/status", *card]


def test_a_prompt_still_renders_its_arguments(tmp_path: Path) -> None:
    async def _text() -> str:
        rendered = await _server(tmp_path, compact=False).get_prompt("quick_cast", {"technique": "大六壬", "question": "问事业"})
        return rendered.messages[0].content.text

    text = anyio.run(_text)
    assert "大六壬" in text and "问事业" in text


@pytest.mark.parametrize("name", ["natal_overview", "annual_fortune", "period_digest", "synastry", "single_question", "choose_date"])
def test_the_reading_prompts_ask_for_the_settings_used_and_the_technique_card(tmp_path: Path, name: str) -> None:
    """本命总论 / 流年 / 合盘 / 一事一卦：回答要写明所用口径，取自结果（technique_card.settings / settings_used），末尾接技法依据卡。"""
    async def _text() -> str:
        rendered = await _server(tmp_path, compact=False).get_prompt(name, {})
        return rendered.messages[0].content.text

    text = anyio.run(_text)
    assert "口径" in text and "technique_card.settings" in text and "settings_used" in text and "技法依据卡" in text
    assert "手算" in text  # 不许手算
