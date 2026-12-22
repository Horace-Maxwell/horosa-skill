"""把报告文档画成 DOCX。"""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

from horosa_skill.reports.layout import _human_sections, body_blocks
from horosa_skill.reports.markup import (
    _CITE_RE,
    _LABEL_LINE_RE,
    _MD_BOLD_RE,
    _MD_CODE_RE,
    _MdCell,
    _column_widths,
    _display_number,
    _display_question,
    _drop_empty_columns,
    _is_time_colon,
    _labeler,
    _md_lines,
    _split_markdown_blocks,
    _transpose_wide_table,
)
from horosa_skill.reports.report_fonts import _drawing_font_files
from horosa_skill.textscript import SIMPLIFIED, TRADITIONAL_HK


# 版面块的用途 → 各格式的画法（layout.py 只说用途）。
_DOCX_HEADING_LEVELS = {"summary": 1, "ai_topic": 2, "ai_section": 2, "figures": 2}
_DOCX_ACCENTS = {"green": "0F766E", "blue": "2563EB", "amber": "B7791F"}


def _render_docx(document: dict[str, Any], output_path: Path, script: str = SIMPLIFIED) -> None:
    from docx import Document
    from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Mm, Pt, RGBColor

    t = _labeler(script, document.get("interface"))
    doc = Document()
    font_name = _docx_font_name(script)
    for section in doc.sections:
        section.page_width = Mm(210)  # A4，与 PDF 同纸张（python-docx 缺省是 Letter）
        section.page_height = Mm(297)
        section.top_margin = Inches(0.65)
        section.bottom_margin = Inches(0.62)
        section.left_margin = Inches(0.72)
        section.right_margin = Inches(0.72)
    _docx_apply_base_styles(doc, font_name, qn, Pt, RGBColor)
    docx_content_width = Inches(6.25)
    # 本报告里真有的盘面段号：段标题加书签、正文里的 [E3] 写成跳到书签的内部链接（与 PDF 同一规则：只链真有的段）。
    docx_anchors = frozenset(
        str(section.get("cite_id")) for section in _human_sections(document) if section.get("group") == "chart" and section.get("cite_id")
    )
    bookmark_ids = iter(range(1, 10_000))

    def set_cell_shading(cell: Any, fill: str) -> None:
        tc_pr = cell._tc.get_or_add_tcPr()
        shading = OxmlElement("w:shd")
        shading.set(qn("w:fill"), fill)
        tc_pr.append(shading)

    def set_cell_border(cell: Any, color: str = "D8DED9", size: str = "8") -> None:
        tc_pr = cell._tc.get_or_add_tcPr()
        borders = tc_pr.first_child_found_in("w:tcBorders")
        if borders is None:
            borders = OxmlElement("w:tcBorders")
            tc_pr.append(borders)
        for edge in ["top", "left", "bottom", "right"]:
            tag = f"w:{edge}"
            element = borders.find(qn(tag))
            if element is None:
                element = OxmlElement(tag)
                borders.append(element)
            element.set(qn("w:val"), "single")
            element.set(qn("w:sz"), size)
            element.set(qn("w:color"), color)

    def set_table_full_width(table: Any) -> None:
        tbl_pr = table._tbl.tblPr
        tbl_w = tbl_pr.find(qn("w:tblW"))
        if tbl_w is None:
            tbl_w = OxmlElement("w:tblW")
            tbl_pr.append(tbl_w)
        tbl_w.set(qn("w:type"), "pct")
        tbl_w.set(qn("w:w"), "5000")
        layout = tbl_pr.find(qn("w:tblLayout"))
        if layout is None:
            layout = OxmlElement("w:tblLayout")
            tbl_pr.append(layout)
        layout.set(qn("w:type"), "fixed")

    def set_left_border(cell: Any, color: str = "0F766E", size: str = "28") -> None:
        tc_pr = cell._tc.get_or_add_tcPr()
        borders = tc_pr.first_child_found_in("w:tcBorders")
        if borders is None:
            borders = OxmlElement("w:tcBorders")
            tc_pr.append(borders)
        left = borders.find(qn("w:left"))
        if left is None:
            left = OxmlElement("w:left")
            borders.append(left)
        left.set(qn("w:val"), "single")
        left.set(qn("w:sz"), size)
        left.set(qn("w:color"), color)

    def style_run(run: Any, *, size: int | float | None = None, bold: bool = False, color: str | None = None) -> None:
        run.font.name = font_name
        run._element.rPr.rFonts.set(qn("w:eastAsia"), font_name)
        run.bold = bold
        if size is not None:
            run.font.size = Pt(size)
        if color:
            run.font.color.rgb = RGBColor.from_string(color)

    def add_data_table(header: list[str], rows: list[list[str]]) -> None:
        # Markdown 管道表 → Word 真表格：表头底纹加粗 + 跨页重复（w:tblHeader）+ 全宽 + 细边框。
        # 与 PDF 同一套整理：全空列不印、宽而矮的盘式表转竖排。
        header, rows = _drop_empty_columns(header, rows)
        header, rows = _transpose_wide_table(header, rows)
        cols = max(1, len(header))
        table = doc.add_table(rows=1, cols=cols)
        table.autofit = False
        set_table_full_width(table)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        widths = [Inches(w / 72) for w in _column_widths(header, rows, 6.25 * 72, min(36, 6.25 * 72 / cols * 0.6))]
        for column, width in zip(table.columns, widths):
            column.width = width
        header_row = table.rows[0]
        # 跨页重复表头
        tr_pr = header_row._tr.get_or_add_trPr()
        tbl_header = OxmlElement("w:tblHeader")
        tbl_header.set(qn("w:val"), "true")
        tr_pr.append(tbl_header)
        for idx, cell in enumerate(header_row.cells):
            cell.width = widths[idx]
            set_cell_shading(cell, "EEF6F2")
            set_cell_border(cell)
            p = cell.paragraphs[0]
            head = header[idx] if idx < len(header) else ""
            if isinstance(head, _MdCell):
                add_spans(p, head.spans, size=9.6, bold=True, color="0F766E")
            else:
                style_run(p.add_run(head), size=9.6, bold=True, color="0F766E")
        for data_row in rows:
            row = table.add_row()
            row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))   # 一行不拆到两页
            for idx, cell in enumerate(row.cells):
                cell.width = widths[idx]
                set_cell_border(cell)
                value = data_row[idx] if idx < len(data_row) else ""
                if isinstance(value, _MdCell):
                    add_spans(cell.paragraphs[0], value.spans, size=9.6)
                else:
                    add_inline_runs(cell.paragraphs[0], value, size=9.6)
        doc.add_paragraph()

    def add_inline_runs(paragraph: Any, text: str, *, size: float = 10.2, color: str = "14211F", bold_label: bool = False) -> None:
        # **粗体** 成粗体 run，`代码` 去反引号；「键：值」行键加粗（与 PDF 同一口径）。
        text = _display_number(text)
        labelled = _LABEL_LINE_RE.match(text) if bold_label else None
        if labelled and _is_time_colon(labelled.group(1), labelled.group(3)):
            labelled = None
        if labelled:
            style_run(paragraph.add_run(labelled.group(1) + labelled.group(2)), size=size, bold=True, color=color)
            text = labelled.group(3)
        for index, piece in enumerate(_MD_BOLD_RE.split(text)):
            if piece:
                style_run(paragraph.add_run(_MD_CODE_RE.sub(r"\1", piece)), size=size, bold=index % 2 == 1, color=color)

    def add_kv_table(pairs: list[tuple[str, str]]) -> None:
        # 连续的「键：值」行排成两列对照表（与 PDF 同一口径；此前 Word 版是一行一段）。
        table = doc.add_table(rows=0, cols=2)
        table.autofit = False
        widths = [Inches(1.45), Inches(6.25 - 1.45)]
        for key, value in pairs:
            row = table.add_row()
            for idx, cell in enumerate(row.cells):
                cell.width = widths[idx]
                set_cell_border(cell, color="E3E8E5", size="4")
            style_run(row.cells[0].paragraphs[0].add_run(key), size=9.4, bold=True, color="66706D")
            add_inline_runs(row.cells[1].paragraphs[0], value, size=9.8)

    def add_text(text: str, *, style: str = "Normal") -> None:
        # 正文按块渲染：Markdown 管道表成真表格；其余逐行认标题 / 列表 / 引用 / 键值行。
        for kind, payload in _split_markdown_blocks(text):
            if kind == "table":
                add_data_table(payload["header"], payload["rows"])
                continue
            pending_kv: list[tuple[str, str]] = []
            for line_kind, marker, body in _md_lines(payload):
                labelled = _LABEL_LINE_RE.match(body) if line_kind == "text" else None
                if labelled and not _is_time_colon(labelled.group(1), labelled.group(3)) and "<" not in labelled.group(1):
                    pending_kv.append((labelled.group(1).strip(), labelled.group(3).strip()))
                    continue
                if pending_kv:
                    add_kv_table(pending_kv)
                    pending_kv = []
                if line_kind in {"blank", "rule"}:
                    continue
                if line_kind == "heading":
                    p = doc.add_paragraph()
                    p.paragraph_format.space_before = Pt(6)
                    style_run(p.add_run(body.replace("**", "")), size=11, bold=True, color="0F766E")
                elif line_kind in {"bullet", "ordered"}:
                    p = doc.add_paragraph(style="List Bullet" if line_kind == "bullet" else "List Number")
                    add_inline_runs(p, body)
                elif line_kind == "quote":
                    p = doc.add_paragraph(style=style)
                    p.paragraph_format.left_indent = Inches(0.25)
                    add_inline_runs(p, body, size=9.8, color="66706D")
                else:
                    p = doc.add_paragraph(style=style)
                    add_inline_runs(p, body, bold_label=True)
            if pending_kv:
                add_kv_table(pending_kv)

    def set_outline_level(paragraph: Any, level: int) -> None:
        # 给段落挂大纲级别（0=一级）：Word 导航窗格/自动目录识别 outlineLvl，无需换 Heading 视觉样式。
        p_pr = paragraph._p.get_or_add_pPr()
        outline = OxmlElement("w:outlineLvl")
        outline.set(qn("w:val"), str(level))
        p_pr.append(outline)

    def add_heading_block(text: str, *, level: int = 1, bookmark: str = "") -> None:
        table = doc.add_table(rows=1, cols=1)
        table.autofit = False
        set_table_full_width(table)
        table.columns[0].width = docx_content_width
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        cell = table.cell(0, 0)
        cell.width = docx_content_width
        set_cell_shading(cell, "EEF6F2")
        set_cell_border(cell)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        set_outline_level(p, 0 if level == 1 else 1)
        p.paragraph_format.keep_with_next = True   # 标题不落在页底、和正文分家
        run = p.add_run(text)
        style_run(run, size=16 if level == 1 else 12.5, bold=True, color="14211F" if level == 1 else "0F766E")
        if bookmark:
            mark = str(next(bookmark_ids))
            start = OxmlElement("w:bookmarkStart")
            start.set(qn("w:id"), mark)
            start.set(qn("w:name"), bookmark)
            end = OxmlElement("w:bookmarkEnd")
            end.set(qn("w:id"), mark)
            p._p.insert(p._p.index(run._r), start)
            p._p.append(end)
        doc.add_paragraph().paragraph_format.keep_with_next = True

    def add_hyperlink(paragraph: Any, url: str, text: str, *, size: float, bold: bool, italic: bool, strike: bool) -> None:
        # 真超链接（w:hyperlink + 外部关系），不是蓝色文字。
        from docx.opc.constants import RELATIONSHIP_TYPE as RT

        rel_id = paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True)
        link = OxmlElement("w:hyperlink")
        link.set(qn("r:id"), rel_id)
        run = paragraph.add_run(text)
        style_run(run, size=size, bold=bold, color="0F766E")
        run.italic = italic or None
        run.font.strike = strike or None
        run.font.underline = True
        link.append(run._r)
        paragraph._p.append(link)

    def add_cite_link(paragraph: Any, cite: str, *, size: float, bold: bool) -> None:
        link = OxmlElement("w:hyperlink")
        link.set(qn("w:anchor"), cite)
        run = paragraph.add_run(f"[{cite}]")
        style_run(run, size=size, bold=bold, color="0F766E")
        run.font.underline = True
        link.append(run._r)
        paragraph._p.append(link)

    def add_spans(paragraph: Any, spans: list[Any], *, size: float = 10.2, color: str = "14211F", bold: bool = False) -> None:
        # 调用方 Markdown 的行内片段 → Word run：粗 / 斜 / 删除线 / 行内代码 / 换行 / 超链接；文字原样（不改数字、不换 emoji）。
        for span in spans:
            if span.brk:
                paragraph.add_run().add_break()
                continue
            if span.href:
                add_hyperlink(paragraph, span.href, span.text, size=size, bold=bold or span.bold, italic=span.italic, strike=span.strike)
                continue
            pieces = [span.text] if span.code or not docx_anchors else _CITE_RE.split(span.text)
            for index, piece in enumerate(pieces):
                if index % 2 == 1:
                    if piece in docx_anchors:
                        add_cite_link(paragraph, piece, size=size, bold=bold or span.bold)
                        continue
                    piece = f"[{piece}]"
                if not piece:
                    continue
                run = paragraph.add_run(piece)
                style_run(run, size=size, bold=bold or span.bold, color="0F766E" if span.code else color)
                if span.italic:
                    run.italic = True
            if span.strike:
                run.font.strike = True

    _LIST_STYLES = {(False, 0): "List Bullet", (False, 1): "List Bullet 2", (False, 2): "List Bullet 3",
                    (True, 0): "List Number", (True, 1): "List Number 2", (True, 2): "List Number 3"}

    def add_markdown(text: str, target: Any = None, *, depth: int = 0, quote: bool = False, tables: list[Any] | None = None,
                     toc: bool = False) -> None:
        # 调用方 Markdown 的块树（reports/markdown.py，PDF 画同一棵）。target = 文档或卡片格子；卡片里的表格交给 tables，排在卡片下方。
        from horosa_skill.reports import markdown as md

        target = doc if target is None else target
        color, size = ("66706D", 9.8) if quote else ("14211F", 10.2)

        def blocks_into(blocks: list[Any], depth: int, quote: bool) -> None:
            for block in blocks:
                if isinstance(block, md.Paragraph):
                    p = target.add_paragraph()
                    if depth or quote:
                        p.paragraph_format.left_indent = Inches(0.25 * (depth + (1 if quote else 0)))
                    add_spans(p, block.spans, size=size if not quote else 9.8, color=color if not quote else "66706D")
                elif isinstance(block, md.Heading):
                    p = target.add_paragraph()
                    p.paragraph_format.space_before = Pt(6)
                    if toc and block.level <= 2 and not depth and not quote:
                        set_outline_level(p, 1)  # 解读正文的一、二级标题进 Word 目录（与 PDF 同）
                    add_spans(p, block.spans, size=11, bold=True, color="0F766E")
                elif isinstance(block, md.ListBlock):
                    style_name = _LIST_STYLES[(block.ordered, min(depth, 2))]
                    for number, item in enumerate(block.items, start=block.start):
                        p = target.add_paragraph(style=style_name)
                        if block.ordered and block.start != 1 and number == block.start:
                            pass  # Word 的编号从 1 起；起始号不同的情形少见，内容照印
                        rest = item
                        if item and isinstance(item[0], md.Paragraph):
                            add_spans(p, item[0].spans, size=size, color=color)
                            rest = item[1:]
                        blocks_into(rest, depth + 1, quote)
                elif isinstance(block, md.Quote):
                    blocks_into(block.children, depth, True)
                elif isinstance(block, md.Code):
                    p = target.add_paragraph()
                    p.paragraph_format.left_indent = Inches(0.25 * (depth + 1))
                    for index, code_line in enumerate(block.text.split("\n")):
                        if index:
                            p.add_run().add_break()
                        style_run(p.add_run(code_line), size=9.2, color="0F766E")
                elif isinstance(block, md.Table):
                    header = [_MdCell.of(cell) for cell in block.header]
                    rows = [[_MdCell.of(cell) for cell in row] for row in block.rows]
                    if tables is not None:
                        tables.append({"header": header, "rows": rows})
                    else:
                        add_data_table(header, rows)
                elif isinstance(block, md.Rule):
                    p = target.add_paragraph()
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    style_run(p.add_run("· · ·"), size=9, color="66706D")

        blocks_into(md.parse(text), depth, quote)

    def add_card(title_text: str, body_text: str, *, accent: str = "0F766E") -> None:
        table = doc.add_table(rows=1, cols=1)
        table.autofit = False
        set_table_full_width(table)
        table.columns[0].width = docx_content_width
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        cell = table.cell(0, 0)
        cell.width = docx_content_width
        set_cell_shading(cell, "FFFFFF")
        set_cell_border(cell, color="DFE7E1")
        set_left_border(cell, color=accent, size="28")
        p = cell.paragraphs[0]
        title_run = p.add_run(title_text)
        style_run(title_run, size=12.5, bold=True, color=accent)
        # 卡片内表格：渲染在卡片下方为独立真表格（表格嵌单元格在窄卡内可读性差）。
        add_markdown(body_text, cell, tables=pass_through_tables)
        doc.add_paragraph()
        while pass_through_tables:
            payload = pass_through_tables.pop(0)
            add_data_table(payload["header"], payload["rows"])

    pass_through_tables: list[dict[str, Any]] = []

    def add_figures(figures: list[dict[str, Any]]) -> None:
        # 盘图：十二宫 / 九宫格子盘画成 Word 表格；星盘轮 / 卦图 / 太乙盘 / 90° 度盘画成位图（与 PDF 同一份规格）。
        from horosa_skill.reports import figures as figure_kit

        image_fonts = _drawing_font_files(script)
        for figure in figures:
            kind = figure.get("kind")
            drawing = None
            if figure_kit.is_drawn(figure) and image_fonts is not None:
                from reportlab.lib import colors as rl_colors

                regular, bold = image_fonts["names"]
                drawing = figure_kit.figure_drawing(figure, 420 if kind in {"hexagram", "taiyi", "grid12"} else 380, regular, bold, rl_colors)
            if drawing is None and (kind == "app" or (figure_kit.is_drawn(figure) and kind in figure_kit.DRAWN_KINDS)):
                continue  # 矢量图拿不到字体文件 / 只有 app 画得出的盘没画成：跳过图、留文字说明
            if drawing is not None:
                # 矢量图转位图嵌进 Word（Pillow 画，不依赖 renderPM）；拿不到字体文件就跳过图、留文字说明。
                from horosa_skill.reports.app_charts import glyph_font_files

                png = figure_kit.drawing_to_png(drawing, {**image_fonts["files"], **glyph_font_files()}, photo_jpeg=True)
                if png is None:
                    continue
                import io

                picture = doc.add_paragraph()
                picture.alignment = WD_ALIGN_PARAGRAPH.CENTER
                shape = picture.add_run().add_picture(io.BytesIO(png), width=Inches(4.2 if kind == "hexagram" else 4.6))
                notes = [figure.get("title"), *figure_kit.figure_notes(figure, t)]
                # 替代文字（读屏软件念的那句）：图名 + 图例说明，只描述盘的结构、不做解读（Word 无障碍指南）。
                shape._inline.docPr.set("descr", "；".join(str(n) for n in notes if n)[:1000])
                caption = doc.add_paragraph()
                caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
                style_run(caption.add_run("　".join(str(n) for n in notes if n)), size=8.6, color="66706D")
                continue
            grid = 4 if kind == "grid12" else 3
            table = doc.add_table(rows=grid, cols=grid)
            table.autofit = False
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            width = docx_content_width / grid
            for row in table.rows:
                for cell in row.cells:
                    cell.width = width
                    set_cell_border(cell, color="C9D3CE")
            for item in figure.get("cells") or []:
                position = figure_kit.grid_position(figure, item)
                if not position:
                    continue
                cell = table.cell(*position)
                if item.get("emphasis"):
                    set_cell_shading(cell, "EEF6F2")
                paragraph = cell.paragraphs[0]
                style_run(paragraph.add_run(str(item.get("title") or "")), size=8.6, bold=True, color="0F766E")
                if item.get("label") and kind == "grid12":
                    style_run(paragraph.add_run("　" + str(item["label"])), size=8.6 if figure.get("cell_style") != "liureng" else 14,
                              bold=figure.get("cell_style") == "liureng", color="66706D" if figure.get("cell_style") != "liureng" else "14211F")
                for line in item.get("lines") or []:
                    if line:
                        style_run(cell.add_paragraph().add_run(str(line)), size=8.2, color="14211F")
                if item.get("label") and kind == "grid9":
                    style_run(cell.add_paragraph().add_run(str(item["label"])), size=8.2, color="B7791F")
            if kind == "grid12":
                center = table.cell(1, 1).merge(table.cell(2, 2))
                set_cell_shading(center, "F3F7F5")
                info = figure.get("center") or {}
                style_run(center.paragraphs[0].add_run(str(info.get("title") or "")), size=11, bold=True, color="0F766E")
                columns = info.get("columns") or []
                for r in range(4 if columns else 0):  # 六壬四课竖格（右起一课）：课名 / 天将 / 上神 / 下神
                    cells = [str(col.get("title") or "") if r == 0 else str((col.get("lines") or ["", "", ""])[r - 1]) for col in columns]
                    style_run(center.add_paragraph().add_run("　".join(cells)), size=9 if r else 8, bold=r == 2,
                              color="14211F" if r else "66706D")
                for line in info.get("lines") or []:
                    style_run(center.add_paragraph().add_run(str(line)), size=8.8, color="14211F")
            caption = doc.add_paragraph()
            caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
            notes = [*figure_kit.figure_notes(figure, t), figure.get("title")]  # 含 legend（自绘格子盘的画法说明）
            style_run(caption.add_run("　".join(str(x) for x in notes if x)), size=8.6, color="66706D")
        if image_fonts is None and any(f.get("kind") in figure_kit.DRAWN_KINDS for f in figures):
            note = doc.add_paragraph()
            style_run(note.add_run(t("图形盘图（星盘 / 卦象 / 太乙盘 / 度盘）见同一报告的 PDF 版；下文为完整的位置与相位表。")), size=9, color="66706D")

    ai_report = document.get("ai_report") if isinstance(document.get("ai_report"), dict) else {}
    display_question = str(document.get("intro_text") or "") or _display_question(document, ai_report, t)
    cover = doc.add_table(rows=3, cols=1)
    cover.autofit = False
    set_table_full_width(cover)
    cover.columns[0].width = docx_content_width
    cover.alignment = WD_TABLE_ALIGNMENT.CENTER
    for row in cover.rows:
        cell = row.cells[0]
        cell.width = docx_content_width
        set_cell_shading(cell, "11231F")
        set_cell_border(cell, color="24443E", size="10")
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    p = cover.cell(0, 0).paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(str(document.get("cover_label") or t("专业咨询报告")))
    style_run(run, size=9.5, color="DBE8E3")
    p = cover.cell(1, 0).paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(str(document.get("cover_title") or document.get("title") or t("结构化咨询报告")))
    style_run(run, size=27, bold=True, color="FFFFFF")
    p = cover.cell(2, 0).paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta = str(document.get("cover_meta") or t("结构化解读 · 行动建议 · 风险提示"))
    run = p.add_run(meta)
    style_run(run, size=9.5, color="DBE8E3")
    doc.add_paragraph()

    # 目录：TOC 域（取大纲级别 1-2），Word 打开时经 updateFields 自动生成、可点击跳转。
    toc_head = doc.add_paragraph()
    toc_run = toc_head.add_run(t("目录"))
    style_run(toc_run, size=13, bold=True, color="0F766E")
    toc_paragraph = doc.add_paragraph()
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), 'TOC \\o "1-2" \\h \\z \\u')
    # 域的缓存结果预填各章标题：WPS / Pages / 网页预览这些不更新域的软件也能看到一份目录；
    # Word 打开时照常按 updateFields 重建成带页码、可点击的目录。
    placeholder = OxmlElement("w:r")
    # 占位目录与真实目录同源：
    # 按下面真的会写成标题块（带大纲级别）的那一串排。
    toc_lines = [t("目录（Word 中右键「更新域」生成页码）"), str(document.get("intro_heading") or t("解读目标"))]
    toc_lines += [str(section.get("title") or t("基本信息")) for section in _human_sections(document) if section.get("group") == "basis"]
    toc_lines += [(f"{block.cite} · {block.text}" if block.cite else block.text) for block in body_blocks(document, t)
                  if block.kind in {"heading", "part", "section"}]
    for index, line in enumerate(toc_lines):
        if index:
            placeholder.append(OxmlElement("w:br"))
        text_element = OxmlElement("w:t")
        text_element.set(qn("xml:space"), "preserve")
        text_element.text = line
        placeholder.append(text_element)
    fld.append(placeholder)
    toc_paragraph._p.append(fld)
    settings_element = doc.settings.element
    update_fields = settings_element.find(qn("w:updateFields"))
    if update_fields is None:
        update_fields = OxmlElement("w:updateFields")
        settings_element.append(update_fields)
    update_fields.set(qn("w:val"), "true")
    doc.add_paragraph()

    add_heading_block(str(document.get("intro_heading") or t("解读目标")))
    add_markdown(display_question)
    human_sections = [s for s in _human_sections(document) if isinstance(s, dict)]
    for section in human_sections:
        if section.get("group") == "basis":
            add_heading_block(str(section.get("title") or t("基本信息")))
            add_text(str(section.get("body") or ""))
    figures = [f for f in document.get("figures") or [] if isinstance(f, dict)]
    for block in body_blocks(document, t):
        if block.kind == "card":
            add_card(block.text, block.body, accent=_DOCX_ACCENTS[block.role])
        elif block.kind == "heading":
            add_heading_block(block.text, level=_DOCX_HEADING_LEVELS[block.role])
        elif block.kind == "body":  # 调用方写的（解读正文 / 摘要）：Markdown 块树
            add_markdown(block.body, toc=True)
        elif block.kind == "part":
            doc.add_page_break()
            add_heading_block(block.text)
        elif block.kind == "note":
            style_run(doc.add_paragraph().add_run(block.text), size=9, color="66706D")
        elif block.kind == "figures":
            add_figures(figures)
        elif block.kind == "section":
            add_heading_block(f"{block.cite} · {block.text}" if block.cite else block.text, level=2 if block.in_part else 1,
                              bookmark=block.cite if block.cite in docx_anchors else "")
            add_text(block.body)
        # orphan_figures：DOCX 一直不补印（盘图只跟着「完整盘面」走）

    # 文档元数据：文件属性可检索/归档（标题/作者/主题/关键词/创建时间）。
    # OOXML core property 单项硬限 255 字符；search_index 里可能混入整段长文本，先滤短词再截断。
    source_meta = document.get("source") if isinstance(document.get("source"), dict) else {}
    props = doc.core_properties
    props.title = _core_prop_text(document.get("title") or t("结构化咨询报告"))
    props.author = "Horosa Skill"
    props.subject = _core_prop_text(source_meta.get("technique_label") or source_meta.get("tool_name") or "")
    # 文件属性的关键词给人检索用：技法名 + 正文里真有的章名。此前取检索索引的键，混着「直接回答」「证据绑定」
    # 这类模板内部用语与 bazi_birth 这类内部标识。
    candidates = [source_meta.get("technique_label"), *(section.get("title") for section in _human_sections(document))]
    short_keywords = [str(k).strip() for k in candidates
                      if k and str(k).strip() and len(str(k).strip()) <= 24 and not _INTERNAL_KEYWORD_RE.match(str(k).strip())]
    props.keywords = _core_prop_text(", ".join(dict.fromkeys(short_keywords[:12])))
    props.comments = "Generated by Horosa Skill report renderer"
    # python-docx 的模板自带 2013-12-23 的创建 / 修改时间与空的修改人：写成这次生成的时刻。
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc).replace(microsecond=0)
    props.created = now
    props.modified = now
    props.last_modified_by = "Horosa Skill"
    props.revision = 1
    props.language = _docx_lang(script)
    _docx_apply_language_and_font_fallback(doc, script, font_name, qn)

    # 页脚：报告标题 + 「第 X 页 / 共 Y 页」域（与 PDF 页脚对齐）。
    doc.sections[0].different_first_page_header_footer = True  # 封面不印页脚（与 PDF 一致）
    footer = doc.sections[0].footer
    footer_p = footer.paragraphs[0]
    footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = footer_p.add_run(f"{props.title}　·　{t('第')} ")  # 标题已转过，不能再转（不幂等）
    style_run(title_run, size=8, color="66706D")
    for instr in ("PAGE", "NUMPAGES"):
        fld_page = OxmlElement("w:fldSimple")
        fld_page.set(qn("w:instr"), instr)
        run_el = OxmlElement("w:r")
        text_el = OxmlElement("w:t")
        text_el.text = "1"
        run_el.append(text_el)
        fld_page.append(run_el)
        footer_p._p.append(fld_page)
        if instr == "PAGE":
            mid_run = footer_p.add_run(t(" 页 / 共 "))
            style_run(mid_run, size=8, color="66706D")
    tail_run = footer_p.add_run(t(" 页"))
    style_run(tail_run, size=8, color="66706D")

    doc.save(str(output_path))


