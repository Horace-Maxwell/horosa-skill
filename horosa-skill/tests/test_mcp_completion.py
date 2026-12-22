"""MCP 参数补全与书目 / 手册资源（surfaces/mcp_completion.py、mcp_catalog.register_library），经真客户端连接测。"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import anyio
import pytest
from mcp.client import Client
from mcp.types import PromptReference, ResourceTemplateReference
from test_knowledge_classics import SHELF, Shelf

from horosa_skill.config import Settings
from horosa_skill.engine.registry import TOOL_DEFINITIONS
from horosa_skill.errors import ToolTransportError
from horosa_skill.knowledge import classics
from horosa_skill.memory.store import MemoryStore
from horosa_skill.service import HorosaSkillService
from horosa_skill.surfaces import mcp_completion
from horosa_skill.surfaces import mcp_server as M


class _Library(Shelf):
    """小书架，再加一本能翻开的书。"""

    def __call__(self, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
        source = {"name": "Kanripo", "url": "https://example.org/smth", "license": "CC BY-SA 4.0"}
        if endpoint == "/dianji/book":
            book = next(one for one in SHELF if one["id"] == payload["id"])
            return {**book, "source": source, "chapters": [{"idx": 0, "title": "提要", "charCount": 9}, {"idx": 1, "title": "卷一", "charCount": 20}]}
        if endpoint == "/dianji/chapter":
            return {"title": "卷一", "reading": ["### 論羊刃", "刃者，宰割之義。"], "blocks": [{"pb": [[0, "001-1a"]]}, {}], "outline": [{"t": "論羊刃", "para": 0}], "prev": 0, "next": None}
        return super().__call__(endpoint, payload)


@pytest.fixture
def service(tmp_path: Path) -> HorosaSkillService:
    settings = Settings(server_root="http://127.0.0.1:9", chart_server_root="http://127.0.0.1:9", data_dir=tmp_path, runtime_root=tmp_path / "rt",
                        db_path=tmp_path / "memory.db", output_dir=tmp_path / "runs")
    return HorosaSkillService(settings, store=MemoryStore(settings))


def _with_engine(service: HorosaSkillService) -> _Library:
    library = _Library()
    service._call_remote = lambda endpoint, payload, **_: library(endpoint, payload)
    service.chart_client.probe = lambda *_args, **_kwargs: True
    return library


def _ask(service: HorosaSkillService, ref: Any, name: str, value: str = "", given: dict[str, str] | None = None) -> Any:
    async def go() -> Any:
        async with Client(M.create_mcp_server(service, service.settings)) as client:
            return (await client.complete(ref, {"name": name, "value": value}, context_arguments=given)).completion

    return anyio.run(go)


def _read(service: HorosaSkillService, uri: str) -> str:
    async def go() -> str:
        async with Client(M.create_mcp_server(service, service.settings)) as client:
            return (await client.read_resource(uri)).contents[0].text

    return anyio.run(go)


@pytest.mark.parametrize(("typed", "first"), [("紫微", "ziwei_birth"), ("ziwei_b", "ziwei_birth"), ("六爻", "sixyao"), ("奇門", "qimen"), ("TAROT", "tarot"), ("liu yao", "sixyao"), ("塔罗", "tarot")])
def test_a_technique_is_found_by_either_name(service: HorosaSkillService, typed: str, first: str) -> None:
    values = _ask(service, PromptReference(type="ref/prompt", name="quick_cast"), "technique", typed).values
    assert any(value.endswith(f"（{first}）") for value in values), values
    keys = [re.search(r"（([a-z0-9_]+)）$", value).group(1) for value in values]
    assert set(keys) <= set(TOOL_DEFINITIONS), "候选里的键都真能用"


def test_every_fill_in_of_every_prompt_is_known_to_completion(service: HorosaSkillService) -> None:
    """提示词加了参数却忘了补全：要么给候选，要么在这里写明是自由文本。"""
    free = {("quick_cast", "question"), ("single_question", "question"), ("ask_classics", "question"), ("choose_date", "window")}
    needs_engine = {("ask_classics", "book")}

    async def go() -> dict[tuple[str, str], int]:
        out = {}
        async with Client(M.create_mcp_server(service, service.settings)) as client:
            for prompt in (await client.list_prompts()).prompts:
                for argument in prompt.arguments or []:
                    found = (await client.complete(PromptReference(type="ref/prompt", name=prompt.name), {"name": argument.name, "value": ""})).completion
                    out[(prompt.name, argument.name)] = len(found.values)
        return out

    counts = anyio.run(go)
    people = {key for key in counts if key[1] in {"birth", "person_a", "person_b", "person"}}
    assert {key for key, count in counts.items() if not count} == free | needs_engine | people


def test_saved_people_are_offered(service: HorosaSkillService) -> None:
    saved = service.profile({"action": "save", "name": "小明", "data": {"date": "1990-06-15", "time": "08:30:00", "zone": "+08:00", "lat": "31n13", "lon": "121e28", "gender": 1}})
    assert saved["ok"]
    values = _ask(service, PromptReference(type="ref/prompt", name="synastry"), "person_a", "小").values
    assert values == ["档案：小明"]


def test_book_titles_need_a_running_engine_and_never_start_one(service: HorosaSkillService, monkeypatch: pytest.MonkeyPatch) -> None:
    def started(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("补全不许启动引擎")

    monkeypatch.setattr(service.runtime_manager, "start_local_services", started)
    book = ResourceTemplateReference(type="ref/resource", uri="horosa://classics/{book}")
    assert _ask(service, book, "book", "三命").values == []
    _with_engine(service)
    assert _ask(service, book, "book", "三命").values == ["三命通會"]
    assert "重校正地理新書" not in _ask(service, book, "book").values, "只有影印本的不当候选"
    volume = ResourceTemplateReference(type="ref/resource", uri="horosa://classics/{book}/{volume}{?from_line}")
    assert _ask(service, volume, "volume", "卷", {"book": "三命通會"}).values == ["卷一"]


def test_manual_chapters_follow_the_chosen_manual(service: HorosaSkillService) -> None:
    ref = ResourceTemplateReference(type="ref/resource", uri="horosa://manual/{domain}/{chapter}")
    assert "bazi" in _ask(service, ref, "domain", "ba").values
    chapters = _ask(service, ref, "chapter", "", {"domain": "bazi"}).values
    assert chapters and len(_read(service, "horosa://manual/bazi/" + chapters[0])) > 200
    assert _ask(service, ref, "chapter", "", {"domain": "没有这个"}).values == []


def test_an_engine_that_stops_mid_typing_only_costs_the_suggestions(service: HorosaSkillService) -> None:
    def gone(endpoint: str, payload: dict[str, Any], **_: Any) -> dict[str, Any]:
        raise ToolTransportError("停了", code="transport.connection_error", details={"endpoint": endpoint})

    service.chart_client.probe = lambda *_args, **_kwargs: True
    service._call_remote = gone
    found = _ask(service, PromptReference(type="ref/prompt", name="ask_classics"), "book")
    assert found.values == [] and found.total == 0
    assert _ask(service, PromptReference(type="ref/prompt", name="natal_overview"), "system").values


def test_a_classic_opens_by_address(service: HorosaSkillService) -> None:
    _with_engine(service)
    book = _read(service, "horosa://classics/三命通会")
    assert book.startswith("# 《三命通會》") and "horosa://classics/smth/1" in book
    volume = _read(service, "horosa://classics/smth/1")
    assert "刃者，宰割之義。" in volume and "《三命通會》卷一" in volume and "CC BY-SA 4.0" in volume and "https://example.org/smth" in volume
    later = _read(service, "horosa://classics/smth/1?from_line=2")
    assert "### 論羊刃" not in later and "刃者" in later


def test_ranking_puts_the_beginning_first_and_ignores_script() -> None:
    assert mcp_completion.rank(["甲子平", "子平真詮", "滴天髓"], "子平") == ["子平真詮", "甲子平"]
    assert mcp_completion.rank(["b", "a", "b"], "") == ["b", "a"]
    assert mcp_completion.rank([("塔罗（tarot）", "tarot", "ta luo")], "ta luo") == ["塔罗（tarot）"]
    assert classics.fold("《三命通會》") == classics.fold("三命通会")
