from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from horosa_skill import fsretry
from horosa_skill.errors import bilingual
from horosa_skill.reports.markup import _labeler, _reader_text
from horosa_skill.textscript import SIMPLIFIED


# 临时文件名不带目标文件名：`.{目标名}.xxxxxxxx.tmp` 比目标名长 14 字节，文件名上限（output_path.MAX_NAME_BYTES）就得替它留余量。
_TMP_PREFIX = ".horosa-report-"


def render_report(
    document: dict[str, Any], *, output_path: Path, format_name: str, script: str = SIMPLIFIED
) -> dict[str, Any]:
    """`script` 决定 DOCX/PDF 选哪套字形的字体（繁体用 TC/HK 字体）与渲染器自带标签的写法。

    咨询 / 排盘报告的文字由调用方先转好；**技法依据报告传简体原文**——它的人读版与 markdown 由模板现生成，模板里的标签
    也要转，所以在这里生成之后整体转一次（先转再生成会让模板标签漏转，生成后再转已转的部分又不幂等）。
    """
    normalized = format_name.lower()
    if normalized not in {"json", "docx", "pdf", "markdown"}:
        raise ValueError("format must be one of: json, docx, pdf, markdown")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Render to a temp sibling first, then atomically os.replace() into place. A mid-render failure
    # (python-docx / reportlab raising, disk error) thus can never leave a truncated/corrupt artifact
    # at output_path — the destination is only touched once a complete file exists.
    fd, tmp_name = tempfile.mkstemp(dir=str(output_path.parent), prefix=_TMP_PREFIX, suffix=".tmp")
    os.close(fd)
    tmp_path = Path(tmp_name)
    technique_report = _is_technique_report(document)
    if technique_report:
        from horosa_skill.textscript.localize import localize_document

        if normalized in {"docx", "pdf"}:
            document = _technique_report_human_document(document)
        if normalized != "markdown":
            document = localize_document(document, script)
    warnings: list[str] = []
    try:
        if normalized == "json":
            tmp_path.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")
        elif normalized == "markdown":
            # markdown 只服务**技法依据报告**（确定性元数据）。咨询报告不走这条：它的正文样式规矩
            # 由 DOCX/PDF 渲染器承载，且 references/reports.md 明令正文不带机器元数据。
            from horosa_skill.reports.technique_card import render_technique_report_markdown

            tmp_path.write_text(_labeler(script)(render_technique_report_markdown(document)), encoding="utf-8")
        elif normalized == "docx":
            from horosa_skill.reports.docx_report import _render_docx

            _render_docx(document, tmp_path, script)
        else:  # pdf
            from horosa_skill.reports.pdf_report import _render_pdf

            warnings = _render_pdf(document, tmp_path, script)
        payload = tmp_path.read_bytes()
        final_path = _place_rendered(tmp_path, output_path)
    except BaseException as exc:
        tmp_path.unlink(missing_ok=True)  # cleanup on ANY exit, cancellation included
        # Only an ordinary render failure degrades to TXT. Ctrl-C, SystemExit and an MCP cancel (BaseException) must
        # propagate — before v0.41.1 they came back as a "successful" degraded report.
        if normalized in {"docx", "pdf"} and isinstance(exc, Exception):
            # 渲染失败降级：自动改存 TXT（同一份人读内容的纯文本），绝不静默丢内容——结果里如实标注降级。
            degraded = _render_txt_degraded(document, output_path, script=script, format_name=normalized)
            if degraded is not None:
                degraded["degraded_from"] = normalized
                degraded["degrade_reason"] = (
                    f"{normalized.upper()} 排版时出错，改存为纯文本，内容与 {normalized.upper()} 版相同"
                    f"（技术原因：{type(exc).__name__}: {exc}）"
                )
                return degraded
        raise
    return {
        "path": str(final_path),
        "format": normalized,
        "file_size": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
        **({"requested_output_path": str(output_path)} if final_path != output_path else {}),
        **({"warnings": warnings} if warnings else {}),
    }


