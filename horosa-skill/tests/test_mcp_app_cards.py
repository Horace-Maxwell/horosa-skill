"""交互盘面卡片（MCP Apps，surfaces/mcp_apps.py，v0.57.0-dev）。

判据：支持 MCP Apps 的客户端调星盘 / 合盘 / 八字 / 紫微 / 奇门 / 六壬 / 六爻，结果 `_meta["horosa/card"]` 带星阙 app 原版画法的盘面 SVG，
工具在 tools/list 里绑着 `mcp_apps.card_uri()`；不支持的客户端结果逐字节照旧（零回归）；查看器页面零外连。
负向对照（实跑过）：call_tool 末尾不经 `_with_card` → 「声明了扩展就带卡片」红；`client_wants_cards` 恒真 →
「没声明扩展就不带」红；符号字母表改一个字 → 与 AstroText.js 比对红。
"""
from __future__ import annotations

import gzip
import json
import re
import shutil
import subprocess
from pathlib import Path

import anyio
import pytest
from mcp.client import Client
from mcp.client.extension import advertise

from horosa_skill.config import Settings
from horosa_skill.memory.store import MemoryStore
from horosa_skill.service import HorosaSkillService
from horosa_skill.surfaces import mcp_apps
from horosa_skill.surfaces import mcp_server as M

PKG_ROOT = Path(__file__).resolve().parents[1]
FIXTURE = json.loads(gzip.decompress((PKG_ROOT / "tests" / "fixtures" / "app_charts_live.json.gz").read_bytes()))
APPS = "io.modelcontextprotocol/ui"
APP_MIME = "text/html;profile=mcp-app"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="[host] node not on PATH")
FIXTURE_KEY = {"horosa_astro_chart": "chart", "horosa_cn_ziwei_birth": "ziwei_birth", "horosa_cn_qimen": "qimen",
               "horosa_cn_liureng_gods": "liureng_gods", "horosa_cn_bazi_birth": "bazi_birth", "horosa_cn_sixyao": "sixyao",
               "horosa_astro_relative": "relative"}
for _line in FIXTURE["sixyao"]["lines"]:
    _line["change"] = False  # 样例的动爻与变卦对不上，app 不画（见 test_app_charts）；当静卦用


class _SourceTreeJs:
    """真引擎客户端的出图调用，钉到源码树的 horosa-core-js（与 tests/test_app_charts.py 同一做法）。"""

    def render_app_charts(self, figures):
        from horosa_skill.engine.js_client import HorosaJsEngineClient

        client = HorosaJsEngineClient(Settings.from_env())
        client._candidate_engine_roots = lambda: [PKG_ROOT / "horosa-core-js"]  # type: ignore[method-assign]
        return client.render_app_charts(figures)


def _settings(tmp_path: Path, *, compact: bool = False) -> Settings:
    return Settings(server_root="http://127.0.0.1:9", chart_server_root="http://127.0.0.1:9", data_dir=tmp_path,
                    runtime_root=tmp_path / "runtime", db_path=tmp_path / "memory.db", output_dir=tmp_path / "runs",
                    trace_enabled=False, mcp_compact=compact)


def _server(tmp_path: Path, *, compact: bool = False, canned: str | None = None):
    settings = _settings(tmp_path, compact=compact)
    service = HorosaSkillService(settings, store=MemoryStore(settings))
    service.js_client = _SourceTreeJs()
    if canned is not None:
        def run_tool(tool_name, payload, **_kwargs):
            return {"ok": True, "tool": tool_name, "data": FIXTURE[canned], "summary": [], "warnings": []}
        service.run_tool = run_tool  # type: ignore[method-assign]
    return M.create_mcp_server(service, settings)


def _call(mcp, name: str, *, apps: bool) -> dict:
    extensions = [advertise(APPS, {"mimeTypes": [APP_MIME]})] if apps else None

    async def _run():
        async with Client(mcp, extensions=extensions) as client:
            result = await client.call_tool(name, {"date": "2028-04-06", "time": "09:33", "zone": "+08:00", "lat": "31n13",
                                                   "lon": "121e28", "gender": 1, "defaults_accepted": True})
            return result.model_dump(mode="json", by_alias=True, exclude_none=True)

    return anyio.run(_run)


def test_the_chart_tools_bind_the_card_and_nothing_else_does(tmp_path: Path) -> None:
    tools = anyio.run(_server(tmp_path).list_tools)
    bound = {tool.name for tool in tools if ((tool.meta or {}).get("ui") or {}).get("resourceUri") == mcp_apps.card_uri()}
    assert bound == set(mcp_apps.CARD_TOOLS) == set(FIXTURE_KEY) == set(mcp_apps.CARD_TITLES_EN)


