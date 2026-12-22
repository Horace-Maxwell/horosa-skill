"""报告正文的共用读法：Markdown 分块与行内标记、表格取舍与列宽、数字与日期写法。DOCX / PDF / 纯文本都用。"""

from __future__ import annotations

import html
import json
import re
from typing import Any

from horosa_skill.reports.layout import _human_sections, body_blocks
from horosa_skill.textscript import SIMPLIFIED


def _labeler(script: str, interface: Any = None) -> Any:
    """渲染器自己写死的标签（目录 / 完整盘面 / 页脚…）按输出文字转一次；英文界面（document["interface"]="en"）换成英文。

    只用于字面量：文档里的文字调用方已转好，对繁体再转一次不幂等（萬里 → 萬裡、征戰 → 徵戰），绝不能整段再过一遍。
    """
    if interface == "en":
        from horosa_skill.reports.frame_en import label

        return label
    if script == SIMPLIFIED:
        return str
    from horosa_skill.textscript import convert

    return lambda text: convert(text, script)


def _markdown_plain(text: str) -> str:
    """调用方 Markdown → 纯文本（块树同 PDF / DOCX）：列表留 - / 1.，引用留 >，表格一行一行用 | 隔开。"""
    from horosa_skill.reports import markdown as md

    lines: list[str] = []

    def walk(blocks: list[Any], indent: str = "") -> None:
        for block in blocks:
            if isinstance(block, (md.Paragraph, md.Heading)):
                lines.extend(indent + line for line in md.plain(block.spans).split("\n"))
            elif isinstance(block, md.ListBlock):
                for number, item in enumerate(block.items, start=block.start):
                    marker = f"{number}. " if block.ordered else "- "
                    head = item[0] if item and isinstance(item[0], md.Paragraph) else None
                    first = md.plain(head.spans).split("\n") if head else [""]
                    lines.append(indent + marker + first[0])
                    lines.extend(indent + " " * len(marker) + line for line in first[1:])
                    walk(item[1:] if head else item, indent + " " * len(marker))
            elif isinstance(block, md.Quote):
                walk(block.children, indent + "> ")
            elif isinstance(block, md.Code):
                lines.extend(indent + "    " + line for line in block.text.split("\n"))
            elif isinstance(block, md.Table):
                for row in [block.header, *block.rows]:
                    lines.append(indent + " | ".join(md.plain(cell) for cell in row))
            elif isinstance(block, md.Rule):
                lines.append(indent + "———")
            lines.append("")

    walk(md.parse(text))
    return "\n".join(lines).strip()


def _engine_plain(text: str) -> str:
    """引擎导出段 → 纯文本：去掉行内 ** 与反引号，长小数照人读版取 4 位；表格行原样（| 隔开本就是纯文本）。"""
    out = []
    for line in str(text or "").splitlines():
        if _MD_TABLE_SEP_RE.match(line):
            continue
        out.append(_display_number(_plain(line)).rstrip())
    return "\n".join(out).strip()


