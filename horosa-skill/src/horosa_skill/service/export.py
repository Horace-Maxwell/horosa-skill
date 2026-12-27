"""导出层：TOOL_EXPORT_TECHNIQUE_MAP、逐工具自动快照分派、生成式导出快照与导出契约。"""
from __future__ import annotations

from datetime import timezone
from typing import Any

from horosa_skill.engine.pair_modes import PAIR_SECTIONS, WESTERN, relative_modes
from horosa_skill.exports.contract import (  # noqa: F401 - 这里是这几个名字的历史出处
    _EXPORT_TECHNIQUE_OVERRIDES,
    TOOL_EXPORT_TECHNIQUE_MAP,
    _derive_export_technique_map,
)
from horosa_skill.exports import (
    build_export_registry,
    get_technique_info,
    parse_export_content,
)
from horosa_skill.exports.registry import AI_EXPORT_OPTIONAL_SECTIONS, MIRRORED_UPSTREAM_AIEXPORT_VERSION
from horosa_skill.service import _clock
from horosa_skill.service._context import degrade_notes
from horosa_skill.service._common import (
    _export_body,
    _is_astro_chart_payload,
    _missing_detail_text,
    _render_snapshot_text,
    _stringify_export_body,
)
from horosa_skill.service.text.astro_core import (
    _build_aspect_section,
    _build_base_info_lines,
    _build_house_cusp_lines,
    _build_info_section,
    _build_lots_section,
    _build_planet_section,
    _build_possibility_section,
    _build_star_and_lot_position_lines,
    _top_level_chart_wrap,
)
from horosa_skill.service.text.chart_family import (
    _CHART_FAMILY_SNAPSHOT_TOOLS,
    _build_astro_snapshot_text,
    _build_india_snapshot_text,
    _chart_family_snapshot_fields,
)
from horosa_skill.service.text.chinese import (
    _build_calendar_month_snapshot_text,
    _build_gua_lookup_snapshot_text,
    _build_jieqi_snapshot_text,
    _build_liureng_snapshot_text,
    _build_nongli_snapshot_text,
)
from horosa_skill.service.text.pd_zr import (
    _build_pdchart_snapshot_text,
    _build_primarydirect_snapshot_text,
    _build_zr_snapshot_text,
    _pd_effective_params,
    _pd_nearest_line,
    _pd_source_rows,
    _pd_table_rows,
    _zr_current_period_line,
    _zr_items,
)
from horosa_skill.service.text.predictive import (
    _build_predictive_snapshot_text,
    _natal_chart_wrap,
    _predictive_common_sections_text,
    _predictive_setup_section_text,
)
from horosa_skill.service.text.western import (
    _build_harmonic_snapshot_text,
    _build_relative_snapshot_text,
)

# 工具 → 导出键的表搬到了 exports/contract.py（knowledge 也要用）；名字留在这里，调用方不用改。



def _ziwei_rule_lines(table: Any) -> str:
    """{名: [条文…]} → 「名：条文 1；条文 2…」一名一行；值是嵌套表（化入各宫：化 → 宫 → 条文）就再分一层。"""
    if not isinstance(table, dict) or not table:
        return _ZIWEI_RULES_ABSENT
    lines: list[str] = []
    for name, value in table.items():
        if isinstance(value, dict):
            for sub, items in value.items():
                body = "；".join(str(item).strip() for item in (items if isinstance(items, list) else [items]) if str(item).strip() and str(item).strip() != "==")
                lines.append(f"{name}·{sub}：{body}")
        else:
            body = "；".join(str(item).strip() for item in (value if isinstance(value, list) else [value]) if str(item).strip() and str(item).strip() != "==")
            lines.append(f"{name}：{body}")
    return "\n".join(lines) or _ZIWEI_RULES_ABSENT


_ZIWEI_RULES_ABSENT = "本次 /ziwei/rules 回包没有这张表（规则库由 Java 后端提供；后端版本旧或回包不全时会缺）"