def test_the_full_surface_declares_the_extension_and_serves_the_viewer(tmp_path: Path) -> None:
    mcp = _server(tmp_path)
    assert APPS in mcp._lowlevel_server.extensions

    async def _read():
        listed = await mcp.list_resources()
        entries = [r for r in getattr(listed, "resources", listed) if str(r.uri).startswith("ui://")]
        # v0.57.0 发过的旧地址照样给当前页面：旧对话里的卡片还会来取
        assert {str(r.uri) for r in entries} == {mcp_apps.card_uri(), mcp_apps.LEGACY_CARD_URI}
        old = list(await mcp.read_resource(mcp_apps.LEGACY_CARD_URI))
        contents = list(await mcp.read_resource(mcp_apps.card_uri()))
        assert old[0].content == contents[0].content == mcp_apps.card_html()
        return entries, contents

    entries, contents = anyio.run(_read)
    assert {entry.mime_type for entry in entries} == {APP_MIME}
    html = contents[0].content if hasattr(contents[0], "content") else contents[0].text
    assert '"A": ["太阳", "日"]' in html and '"units_per_em":' in html  # 星盘符号字母表与字形路径表已内联
    assert "/*@CARD_" not in html


def test_the_viewer_makes_no_outside_requests() -> None:
    html = mcp_apps.card_html()
    assert not re.search(r"""(?:src|href)\s*=\s*["']?\s*(?:https?:)?//""", html, re.I)
    assert not re.search(r"url\(\s*['\"]?\s*(?:https?:)?//", html, re.I)
    for forbidden in ("@import", "fetch(", "XMLHttpRequest", "WebSocket", "<link", "importScripts", "<img"):
        assert forbidden not in html, forbidden
    # MCP Apps 的缺省 CSP 是 default-src 'none'（没有 font-src）：内联字体会被拦，符号要靠字形路径画。
    assert "@font-face" not in html and "data:font" not in html


def test_the_viewer_parses_svg_as_html_and_its_hit_boxes_draw_nothing() -> None:
    """紫微 / 六壬盘的 SVG 不带 xmlns：按 XML（image/svg+xml）解析整张变成一串文字，要用 HTML 解析器（浏览器实画查出）。
    符号换成路径后补的透明点击框要写 stroke none：app 的 <svg> 根上设了描边，不写就每个字框一圈（LESSONS v0.57.0-dev）。"""
    html = mcp_apps.card_html()
    assert '"</body>"' not in html and '+ (card.svg || "<svg></svg>"), "text/html")' in html
    assert 'hit.setAttribute("stroke", "none")' in html and 'hit.setAttribute("fill", "transparent")' in html


def test_the_glyph_paths_come_from_the_bundled_font_and_cover_the_glyph_table() -> None:
    """星盘符号在查看器里画成字形路径（scripts/gen_mcp_app_glyph_paths.py 从随包 ywastro.ttf 导出）。字体换了没重生成 → 红。"""
    import hashlib

    data = PKG_ROOT / "src" / "horosa_skill" / "data"
    paths = json.loads((data / "mcp_apps" / "ywastro_paths.json").read_text(encoding="utf-8"))
    assert paths["font_sha256"] == hashlib.sha256((data / "fonts" / "ywastro.ttf").read_bytes()).hexdigest(), \
        "uv run --with fonttools python scripts/gen_mcp_app_glyph_paths.py"
    glyphs = json.loads((data / "mcp_apps" / "ywastro_glyphs.json").read_text(encoding="utf-8"))["glyphs"]
    assert set(glyphs) <= set(paths["glyphs"])
    assert all(entry["d"] and entry["adv"] > 0 for entry in paths["glyphs"].values())


def test_compact_surface_and_the_off_switch_leave_everything_as_before(tmp_path: Path, monkeypatch) -> None:
    compact = _server(tmp_path, compact=True)
    assert APPS not in compact._lowlevel_server.extensions
    monkeypatch.setenv("HOROSA_MCP_APPS", "0")
    full = _server(tmp_path / "off")
    assert APPS not in full._lowlevel_server.extensions
    assert not any((tool.meta or {}).get("ui") for tool in anyio.run(full.list_tools))


@needs_node
@pytest.mark.parametrize("name", sorted(mcp_apps.CARD_TOOLS))
def test_each_card_is_drawn_with_the_app_renderer_and_fits(name: str) -> None:
    card = mcp_apps.build_card(name, {"ok": True, "data": FIXTURE[FIXTURE_KEY[name]]}, _SourceTreeJs())
    assert card is not None
    assert card["kind"] == mcp_apps.CARD_TOOLS[name][1] and card["svg"].lstrip().startswith("<svg")
    assert 4_000 < card["bytes"] <= mcp_apps.CARD_MAX_SVG_BYTES
    assert set(card) == {"v", "kind", "tool", "title", "title_en", "svg", "bytes"}  # _meta 只放盘面，不带用户写的自由文本


