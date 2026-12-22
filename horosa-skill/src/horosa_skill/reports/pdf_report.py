"""把报告文档画成带标签的 PDF（PDF/UA-1）。"""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

from horosa_skill.reports.layout import _human_sections, body_blocks
from horosa_skill.reports.markup import (
    _LABEL_LINE_RE,
    _MdCell,
    _column_widths,
    _display_question,
    _drop_empty_columns,
    _esc,
    _is_time_colon,
    _labeler,
    _local_date,
    _md_inline,
    _md_lines,
    _md_spans_markup,
    _plain,
    _split_markdown_blocks,
    _transpose_wide_table,
    _visual_width,
)
from horosa_skill.reports.report_fonts import _pdf_glyph_fallback, _pdf_symbols, _register_pdf_fonts
from horosa_skill.textscript import SIMPLIFIED, TRADITIONAL_HK


_PDF_HEADING_LEVELS = {"summary": 0, "ai_topic": 0, "ai_section": 1, "figures": 1}
_LISTING_MIN_LINES = 14  # 连续这么多条互不相干的短行才分栏排（几行的小段照常一行一段）
# PDF 版面的「长」：格子 / 键值的值超过这么多字就按可跨页的方式排；标题超过这么多字就不进标题条（见 _render_pdf）。
_LONG_CELL_CHARS = 400
_LONG_HEADING_CHARS = 120
_PANEL_MIN_ROW_HEIGHT = 12.0  # 分栏清单一行的最小高度（8.8 pt 字、行距 12.4 + 上下各 1.6 内边距，取保守下限）


_KINSOKU_NO_START = "，：；？！）》〉」』】〕…·．％、。"
_KINSOKU_NO_END = "（《〈「『【〔"


def _extend_kinsoku() -> None:
    """reportlab 的行首 / 行尾禁则表只有半角 , : 与部分日文标点，全角 ，：；（） 不在里面——报告里 229 行以「，、」开头
    （v0.43 评审）。补进去（只增不删，幂等）；wordWrap="CJK" 的段落按它断行。"""
    from reportlab.lib import textsplit

    missing_start = "".join(ch for ch in _KINSOKU_NO_START if ch not in textsplit.ALL_CANNOT_START)
    if missing_start:
        textsplit.ALL_CANNOT_START += missing_start
    missing_end = "".join(ch for ch in _KINSOKU_NO_END if ch not in textsplit.ALL_CANNOT_END)
    if missing_end:
        textsplit.ALL_CANNOT_END += missing_end


def _mostly_latin(markup: str) -> bool:
    text = re.sub(r"<[^>]+>", "", markup)
    latin = sum(1 for ch in text if ch.isascii() and ch.isalpha())
    cjk = sum(1 for ch in text if ord(ch) >= 0x2E80)
    return latin >= 6 and latin > cjk * 2


_LINES_PER_FLOWABLE = 40
# 兜底（_render_pdf 里的 Guarded）摊开过的块：只给测试看「这块是正常排出来的，还是靠兜底」。
LAYOUT_SPILLS: list[str] = []


def _line_groups(spans: list[Any], size: int) -> list[list[Any]]:
    """按换行把一段的行内片段切成每组至多 size 行（组间的那个换行去掉：组本身就是新的一行）。"""
    groups: list[list[Any]] = [[]]
    lines = 0
    for span in spans:
        if span.brk:
            lines += 1
            if lines % size == 0:
                groups.append([])
                continue
        groups[-1].append(span)
    return [group for group in groups if group] or [[]]


def _code_markup(text: str) -> str:
    """代码块：保留缩进与换行（空格转不断行空格），不解释里面的任何记号。"""
    return "<br/>".join(html.escape(line).replace(" ", "&nbsp;") for line in str(text).split("\n")) or "&nbsp;"


def _label_first_widths(header: list[str], rows: list[list[str]], total: float) -> list[float]:
    """转置后的盘式表：首列（干支 / 藏干…）按内容定宽，其余各柱等宽——四柱并排要齐。"""
    first = max([_visual_width(header[0])] + [_visual_width(row[0]) for row in rows if row])
    first_width = min(max(first * 5.2 + 14.0, total * 0.12), total * 0.28)
    rest = (total - first_width) / max(len(header) - 1, 1)
    return [first_width] + [rest] * (len(header) - 1)