def _build_ziwei_rules_text(response_data: dict[str, Any]) -> str:
    """紫微规则库正文（审计 O-02）：Java /ziwei/rules 的各张表按段写成条文。以前借命盘的快照器，正文是一张空命盘骨架
    （「日期：— —」「命中格局：无」），模型照 SKILL「只从 export_text 解释」会答「没有命中格局」；规则本身只在 response_view=full 的原始树里。"""
    rules = response_data.get("ZWRules") if isinstance(response_data.get("ZWRules"), dict) else {}
    sihua = response_data.get("ZWRuleSihua") if isinstance(response_data.get("ZWRuleSihua"), dict) else {}
    stars = rules.get("ZWStarArray")
    return _render_snapshot_text([
        ("四化义", _ziwei_rule_lines(rules.get("RuleSihua"))),
        ("宫位义", _ziwei_rule_lines(rules.get("RuleHouses"))),
        ("宫位分类", _ziwei_rule_lines(rules.get("RuleHouseType"))),
        ("主星序", "、".join(str(star) for star in stars) if isinstance(stars, list) and stars else _ZIWEI_RULES_ABSENT),
        ("星曜义", _ziwei_rule_lines(rules.get("RuleStars"))),
        ("双化", _ziwei_rule_lines(sihua.get("TwoHua"))),
        ("多象", _ziwei_rule_lines(sihua.get("MultiHua"))),
        ("化入各宫", _ziwei_rule_lines(sihua.get("HuaInHouse"))),
    ])

def _build_export_provenance(technique: str, snapshot_text: str | None) -> dict[str, Any]:
    technique_info = get_technique_info(technique) or {}
    registry = build_export_registry(technique=technique)
    return {
        "source_domain": "xingque_ai_export",
        "technique": technique,
        "category": technique_info.get("label"),
        "snapshot_key": technique_info.get("snapshot_key"),
        "bundle_version": registry.get("settings_version"),
        "section_migration_version": registry.get("section_migration_version"),
        "upstream_source_marker": "aiExport.js",
        # 快照排版口径 = 镜像的上游 aiExport 版本（与 exports.registry 常量锁步；v57 切换时同批动）
        "astro_snapshot_format_version": MIRRORED_UPSTREAM_AIEXPORT_VERSION,
        "build_timestamp": _clock.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "snapshot_text_present": bool(snapshot_text),
    }


def _auto_snapshot_text_for_tool(tool_name: str, input_normalized: dict[str, Any], response_data: dict[str, Any]) -> str | None:
    if tool_name == "india_chart" and _is_astro_chart_payload(response_data):
        return _build_india_snapshot_text(input_normalized, response_data)
    if tool_name in _CHART_FAMILY_SNAPSHOT_TOOLS and tool_name != "harmonic" and _is_astro_chart_payload(response_data):
        return _build_astro_snapshot_text(_chart_family_snapshot_fields(input_normalized), response_data)
    # 调波盘：盘面已在 `_run_harmonic_tool` 摊平到顶层，走通用盘面渲染器（[调波盘] 由 _derivedSelf 带出）。
    # 后端只回了调波数据、没回盘面时退回「起盘信息 + 调波盘」。
    if tool_name == "harmonic":
        if not _is_astro_chart_payload(response_data):
            return _build_harmonic_snapshot_text(input_normalized, response_data)
        return _build_astro_snapshot_text(_chart_family_snapshot_fields(input_normalized), response_data)
    if tool_name in {"solarreturn", "lunarreturn", "solararc", "givenyear", "profection"}:
        return _build_predictive_snapshot_text(tool_name, input_normalized, response_data)
    if tool_name == "pd":
        return _build_primarydirect_snapshot_text(input_normalized, response_data)
    if tool_name == "pdchart":
        return _build_pdchart_snapshot_text(input_normalized, response_data)
    if tool_name == "zr":
        return _build_zr_snapshot_text(input_normalized, response_data)
    if tool_name == "relative":
        return _build_relative_snapshot_text(input_normalized, response_data)
    if tool_name == "ziwei_rules":
        return _build_ziwei_rules_text(response_data)
    if tool_name in {"liureng_gods", "liureng_runyear"}:
        return _build_liureng_snapshot_text(input_normalized, response_data)
    if tool_name == "jieqi_year":
        return _build_jieqi_snapshot_text(input_normalized, response_data)
    if tool_name == "nongli_time":
        return _build_nongli_snapshot_text(input_normalized, response_data)
    if tool_name == "calendar_month":
        return _build_calendar_month_snapshot_text(input_normalized, response_data)
    if tool_name in {"gua_desc", "gua_meiyi"}:
        return _build_gua_lookup_snapshot_text(tool_name, input_normalized, response_data)
    return None