def _reader_text(document: dict[str, Any], *, script: str = SIMPLIFIED, format_name: str = "pdf") -> str:
    """降级 TXT 的正文：与 PDF / DOCX 同一串块，只换成纯文字。没有任何人读内容（极简的测试文档）时退回 plain_text。"""
    t = _labeler(script, document.get("interface"))
    kind = format_name.upper()
    out: list[str] = [
        t(f"说明：这份报告本应是 {kind}，排版时出了问题，改存为纯文本。内容与 {kind} 版相同；盘图画不出来，见同一报告的 PDF 或 PNG。"),
        "",
    ]
    title = str(document.get("cover_title") or document.get("title") or "")
    if title:
        out += [title, "=" * min(40, max(8, len(title) * 2)), ""]
    generated = _local_date(document.get("generated_at"))
    if generated:
        out += [t("生成于") + f" {generated}", ""]
    content_start = len(out)
    human_sections = _human_sections(document)
    for section in human_sections:
        if section.get("group") == "basis":
            out += [f"【{section.get('title') or t('基本信息')}】", _engine_plain(str(section.get("body") or "")), ""]
    ai_report = document.get("ai_report") if isinstance(document.get("ai_report"), dict) else {}
    # 只印真有的所问（没写问题时 PDF 印一句缺省话「整体综合解盘」，那不算内容）
    question = str(document.get("intro_text") or document.get("user_question") or ai_report.get("analysis_focus") or "")
    if question.strip() and document.get("style") != "chart":
        out += [f"【{document.get('intro_heading') or t('解读目标')}】", _markdown_plain(question), ""]
    figures = [f for f in document.get("figures") or [] if isinstance(f, dict)]
    for block in body_blocks(document, t):
        if block.kind == "card":
            out += [f"【{block.text}】", _markdown_plain(block.body), ""]
        elif block.kind == "heading":
            out += [block.text, "-" * min(40, max(8, len(block.text) * 2))]
        elif block.kind == "body":
            out += [_markdown_plain(block.body), ""]
        elif block.kind in {"part", "orphan_figures"}:
            out += ["", f"==== {block.text} ====", ""]
        elif block.kind == "note":
            out += [block.text, ""]
        elif block.kind == "figures" and figures:
            names = "、".join(str(f.get("title") or "") for f in figures if f.get("title"))
            out += [t("盘图（纯文本里画不出）：") + names, ""]
        elif block.kind == "section":
            heading = f"{block.cite} · {block.text}" if block.cite else block.text
            out += [heading, "-" * min(40, max(8, len(heading) * 2)), _engine_plain(block.body), ""]
    if not any(line.strip() for line in out[content_start:]):
        fallback = document.get("plain_text")
        out.append(fallback if isinstance(fallback, str) and fallback.strip() else json.dumps(document, ensure_ascii=False, indent=2))
    return "\n".join(out).rstrip() + "\n"


_MD_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$")
# 表体里判「这一行是下一张表的表头」用的严格分隔行：每格至少三个连字符（上游 v3.14.0 `utils/mdTableParse.js`
# STRICT_TABLE_SEP；表体里的 `| - | - |` 占位行不算分隔行）。
_MD_TABLE_STRICT_SEP_RE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$")


def _split_markdown_blocks(text: str) -> list[tuple[str, Any]]:
    """把正文拆成 ('text', str) 与 ('table', {'header': [...], 'rows': [[...]]}) 块序列。

    识别标准 Markdown 管道表：表头行 `| a | b |` + 分隔行 `|---|---|` + 数据行。
    非表格内容原样归入 text 块（含空行分段语义交由调用方 _paragraphs 处理）。
    """
    lines = (text or "").splitlines()
    blocks: list[tuple[str, Any]] = []
    buffer: list[str] = []

    def flush_text() -> None:
        if buffer:
            blocks.append(("text", "\n".join(buffer)))
            buffer.clear()

    def parse_row(line: str) -> list[str]:
        row = line.strip()
        if row.startswith("|"):
            row = row[1:]
        if row.endswith("|"):
            row = row[:-1]
        return [cell.strip() for cell in row.split("|")]

    i = 0
    while i < len(lines):
        line = lines[i]
        is_pipe_row = "|" in line and line.strip().startswith("|")
        if is_pipe_row and i + 1 < len(lines) and _MD_TABLE_SEP_RE.match(lines[i + 1] or ""):
            header = parse_row(line)
            rows: list[list[str]] = []
            j = i + 2
            while j < len(lines) and "|" in lines[j] and lines[j].strip().startswith("|"):
                # 两张表紧挨着（中间没空行，如印占「星盘信息」的宫头表 + 星点表）：下一行是严格分隔行且列数相同 = 这一行是
                # 下一张表的表头，本表到此为止。此前把它和分隔行吞成两行正文，两张表并成一张、中间多一行「--- | ---」
                # （上游 v3.14.0 `isNextTableStart`，导出 Word / PDF 同修）。
                following = lines[j + 1] if j + 1 < len(lines) else ""
                if _MD_TABLE_STRICT_SEP_RE.match(following) and len(parse_row(lines[j])) == len(parse_row(following)):
                    break
                cells = parse_row(lines[j])
                # 列数对齐表头（缺补空、多截断），保证表格矩形。
                if len(cells) < len(header):
                    cells = cells + [""] * (len(header) - len(cells))
                rows.append(cells[: len(header)])
                j += 1
            flush_text()
            blocks.append(("table", {"header": header, "rows": rows}))
            i = j
            continue
        buffer.append(line)
        i += 1
    flush_text()
    return blocks


