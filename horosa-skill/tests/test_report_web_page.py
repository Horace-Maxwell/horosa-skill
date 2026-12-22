"""报告 format=html（交互盘面网页，reports/web_page.py）：一条记录 → 一个不联网就能看的网页文件。

页面自己的行为（点、查、存图、换盘）在 tests/mcp_app_card_page.mjs 里按「存成文件」的形状跑；这里锁服务端拼进去的东西：
盘图、正文、解读与存档逐字相同，任意文字都关不掉那段数据，页面不带任何外链，写回与错误口径同别的格式。"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from fakes import FakeClient, FakeJsClient
from test_mcp_app_cards import _SourceTreeJs

from horosa_skill.config import Settings
from horosa_skill.errors import ToolValidationError
from horosa_skill.memory.store import MemoryStore
from horosa_skill.reports import chart_png, web_page
from horosa_skill.service import HorosaSkillService
from horosa_skill.surfaces import mcp_apps
from horosa_skill.surfaces.mcp_schema import _REPORT_FORMATS
from horosa_skill.testing_payloads import build_sample_payloads
from horosa_skill.textscript import TRADITIONAL, convert

_DATA = re.compile(r'<script type="application/json" id="horosa-file">(.*?)</script>', re.S)


def _service(tmp_path: Path, js: Any = None) -> HorosaSkillService:
    settings = Settings(server_root="http://127.0.0.1:9", chart_server_root="http://127.0.0.1:9", db_path=tmp_path / "m.db",
                        output_dir=tmp_path / "runs", runtime_root=tmp_path / "rt", data_dir=tmp_path / "data")
    return HorosaSkillService(settings, client=FakeClient(), store=MemoryStore(settings), js_client=js or FakeJsClient())


def _run(service: HorosaSkillService, tool: str) -> tuple[str, str]:
    env = service.run_tool(tool, build_sample_payloads()[tool], save_result=True)
    assert env.ok and env.memory_ref
    return env.memory_ref.run_id, env.data["export_snapshot"]["export_text"]


def _page(result: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    page = Path(result["artifact_path"]).read_text(encoding="utf-8")
    found = _DATA.findall(page)
    assert len(found) == 1
    return page, json.loads(found[0])


def test_the_page_carries_the_chart_and_the_whole_reading(tmp_path: Path) -> None:
    service = _service(tmp_path)
    run_id, text = _run(service, "tongshefa")
    result = service.report_render({"run_id": run_id, "format": "html"})
    assert result["artifact_path"].endswith(".html") and result["file"]["mime"] == "text/html"
    page, data = _page(result)
    assert data["text"] == text.strip(), "正文逐字是导出正文"
    assert data["answer"] == "" and result["has_interpretation"] is False and result["answer_writeback"] is None
    assert page.startswith("<!doctype html>") or page.lower().startswith("<!doctype html>")
    assert len(data["charts"]) == len(result["charts"])


def test_the_page_reaches_out_to_nothing(tmp_path: Path) -> None:
    """打开文件不许联网：除了 SVG 命名空间，页面里没有任何网址能被加载。"""
    service = _service(tmp_path)
    run_id, _ = _run(service, "tongshefa")
    page, _ = _page(service.report_render({"run_id": run_id, "format": "html"}))
    shell = _DATA.sub("", page)
    assert not re.search(r"""(?:src|href|action)\s*=\s*["']?(?:https?:)?//""", shell)
    assert not re.search(r"""(?:fetch|import|XMLHttpRequest|WebSocket|EventSource|sendBeacon)\s*\(""", shell)
    assert set(re.findall(r"https?://[^\s\"'<>)]+", shell)) <= {"http://www.w3.org/2000/svg"}


@pytest.mark.parametrize("hostile", ["</script><script>alert(1)</script>", "<!--", "]]>", "\u2028\u2029", "</SCRIPT >", "<\\/script>"])
def test_no_text_can_close_the_data_early(tmp_path: Path, hostile: str) -> None:
    service = _service(tmp_path)
    run_id, _ = _run(service, "tongshefa")
    said = f"## 性格\n前{hostile}后"
    page, data = _page(service.report_render({"run_id": run_id, "format": "html", "ai_answer_text": said, "title": f"盘{hostile}"}))
    assert f"前{hostile}后" in data["answer"] and data["title"] == f"盘{hostile}"
    raw = _DATA.findall(page)[0]
    assert "<" not in raw and "\u2028" not in raw
    assert page.count("<script") == mcp_apps.card_html().count("<script") + 1


def test_the_interpretation_is_printed_once_and_written_back(tmp_path: Path) -> None:
    service = _service(tmp_path)
    run_id, _ = _run(service, "tongshefa")
    ai = {"direct_answer": "先稳后进", "analysis_sections": [{"title": "事业", "body": "看世爻。"}], "recommendations": ["早睡"], "follow_up_questions": ["何时动？"]}
    result = service.report_render({"run_id": run_id, "format": "html", "ai_report": ai, "ai_answer_text": "**先稳后进**，不急。"})
    _, data = _page(result)
    assert data["answer"].replace("*", "").count("先稳后进") == 1, "结论取自正文第一句时不再单列"
    assert [line for line in data["answer"].splitlines() if line.startswith("## ")] == ["## 解读", "## 事业", "## 建议", "## 可以继续问"]
    assert result["answer_writeback"]["ok"] and result["has_interpretation"] is True
    # 写回之后不再给解读，也印存档里的那一份
    _, again = _page(service.report_render({"run_id": run_id, "format": "html", "output_path": None}))
    assert "先稳后进" in again["answer"]