def write_artifact(payload: bytes, *, output_path: Path, format_name: str) -> dict[str, Any]:
    """已经生成好的字节（PNG 盘图 / ICS 日历）落盘：同 render_report 的临时文件 + 原子替换（半截文件不会出现在目标路径）、
    目标被占用时另存旁边的空闲名字；返回同一形状的结果。"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(output_path.parent), prefix=_TMP_PREFIX, suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
        final_path = _place_rendered(tmp_path, output_path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
    return {
        "path": str(final_path),
        "format": format_name,
        "file_size": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
        **({"requested_output_path": str(output_path)} if final_path != output_path else {}),
    }


def _place_rendered(tmp_path: Path, output_path: Path) -> Path:
    """把渲染好的临时文件原子地放到位，返回最终路径。

    Windows 上目标开在 Acrobat / Word 里时 replace 拿不到（共享冲突，等也等不来）。整份报告已经渲染好，不能因为用户开着上一版就退化成
    TXT（v0.47.2-dev 之前正是如此）：存到旁边第一个空闲的 `名字 (1).pdf`，由调用方如实告知。其他错误照常抛。
    """
    try:
        fsretry.replace(tmp_path, output_path)
        return output_path
    except PermissionError as exc:
        if not fsretry.is_sharing_violation(exc):
            raise
    for index in range(1, 100):
        candidate = output_path.with_name(f"{output_path.stem} ({index}){output_path.suffix}")
        if not candidate.exists():
            fsretry.replace(tmp_path, candidate, budget_seconds=0.2)
            return candidate
    raise PermissionError(bilingual(
        f"目标文件正被占用，旁边也没有空闲的名字：{output_path}",
        f"output file is in use and no free name next to it: {output_path}",
    ))


def _is_technique_report(document: dict[str, Any]) -> bool:
    from horosa_skill.reports.technique_card import TECHNIQUE_REPORT_SCHEMA

    return document.get("schema") == TECHNIQUE_REPORT_SCHEMA


def _technique_report_human_document(report: dict[str, Any]) -> dict[str, Any]:
    """技法依据报告 → DOCX/PDF 人读文档。

    技法依据报告没有 ai_report，渲染器只画 ai_report 块与 human_visible 段，直接渲染会只剩封面和目录。
    这里取 markdown 版（同一份确定性元数据），按 `## ` 拆成人读段；管道表照常成真表格，行内 `**` / 反引号去掉。
    """
    from horosa_skill.reports.technique_card import render_technique_report_markdown

    sections: list[dict[str, Any]] = []
    title, body = "概览", []

    def flush() -> None:
        if any(line.strip() for line in body):
            sections.append({
                "id": f"technique_report_{len(sections) + 1}",
                "title": title,
                "body": "\n".join(body).strip(),
                "human_visible": True,
            })

    for line in render_technique_report_markdown(report).splitlines():
        if line.startswith("# "):
            continue
        if line.startswith("## "):
            flush()
            title, body = line[3:].strip(), []
            continue
        body.append(line.replace("**", "").replace("`", ""))
    flush()
    return {
        "title": report.get("title"),
        "cover_label": "技法依据报告",
        "cover_meta": "算源 · 口径 · 导出契约 · 一致性检查",
        "intro_heading": "报告说明",
        "user_question": "本报告只列确定性的技法依据（算源、口径、导出契约与一致性检查），不含任何解读。",
        "sections": sections,
    }


def _render_txt_degraded(
    document: dict[str, Any], intended_path: Path, *, script: str = SIMPLIFIED, format_name: str = "pdf"
) -> dict[str, Any] | None:
    """DOCX/PDF 渲染异常时的兜底：同一份**人读**内容写成 UTF-8 纯文本（v0.50.0，评审 R-01）。

    此前写的是 document["plain_text"]——机器版全文：run / trace id、质量闸、交付清单、覆盖矩阵、机器回填的「建议」、
    产物绝对路径，读者拿到的是一份内部记录。现在按渲染器同一串块（layout.body_blocks）出文字：封面信息、所问、核心结论、
    盘面、AI 解读、附录，开头一句白话说明为什么是纯文本。落在同名 .txt；那个名字已有文件就用 -2、-3（不盖掉别的文件）。"""
    try:
        text = _reader_text(document, script=script, format_name=format_name)
        candidate = intended_path.with_suffix(".txt")
        for index in range(1, 100):
            target = candidate if index == 1 else candidate.with_name(f"{candidate.stem}-{index}.txt")
            try:
                with open(target, "x", encoding="utf-8", newline="\n") as handle:
                    handle.write(text)
                break
            except FileExistsError:
                continue
        else:
            return None
        payload = target.read_bytes()
        return {
            "path": str(target),
            "format": "txt",
            "file_size": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
        }
    except OSError:
        return None