@needs_node
def test_a_composite_synastry_is_one_wheel() -> None:
    """合盘的组合盘 / 时空中点盘只有一张盘：曾因为只认双圈轮，这两种方式一直没有卡片（真结果查出，2026-12-21）。"""
    card = mcp_apps.build_card("horosa_astro_relative", {"ok": True, "data": FIXTURE["chart"]}, _SourceTreeJs())
    assert card is not None and (card["kind"], card["title"]) == ("natal_wheel", "合盘")


@needs_node
@pytest.mark.parametrize("name", sorted(mcp_apps.CARD_TOOLS))
def test_what_the_user_wrote_never_reaches_the_card(name: str, monkeypatch) -> None:
    """姓名、事项、地名不进 `_meta`。合盘的画法会把甲方姓名、地名印在盘角（真结果查出，2026-12-21）；对照：不去掉，合盘这一条要红。"""
    written = "阿某某某"
    data = FIXTURE[FIXTURE_KEY[name]]
    data = {**data, **{key: written for key in ("name", "question", "pos", "place")}}
    for layer in ("inner", "outer"):
        if layer in data:
            data[layer] = {**data[layer], "params": {**data[layer]["params"], "name": written, "pos": written}}
    if isinstance(data.get("params"), dict):
        data["params"] = {**data["params"], "name": written, "pos": written}
    card = mcp_apps.build_card(name, {"ok": True, "data": data}, _SourceTreeJs())
    assert card is not None and written not in json.dumps(card, ensure_ascii=False)
    if name == "horosa_astro_relative":
        monkeypatch.setattr(mcp_apps, "_without_user_text", lambda raw: raw)
        assert written in mcp_apps.build_card(name, {"ok": True, "data": data}, _SourceTreeJs())["svg"]


def test_a_failed_or_foreign_result_gets_no_card() -> None:
    js = _SourceTreeJs()
    assert mcp_apps.build_card("horosa_cn_qimen", {"ok": False, "error": {"code": "x"}}, js) is None
    assert mcp_apps.build_card("horosa_cn_qimen", {"ok": True, "data": {}}, js) is None
    assert mcp_apps.build_card("horosa_cn_taiyi", {"ok": True, "data": FIXTURE["taiyi"]}, js) is None


@needs_node
def test_a_client_that_declares_mcp_apps_gets_the_card_in_meta(tmp_path: Path) -> None:
    result = _call(_server(tmp_path, canned="qimen"), "horosa_cn_qimen", apps=True)
    card = (result.get("_meta") or {}).get(mcp_apps.CARD_META_KEY)
    assert card and card["kind"] == "qimen" and card["svg"].lstrip().startswith("<svg")
    assert "<svg" not in result["content"][0]["text"]  # 盘面不进模型读的正文


@needs_node
def test_a_client_without_mcp_apps_gets_exactly_the_old_result(tmp_path: Path, monkeypatch) -> None:
    plain = _call(_server(tmp_path, canned="qimen"), "horosa_cn_qimen", apps=False)
    assert mcp_apps.CARD_META_KEY not in (plain.get("_meta") or {})
    monkeypatch.setenv("HOROSA_MCP_APPS", "0")
    off = _call(_server(tmp_path / "off", canned="qimen"), "horosa_cn_qimen", apps=True)
    assert mcp_apps.CARD_META_KEY not in (off.get("_meta") or {})
    strip = lambda r: re.sub(r'"(run_id|trace_id|group_id|generated_at|created_at)":"[^"]*"', "", r["content"][0]["text"])  # noqa: E731
    assert strip(plain) == strip(off)