_MD_HEADING_RE = re.compile(r"^(#{1,4})\s+(.*)$")
_MD_BULLET_RE = re.compile(r"^\s*[-*•·]\s+(.*)$")
_MD_ORDERED_RE = re.compile(r"^\s*(\d{1,3})[.)、]\s+(.*)$")
_MD_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_MD_CODE_RE = re.compile(r"`([^`]+)`")
# 键：最长 14 字；带括注 / 数字的星名（「金 (12th; 5R12R)」）放宽到 24 字。键里不能有逗号 / 句号 / 分号——那是句子。
_LABEL_LINE_RE = re.compile(r"^((?:[^：:|*`\[\]，。；]{1,14})|(?=[^：:]*[()（）0-9])[^：:|*`\[\]，。；]{15,24})([：:])(.+)$")


def _is_time_colon(label: str, value: str) -> bool:
    return bool(re.search(r"\d\s*$", label) and re.match(r"\s*\d", value))


def _drop_empty_columns(header: list[str], rows: list[list[str]]) -> tuple[list[str], list[list[str]]]:
    """整列都是空 / 「—」的列不印（星体表的「逆行」「月宿」、塔罗的「尊位」）；至少三行数据才判，首列永远保留。"""
    if len(rows) < 3 or len(header) < 3:
        return header, rows
    blank = {"", "—", "-", "–", "－", "无"}
    keep = [i for i in range(len(header))
            if i == 0 or any(str(row[i] if i < len(row) else "").strip() not in blank for row in rows)]
    if len(keep) == len(header):
        return header, rows
    return [header[i] for i in keep], [[row[i] if i < len(row) else "" for i in keep] for row in rows]


def _is_sentence(text: str) -> bool:
    """「◆ 兄弟数：3–9 人」「◆ 互见…：刑伤已定。」是一条结论，不是小标题：冒号后有值，或以句号收尾。"""
    text = text.strip()
    _, sep, tail = text.partition("：") if "：" in text else text.partition(":")
    return bool(sep and tail.strip()) or text.endswith(("。", "！", "？"))


def _local_date(value: Any) -> str:
    """报告的 generated_at（UTC ISO）→ 本机时区的日期；解析不了就不印。"""
    from datetime import datetime

    try:
        return datetime.fromisoformat(str(value)).astimezone().strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        return ""


def _plain(text: str) -> str:
    """量宽度用：去掉行内 Markdown 记号（粗体星号、反引号），只留会印出来的字。"""
    return str(text or "").replace("**", "").replace("`", "")


_LONG_FLOAT_RE = re.compile(r"(?<![\d.])(-?\d+\.\d{4})\d{3,}(?![\d.])")


def _display_number(text: str) -> str:
    """人读版里把 7 位以上小数（引擎原文的 `误差0.7548645849180389`）四舍五入到 4 位。只对引擎原文；机读 JSON 不经这里。
    emoji 不在这里换（v0.50.0）：DOCX 原样保留（Word 有彩色字体兜底），PDF 在 _pdf_symbols 里按含义换成画得出的符号。"""
    return _LONG_FLOAT_RE.sub(lambda m: f"{float(m.group(0)):.4f}", text)