def _panel_count(widths: list[int], *, budget: int) -> int:
    """一列短行（或一张窄表）能并排放几栏：每栏需要 sum(widths) 个视觉宽度单位，整页约 budget 个。"""
    need = max(sum(widths), 1) + 2
    return max(1, min(3, budget // need))



def _render_pdf(document: dict[str, Any], output_path: Path, script: str = SIMPLIFIED) -> list[str]:
    """排版并写出 PDF；返回要告诉调用方的事（如：没有可嵌入的中文字体）。"""
    cite_anchors = frozenset(
        str(section.get("cite_id")) for section in _human_sections(document) if section.get("group") == "chart" and section.get("cite_id")
    )

    def inline(text: str) -> str:
        if isinstance(text, _MdCell):
            return text.markup(cite_anchors)
        return _md_inline(text, cite_anchors)

    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_RIGHT
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        CondPageBreak, Flowable, KeepTogether, PageBreak, SimpleDocTemplate, Spacer, TableStyle,
    )
    from reportlab.platypus.tables import Table as RLTable
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.pdfbase.ttfonts import TTFont

    _extend_kinsoku()
    font_name, bold_font_name = _register_pdf_fonts(pdfmetrics, UnicodeCIDFont, TTFont, script)
    t = _labeler(script, document.get("interface"))
    # 本机没有能嵌入的中文 TrueType：PDF 用 reportlab 自带的 CID 字体（不嵌入，由阅读器的中文字体显示）。此前静默如此：
    # 换台电脑打开字形可能不同、个别符号缺字。结果的 warnings 与 PDF 封面都写明，并说怎么办。
    font_note = "" if isinstance(pdfmetrics.getFont(font_name), TTFont) else t(
        "本机没有可嵌入的中文字体，这份 PDF 的中文由阅读器自带的字体显示（未嵌入）：换一台电脑打开，字形可能不同，个别符号可能缺字。"
        "装一款中文 TrueType 字体（如 Noto Sans CJK）后重出即可嵌入。")
    # 主字体缺字形的生僻字（Ext-B 起，如《灵棋经》里的 𡛸 𤣥 𥦗）交给补字字体画——不补就是方块。下面所有 Paragraph 都经它。
    patch_glyphs = _pdf_glyph_fallback(pdfmetrics, TTFont, font_name, bold_font_name, script)
    # 带标签 PDF（PDF/UA-1，reports/pdf_tagging.py）：段落打 P / H 标签，版式表的底色与框线标 Artifact，数据表格子是 TH / TD。
    from horosa_skill.reports import pdf_tagging as tagging

    _Paragraph = tagging.TaggedParagraph
    def _own_font(table: Any) -> Any:
        # reportlab 画字符串格子（含占位的空串）前会 setFont 成格子样式的字体，缺省是不嵌入的 Helvetica——PDF 里就多了一款没嵌入的
        # 字体，「PDF/UA-1」的声明就不成立。每张表的格子字体都设成报告字体。
        table.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), font_name)]))
        return table

    def Table(*args: Any, **kwargs: Any) -> Any:  # noqa: N802 - 下文所有版式表沿用原名
        return _own_font(tagging.layout_table(*args, **kwargs))

    def data_table(*args: Any, **kwargs: Any) -> Any:
        return _own_font(tagging.data_table(*args, **kwargs))
    heading_tags = {
        "HorosaCoverTitle": "H1", "HorosaPart": "H1",
        "HorosaHeading": "H2", "HorosaSection0": "H2", "HorosaTocTitle": "H2",
        "HorosaSection1": "H3", "HorosaSubHeading": "H3", "HorosaCoverSection": "H3", "CardTitle": "H3",
        "HorosaInnerHeading": "H4",
    }

    latin_styles: dict[str, Any] = {}

    def Paragraph(text: str, *args: Any, **kwargs: Any) -> Any:  # noqa: N802 - 与 reportlab 同名，下文调用点不变
        # 以西文为主的段落（North Node、King of Cups、中点名）不走 CJK 断行——那会把单词拆成「North Nod / e」。
        style = args[0] if args else kwargs.get("style")
        if style is not None and getattr(style, "wordWrap", None) == "CJK" and _mostly_latin(text):
            if style.name not in latin_styles:
                latin_styles[style.name] = ParagraphStyle(f"{style.name}Latin", parent=style, wordWrap=None)
            if args:
                args = (latin_styles[style.name], *args[1:])
            else:
                kwargs["style"] = latin_styles[style.name]
        paragraph = _Paragraph(patch_glyphs(_pdf_symbols(text)), *args, **kwargs)
        paragraph.pdf_tag = heading_tags.get(str(getattr(paragraph.style, "name", "")).removesuffix("Latin"), "P")
        return paragraph

    styles = getSampleStyleSheet()
    page_width, page_height = A4
    left_margin = right_margin = 22 * mm
    top_margin = bottom_margin = 18 * mm
    # Frame 四边各有 6 pt 内边距：可用宽 = 版心 − 12。
    content_width = page_width - left_margin - right_margin - 12
    ink = colors.HexColor("#14211f")
    muted = colors.HexColor("#66706d")
    green = colors.HexColor("#0f766e")
    amber = colors.HexColor("#b7791f")
    paper = colors.HexColor("#fbfaf5")
    pale = colors.HexColor("#eef6f2")
    line = colors.HexColor("#d8ded9")
    stripe = colors.HexColor("#f7faf8")
    dark = colors.HexColor("#11231f")

    base = ParagraphStyle(
        "HorosaBody",
        parent=styles["BodyText"],
        fontName=font_name,
        fontSize=10,
        leading=16.5,
        textColor=ink,
        spaceAfter=4,
        wordWrap="CJK",  # 中文按字断行 + 行首禁则（标点不落行首，见 _extend_kinsoku）
    )
    cover_title = ParagraphStyle(
        "HorosaCoverTitle",
        parent=styles["Title"],
        fontName=bold_font_name,
        fontSize=27,
        leading=34,
        textColor=colors.white,
        alignment=TA_CENTER,
    )
    cover_meta = ParagraphStyle(
        "HorosaCoverMeta",
        parent=base,
        fontName=font_name,
        fontSize=10.5,
        leading=16,
        textColor=colors.HexColor("#dbe8e3"),
        alignment=TA_CENTER,
    )
    heading = ParagraphStyle(
        "HorosaHeading",
        parent=styles["Heading1"],
        fontName=bold_font_name,
        fontSize=15,
        leading=21,
        textColor=ink,
        spaceBefore=14,
        spaceAfter=8,
    )
    subheading = ParagraphStyle(
        "HorosaSubHeading",
        parent=styles["Heading2"],
        fontName=bold_font_name,
        fontSize=11.5,
        leading=17,
        textColor=green,
        spaceBefore=8,
        spaceAfter=5,
    )
    cover_label_style = ParagraphStyle("HorosaCoverLabel", parent=cover_meta, fontSize=9.5, leading=14,
                                       textColor=colors.HexColor("#e9c46a"))
    cover_section_style = ParagraphStyle("HorosaCoverSection", parent=base, fontName=bold_font_name, fontSize=10.5,
                                         leading=15, textColor=green, spaceAfter=4)
    cover_note_style = ParagraphStyle("HorosaCoverNote", parent=base, fontSize=8.8, leading=13.5, textColor=muted,
                                      spaceAfter=0)
    cover_footnote_style = ParagraphStyle("HorosaCoverFootnote", parent=base, fontSize=8, leading=12, textColor=muted)
    toc_title_style = ParagraphStyle("HorosaTocTitle", parent=heading, fontSize=17, leading=24, spaceBefore=4,
                                     spaceAfter=10)
    cover_key = ParagraphStyle("HorosaCoverKey", parent=base, fontSize=8.4, leading=12, textColor=muted, spaceAfter=0)
    cover_value = ParagraphStyle("HorosaCoverValue", parent=base, fontName=bold_font_name, fontSize=10, leading=14,
                                 spaceAfter=0)

    def cover_info_grid(pairs: list[tuple[str, str]]) -> Any:
        # 封面信息卡：每格「小字键 / 粗体值」上下两行，三格一排；长值（所问、地点全称）独占一整排。
        cells: list[list[Any]] = []
        row: list[Any] = []
        spans: list[tuple[int, int]] = []
        per_row = 3
        for key, value in pairs:
            cell = [Paragraph(_esc(key), cover_key), Paragraph(inline(value), cover_value)]
            if _visual_width(value) > 24:
                if row:
                    cells.append(row + [""] * (per_row - len(row)))
                    row = []
                spans.append((len(cells), len(cells)))
                cells.append([cell] + [""] * (per_row - 1))
                continue
            row.append(cell)
            if len(row) == per_row:
                cells.append(row)
                row = []
        if row:
            cells.append(row + [""] * (per_row - len(row)))
        style = [
            ("BACKGROUND", (0, 0), (-1, -1), colors.white),
            ("BOX", (0, 0), (-1, -1), 0.6, line),
            ("LINEBELOW", (0, 0), (-1, -2), 0.4, line),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]
        style += [("SPAN", (0, r), (-1, r)) for r, _ in spans]
        # splitInRow：「所问」一类长值（上千字）独占的那一行可以续到下一页，不让封面整份排不下。
        return Table(cells, colWidths=[content_width / per_row] * per_row, style=TableStyle(style), splitInRow=1)

    section_styles = [
        ParagraphStyle("HorosaSection0", parent=heading, fontSize=14, leading=19, spaceBefore=0, spaceAfter=0),
        ParagraphStyle("HorosaSection1", parent=heading, fontSize=12.5, leading=17, spaceBefore=0, spaceAfter=0),
    ]
    part_style = ParagraphStyle("HorosaPart", parent=heading, fontSize=19, leading=26, textColor=colors.white)
    inner_heading = ParagraphStyle("HorosaInnerHeading", parent=base, fontName=bold_font_name, fontSize=10.4,
                                   leading=16, textColor=green, spaceBefore=6, spaceAfter=2)
    bullet_style = ParagraphStyle("HorosaBullet", parent=base, leftIndent=14, bulletIndent=3, spaceAfter=2,
                                  bulletFontName=font_name)  # 列表序号与正文同一字体（缺省是不嵌入的 Helvetica）
    quote_style = ParagraphStyle("HorosaQuote", parent=base, leftIndent=12, textColor=muted, fontSize=9.2)
    code_style = ParagraphStyle("HorosaCode", parent=base, fontSize=8.8, leading=13, textColor=green, backColor=stripe,
                                borderPadding=(3, 4, 3, 4), spaceBefore=3, spaceAfter=6, wordWrap="CJK")
    muted_note = ParagraphStyle("HorosaMutedNote", parent=base, fontSize=8.8, leading=13, textColor=muted)
    kv_label = ParagraphStyle("HorosaKvLabel", parent=base, fontName=bold_font_name, fontSize=8.8, leading=13,
                              textColor=muted, spaceAfter=0)
    kv_value = ParagraphStyle("HorosaKvValue", parent=base, fontSize=9.4, leading=13.6, spaceAfter=0)
    toc_styles = [
        ParagraphStyle("HorosaToc0", parent=base, fontName=bold_font_name, fontSize=10, leading=14, leftIndent=0,
                       spaceBefore=3, spaceAfter=0),
        ParagraphStyle("HorosaToc1", parent=base, fontSize=8.8, leading=11.5, leftIndent=14, textColor=muted,
                       spaceBefore=0, spaceAfter=0),
    ]
    toc_page_styles = [ParagraphStyle(f"{style.name}Page", parent=style, leftIndent=0, alignment=TA_RIGHT)
                       for style in toc_styles]

    def toc_table(entries: list[tuple[int, str, str]], pages: dict[str, int]) -> Any:
        # 自绘目录：第一遍页码还不知道就留空（行高不变，版面与第二遍一致），第二遍填上一遍记下的页码。
        rows = []
        for level, text, key in entries:
            depth = min(level, len(toc_styles) - 1)
            page = pages.get(key)
            rows.append([
                Paragraph(f'<a href="#{key}">{_esc(text)}</a>', toc_styles[depth]),
                Paragraph(str(page) if page else "", toc_page_styles[depth]),
            ])
        return Table(
            rows,
            colWidths=[content_width - 18 * mm, 18 * mm],
            style=TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                *[("LINEBELOW", (0, r), (-1, r), 0.3, line) for r, (lv, _, _) in enumerate(entries) if lv == 0],
            ]),
        )

    figures = [f for f in document.get("figures") or [] if isinstance(f, dict)]
    cell_base = ParagraphStyle("HorosaFigCell", parent=base, fontSize=7.6, leading=10.2, spaceAfter=0)
    figure_styles = {
        "cell": cell_base,
        "cell_muted": ParagraphStyle("HorosaFigMuted", parent=cell_base, textColor=muted),
        "cell_strong": ParagraphStyle("HorosaFigStrong", parent=cell_base, fontName=bold_font_name, fontSize=8.2),
        "cell_title": ParagraphStyle("HorosaFigTitle", parent=cell_base, fontName=bold_font_name, fontSize=8.2,
                                     textColor=green),
        "cell_big": ParagraphStyle("HorosaFigBig", parent=cell_base, fontName=bold_font_name, fontSize=15, leading=19,
                                   alignment=TA_CENTER),
        "center_title": ParagraphStyle("HorosaFigCenterTitle", parent=cell_base, fontName=bold_font_name, fontSize=11,
                                       leading=15, alignment=TA_CENTER, textColor=green),
        "center": ParagraphStyle("HorosaFigCenter", parent=cell_base, fontSize=8.4, leading=12, alignment=TA_CENTER),
        "caption": ParagraphStyle("HorosaFigCaption", parent=base, fontSize=8.2, leading=12, textColor=muted,
                                  alignment=TA_CENTER, spaceBefore=2),
    }

    def figure_flowables() -> list[Any]:
        from horosa_skill.reports.figures import pdf_flowables

        return pdf_flowables(figures, content_width=content_width, font=font_name, bold_font=bold_font_name,
                             styles=figure_styles, colors=colors, paragraph=Paragraph, esc=_esc, t=t,
                             table=Table, figure=tagging.TaggedFigure)

    frame_height = page_height - top_margin - bottom_margin - 12

    class Guarded(Flowable):
        """包住一块版式表：照常排；只有在一整页上都排不下、它自己又拆不开时，才把格子里的内容摊成段落照排。"""

        def __init__(self, inner: Any) -> None:
            super().__init__()
            self.inner = inner
            self.keepWithNext = getattr(inner, "keepWithNext", 0)

        def __getattr__(self, name: str) -> Any:  # 目录 / 书签标记、测试读的格子都在里面那块上
            if name == "inner":
                raise AttributeError(name)
            return getattr(self.inner, name)

        def wrap(self, avail_width: float, avail_height: float) -> tuple[float, float]:
            canvas = self.__dict__.get("canv")
            self.width, self.height = (self.inner.wrapOn(canvas, avail_width, avail_height) if canvas is not None
                                       else self.inner.wrap(avail_width, avail_height))
            return self.width, self.height

        def split(self, avail_width: float, avail_height: float) -> list[Any]:
            canvas = self.__dict__.get("canv")
            parts = (self.inner.splitOn(canvas, avail_width, avail_height) if canvas is not None
                     else self.inner.split(avail_width, avail_height))
            if parts or avail_height < frame_height * 0.95:
                return parts
            LAYOUT_SPILLS.append(type(self.inner).__name__)
            return _spill(self.inner)

        def getSpaceBefore(self) -> float:  # noqa: N802 - reportlab 接口名
            return self.inner.getSpaceBefore()

        def getSpaceAfter(self) -> float:  # noqa: N802 - reportlab 接口名
            return self.inner.getSpaceAfter()

        def drawOn(self, canvas: Any, x: float, y: float, _sW: float = 0) -> None:  # noqa: N802 - reportlab 接口名
            self.inner.drawOn(canvas, x, y, _sW)

    card_box = colors.HexColor("#dfe7e1")

    class CardPiece(Flowable):
        """卡片的一块：里面的段落照常排（能拆就跟着拆），外面画白底、框线与左侧色条（标 Artifact）。
        首块画上框、末块画下框；拆开时前半不画下框、后半不画上框——跨页的卡片看起来就是一张续到下一页的卡。"""

        _PAD_X = 11

        def __init__(self, inner: Any, accent: Any, *, first: bool, last: bool) -> None:
            super().__init__()
            self.inner, self.accent, self.first, self.last = inner, accent, first, last
            self._content = [inner]  # 测试与书签沿用「容器」的读法
            self._pad_top = 7 if first else 2
            self._pad_bottom = 7 if last else 2

        def wrap(self, avail_width: float, avail_height: float) -> tuple[float, float]:
            canvas = self.__dict__.get("canv")
            inner_width = avail_width - 2 * self._PAD_X
            room = avail_height - self._pad_top - self._pad_bottom
            _, height = (self.inner.wrapOn(canvas, inner_width, room) if canvas is not None
                         else self.inner.wrap(inner_width, room))
            self.width, self.height = avail_width, height + self._pad_top + self._pad_bottom
            return self.width, self.height

        def split(self, avail_width: float, avail_height: float) -> list[Any]:
            canvas = self.__dict__.get("canv")
            inner_width = avail_width - 2 * self._PAD_X
            room = avail_height - self._pad_top - 2
            parts = (self.inner.splitOn(canvas, inner_width, room) if canvas is not None
                     else self.inner.split(inner_width, room))
            if len(parts) < 2:
                return []
            return [CardPiece(parts[0], self.accent, first=self.first, last=False),
                    *[CardPiece(part, self.accent, first=False, last=self.last and index == len(parts) - 2)
                      for index, part in enumerate(parts[1:])]]

        def draw(self) -> None:
            canvas = self.canv
            tagged = isinstance(canvas, tagging.TaggingCanvas)
            if tagged:
                canvas.artifact_begin()
            canvas.saveState()
            canvas.setFillColor(colors.white)
            canvas.rect(0, 0, self.width, self.height, fill=1, stroke=0)
            canvas.setStrokeColor(card_box)
            canvas.setLineWidth(0.6)
            canvas.line(self.width, 0, self.width, self.height)
            if self.first:
                canvas.line(0, self.height, self.width, self.height)
            if self.last:
                canvas.line(0, 0, self.width, 0)
            canvas.setStrokeColor(self.accent)
            canvas.setLineWidth(3)
            canvas.line(0, 0, 0, self.height)
            canvas.restoreState()
            if tagged:
                canvas.artifact_end()
            self.inner.drawOn(canvas, self._PAD_X, self._pad_bottom)

    def settle_keep_with_next(story: list[Any]) -> list[Any]:
        """标题与它下面的第一块排在同一页（评审 R-10）。不用 reportlab 的 keepWithNext：它把标题与下一块包成 KeepTogether，
        下一块本身是 KeepTogether（整张不拆的小表、盘图）时内层量出来恒为「无限高」，于是每次都强制换页——标题跟着盘图去了下一页，
        上一页留下大半空白。这里自己分组：
        - 下一块是 KeepTogether：把标题（与中间的间距）放进它的内容开头；
        - 下一块不到四分之一页高：标题与它包成一个 KeepTogether；
        - 下一块很长（一大段结论、长表、分栏清单）：不整组挪页，只要求标题下面至少还有 40 mm。
        「完整盘面」这类部分标题的换页高度也在这里按「标题 + 下面第一块正文」现量（_part_room）。"""
        for index, flowable in enumerate(story):
            if getattr(flowable, "_horosa_part_break", False):
                flowable.height = _part_room(story[index + 1:])
        out: list[Any] = []
        index = 0
        while index < len(story):
            flowable = story[index]
            if not getattr(flowable, "keepWithNext", 0) or isinstance(flowable, Spacer):
                out.append(flowable)
                index += 1
                continue
            group = [flowable]
            nxt = index + 1
            while nxt < len(story) and isinstance(story[nxt], Spacer) and not isinstance(story[nxt], CondPageBreak):
                group.append(story[nxt])
                nxt += 1
            for member in group:
                member.keepWithNext = 0
            following = story[nxt] if nxt < len(story) else None
            if isinstance(following, KeepTogether):
                following._content[0:0] = group
                index = nxt
            elif following is not None and not isinstance(following, CondPageBreak) and _height(following) <= frame_height * 0.25:
                if getattr(following, "keepWithNext", 0):  # 连着的小标题：留给下一轮与它自己的下一块分组
                    out.extend(group)
                    index = nxt
                    continue
                out.append(KeepTogether([*group, following]))
                index = nxt + 1
            else:
                out.append(CondPageBreak(40 * mm))
                out.extend(group)
                index = nxt
        return out

    def _height(flowable: Any) -> float:
        """一块的自然高度；KeepTogether 量里面的内容（它自己的 wrap 恒报「无限高」）；量不了当作一整页。"""
        try:
            if isinstance(flowable, KeepTogether):
                return sum(_height(item) for item in flowable._content)
            _, height = flowable.wrap(content_width, frame_height)
            extra = flowable.getSpaceBefore() + flowable.getSpaceAfter() if hasattr(flowable, "getSpaceBefore") else 0
            return float(height) + float(extra)
        except Exception:  # noqa: BLE001 - 量不了：按一整页算（最坏是多换一次页）
            return frame_height

    def _part_room(following: list[Any]) -> float:
        """部分标题要接着排需要的高度：标题与间距 + 后面的小标题 + 第一块正文（比一页还高 → 当作要一整页）。"""
        need = 0.0
        for flowable in following:
            if isinstance(flowable, CondPageBreak):
                continue
            need += _height(flowable)
            if not isinstance(flowable, Spacer) and getattr(flowable, "_horosa_toc", None) is None:
                break  # 第一块正文量完了
        return min(max(need, frame_height * 0.4), frame_height)

    def _spill(flowable: Any) -> list[Any]:
        out: list[Any] = []
        cells = getattr(flowable, "_cellvalues", None)
        content = getattr(flowable, "_content", None)
        if cells is not None:
            for row in cells:
                for cell in row:
                    for leaf in cell if isinstance(cell, (list, tuple)) else [cell]:
                        if isinstance(leaf, str):
                            if leaf.strip():
                                out.append(Paragraph(_esc(leaf), base))
                        elif isinstance(leaf, Flowable):
                            out.extend(_spill(leaf) if hasattr(leaf, "_cellvalues") else [leaf])
        elif isinstance(content, list):
            for leaf in content:
                out.extend(_spill(leaf) if hasattr(leaf, "_cellvalues") or hasattr(leaf, "_content") else [leaf])
        elif hasattr(flowable, "rows"):  # Panels：一行一段
            out.extend(Paragraph(inline(" ".join(str(c) for c in row)), base) for row in flowable.rows)
        return out

    def compose(pages: dict[str, int]) -> list[Any]:
        # 每遍排版都现组一份 story：flowable 被 wrap/split 过就不能再排（multiBuild 复用同一批对象会 LayoutError）。
        story: list[Any] = []
        entries: list[tuple[int, str, str]] = []
        toc_at: int | None = None

        def mark(flowable: Any, level: int, text: str) -> Any:
            # 目录 / 书签登记：afterFlowable 看见这个标记就记一条（标题块是 Table，不是 Paragraph）。
            # 键按出现顺序编号，各遍一致——上一遍记下的页码才能对回这一遍的同一个标题。
            key = f"h{len(entries)}"
            entries.append((level, text, key))
            dest_labels[key] = f"跳到「{text}」"
            flowable._horosa_toc = (level, text, key)
            return flowable

        def add_heading(text: str, style: ParagraphStyle = heading, *, level: int = 0, anchor: str = "") -> None:
            # 章节标题：左侧色条 + 细底线，不再整块铺底色（满篇浅绿框太重，层级反而看不出来）。
            # anchor = 盘面段号（E3）：AI 正文里的 [E3] 链到这里。
            if anchor:
                dest_labels[anchor] = f"跳到盘面段「{text}」"
            block = Table(
                [[Paragraph((f'<a name="{anchor}"/>' if anchor else "") + _esc(text), section_styles[min(level, 1)])]],
                colWidths=[content_width],
                style=TableStyle(
                    [
                        ("LINEBEFORE", (0, 0), (0, -1), 3.2 if level == 0 else 2.4, green),
                        ("LINEBELOW", (0, 0), (-1, -1), 0.6, line),
                        ("LEFTPADDING", (0, 0), (-1, -1), 9),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                        ("TOPPADDING", (0, 0), (-1, -1), 2),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ]
                ),
            )
            if len(text) > _LONG_HEADING_CHARS:  # 一页都放不下的「标题」（调用方给的超长章名）：不进标题条，按标题字号的段落排
                block = Paragraph((f'<a name="{anchor}"/>' if anchor else "") + _esc(text), section_styles[min(level, 1)])
            story.append(CondPageBreak(60 * mm if level == 0 else 40 * mm))  # 标题不落在页底孤零零一行
            story.append(Spacer(1, 10))
            # 标题和它下面的第一块排在同一页（标题后面是整张不拆的表时，表挪到下一页、标题留在页底）
            story.append(keep_with_next(mark(block, level, text)))
            story.append(keep_with_next(Spacer(1, 6)))

        def keep_with_next(flowable: Any) -> Any:
            flowable.keepWithNext = 1
            return flowable

        def add_part(text: str, *, new_page: bool = True) -> None:
            # 「完整盘面」「AI 解读」原则上另起一页；但上一页只印了寥寥几行（所问 + 一句结论）时就接着排，不留一页大半空白
            # （解读报告第 3 页只有两行）。「附录」通常只有几行，够地方就接着排。
            if new_page:
                # 高度在 settle_keep_with_next 里按「部分标题 + 它下面第一块正文」现量：放得下才接着排，放不下就换页
                # （只看剩余比例时，部分标题留在页上、下面的盘图挪去下一页，又是半页空白）。
                part_break = CondPageBreak(frame_height * 0.62)
                part_break._horosa_part_break = True
                story.append(part_break)
            else:
                story.append(CondPageBreak(70 * mm))
            story.append(Spacer(1, 12))
            block = Table(
                [[Paragraph(_esc(text), part_style)]],
                colWidths=[content_width],
                style=TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), dark),
                    ("LINEBELOW", (0, 0), (-1, -1), 2, amber),
                    ("LEFTPADDING", (0, 0), (-1, -1), 14),
                    ("TOPPADDING", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 11),
                ]),
            )
            story.append(mark(block, 0, text))
            story.append(Spacer(1, 6))

        table_cell = ParagraphStyle("HorosaTableCell", parent=base, fontSize=8.8, leading=12.4, spaceAfter=0)
        table_head = ParagraphStyle("HorosaTableHead", parent=table_cell, fontName=bold_font_name, textColor=green)
        list_cell = ParagraphStyle("HorosaListCell", parent=table_cell, fontSize=8.8, leading=12.4)

        def table_style_for(data_rows: int, *, header: bool = True, compact: bool = False) -> list[Any]:
            pad = 2 if compact else 3
            style = [
                ("GRID", (0, 0), (-1, -1), 0.4, line),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), pad),
                ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
            ]
            first = 1 if header else 0
            if header:
                style.append(("BACKGROUND", (0, 0), (-1, 0), pale))
            style += [("BACKGROUND", (0, r), (-1, r), stripe) for r in range(first + 1, first + data_rows, 2)]
            return style

        def panel_table(header: list[str] | None, rows: list[list[str]], per_panel: int, panels: int,
                        widths: list[float]) -> Any:
            # 一张「k 栏并排」的表：第 p 栏放 rows[p*n:(p+1)*n]，栏间空一窄列。先左栏到底、再右栏，读序不乱。
            gap = 4 * mm
            cols = len(widths)
            data: list[list[Any]] = []
            used_panels = -(-len(rows) // per_panel) if per_panel else 0
            if header:
                head_row: list[Any] = []
                for p in range(panels):
                    head_row += [Paragraph(inline(h), table_head) if p < max(used_panels, 1) else "" for h in header]
                    head_row += [""] if p < panels - 1 else []
                data.append(head_row)
            for r in range(per_panel):
                row_cells: list[Any] = []
                for p in range(panels):
                    index = p * per_panel + r
                    cells = rows[index] if index < len(rows) else [""] * cols
                    style = table_cell if header else list_cell
                    row_cells += [Paragraph(inline(cells[c] if c < len(cells) else ""), style) for c in range(cols)]
                    row_cells += [""] if p < panels - 1 else []
                data.append(row_cells)
            col_widths: list[float] = []
            for p in range(panels):
                col_widths += widths + ([gap] if p < panels - 1 else [])
            used = -(-len(rows) // per_panel) if per_panel else 0  # 行数少时最后一栏可能一行都没有：不给它印表头与边框
            style = []
            first = 1 if header else 0
            for p in range(used):
                c0 = p * (cols + 1)
                c1 = c0 + cols - 1
                if header:
                    style += [("BACKGROUND", (c0, 0), (c1, 0), pale), ("GRID", (c0, 0), (c1, -1), 0.4, line)]
                else:
                    style += [("LINEBELOW", (c0, 0), (c1, -1), 0.3, line)]
                style += [("BACKGROUND", (c0, r), (c1, r), stripe) for r in range(first + 1, first + per_panel, 2)]
            style += [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 1.6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1.6),
            ]
            return data_table(data, colWidths=col_widths, style=TableStyle(style), hAlign="LEFT",
                                      header_rows=1 if header else 0)

        class Panels(Flowable):
            """长清单 / 窄长表分栏排：每到一页按剩余高度现算这一屏每栏放几行，放不下的留给下一屏。

            reportlab 的 Table 跨页只会竖着断，k 栏并排的表一断读序就乱（左栏续到下一页、右栏却在上一页）；
            这里先量再切，每一屏都是「左栏读完读右栏」。
            """

            def __init__(self, header: list[str] | None, rows: list[list[str]], panels: int, widths: list[float]) -> None:
                super().__init__()
                self.header, self.rows, self.panels, self.widths = header, rows, panels, widths
                self._table: Any = None

            def _build(self, rows: list[list[str]]) -> Any:
                per_panel = -(-len(rows) // self.panels)
                return panel_table(self.header, rows, per_panel, self.panels, self.widths)

            def _screen_cap(self, avail_height: float) -> int:
                # 一屏每栏最多放得下几行：每行至少 _PANEL_MIN_ROW_HEIGHT 高。只拿这么多行去量——此前每一页都把剩下的全部行
                # 建成表再量（二分里还要建十几次），8000 行的清单渲染 70 多秒（按页数平方增长）。
                return max(1, int(avail_height // _PANEL_MIN_ROW_HEIGHT) + 1)

            def wrap(self, avail_width: float, avail_height: float) -> tuple[float, float]:
                # 剩下的行比一屏放得下的上限还多：只建上限那么多行，量出的高度已经超过可用高度，排版器随后调 split。
                cap = self._screen_cap(max(avail_height, 1.0)) * self.panels
                self._table = self._build(self.rows if len(self.rows) <= cap else self.rows[:cap])
                self.width, self.height = self._table.wrap(avail_width, avail_height)
                return self.width, self.height

            def split(self, avail_width: float, avail_height: float) -> list[Any]:
                low, high, best = 1, min(-(-len(self.rows) // self.panels), self._screen_cap(avail_height)), 0
                while low <= high:  # 二分：这一屏每栏最多放几行
                    mid = (low + high) // 2
                    _, height = self._build(self.rows[: mid * self.panels]).wrap(avail_width, avail_height)
                    if height <= avail_height:
                        best, low = mid, mid + 1
                    else:
                        high = mid - 1
                if best < 4:
                    return []  # 剩下的地方连四行都放不下：整体挪到下一页
                cut = best * self.panels
                if cut >= len(self.rows):
                    return [self._build(self.rows)]
                return [self._build(self.rows[:cut]), Panels(self.header, self.rows[cut:], self.panels, self.widths)]

            def draw(self) -> None:
                self._table.drawOn(self.canv, 0, 0)

        def add_data_table(header: list[str], rows: list[list[str]]) -> None:
            story.extend(data_table_flowables(header, rows))

        def data_table_flowables(header: list[str], rows: list[list[str]]) -> list[Any]:
            # Markdown 管道表 → PDF 真表格：按内容分配列宽、表头底纹 + repeatRows 跨页重复表头 + 隔行浅底。
            # 格子是 _MdCell（调用方 Markdown 表）时印它自己的行内标记，量宽仍按纯文字。
            header, rows = _drop_empty_columns(header, rows)
            transposed = _transpose_wide_table(header, rows)
            was_transposed = transposed[0] is not header
            header, rows = transposed
            cols = max(1, len(header))
            col_max = [
                max([_visual_width(_plain(header[c]))] + [_visual_width(_plain(row[c])) if c < len(row) else 0 for row in rows])
                for c in range(cols)
            ]
            panels = _panel_count(col_max, budget=96) if cols <= 4 and len(rows) >= 16 else 1
            if panels > 1:
                # 窄长表（小运 / 流年 / 宫位表…）：一栏只占半页宽，拖好几页——并排成两三栏。
                panel_width = (content_width - 4 * mm * (panels - 1)) / panels
                widths = _column_widths(header, rows, panel_width, 9 * mm)
                return [Panels(header, rows, panels, widths), Spacer(1, 6)]
            data = [[Paragraph(inline(h), table_head) for h in header]]
            for row in rows:
                data.append([Paragraph(inline(row[idx] if idx < len(row) else ""), table_cell) for idx in range(cols)])
            # 短值的窄表（五行力量：木 / 7.7%）不拉满整行：按内容定宽、靠左，省得两列各占半页空着。
            natural = sum(w * 4.6 + 14 for w in col_max)
            table_width = content_width if was_transposed or natural > content_width * 0.6 else max(natural * 1.25, content_width * 0.4)
            # 格子里有长文（一格上千字）：允许从行内断开续到下一页（splitInRow），否则一格比一页高就整份 LayoutError、
            # 退成 TXT。只对这种表开：普通表的行照旧整行挪页，不在行中间断。
            tall = any(len(_plain(cell)) > _LONG_CELL_CHARS for row in rows for cell in row)
            table = data_table(
                data,
                header_rows=1,
                colWidths=(_label_first_widths(header, rows, content_width) if was_transposed
                           else _column_widths(header, rows, table_width, min(12 * mm, table_width / cols * 0.6))),
                repeatRows=1,
                style=TableStyle(table_style_for(len(rows))),
                hAlign="LEFT",
                splitInRow=1 if tall else 0,
            )
            # 十几行以内的表整张不拆（拆了常剩一两行孤零零在下一页顶上，如大运第 10 步）。
            return [KeepTogether([table]) if len(rows) <= 14 and not tall else table, Spacer(1, 6)]

        def add_kv_grid(pairs: list[tuple[str, str]]) -> None:
            # 值是一大段的（上千字）不进对照表：键成一行粗体、值按正文段落排，可以跨页（一格比一页高 → LayoutError →
            # 整份退成 TXT）。其余照旧成表；顺序不变。
            run: list[tuple[str, str]] = []
            for key, value in pairs:
                if len(value) <= _LONG_CELL_CHARS:
                    run.append((key, value))
                    continue
                if run:
                    add_kv_table(run)
                    run = []
                story.append(keep_with_next(Paragraph(_esc(key), kv_label)))
                story.append(Paragraph(inline(value), base))
            if run:
                add_kv_table(run)

        def add_kv_table(pairs: list[tuple[str, str]]) -> None:
            # 连续的「键：值」行（起盘信息、命宫、节气…）排成两列对照表：键一列对齐，值不再被行距拉散。
            # 键列固定 30mm（同一报告里各段对齐），键特别长才放宽，封顶 44mm。
            label_width = min(max(max(_visual_width(k) for k, _ in pairs) * 1.75 * mm + 8 * mm, 30 * mm), 44 * mm)
            data = [[Paragraph(_esc(k), kv_label), Paragraph(inline(v), kv_value)] for k, v in pairs]
            story.append(
                data_table(  # 键列是行表头（TH Scope=Row）
                    data,
                    header_rows=0,
                    header_cols=1,
                    colWidths=[label_width, content_width - label_width],
                    style=TableStyle([
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LINEBELOW", (0, 0), (-1, -1), 0.3, line),
                        ("LEFTPADDING", (0, 0), (-1, -1), 4),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                        ("TOPPADDING", (0, 0), (-1, -1), 2.6),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6),
                    ]),
                    hAlign="LEFT",
                )
            )
            story.append(Spacer(1, 5))

        def add_listing(lines: list[str]) -> None:
            # 一长串互不相干的短行（中点树、星体逐条、神数条文…）：一行一段要拖几十页，分两三栏排。
            widths = [max(_visual_width(_plain(text)) for text in lines)]
            panels = _panel_count(widths, budget=100)
            panel_width = (content_width - 4 * mm * (panels - 1)) / panels
            story.append(Panels(None, [[text] for text in lines], panels, [panel_width]))
            story.append(Spacer(1, 6))

        def add_text(text: str) -> None:
            pending_kv: list[tuple[str, str]] = []
            pending_lines: list[str] = []

            def flush() -> None:
                if pending_kv:  # 单独一行的「键：值」也排成对照表：同一份报告里键值只有一种样子
                    add_kv_grid(pending_kv)
                pending_kv.clear()
                if len(pending_lines) >= _LISTING_MIN_LINES and _panel_count(
                        [max(_visual_width(_plain(text)) for text in pending_lines)], budget=100) > 1:
                    add_listing(list(pending_lines))
                else:
                    for line_text in pending_lines:
                        story.append(Paragraph(inline(line_text), base))
                pending_lines.clear()

            for kind, marker, body in _md_lines(text):
                labelled = _LABEL_LINE_RE.match(body) if kind == "text" else None
                if labelled and _is_time_colon(labelled.group(1), labelled.group(3)):
                    labelled = None  # 「2028-04-06 09:33:00 周四」的冒号是时刻，不是键值分隔
                if labelled and "<" not in labelled.group(1):
                    if pending_lines:
                        flush()
                    pending_kv.append((labelled.group(1).strip(), labelled.group(3).strip()))
                    continue
                if kind == "text":
                    if pending_kv:
                        flush()
                    pending_lines.append(body)
                    continue
                flush()
                if kind == "blank":
                    story.append(Spacer(1, 3))
                elif kind == "rule":
                    story.append(tagging.ArtifactHR(width="100%", thickness=0.5, color=line, spaceBefore=4, spaceAfter=4))
                elif kind == "heading":
                    # 段内小标题：进 PDF 书签（第三级），不进目录（目录只到两级，保证一页放得下）。
                    sub = Paragraph(inline(body), inner_heading)
                    sub._horosa_outline = (2, _plain(body))
                    story.append(keep_with_next(sub))
                elif kind in {"bullet", "ordered"}:
                    story.append(Paragraph(inline(body), bullet_style, bulletText=marker))
                elif kind == "quote":
                    story.append(Paragraph(inline(body), quote_style))
            flush()

        def bind_lead_in(flowables: list[Any]) -> None:
            """以「：」结尾的引导句和下面的表排在同一页（审计 O-19：「多派用神对照：」在第 5 页底、表在第 6 页）。"""
            last = flowables[-1] if flowables else None
            if last is not None and re.sub(r"<[^>]+>", "", str(getattr(last, "text", "") or "")).rstrip().endswith(("：", ":")):
                keep_with_next(last)

        def add_body(text: str) -> None:
            for kind, payload in _split_markdown_blocks(text):
                if kind == "table":
                    bind_lead_in(story)
                    add_data_table(payload["header"], payload["rows"])
                else:
                    add_text(payload)

        def md_flowables(blocks: list[Any], indent: float = 0.0, quote: bool = False, depth: int = 0, toc: bool = False) -> list[Any]:
            """调用方 Markdown 的块树 → flowable（reports/markdown.py；DOCX 画同一棵树）。不做键值对照表、不改数字。"""
            from horosa_skill.reports import markdown as md

            body_style = md_style("HorosaMd", base, indent, quote)
            out: list[Any] = []
            for block in blocks:
                if isinstance(block, md.Paragraph):
                    # 一段里换行很多（AI 一行一条写了几千行）：每 _LINES_PER_FLOWABLE 行一个段落对象。reportlab 拆段时把剩下的
                    # 全部行重新断一遍，一个几千行的段落按页数平方变慢（8000 行 72 秒）；分组后每次只重断一组。
                    groups = _line_groups(block.spans, _LINES_PER_FLOWABLE)
                    for index, group in enumerate(groups):
                        style = body_style if index == len(groups) - 1 else md_style("HorosaMdTight", base, indent, quote, tight=True)
                        out.append(Paragraph(_md_spans_markup(group, cite_anchors), style))
                elif isinstance(block, md.Heading):
                    sub = Paragraph(_md_spans_markup(block.spans, cite_anchors), md_style("HorosaMdHeading", inner_heading, indent, quote))
                    if toc and block.level <= 2 and not indent and not quote:
                        # 解读正文自己的一、二级标题进目录（第二级）：读者翻解读报告要找的就是这些
                        mark(sub, 1, md.plain(block.spans))
                    else:
                        sub._horosa_outline = (2, md.plain(block.spans))  # 更细的小标题：书签第三级，不进目录
                    out.append(keep_with_next(sub))
                elif isinstance(block, md.ListBlock):
                    item_style = md_style("HorosaMdItem", bullet_style, indent + 14, quote, bullet_at=indent + 3)
                    for number, item in enumerate(block.items, start=block.start):
                        marker = f"{number}." if block.ordered else ("•" if depth == 0 else "◦")
                        rest = item
                        if item and isinstance(item[0], md.Paragraph):
                            out.append(Paragraph(_md_spans_markup(item[0].spans, cite_anchors), item_style, bulletText=marker))
                            rest = item[1:]
                        else:
                            out.append(Paragraph("", item_style, bulletText=marker))
                        out.extend(md_flowables(rest, indent + 14, quote, depth + 1))
                elif isinstance(block, md.Quote):
                    out.extend(md_flowables(block.children, indent + 12, True, depth))
                elif isinstance(block, md.Code):
                    out.append(Paragraph(_code_markup(block.text), md_style("HorosaMdCode", code_style, indent + 6, quote)))
                elif isinstance(block, md.Table):
                    bind_lead_in(out)
                    header = [_MdCell.of(cell) for cell in block.header]
                    rows = [[_MdCell.of(cell) for cell in row] for row in block.rows]
                    out.extend(data_table_flowables(header, rows))
                elif isinstance(block, md.Rule):
                    out.append(tagging.ArtifactHR(width="100%", thickness=0.5, color=line, spaceBefore=4, spaceAfter=4))
            return out

        md_styles: dict[tuple[str, float, bool, float | None], Any] = {}

        def md_style(name: str, parent: Any, indent: float, quote: bool, bullet_at: float | None = None, tight: bool = False) -> Any:
            key = (name, indent, quote, bullet_at)
            if key not in md_styles:
                extra: dict[str, Any] = {"leftIndent": parent.leftIndent + indent if bullet_at is None else indent}
                if tight:
                    extra["spaceAfter"] = 0
                if bullet_at is not None:
                    extra["bulletIndent"] = bullet_at
                if quote:
                    extra.update(textColor=muted, fontSize=min(parent.fontSize, 9.6))
                md_styles[key] = ParagraphStyle(f"{name}{len(md_styles)}", parent=parent, **extra)
            return md_styles[key]

        def add_markdown(text: str, *, toc: bool = False) -> None:
            from horosa_skill.reports import markdown as md

            story.extend(md_flowables(md.parse(text), toc=toc))

        def add_note_card(title_text: str, body_text: str, *, accent: Any = green) -> None:
            # 卡片 = 标题 + 正文各块，每块包一层 CardPiece 画框与左侧色条：块与块之间、一段长文内部都能照常跨页
            # （评审 C-17 / R-03：此前整张卡是一张表，一段 2000 字的结论比一页高 → LayoutError → 整份退成 TXT；
            # 拆成一行一块的表又让每页重排剩下的全部行，几千行时按页数平方变慢）。正文里的表格排在卡片下方（DOCX 同样处理）。
            from horosa_skill.reports import markdown as md

            blocks = md.parse(body_text)
            tables = [block for block in blocks if isinstance(block, md.Table)]
            inner = md_flowables([block for block in blocks if not isinstance(block, md.Table)]) or [Paragraph(_esc(t("无")), base)]
            title = Paragraph(_esc(title_text), ParagraphStyle("CardTitle", parent=subheading, textColor=accent))
            pieces = [title, *inner]
            for index, flowable in enumerate(pieces):
                piece = CardPiece(flowable, accent, first=index == 0, last=index == len(pieces) - 1)
                story.append(keep_with_next(piece) if index == 0 else piece)
            for table in tables:
                story.extend(md_flowables([table]))
            story.append(Spacer(1, 9))

        ai_report = document.get("ai_report") if isinstance(document.get("ai_report"), dict) else {}
        display_question = str(document.get("intro_text") or "") or _display_question(document, ai_report, t)
        chart_style = document.get("style") == "chart"
        human_sections = [s for s in _human_sections(document) if isinstance(s, dict)]
        basis_sections = [s for s in human_sections if s.get("group") == "basis"]

        # ── 封面：独占一页。深色题签 + 基本信息卡 +（排盘报告）报告说明 + 生成时间；不印页脚。
        cover = Table(
            [
                [Paragraph(_esc(str(document.get("cover_label") or t("专业咨询报告"))), cover_label_style)],
                [Paragraph(_esc(str(document.get("cover_title") or document.get("title") or t("结构化咨询报告"))), cover_title)],
                [Paragraph(_esc(str(document.get("cover_meta") or t("结构化解读 · 行动建议 · 风险提示"))), cover_meta)],
            ],
            colWidths=[content_width],
            style=TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), dark),
                    ("LINEBELOW", (0, -1), (-1, -1), 3, amber),
                    ("LEFTPADDING", (0, 0), (-1, -1), 22),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 22),
                    ("TOPPADDING", (0, 0), (0, 0), 46),
                    ("BOTTOMPADDING", (0, 0), (0, 0), 10),
                    ("TOPPADDING", (0, 1), (0, 1), 12),
                    ("BOTTOMPADDING", (0, 1), (0, 1), 14),
                    ("TOPPADDING", (0, 2), (0, 2), 6),
                    ("BOTTOMPADDING", (0, 2), (0, 2), 42),
                ]
            ),
        )
        story.append(Spacer(1, 18 * mm))
        story.append(cover)
        story.append(Spacer(1, 16))
        for section in basis_sections:
            pairs = [
                (row[0], row[1])
                for kind, block in _split_markdown_blocks(str(section.get("body") or ""))
                if kind == "table"
                for row in block["rows"]
                if len(row) >= 2 and str(row[1]).strip()
            ]
            if not pairs:
                continue
            story.append(Paragraph(_esc(str(section.get("title") or t("基本信息"))), cover_section_style))
            story.append(cover_info_grid(pairs))
            story.append(Spacer(1, 12))
        if chart_style and display_question.strip():
            story.append(
                Table(
                    [[Paragraph(inline(paragraph), cover_note_style)] for paragraph in _paragraphs(display_question)],
                    colWidths=[content_width],
                    splitInRow=1,
                    style=TableStyle([
                        ("LINEBEFORE", (0, 0), (0, -1), 2.4, amber),
                        ("LEFTPADDING", (0, 0), (-1, -1), 10),
                        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
                    ]),
                )
            )
        generated = _local_date(document.get("generated_at"))
        if generated:
            story.append(Spacer(1, 14))
            story.append(Paragraph(_esc(t("生成于") + f" {generated} · " + t("星阙 Horosa")), cover_footnote_style))
        if font_note:
            story.append(Spacer(1, 8))
            story.append(Paragraph(_esc(font_note), cover_footnote_style))

        if len(human_sections) >= 4:
            # 条目少的目录直接排在封面下方，不单独占一页（十来行的目录独占一页、封面又空三分之二，两页都浪费）。
            if len(human_sections) + (2 if figures else 1) <= 12:
                story.append(Spacer(1, 16))
                story.append(Paragraph(_esc(t("目录")), cover_section_style))
            else:
                story.append(PageBreak())
                story.append(Paragraph(_esc(t("目录")), toc_title_style))
            toc_at = len(story)  # 目录表等全部标题登记完再插进来
        if not chart_style:
            story.append(PageBreak())
            add_heading(str(document.get("intro_heading") or t("解读目标")))
            add_markdown(display_question)
        # 摘要照 STORM 的 lead：能单独读、句句带段号；细读放在盘面之后，读者先看到「算出了什么」再看「怎么解」。
        accents = {"green": green, "blue": colors.HexColor("#2563eb"), "amber": amber}
        for block in body_blocks(document, t):
            if block.kind == "card":
                add_note_card(block.text, block.body, accent=accents[block.role])
            elif block.kind == "heading":
                add_heading(block.text, level=_PDF_HEADING_LEVELS[block.role])
            elif block.kind == "body":  # 调用方写的（解读正文 / 摘要）：Markdown 块树
                add_markdown(block.body, toc=True)
            elif block.kind == "part":
                # 「完整盘面」另起一页；「附录」通常只有几行，够地方就接着排。
                add_part(block.text, new_page=block.role != "appendix")
            elif block.kind == "note":
                story.append(Paragraph(_esc(block.text), muted_note))
                story.append(Spacer(1, 4))
            elif block.kind == "figures":
                story.extend(figure_flowables())
            elif block.kind == "section":
                if block.role == "appendix":
                    story.append(CondPageBreak(70 * mm))  # 附录小表（技法依据 ~10 行）不被拆成「标题 + 两行」留在页底
                add_heading(f"{block.cite} · {block.text}" if block.cite else block.text, level=1 if block.in_part else 0, anchor=block.cite)
                add_body(block.body)
            elif block.kind == "orphan_figures":  # 没有盘面段（极少数工具）：盘图跟在封面后
                add_part(block.text)
                add_heading(t("盘图"), level=1)
                story.extend(figure_flowables())
        if toc_at is not None:
            story.insert(toc_at, toc_table(entries, pages))
        story = settle_keep_with_next(story)
        # 最后一道：任何一块在整页上都排不下又拆不开时，只把这一块拆成段落照排，其余版面不受影响（评审 R-03 的兜底；
        # 此前一块 LayoutError 就整份退成 TXT）。
        return [Guarded(flowable) if isinstance(flowable, (RLTable, KeepTogether, Panels)) else flowable for flowable in story]

    title_text =str(document.get("title") or t("咨询报告"))

    page_total = {"value": 0}
    # 页脚：报告名 + 起盘时刻（几份报告打印混在一起时能分开）；没有时刻的技法只印报告名。
    footer_text = "　·　".join(part for part in (title_text, str(document.get("footer_meta") or "")) if part)

    @tagging.artifact
    def on_cover(canvas: Any, doc: Any) -> None:
        canvas.showOutline()  # 打开就显示书签栏
        canvas.saveState()
        canvas.setFillColor(paper)
        canvas.rect(0, 0, page_width, page_height, fill=1, stroke=0)
        canvas.restoreState()

    @tagging.artifact
    def on_page(canvas: Any, doc: Any) -> None:
        canvas.saveState()
        canvas.setFillColor(paper)
        canvas.rect(0, 0, page_width, page_height, fill=1, stroke=0)
        canvas.setStrokeColor(line)
        canvas.setLineWidth(0.4)
        canvas.line(left_margin, 13.5 * mm, page_width - right_margin, 13.5 * mm)
        canvas.setFont(font_name, 7.5)
        canvas.setFillColor(muted)
        canvas.drawString(left_margin, 10 * mm, footer_text)
        total = page_total["value"]
        canvas.drawRightString(page_width - right_margin, 10 * mm,
                               t(f"第 {doc.page} 页 / 共 {total} 页") if total else t(f"第 {doc.page} 页"))
        canvas.restoreState()

    class _Doc(SimpleDocTemplate):
        def afterFlowable(self, flowable: Any) -> None:  # reportlab 回调名
            outline = getattr(flowable, "_horosa_outline", None)
            if outline is not None:
                level, text = outline
                level = min(level, getattr(self, "_horosa_level", 0) + 1)  # 书签层级不能跳级（reportlab 会抛错）
                key = f"o{id(flowable)}"
                self.canv.bookmarkPage(key)
                self.canv.addOutlineEntry(text, key, level=level, closed=True)
                return
            entry = getattr(flowable, "_horosa_toc", None)
            if entry is None:
                return
            level, text, key = entry
            self._horosa_level = level
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, level=level, closed=level > 0)
            pages_seen[key] = self.page

    doc = _Doc(
        str(output_path),
        pagesize=A4,
        rightMargin=right_margin,
        leftMargin=left_margin,
        topMargin=top_margin,
        bottomMargin=bottom_margin,
        title=title_text,
        lang="zh-CN" if script == SIMPLIFIED else "zh-HK" if script == TRADITIONAL_HK else "zh-TW",
        author="Horosa 星阙",
        subject=str(document.get("footer_meta") or document.get("cover_meta") or ""),
        creator="Horosa 星阙",
    )
    # 「共 M 页」与目录页码：先排一遍拿到总页数和各标题页码，再排一遍写进页脚 / 目录。
    # 不用「延迟出页」的 canvas：那会把每个书签都钉在第 1 页。
    pages: dict[str, int] = {}
    pages_seen: dict[str, int] = {}
    # 链接的替代文字（读屏念「跳到哪」）：目录项与 [E3] 引用的去处；字体退回不嵌入的 CID 字体时不声称 PDF/UA。
    dest_labels: dict[str, str] = {}
    ua_claim = isinstance(pdfmetrics.getFont(font_name), TTFont)

    class canvas_class(tagging.TaggingCanvas):  # noqa: N801 - reportlab 的 canvasmaker
        pass

    canvas_class.dest_labels = dest_labels
    canvas_class.ua_claim = ua_claim
    canvas_class.initial_font = font_name
    for _ in range(3):
        pages_seen.clear()
        doc._horosa_level = 0
        doc.build(compose(pages), onFirstPage=on_cover, onLaterPages=on_page, canvasmaker=canvas_class)
        stable = pages_seen == pages and page_total["value"] == doc.page
        pages = dict(pages_seen)
        page_total["value"] = doc.page
        if stable:
            break
    notes = [font_note] if font_note else []
    missing = sorted(getattr(patch_glyphs, "missing", ()) or ())
    if missing:
        shown = "、".join(missing[:20]) + ("…" if len(missing) > 20 else "")
        notes.append(t(f"这份 PDF 里有 {len(missing)} 个字本机没有任何字体画得出，印出来是空白或方块：{shown}。"
                       "DOCX 版由阅读器的字体显示，可能画得出；装一款收扩展 B 的字体（如 Windows 的 SimSun-ExtB）后重出 PDF 即可。"))
    return notes


def _paragraphs(text: str) -> list[str]:
    raw = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = [item.strip() for item in raw.split("\n") if item.strip()]
    return paragraphs or ["无"]