def _pick_section_data(title: str, *, input_normalized: dict[str, Any], response_data: dict[str, Any]) -> Any:
    normalized_title = title.strip()
    if _is_astro_chart_payload(response_data):
        if normalized_title in {"起盘信息", "出生时间", "关系起盘信息", "节气盘参数", "星盘信息"}:
            lines = _build_base_info_lines(response_data, input_normalized)
            return _export_body("\n".join(lines).strip())
        if normalized_title in {"宫位宫头", "宫位总览"}:
            lines = _build_house_cusp_lines(response_data)
            return _export_body("\n".join(lines).strip())
        if normalized_title in {"星与虚点"}:
            lines = _build_star_and_lot_position_lines(response_data)
            return _export_body("\n".join(lines).strip())
        if normalized_title == "信息":
            lines = _build_info_section(response_data, input_normalized)
            return _export_body("\n".join(lines).strip())
        if normalized_title == "相位":
            lines = _build_aspect_section(response_data)
            return _export_body("\n".join(lines).strip())
        if normalized_title == "行星":
            lines = _build_planet_section(response_data)
            return _export_body("\n".join(lines).strip())
        if normalized_title == "希腊点":
            lines = _build_lots_section(response_data)
            return _export_body("\n".join(lines).strip())
        if normalized_title == "可能性":
            lines = _build_possibility_section(response_data)
            return _export_body("\n".join(lines).strip())

    if normalized_title in {"起盘信息", "出生时间", "关系起盘信息", "节气盘参数"}:
        return input_normalized
    if normalized_title in {"主限法设置", "主/界限法设置", "主限法盘设置", "十年大运设置"}:
        return {"input": input_normalized}
    # 其余段一律不带 data：引擎对象 chart/pan/liureng/bazi/jinkou/predictives 只在
    # `data.<key>` 出现一次。此前这里兜底 `return response_data` / `X or response_data` 把整份引擎
    # 对象复制进每个段，见 LESSONS v0.36.0「导出段 data 逐段整份复制」。
    return None


_SOLSTICE_EQUINOX = ("春分", "夏至", "秋分", "冬至")


_DEFAULT_OFF_REASON = "默认关段（上游 AI_EXPORT_DEFAULT_OFF_SECTIONS：体量大 / 教义型，缺省不导出；要它请在 sections 里点名）"


FENGSHUI_FLOOR_PLAN_SECTIONS = frozenset({"风水·纳气盘", "风水·八卦阳宅"})


_OFF = ("0", "false", "False")
_JINHAN_SECTION = "日家占方（古籍金函系）"   # 奇门 paiPanType=6：上游 buildDunJiaSnapshotText 在 pan.isJinhan 时提前返回
# 神数设置关掉 / 换掉的段（上游：该段直接不出）：{技法: [(设置键, 哪些值, 受影响的段（None = 这次缺的全算）, 理由)]}。
_SECTIONS_OFF_BY_SETTING: dict[str, list[tuple[str, tuple[str, ...], tuple[str, ...] | None, str]]] = {
    "tieban": [("method", ("suanpan",), None, "算盘定部法（method=suanpan）不排这一段")],
    "cetian": [
        ("method", ("kentang",), None, "kentang 算法（method=kentang）不排这一段"),
        ("palaceNameMode", ("monk",), None, "僧道宫名（palaceNameMode=monk）下没有这一宫"),
        ("showLiunian", _OFF, ("流年飞星", "流年七煞", "十七飞星"), "showLiunian 关了"),
        ("showShensha", _OFF, ("神煞·岁前", "神煞·岁后", "神煞·年干", "神煞·月煞"), "showShensha 关了"),
        ("showZaYao", _OFF, ("杂曜",), "showZaYao 关了"),
        ("showDuanjue", _OFF, ("断诀",), "showDuanjue 关了"),
        ("showXiu", _OFF, ("三日宫", "廿八宿分野"), "showXiu 关了"),
        ("showBianyao", _OFF, ("十干变曜",), "showBianyao 关了"),
    ],
}