_CITE_RE = re.compile(r"\[(E\d+)\]")


def _md_inline(text: str, anchors: frozenset[str] = frozenset()) -> str:
    """一行 Markdown → reportlab 段落标记：先转义，再还原 **粗体** 与 `代码`（引擎正文里常见的两种）。

    anchors = 本报告里真有的盘面段号：AI 正文里的 [E3] 变成跳到该段的内部链接（STORM 式行内引用）；
    报告里没有的段号原样留字，不生成指向空处的链接（reportlab 对悬空目标会报错）。"""
    escaped = _esc(_display_number(text))
    escaped = _MD_BOLD_RE.sub(r"<b>\1</b>", escaped)
    escaped = _MD_CODE_RE.sub(r'<font color="#0f766e">\1</font>', escaped)
    if anchors:
        escaped = _CITE_RE.sub(lambda m: f'<a href="#{m.group(1)}" color="#0f766e">[{m.group(1)}]</a>'
                               if m.group(1) in anchors else m.group(0), escaped)
    return escaped


def _md_spans_markup(spans: list[Any], anchors: frozenset[str] = frozenset()) -> str:
    """调用方 Markdown 的行内片段（reports/markdown.Span）→ reportlab 段落标记。不四舍五入数字（那只对引擎原文）。
    [E3] 段号照旧链到报告里真有的盘面段；链接是真链接（只有 http / https / mailto，解析时已筛过）。"""
    out: list[str] = []
    for span in spans:
        if span.brk:
            out.append("<br/>")
            continue
        text = _esc(span.text)
        if span.code:
            text = f'<font color="#0f766e">{text}</font>'
        elif anchors:
            text = _CITE_RE.sub(lambda m: f'<a href="#{m.group(1)}" color="#0f766e">[{m.group(1)}]</a>'
                                if m.group(1) in anchors else m.group(0), text)
        if span.strike:
            text = f"<strike>{text}</strike>"
        if span.italic:
            text = f"<i>{text}</i>"
        if span.bold:
            text = f"<b>{text}</b>"
        if span.href:
            text = f'<a href="{html.escape(span.href, quote=True)}" color="#0f766e"><u>{text}</u></a>'
        out.append(text)
    return "".join(out)


class _MdCell(str):
    """调用方 Markdown 表格的一格：字符串值 = 纯文字（量列宽、判空列用），`spans` = 行内片段（PDF / DOCX 各自画）。"""

    spans: list[Any]

    @classmethod
    def of(cls, spans: list[Any]) -> _MdCell:
        cell = cls("".join(span.text for span in spans))
        cell.spans = spans
        return cell

    def markup(self, anchors: frozenset[str] = frozenset()) -> str:
        return _md_spans_markup(self.spans, anchors)


def _md_lines(text: str) -> list[tuple[str, str, str]]:
    """正文逐行分类：(kind, marker, text)，kind ∈ heading / bullet / ordered / quote / rule / blank / text。"""
    out: list[tuple[str, str, str]] = []
    for raw in (text or "").splitlines():
        line = raw.rstrip()
        stripped = line.strip()
        if not stripped:
            out.append(("blank", "", ""))
        elif stripped in {"---", "***", "___", "==", "==="}:
            out.append(("rule", "", ""))
        elif (m := _MD_HEADING_RE.match(stripped)):
            out.append(("heading", m.group(1), m.group(2).strip()))
        elif stripped.startswith("[") and stripped.endswith("]") and len(stripped) <= 40:
            out.append(("heading", "###", stripped[1:-1]))
        elif stripped.startswith("◆") and len(stripped) <= 40 and not _is_sentence(stripped.lstrip("◆ ")):
            out.append(("heading", "###", stripped.lstrip("◆ ").strip()))
        elif (m := _MD_BULLET_RE.match(line)):
            out.append(("bullet", "•", m.group(1)))
        elif (m := _MD_ORDERED_RE.match(line)):
            out.append(("ordered", f"{m.group(1)}.", m.group(2)))
        elif stripped.startswith(">"):
            out.append(("quote", "", stripped.lstrip("> ").strip()))
        else:
            out.append(("text", "", stripped))
    return out