@needs_node
def test_the_glyph_table_matches_the_app_text_constants(tmp_path: Path) -> None:
    script = tmp_path / "glyphs.mjs"
    script.write_text(
        "const T = await import(process.argv[2]); const out = {};\n"
        "for (const [k, letter] of Object.entries(T.AstroMsg)) {\n"
        "  if (typeof letter !== 'string' || letter.length !== 1 || letter in out) continue;\n"
        "  const names = [T.AstroMsgCN[k], T.AstroTxtMsg[k]].filter((n) => typeof n === 'string' && n && !n.endsWith('º'));\n"
        "  if (names.length) out[letter] = [...new Set(names)]; }\n"
        "console.log(JSON.stringify(out));\n", encoding="utf-8")
    source = (PKG_ROOT / "horosa-core-js" / "src" / "constants" / "AstroText.js").resolve().as_uri()
    derived = json.loads(subprocess.run(["node", str(script), source], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    recorded = json.loads((PKG_ROOT / "src" / "horosa_skill" / "data" / "mcp_apps" / "ywastro_glyphs.json").read_text(encoding="utf-8"))
    assert recorded["glyphs"] == derived


@needs_node
def test_traditional_output_converts_the_card_and_the_lookup_tables() -> None:
    """繁体输出（HOROSA_OUTPUT_SCRIPT=zh-Hant）时正文是繁体：盘面与点盘查正文用的名表要转成同一种字，否则一个也查不到。
    负向对照（实跑过）：build_card / card_html 不转写 → 红。"""
    from horosa_skill.textscript import TRADITIONAL

    card = mcp_apps.build_card("horosa_cn_ziwei_birth", {"ok": True, "data": FIXTURE["ziwei_birth"]}, _SourceTreeJs(), TRADITIONAL)
    assert card is not None and card["title"] == "紫微命盤"
    assert "宮" in card["svg"] and "命宫" not in card["svg"]
    html = mcp_apps.card_html(TRADITIONAL)
    assert '"B": ["月亮", "月"]' in html and '"A": ["太陽", "日"]' in html
    assert '"傷": "傷門"' in html and '"生": "生門"' in html
    assert "適應" in html and "正文裡" in html and "适应" not in html
    simplified = mcp_apps.card_html()
    assert '"A": ["太阳", "日"]' in simplified and '"伤": "伤门"' in simplified


_TEXT_FUNCTIONS = ("textBlock", "snapshotText", "resultText", "sectionHead", "splitSections")


def _viewer_text_functions() -> str:
    """从查看器页面里原样取出「正文来源 + 分段」那几个函数（测的是发出去的代码，不是抄一份）。"""
    html = mcp_apps.card_html()
    chunks = [line for line in html.splitlines() if line.startswith(("  const isRow = ", "  const isRule = "))]
    assert len(chunks) == 2
    for name in _TEXT_FUNCTIONS:
        start = html.index(f"  function {name}(")
        end = html.index("\n  }\n", start) + len("\n  }\n")
        chunks.append(html[start:end])
    return "\n".join(chunks)


@needs_node
def test_the_viewer_reads_section_text_from_every_host_shape(tmp_path: Path) -> None:
    """点盘查行要能拿到正文，三种宿主形状都要切得出段：
    - skill 自己的 MCP 面：content[0].text 是 JSON，正文在 data.export_snapshot（「[段名]」分段）；
    - ChatGPT 插件：content[0].text 是 Markdown 阅读文本（「# 标题」「## 段名」「计算设置 / Settings used:」尾巴）；
    - Apps SDK 组件拿不到 content：宿主把阅读文本放进 _meta["horosa/card"].text，它优先。"""
    markdown = "# 奇门盘\n\n## 盘型\n值使：生门\n\n## 八宫详解\n生门加艮：吉\n\n计算设置 / Settings used:\n- 转盘\n"
    skill_json = json.dumps({"ok": True, "data": {"export_snapshot": {"export_text": "[盘型]\n值使：生门\n[宫位]\n生门在艮"}}}, ensure_ascii=False)
    cases = {
        "skill": {"content": [{"type": "text", "text": skill_json}]},
        "markdown": {"content": [{"type": "text", "text": markdown}]},
        "card_text": {"structuredContent": {"tool": "qimen"}, "_meta": {"horosa/card": {"svg": "<svg/>", "text": markdown}}},
    }
    script = tmp_path / "viewer_text.mjs"
    script.write_text(
        _viewer_text_functions()
        + "\nconst cases = JSON.parse(process.argv[2]);\nconst out = {};\n"
        + "for (const [k, r] of Object.entries(cases)) {\n"
        + "  const card = ((r._meta || {})['horosa/card']) || null;\n"
        + "  out[k] = splitSections(resultText(r, card)).map((s) => [s.title, s.lines]);\n}\n"
        + "console.log(JSON.stringify(out));\n",
        encoding="utf-8", newline="\n",
    )
    run = subprocess.run(["node", str(script), json.dumps(cases, ensure_ascii=False)],
                         capture_output=True, text=True, encoding="utf-8", check=True)
    got = json.loads(run.stdout)
    assert got["skill"] == [["盘型", ["值使：生门"]], ["宫位", ["生门在艮"]]]
    expected_md = [["盘型", ["值使：生门"]], ["八宫详解", ["生门加艮：吉"]], ["计算设置 / Settings used", ["- 转盘"]]]
    assert got["markdown"] == expected_md
    assert got["card_text"] == expected_md