# DOCX 的中文字体名候选：(本机探测的文件, 简体名, 繁体名, 香港名)。DOCX 不嵌入字体，名字写给**打开文档的那台电脑**看；
# 本机有哪款就写哪款（异机打开时 Word 再按字体表里的备用名 / 字符集找替身，见 _DOCX_FONT_FALLBACK）。
_DOCX_FONT_CANDIDATES: tuple[tuple[tuple[str, ...], str, str, str], ...] = (
    (("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/msyh.ttf"), "Microsoft YaHei", "", ""),
    (("C:/Windows/Fonts/msjh.ttc", "C:/Windows/Fonts/msjh.ttf"), "", "Microsoft JhengHei", "Microsoft JhengHei"),
    (("/System/Library/Fonts/PingFang.ttc",), "PingFang SC", "PingFang TC", "PingFang HK"),
    (("/System/Library/Fonts/Supplemental/Songti.ttc",), "Songti SC", "Songti TC", "Songti TC"),
    (("/System/Library/Fonts/Supplemental/Arial Unicode.ttf",), "Arial Unicode MS", "Arial Unicode MS", "Arial Unicode MS"),
    (("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc"),
     "Noto Sans CJK SC", "Noto Sans CJK TC", "Noto Sans CJK HK"),
)
# 本机一款中文字体都没有（CI 的 ubuntu、精简的 Linux 服务器）：写一款读者那边最可能有的中文字体。
# 🔴 此前退成 "Arial"——w:eastAsia 指向一款没有中文字形的字体，而 Arial 本来就在模板字体表里，字体替身信息
# （altName / charset 86 / 88）也就加不进去：异机打开只能乱猜（v0.50.0-dev，CI Linux 红、本机绿）。
_DOCX_PORTABLE_FONT = {"sc": "Microsoft YaHei", "tc": "Microsoft JhengHei", "hk": "Microsoft JhengHei"}