def _visual_width(text: str) -> int:
    return sum(2 if ord(ch) > 0x2E7F else 1 for ch in text)


def _column_widths(header: list[str], rows: list[list[str]], total: float, minimum: float) -> list[float]:
    """按每列内容的视觉宽度（CJK 记 2）分配列宽：短列不被拉宽、长列多拿空间，每列不低于 minimum。"""
    cols = max(1, len(header))
    weights = []
    for index in range(cols):
        cells = [header[index] if index < len(header) else ""] + [row[index] if index < len(row) else "" for row in rows]
        longest = max((_visual_width(str(cell)) for cell in cells), default=1)
        weights.append(min(max(longest, 4), 60))
    scale = total / sum(weights)
    # 表头尽量不折行（「起始年」被挤成「起始 / 年」）：每列至少放得下表头，表头总宽超过整行时才按比例退让。
    head_need = [_visual_width(str(header[i] if i < len(header) else "")) * 4.6 + 11 for i in range(cols)]
    # 数字 / 西文串（大限「112~121」、「2036-丙辰」的年份）也不该被拆开：每列至少放得下本列最长的那一串。
    token_need = [
        max([len(tok) * 4.6 + 11 for row in rows if i < len(row) for tok in _UNBREAKABLE_RE.findall(_plain(str(row[i])))] or [0])
        for i in range(cols)
    ]
    need = [max(h, t_) for h, t_ in zip(head_need, token_need)]
    if sum(need) <= total:
        minimums = [max(minimum, n) for n in need]
    elif sum(head_need) <= total:
        minimums = [max(minimum, n) for n in head_need]
    else:
        minimums = [minimum] * cols
    widths = [max(w * scale, floor) for w, floor in zip(weights, minimums)]
    overflow = sum(widths) - total
    if overflow > 0:  # 超出的部分只从「比自己下限宽」的列里按余量比例扣，每列都不跌破自己的下限
        flexible = [i for i, w in enumerate(widths) if w > minimums[i]]
        flex_total = sum(widths[i] - minimums[i] for i in flexible) or 1
        for i in flexible:
            widths[i] -= overflow * (widths[i] - minimums[i]) / flex_total
    return widths


_UNBREAKABLE_RE = re.compile(r"[0-9A-Za-z][0-9A-Za-z.~\-–/:%°′″]*")


def _transpose_wide_table(header: list[str], rows: list[list[str]]) -> tuple[list[str], list[list[str]]]:
    """宽而矮的表（≤4 行数据、≥7 列，典型是八字四柱）转成竖排：列 = 年柱 / 月柱 / 日柱 / 时柱，行 = 干支 / 藏干 / 十神…

    这正是排盘的传统盘式；横排时九列挤在一行里，藏干这种长格被压成三行。只换行列，不改任何一格的内容。
    """
    if not rows or len(rows) > 4 or len(header) < 7:
        return header, rows
    new_header = [header[0]] + [row[0] if row else "" for row in rows]
    new_rows = [[header[i]] + [row[i] if i < len(row) else "" for row in rows] for i in range(1, len(header))]
    return new_header, new_rows


def _esc(value: str) -> str:
    return html.escape(str(value)).replace("\n", "<br/>")


def _display_question(document: dict[str, Any], ai_report: dict[str, Any], t: Any = str) -> str:
    raw_question = str(document.get("user_question") or "").strip()
    if raw_question:
        return raw_question
    focus = str(ai_report.get("analysis_focus") or "").strip()
    return focus or t("整体综合解盘")