def _sections_not_requested(
    technique: str, input_normalized: dict[str, Any], preset_sections: list[str], *, tool_name: str | None = None,
    produced: set[str] | frozenset[str] = frozenset(),
) -> dict[str, str]:
    """这次调用本来就不产的预设段 → {段: 理由}：不选、不占位、不算缺（以前印「本次本地计算结果未返回…」，读起来像失败）。

    - 节气盘：二分二至的盘段只在这次要了那个节气时才出（`jieqis` 缺省 = 四个都要；`seedOnly` = 只要节气表）。
    - 风水：没选的流派，以及要在户型图上点位标注才有的段。
    - 合盘：modes 没点到的那几门。
    - 多重回归：日月返照年表、指定日期后的回归都是给了参数才出。
    - 时主轮转：月亮日一法（`tlMethod=moondays`）没有 [当前时段] / [后续]。
    - 这个工具按设计永不产出的段（exports.registry.SECTIONS_NOT_PRODUCED_BY_DESIGN，逐段带理由）——只在确实缺席时归入。
    - 神数设置关掉 / 换掉的段（_SECTIONS_OFF_BY_SETTING）。
    - 奇门的日家占方（金函）：出了它就没有别的段。
    - 默认关段缺席时（上游 AI_EXPORT_DEFAULT_OFF_SECTIONS）。"""
    from horosa_skill.exports.registry import AI_EXPORT_DEFAULT_OFF_SECTIONS, SECTIONS_NOT_PRODUCED_BY_DESIGN

    out: dict[str, str] = {}
    if technique == "jieqi":
        terms = input_normalized.get("jieqis")
        wanted = set(_SOLSTICE_EQUINOX) if not terms else {str(term).strip() for term in terms} & set(_SOLSTICE_EQUINOX)
        if input_normalized.get("seedOnly"):
            wanted = set()
        out.update({title: "这次没要这个节气的盘（jieqis / seedOnly）"
                    for title in preset_sections if title[:2] in _SOLSTICE_EQUINOX and title[:2] not in wanted})
    if technique == "timelords" and input_normalized.get("tlMethod") == "moondays":
        # 时主轮转·月亮日：上游 buildTimeLordText 的月亮日分支只在 [时主轮转] 里逐行列生后三个时刻，本就没有这两段。
        out.update({title: "月亮日一法只列出生后三个时刻（第 3 / 7 / 40 日），不分当前段与后续"
                    for title in ("当前时段", "后续") if title in preset_sections and title not in produced})
    if technique == "relative":
        modes = relative_modes(input_normalized)
        out.update({title: f"这次没要（modes 不含 {mode}）" for mode, title in PAIR_SECTIONS.items()
                    if title in preset_sections and title not in produced and mode not in modes})
        if WESTERN not in modes:
            out.update({title: "这次没要西洋合盘（modes 不含 western）" for title in preset_sections
                        if title not in produced and title not in PAIR_SECTIONS.values() and title != "关系起盘信息"})
    if technique == "extrareturns":
        asked = {"日月返照年表": ("timelineStartYear", "timelineCount"), "指定日期后的回归": ("erAfter",)}
        out.update({title: f"这次没要（{' / '.join(keys)}）" for title, keys in asked.items()
                    if title in preset_sections and title not in produced and all(input_normalized.get(key) in (None, "") for key in keys)})
    if technique == "fengshui":
        # 18 派选几派出几段；户型图点位标注那半边的段（标记判定 … 改运建议、纳气盘、八卦阳宅）只来自外部粘贴的导出。
        out.update({title: "这次没选这一派" if title.startswith("风水·") and title not in FENGSHUI_FLOOR_PLAN_SECTIONS else "要在户型图上点位标注（星阙桌面版）"
                    for title in preset_sections if title != "起盘信息" and title not in produced})
    options = input_normalized.get("options") if isinstance(input_normalized.get("options"), dict) else {}
    for key, values, titles, reason in _SECTIONS_OFF_BY_SETTING.get(technique, []):
        if f"{options.get(key, input_normalized.get(key))}" in values:
            out.update({title: reason for title in titles or preset_sections if title in preset_sections and title not in produced})
    if _JINHAN_SECTION in produced:
        out.update({title: "日家占方（古籍金函系）是独立体系，只出它自己这一段" for title in preset_sections if title not in produced})
    for title, reason in SECTIONS_NOT_PRODUCED_BY_DESIGN.get(tool_name or "", {}).items():
        if title in preset_sections and title not in produced:
            out[title] = reason
    for title in AI_EXPORT_DEFAULT_OFF_SECTIONS.get(technique, []):
        if title in preset_sections and title not in produced:
            out.setdefault(title, _DEFAULT_OFF_REASON)
    return out