def _docx_font_name(script: str = SIMPLIFIED) -> str:
    """正文与 w:eastAsia 用的中文字体名。繁体用繁体字形的字体（简体字体也能显示多数繁体字，但字形是大陆规范，台港读者一眼看出不对）。"""
    column = 0 if script == SIMPLIFIED else 2 if script == TRADITIONAL_HK else 1
    for paths, *names in _DOCX_FONT_CANDIDATES:
        name = names[column]
        if name and any(Path(path).exists() for path in paths):
            return name
    return _DOCX_PORTABLE_FONT["sc" if script == SIMPLIFIED else "hk" if script == TRADITIONAL_HK else "tc"]


_INTERNAL_KEYWORD_RE = re.compile(r"^(?:[a-z0-9]+(?:[_\-][a-z0-9]+)*|[0-9a-f]{16,})$")
# 字体在打开文档的电脑上没有时，Word 按字体表里的备用名 / 字符集 / 字族找替身（不同平台各有一款中文字体）。
# charset：86 = GB2312（简体），88 = Big5（繁体），按十六进制写。
_DOCX_FONT_FALLBACK = {
    "sc": {"altName": "Microsoft YaHei", "serif_altName": "SimSun", "charset": "86"},
    "tc": {"altName": "Microsoft JhengHei", "serif_altName": "PMingLiU", "charset": "88"},
}


