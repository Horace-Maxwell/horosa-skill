"""交互盘面网页（report format="html"）：一条排盘记录 → 一个网页文件，双击就开，不联网、不装东西。

页面就是交互盘面卡片那一页（`card_page.card_html`），只是数据不从宿主来，而是写在文件自己带的一段 JSON 里：盘面能点、能查字、
能缩放存图，正文按段读，写过解读的把解读也放进去。卡片要客户端支持 MCP Apps；这个文件哪家客户端都能用，也能发给别人看。

内容与 PDF 报告同源：盘图是 `_report_figures` 的那一组，正文是导出正文原文，解读是调用方写的原话。文件是用户自己的，姓名照印（与 PDF 同）。
"""
from __future__ import annotations

import base64
import json
import re
from collections.abc import Callable
from typing import Any

from horosa_skill.errors import bilingual
from horosa_skill.reports.app_charts import embed_images
from horosa_skill.reports.card_page import card_html
from horosa_skill.textscript import SIMPLIFIED

_SLOT = "<!--@CARD_FILE@-->"
# 这些盘的字用星盘符号字体画：符号的释义查西洋那一本（页面的 BOOK 只登记了卡片的七种盘）
_ASTRO_GLYPH_FONT = "ywastro"


def _bullets(value: Any) -> list[str]:
    items = value if isinstance(value, list) else [value] if value else []
    return [f"- {item}" for item in (f"{one or ''}".strip() for one in items) if item]


def _plain(text: str) -> str:
    """比对用：去掉强调记号与空白（「核心结论」取自正文第一句，那一句在正文里可能带着 **粗体**）。"""
    return re.sub(r"[*_`#>\s]+", "", text)


_HEADINGS = {
    "zh": {"direct": "核心结论", "summary": "摘要", "main": "解读", "advice": "建议", "limits": "限制", "next": "可以继续问"},
    "en": {"direct": "Main point", "summary": "Summary", "main": "Interpretation", "advice": "Suggestions", "limits": "Limits", "next": "You could also ask"},
}


def answer_text(ai: dict[str, Any], lang: str = "zh") -> str:
    """解读 → 一篇 Markdown，次序与 PDF 相同：结论、摘要、正文、分节、建议、限制、追问。同一句话不印两遍。"""
    names = _HEADINGS[lang]
    parts: list[str] = []
    main = f"{ai.get('answer_text') or ''}".strip()
    for title, key, alias in ((names["direct"], "direct_answer", "answer"), (names["summary"], "executive_summary", "summary")):
        value = f"{ai.get(key) or ai.get(alias) or ''}".strip()
        if value and _plain(value) not in _plain(main) and not any(_plain(value) in _plain(part) for part in parts):
            parts.append(f"## {title}\n{value}")
    if main:
        parts.append(main if main.startswith("#") else f"## {names['main']}\n{main}")
    for section in ai.get("analysis_sections") if isinstance(ai.get("analysis_sections"), list) else []:
        title, body = (section.get("title"), section.get("body") or section.get("content")) if isinstance(section, dict) else ("", section)
        body = f"{body or ''}".strip()
        if body and _plain(body) not in _plain(main):
            parts.append(f"## {title or names['main']}\n{body}")
    for title, key in ((names["advice"], "recommendations"), (names["limits"], "limitations"), (names["next"], "follow_up_questions")):
        rows = _bullets(ai.get(key))
        if rows:
            parts.append("\n".join([f"## {title}", *rows]))
    return "\n\n".join(parts)


def charts(figures: list[dict[str, Any]], draw_png: Callable[[dict[str, Any]], dict[str, Any] | None]) -> list[dict[str, Any]]:
    """盘图规格 → 页面画得出的盘。有星阙网页画法的带 SVG（能点）；没有的画成位图（能看能放大，字点不了，正文照查）。"""
    out: list[dict[str, Any]] = []
    for spec in figures:
        title = f"{spec.get('title') or ''}".strip()
        svg = spec.get("app_svg")
        if isinstance(svg, str) and svg:
            out.append({"kind": spec.get("app_kind"), "title": title, "svg": embed_images(svg), **({"book": "astro"} if _ASTRO_GLYPH_FONT in svg.lower() else {})})
            continue
        image = draw_png(spec)
        if image:
            out.append({"kind": "picture", "title": title, "w": image["width"], "h": image["height"],
                        "png": "data:image/png;base64," + base64.b64encode(image["png"]).decode("ascii")})
    return out


def render_web_page(
    *, title: str, text: str, charts: list[dict[str, Any]], answer: str = "", when: str = "", title_en: str = "", lang: str = "zh", script: str = SIMPLIFIED,
) -> str:
    """拼出整页。`charts` / `text` / `answer` 由调用方先按 `script` 转好字。"""
    page = card_html(script)
    if page.count(_SLOT) != 1:
        raise RuntimeError(bilingual("交互盘面页面里放文件内容的位置不见了（chart-card.html）。", "chart-card.html has lost the slot for the file's own data."))
    if len(charts) == 1 and title_en:
        charts = [{**charts[0], "title_en": title_en}]
    payload = {"title": title, "text": text, "answer": answer, "when": when, "lang": lang, "charts": charts, **({"title_en": title_en} if title_en else {})}
    # 「<」全部写成转义：正文与解读是任意文字，里面的 </script> 不许把这段数据提前关掉
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return page.replace(_SLOT, f'<script type="application/json" id="horosa-file">{data}</script>')
