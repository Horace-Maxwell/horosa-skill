"""交互盘面卡片在宿主里的启动与取数（LESSONS v0.57.1-dev，2026-12-21）。

真 ChatGPT 里每张卡片都停在「didn't finish initializing within 5 seconds」；标准 MCP Apps 宿主里一直是好的。三处原因缺一不可：
见到 `window.openai` 就提前返回、不握手；ChatGPT 的 `toolResponseMetadata` 是整个结果的信封，页面只在顶层找 `_meta`；
不带 `_meta` 的 tool-result 把画好的盘清掉。`mcp_app_card_host.mjs` 用 node 跑页面自己的脚本，两种宿主都走一遍。
负向对照写成用例：每处修正单独撤掉都要红。页面地址带内容哈希（宿主拿地址当缓存键）：页面变了地址必须变。
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from horosa_skill.surfaces import mcp_apps
from horosa_skill.textscript import TRADITIONAL

HOST = Path(__file__).with_name("mcp_app_card_host.mjs")
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="[host] node not on PATH")


def _run(tmp_path: Path, html: str) -> subprocess.CompletedProcess[str]:
    page = tmp_path / "card.html"
    page.write_text(html, encoding="utf-8", newline="\n")
    return subprocess.run(["node", "--test", "--test-reporter=tap", str(HOST)], capture_output=True, text=True, encoding="utf-8", timeout=120,
                          env={**os.environ, "CARD_PAGE": str(page)})


@needs_node
@pytest.mark.parametrize("script", [None, TRADITIONAL], ids=["simplified", "traditional"])
def test_the_page_starts_and_finds_its_chart_in_both_kinds_of_host(tmp_path: Path, script: str | None) -> None:
    run = _run(tmp_path, mcp_apps.card_html(script) if script else mcp_apps.card_html())
    assert run.returncode == 0, run.stdout[-3000:] + run.stderr[-500:]
    assert re.search(r"^# pass 15$", run.stdout, re.M), run.stdout[-600:]  # 一条也没跑也是 0，要数


# 每条：把一处修正改回去（或改坏），宿主用例必须红。
UNDO = {
    "no handshake when window.openai exists": ('sync);\n      sync();\n    }\n', 'sync);\n      sync();\n      return;\n    }\n'),
    "only the top level is searched": ("      if (found) return found.result", "      if (found && depth === 0 && value[key][META_KEY]) return found.result"),
    "a result without a card clears the chart": ('      if (!S.card) showEmpty("empty");\n', '      S.card = null; showEmpty("empty");\n'),
    "the text of the wrapped result is not used": ("resultText(found.result, card) || ", ""),
    "text that came first is thrown away": ("if (text || (S.card && !same)) setText(text);", "setText(text);"),
    "appInfo is not sent": ('        appInfo: { name: "horosa-chart-card", version: "3" },\n', ""),
    "the reading is searched for a card": ('      if (key === "content" || key === "structuredContent") continue;\n', ""),
}


@needs_node
@pytest.mark.parametrize("name", sorted(UNDO))
def test_undoing_any_one_correction_fails(tmp_path: Path, name: str) -> None:
    good, bad = UNDO[name]
    html = mcp_apps.card_html()
    assert html.count(good) == 1, name
    run = _run(tmp_path, html.replace(good, bad))
    assert run.returncode != 0 and "# tests 15" in run.stdout, name


def test_the_address_changes_with_the_page(monkeypatch) -> None:
    before = mcp_apps.card_uri()
    assert re.fullmatch(r"ui://horosa/card-[0-9a-f]{8}", before)
    assert mcp_apps.card_uri(TRADITIONAL) != before  # 两种输出文字是两个页面
    assert mcp_apps.tool_ui_meta("horosa_cn_qimen", TRADITIONAL) == {"ui": {"resourceUri": mcp_apps.card_uri(TRADITIONAL)}}
    page = mcp_apps.card_html()
    monkeypatch.setattr(mcp_apps, "card_html", lambda script="": page + " ")
    mcp_apps.card_uri.cache_clear()
    try:
        assert mcp_apps.card_uri() != before
    finally:
        mcp_apps.card_uri.cache_clear()