def test_english_and_traditional_files(tmp_path: Path) -> None:
    service = _service(tmp_path)
    run_id, text = _run(service, "tongshefa")
    _, english = _page(service.report_render({"run_id": run_id, "format": "html", "language": "en", "ai_report": {"answer_text": "Steady.", "recommendations": ["Sleep early"]}}))
    assert english["lang"] == "en" and english["answer"].startswith("## Interpretation\nSteady.") and "## Suggestions" in english["answer"]
    page, hant = _page(service.report_render({"run_id": run_id, "format": "html", "language": "zh-TW", "ai_answer_text": "用神有力，宜动。"}))
    assert hant["text"] == convert(text.strip(), TRADITIONAL) and "宜動" in hant["answer"]
    assert "複製給 AI" in page, "界面文字也是繁体"


def test_a_technique_without_a_chart_still_gets_its_reading(tmp_path: Path) -> None:
    service = _service(tmp_path)
    run_id, text = _run(service, "gua_desc")
    result = service.report_render({"run_id": run_id, "format": "html"})
    _, data = _page(result)
    assert data["charts"] == [] and data["text"] == text.strip() and result["clickable_charts"] == 0


def test_lookups_have_no_page(tmp_path: Path) -> None:
    service = _service(tmp_path)
    env = service.run_tool("knowledge_registry", {}, save_result=True)
    with pytest.raises(ToolValidationError) as caught:
        service.report_render({"run_id": env.memory_ref.run_id, "tool_name": "knowledge_registry", "format": "html"})
    assert caught.value.code == "report.no_chart_content"


def test_from_tool_casts_and_saves_the_page_without_asking_for_an_interpretation(tmp_path: Path) -> None:
    service = _service(tmp_path)
    result = service.report_from_tool({"tool_name": "tongshefa", "payload": build_sample_payloads()["tongshefa"], "format": "html"})
    assert Path(result["artifact_path"]).is_file() and result["tool_result"]["ok"]
    assert "交互盘面网页" in result["summary"][0]


def test_a_font_that_cannot_write_chinese_only_costs_the_picture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from horosa_skill.service.api import reports

    def no_font(*_args: Any, **_kwargs: Any) -> Any:
        raise chart_png.PngFontUnavailable(["盘"])

    monkeypatch.setattr(reports, "render_figure_pngs", no_font)
    service = _service(tmp_path)
    monkeypatch.setattr(service, "_report_figures", lambda *_args: ([{"title": "动盘", "kind": "grid12"}], []))
    run_id, _ = _run(service, "tongshefa")
    result = service.report_render({"run_id": run_id, "format": "html"})
    _, data = _page(result)
    assert data["text"] and data["charts"] == []
    assert any("动盘" in note and "字体" in note for note in result["figure_gaps"]) and result["warnings"]


def test_drawn_charts_keep_their_drawing_and_tarot_art_is_inside(tmp_path: Path) -> None:
    drawn = web_page.charts([
        {"title": "牌阵", "app_kind": "tarot", "app_svg": '<svg><image href="tarot-art/rws/ar00.jpg" x="1"/><image href="tarot-art/../../etc/passwd"/></svg>'},
        {"title": "星盘", "app_kind": "natal_wheel", "app_svg": '<svg><text font-family="ywastro">A</text></svg>'},
        {"title": "动盘"}, {"title": "没画成"},
    ], lambda spec: {"png": b"\x89PNG", "width": 3, "height": 2} if spec["title"] == "动盘" else None)
    assert [one["title"] for one in drawn] == ["牌阵", "星盘", "动盘"]
    assert 'href="data:image/jpeg;base64,' in drawn[0]["svg"] and "passwd" not in drawn[0]["svg"]
    assert drawn[1]["book"] == "astro" and "book" not in drawn[0]
    assert drawn[2] == {"kind": "picture", "title": "动盘", "w": 3, "h": 2, "png": "data:image/png;base64,iVBORw=="}


def test_a_real_wheel_reaches_the_page_as_a_drawing(tmp_path: Path) -> None:
    from test_mcp_app_cards import FIXTURE

    from horosa_skill.reports.app_charts import attach_app_svgs
    from horosa_skill.reports.figures import extract_figures

    figures = attach_app_svgs(extract_figures("chart", FIXTURE["chart"], "星盘"), "chart", FIXTURE["chart"], _SourceTreeJs())
    charts = web_page.charts(figures, lambda spec: None)
    page = web_page.render_web_page(title="星盘", title_en="Natal chart", text="[行星]\n太阳", charts=charts)
    data = json.loads(_DATA.findall(page)[0])
    assert data["charts"][0]["svg"].startswith("<svg") and data["charts"][0]["book"] == "astro" and data["charts"][0]["title_en"] == "Natal chart"


def test_every_place_that_lists_formats_has_it() -> None:
    from horosa_skill.reports.output_path import FORMAT_SUFFIXES
    from horosa_skill.service.api import reports

    assert list(reports._REPORT_FORMATS) == _REPORT_FORMATS and "html" in _REPORT_FORMATS
    assert set(reports._REPORT_FORMATS) <= set(FORMAT_SUFFIXES) and reports._REPORT_MIME["html"] == "text/html"