ABSENT_CONDITIONAL_NOTE = "条件段：这次的盘没有触发它们，或没给它们要的参数；不是计算失败"


def _conditional_section_failed(title: str) -> bool:
    """这个条件段是「算了但没算出来」（降级说明点了它的名）→ 照旧占位；没人提到它 = 没触发。"""
    return any(f"[{title}]" in note or f"「{title}」" in note for note in degrade_notes())


def _build_generated_export_snapshot(
    *,
    technique: str,
    tool_name: str | None = None,
    input_normalized: dict[str, Any],
    response_data: dict[str, Any],
    snapshot_text: str | None = None,
    parsed_snapshot: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    technique_info = get_technique_info(technique)
    if technique_info is None:
        return None
    if technique == "generic" and tool_name:
        # 「其他页面」是桌面端的页签名：快照的技法名与报告标题同源。
        from horosa_skill.reports.source import report_technique_name

        technique_info = {**technique_info, "label": report_technique_name(tool_name, technique_info.get("label") or "")}

    preset_sections = list(technique_info["preset_sections"])
    forbidden_sections = {f"{item or ''}".strip() for item in technique_info.get("forbidden_sections", [])}
    selected_sections = list(preset_sections)
    settings_used = {
        "version": build_export_registry(technique=technique)["settings_version"],
        "sections": {technique: selected_sections},
        "planetInfo": {},
        "astroMeaning": {},
    }
    if technique_info["supports_planet_info"]:
        settings_used["planetInfo"][technique] = technique_info["planet_info_default"]
    if technique_info["supports_astro_meaning"] or technique_info["supports_hover_meaning"]:
        settings_used["astroMeaning"][technique] = technique_info["astro_meaning_default"]

    # 同一个登记名可以有好几段（[座运·Narayana]、[座运·Drig] … 都归在「座运·X」名下）：按原次序全留，不能后来的盖掉前面的。
    parsed_sections_by_title: dict[str, list[dict[str, Any]]] = {}
    detected_titles: list[str] = []
    unknown_detected_sections: list[str] = []
    missing_selected_sections: list[str] = []
    if isinstance(parsed_snapshot, dict):
        for section in parsed_snapshot.get("sections", []):
            if isinstance(section, dict) and section.get("title"):
                title = f"{section['title']}".strip()
                parsed_sections_by_title.setdefault(title, []).append(section)
                if title and title not in forbidden_sections and title not in detected_titles:
                    detected_titles.append(title)
        if detected_titles:
            merged_sections = list(preset_sections)
            for title in detected_titles:
                if title not in merged_sections:
                    merged_sections.append(title)
            selected_sections = [title for title in merged_sections if title not in forbidden_sections]
            settings_used["sections"][technique] = selected_sections
        unknown_detected_sections = list(parsed_snapshot.get("unknown_detected_sections", []) or [])
        missing_selected_sections = list(parsed_snapshot.get("missing_selected_sections", []) or [])

    # 这次调用没要的段（节气盘只查「立春」/ seedOnly：二分二至的盘本就不算）：不选、不占位、不算缺。
    produced = {title for title, group in parsed_sections_by_title.items() if any(f"{section.get('body') or ''}".strip() for section in group)}
    not_requested = _sections_not_requested(technique, input_normalized, preset_sections, tool_name=tool_name, produced=produced)
    if not_requested:
        selected_sections = [title for title in selected_sections if title not in not_requested]
        settings_used["sections"][technique] = selected_sections
        missing_selected_sections = [title for title in missing_selected_sections if title not in not_requested]

    sections: list[dict[str, Any]] = []
    rendered_blocks: list[str] = []
    optional = set(AI_EXPORT_OPTIONAL_SECTIONS.get(technique, [])) if detected_titles else set()
    absent_conditional: list[str] = []

    def add_section(title: str, raw_title: str, body: str, content: str) -> None:
        rendered_blocks.append(content)
        # 段只存 body（content 可由 "[title]\nbody" 推导）；全文只存 export_text 一份；引擎对象只在
        # data.<key> 存一份 —— 段不再带 data 键（envelope schema 0.8.0）。整族占位名（「座运·X」）对读者没有意义，段名用实际段头。
        sections.append({"index": len(sections) + 1, "raw_title": raw_title, "title": raw_title if title.endswith("·X") else title,
                         "included": True, "body": body})

    for title in selected_sections:
        group = [section for section in parsed_sections_by_title.get(title, []) if f"{section.get('body') or ''}".strip()]
        for section in group:
            body = f"{section['body']}".strip()
            add_section(title, section.get("raw_title", title), body, section.get("content") or f"[{title}]\n{body}")
        if group:
            continue
        if title in optional and not _conditional_section_failed(title):
            absent_conditional.append(title)   # 条件段没触发：列名，不占位、也不另拼一份（正文故意不出的段不能从这里又冒出来）
            continue
        # 段未进快照时才生成兜底正文。
        section_data = _pick_section_data(title, input_normalized=input_normalized, response_data=response_data)
        if isinstance(section_data, dict) and "__export_body__" in section_data:
            body = _stringify_export_body(section_data.get("__export_body__"))
        else:
            body = _stringify_export_body(section_data)
            # 守卫按**字节+行数**双判：单行 JSON dump 曾靠「只数行」漏进 export_text（303 KB）。
            if body and (len(body.encode("utf-8")) > 2048 or len(body.splitlines()) > 80):
                body = _missing_detail_text(title)
        # 段既不在快照里、又无可生成正文 → 明示「未产出」占位（旧实现靠整份 dump 触发 80 行守卫才得到同一
        # 占位；段正文绝不裸空——faithfulness/报告/「不得臆造依赖」检查都以非空正文为前提）。
        body = body or _missing_detail_text(title)
        empty = next(iter(parsed_sections_by_title.get(title, [])), {})
        add_section(title, empty.get("raw_title", title), body, empty.get("content") or f"[{title}]\n{body}".strip())

    if absent_conditional:
        selected_sections = [title for title in selected_sections if title not in absent_conditional]
        settings_used["sections"][technique] = selected_sections
    export_text = "\n\n".join(block for block in rendered_blocks if block.strip()).strip()
    provenance = _build_export_provenance(technique, snapshot_text)
    citation = (
        f"Xingque AI export · {technique_info.get('label', technique)} · "
        f"settings v{provenance.get('bundle_version')} · source {provenance.get('upstream_source_marker')}"
    )
    return {
        "technique": technique_info,
        "settings_used": settings_used,
        "section_titles_detected": detected_titles or [section["title"] for section in sections],
        "selected_sections": selected_sections,
        "unknown_detected_sections": unknown_detected_sections,
        "missing_selected_sections": missing_selected_sections,
        **({"not_requested_sections": [title for title in preset_sections if title in not_requested],
            "not_requested_reasons": {title: not_requested[title] for title in preset_sections if title in not_requested}}
           if not_requested else {}),
        **({"absent_conditional_sections": absent_conditional, "absent_conditional_note": ABSENT_CONDITIONAL_NOTE} if absent_conditional else {}),
        "sections": sections,
        "export_text": export_text,
        "format_source": "snapshot_parser" if parsed_snapshot else "generated_template",
        "bundle_version": provenance.get("bundle_version"),
        "provenance": provenance,
        "citation": citation,
        **({"script_note": SCRIPT_NOTE} if _quotes_traditional(export_text) else {}),
    }


# 一掌经 554 个繁体字、正传 83、河洛 28、策天段名全繁——条文是引文，照原书保留，但要说一声，免得读者以为输出乱了。
SCRIPT_NOTE = "条文保留繁体原文（引文照原书，不折简体）；段名与说明文字按输出文字设定。"
_TRADITIONAL_QUOTE_THRESHOLD = 20


def _quotes_traditional(text: str) -> bool:
    from horosa_skill.textscript import traditional_only_characters

    marks = traditional_only_characters()
    return sum(1 for ch in text if ch in marks) >= _TRADITIONAL_QUOTE_THRESHOLD


def _attach_export_contract(tool_name: str, input_normalized: dict[str, Any], response_data: dict[str, Any]) -> dict[str, Any]:
    technique = TOOL_EXPORT_TECHNIQUE_MAP.get(tool_name)
    if not technique:
        return response_data

    augmented = dict(response_data)
    snapshot_text = augmented.get("snapshot_text") if isinstance(augmented.get("snapshot_text"), str) else None
    parsed_snapshot = augmented.get("export_snapshot") if isinstance(augmented.get("export_snapshot"), dict) else None
    if not snapshot_text:
        snapshot_text = _auto_snapshot_text_for_tool(tool_name, input_normalized, response_data)
        augmented["snapshot_text"] = snapshot_text
    # 星运族公共段（当前时点/方法说明）在统一出口追加一次,22 键全覆盖;追加后强制重解析。
    # [起盘信息] 按上游位于段首；已有该段的技法（推运族等）不重复加。
    predictive_setup = _predictive_setup_section_text(technique, input_normalized, response_data)
    if snapshot_text and predictive_setup and "[起盘信息]" not in snapshot_text:
        snapshot_text = f"{predictive_setup}\n\n{snapshot_text}"
        augmented["snapshot_text"] = snapshot_text
        parsed_snapshot = None
    moment_extra = augmented.pop("_moment_lines", None)
    if moment_extra is None and technique == "zodialrelease":
        # 上游 AstroZR.js:236：[当前时点] 追加「当前所处：L1 …期 / L2 …期」定位行（远端工具在统一出口补算）。
        zr_line = _zr_current_period_line(_zr_items(augmented))
        moment_extra = [zr_line] if zr_line else []
    if moment_extra is None and technique == "primarydirect":
        # 上游 AstroDirectMain.js:405-431：[当前时点] 追加「表中距今最近行」。
        pd_params = _pd_effective_params(augmented, input_normalized)
        pd_rows = _pd_table_rows(_pd_source_rows(augmented), pd_params)
        pd_wrap = _natal_chart_wrap(augmented) or _top_level_chart_wrap(augmented)
        nearest = _pd_nearest_line(pd_rows, pd_params, pd_wrap)
        moment_extra = [nearest] if nearest else []
    predictive_common = _predictive_common_sections_text(
        technique, input_normalized, moment_extra if isinstance(moment_extra, list) else None
    )
    if snapshot_text and predictive_common and "[方法说明]" not in snapshot_text:
        snapshot_text = f"{snapshot_text}\n\n{predictive_common}"
        augmented["snapshot_text"] = snapshot_text
        parsed_snapshot = None
    if snapshot_text and not parsed_snapshot:
        try:
            parsed_snapshot = parse_export_content(technique=technique, content=snapshot_text)
            augmented["export_snapshot"] = parsed_snapshot
        except ValueError:
            parsed_snapshot = None
    export_contract = _build_generated_export_snapshot(
        technique=technique,
        tool_name=tool_name,
        input_normalized=input_normalized,
        response_data=augmented,
        snapshot_text=snapshot_text,
        parsed_snapshot=parsed_snapshot,
    )
    if export_contract is None:
        # 兜底剥离：_run_* 自写 parser 形状 export_snapshot 而模板生成失败时，冗余全文键不外泄。
        if isinstance(augmented.get("export_snapshot"), dict):
            augmented["export_snapshot"] = _slim_export_snapshot(augmented["export_snapshot"])
        return augmented

    # data.export_snapshot 是唯一导出契约（原 export_format 为其真子集，已并入不再单独产出）；
    # 原始全段快照的唯一权威是顶层 data.snapshot_text。
    augmented["export_snapshot"] = export_contract
    return augmented


def _slim_export_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    """剥离 parser 中间态里的冗余全文键（与顶层 snapshot_text / export_text 重复）。"""
    slim = {key: value for key, value in snapshot.items() if key not in {"raw_text", "filtered_text", "snapshot_text"}}
    sections = slim.get("sections")
    if isinstance(sections, list):
        slim["sections"] = [
            {key: value for key, value in section.items() if key != "content"} if isinstance(section, dict) else section
            for section in sections
        ]
    return slim