def _docx_lang(script: str) -> str:
    return "zh-CN" if script == SIMPLIFIED else "zh-HK" if script == TRADITIONAL_HK else "zh-TW"


def _docx_apply_language_and_font_fallback(doc: Any, script: str, font_name: str, qn: Any) -> None:
    """文档语言与字体替身（评审 R-14）：模板的 w:lang 是 en-US（东亚文字也标 en-US），拼写检查与断行都按英文来；
    正文字体是出报告那台电脑上的字体名（PingFang SC / 宋体…），换平台打开没有这款字体时 Word 只能乱猜。"""
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.oxml import OxmlElement

    lang = _docx_lang(script)
    for lang_element in doc.styles.element.iter(qn("w:lang")):
        lang_element.set(qn("w:val"), lang)
        lang_element.set(qn("w:eastAsia"), lang)
    defaults = doc.styles.element.find(qn("w:docDefaults"))
    rpr = defaults.find(qn("w:rPrDefault")).find(qn("w:rPr")) if defaults is not None else None
    if rpr is not None and rpr.find(qn("w:lang")) is None:
        element = OxmlElement("w:lang")
        element.set(qn("w:val"), lang)
        element.set(qn("w:eastAsia"), lang)
        rpr.append(element)
    kind = _DOCX_FONT_FALLBACK["sc" if script == SIMPLIFIED else "tc"]
    serif = any(word in font_name for word in ("Song", "Ming", "Sim", "宋", "明"))
    entry = (
        f'<w:font w:name="{html.escape(font_name, quote=True)}">'
        f'<w:altName w:val="{kind["serif_altName"] if serif else kind["altName"]}"/>'
        f'<w:charset w:val="{kind["charset"]}"/><w:family w:val="{"roman" if serif else "swiss"}"/>'
        '<w:pitch w:val="variable"/></w:font>'
    )
    try:
        table = doc.part.part_related_by(RT.FONT_TABLE)
    except KeyError:
        return
    blob = table.blob.decode("utf-8")
    if f'w:name="{html.escape(font_name, quote=True)}"' not in blob and "</w:fonts>" in blob:
        table._blob = blob.replace("</w:fonts>", entry + "</w:fonts>").encode("utf-8")


def _docx_apply_base_styles(doc: Any, font_name: str, qn: Any, Pt: Any, RGBColor: Any) -> None:
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = font_name
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), font_name)
    normal.font.size = Pt(10.2)
    normal.font.color.rgb = RGBColor.from_string("14211F")
    for style_name, size, color in [
        ("Title", 27, "14211F"),
        ("Heading 1", 16, "14211F"),
        ("Heading 2", 12.5, "0F766E"),
        ("List Bullet", 9.5, "66706D"),
    ]:
        try:
            style = styles[style_name]
        except KeyError:
            continue
        style.font.name = font_name
        style._element.rPr.rFonts.set(qn("w:eastAsia"), font_name)
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string(color)


def _core_prop_text(value: Any, limit: int = 255) -> str:
    """OOXML core property 文本硬限 255 字符，超限写入会直接抛错，统一在此截断。"""
    text = str(value or "").strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"
