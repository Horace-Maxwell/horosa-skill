"""MCP 参数补全（completion/complete）：提示词与资源模板的参数，按用户正在打的字给候选。不占 tools/list。

候选都是能原样填回去的写法。补全只读、不替用户起盘，也**不启动引擎**：典籍书名要引擎在跑才有，没在跑就不给候选（用户一边打字
一边被拉起一个服务，不是他要的）。档案名、技法名在本机就有。
"""
from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from datetime import datetime
from typing import Any

import anyio
from mcp.server.mcpserver import MCPServer
from mcp.types import Completion, ResourceTemplateReference

from horosa_skill.engine.registry import TOOL_DEFINITIONS
from horosa_skill.engine.synonyms import display_name, synonyms_for
from horosa_skill.errors import ToolTransportError, ToolValidationError
from horosa_skill.knowledge import classics, store
from horosa_skill.surfaces.toolsets import UNADVERTISED_TECHNIQUES

logger = logging.getLogger(__name__)
MAX_VALUES = 100  # 规范上限
_SYSTEMS = ("西洋本命盘", "八字", "紫微斗数", "印度占星", "七政四余", "铁板神数")
_RELATIONS = ("伴侣", "恋爱对象", "合作伙伴", "亲子", "朋友", "同事", "上下级")
_METHODS = ("六爻", "大六壬", "奇门遁甲", "塔罗", "西洋卜卦", "小六壬", "金口诀", "灵棋经")
_PERIODS = ("今天", "明天", "本周", "下周", "本月", "下个月", "今年", "明年")
_FOCUS = ("整体", "事业", "财运", "感情", "健康", "学业", "人际")
_FORMATS = ("html", "pdf", "docx", "png", "ics", "json")
_PURPOSES = ("结婚", "搬家", "开业", "签约", "动土", "出行", "安床", "提车", "手术", "面试")
_DATE_METHODS = ("黄历", "奇门", "八字", "天星", "六壬", "太乙", "紫微", "三式合一", "七政", "印度")


def rank(candidates: Iterable[str | tuple[str, ...]], typed: str) -> list[str]:
    """打的字在开头的排前，含在中间的其次；繁简、大小写、空格不论。没打字就按原序全给。
    候选可以是 (填进去的写法, 别的叫法…)：按任一叫法都找得到，填进去的总是第一个。"""
    wanted = classics.fold(typed)
    rows = {(row if isinstance(row, str) else row[0]): ((row,) if isinstance(row, str) else row) for row in candidates}
    if not wanted:
        return list(rows)
    scored = []
    for at, (value, names) in enumerate(rows.items()):
        folded = [classics.fold(name) for name in names]
        if any(wanted in name for name in folded):
            scored.append((0 if any(name.startswith(wanted) for name in folded) else 1, at, value))
    return [value for _, _, value in sorted(scored)]


def _techniques() -> list[tuple[str, ...]]:
    """「紫微斗数（ziwei_birth）」：中文名给人看，括号里的键给 AI 认；拼音、英文、口语叫法也找得到（TOOL_SYNONYMS）。"""
    return [(f"{display_name(name)}（{name}）", name, *synonyms_for(name)) for name, tool in TOOL_DEFINITIONS.items()
            if name not in UNADVERTISED_TECHNIQUES and tool.domain.lower() not in {"knowledge", "export"}]


def _years() -> list[str]:
    this = datetime.now().year
    return [str(this + step) for step in (0, 1, -1, 2, 3, 4, 5)]


def _manual_chapters(domain: str) -> list[str]:
    try:
        listing = store.build_knowledge_registry(domain=domain)["domains"][0]
    except ToolValidationError:  # 域名还没打完 / 打错：没有候选
        return []
    return [key for category in listing.get("categories") or [] for key in (category.get("labels") or category.get("keys") or [])]


def register_completion(mcp: MCPServer, service: Any) -> None:
    def people() -> list[str]:
        return [f"档案：{name}" for name in service.profiles.names()]

    def shelf() -> list[dict[str, Any]]:
        return classics.catalog(service._call_remote) if service.chart_client.probe("/healthz") else []

    def titles() -> list[str]:
        return [str(book["title"]) for book in shelf() if book.get("charCount")]

    def volumes(book: str) -> list[str]:
        if not book or not shelf():
            return []
        return [str(row["title"]) for row in classics.read(service._call_remote, {"key": book}).get("chapters") or []]

    prompts: dict[tuple[str, str], Callable[[], Iterable[str | tuple[str, ...]]]] = {
        ("quick_cast", "technique"): _techniques,
        ("natal_overview", "system"): lambda: _SYSTEMS, ("natal_overview", "birth"): people,
        ("annual_fortune", "year"): _years, ("annual_fortune", "birth"): people,
        ("period_digest", "period"): lambda: _PERIODS, ("period_digest", "birth"): people, ("period_digest", "focus"): lambda: _FOCUS,
        ("synastry", "person_a"): people, ("synastry", "person_b"): people, ("synastry", "relation"): lambda: _RELATIONS,
        ("single_question", "method"): lambda: _METHODS, ("export_report", "format"): lambda: _FORMATS,
        ("choose_date", "purpose"): lambda: _PURPOSES, ("choose_date", "method"): lambda: _DATE_METHODS, ("choose_date", "person"): people,
        ("ask_classics", "book"): titles,
    }

    def candidates(ref: Any, name: str, given: dict[str, str]) -> Iterable[str | tuple[str, ...]]:
        if isinstance(ref, ResourceTemplateReference):
            kind = str(ref.uri).removeprefix("horosa://").split("/")[0]
            if kind == "classics":
                return titles() if name == "book" else volumes(given.get("book", "")) if name == "volume" else []
            if kind == "manual":
                return [row["domain"] for row in store.domain_listing(with_user=False)] if name == "domain" else _manual_chapters(given.get("domain", "")) if name == "chapter" else []
            return []
        found = prompts.get((ref.name, name))
        return found() if found else []

    @mcp.completion()
    async def complete(ref: Any, argument: Any, context: Any) -> Completion:
        given = dict(getattr(context, "arguments", None) or {})
        try:
            rows = rank(await anyio.to_thread.run_sync(lambda: list(candidates(ref, argument.name, given))), argument.value)
        except (ToolTransportError, ToolValidationError) as exc:  # 引擎刚好停了、书名还没打完：没有候选，不打断用户打字
            logger.info("completion for %s skipped: %s", argument.name, exc)  # 补全结果里没有地方写原因，只能进日志
            rows = []
        return Completion(values=rows[:MAX_VALUES], total=len(rows), has_more=len(rows) > MAX_VALUES)
