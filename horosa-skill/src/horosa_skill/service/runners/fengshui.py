"""风水理气 runner（FengshuiRunners）：18 派理气盘，纯本地 JS（上游 computeLiqi / buildSnapshot）。"""
from __future__ import annotations

from typing import Any

from horosa_skill.errors import ToolValidationError, bilingual, tool_code
from horosa_skill.input_normalization import field_issues_error
from horosa_skill.service import _clock
from horosa_skill.service._context import require_js_snapshot

# 缺的事实 → 英文问法（中文原文在 tools/fengshui.js 的 NEED，两处的键由 tests/test_fengshui.py 对齐）
FENGSHUI_ASK_EN: dict[str, str] = {
    "facing": "Which way does the building sit and face? Best is a compass reading at the front door or balcony (0–360), or one of the 24 "
              "mountains; the eight directions (e.g. facing south) are enough to start.",
    "builtYear": "Which year was the building finished or moved into (after a major renovation, that year)? The Xuan Kong schools set the period by it. "
                 "If nobody knows, school=bazhai (Eight Mansions) needs only the facing.",
    "ownerBirth/ownerGender": "What is the owner's birth date (or birth year), and are they male or female? The life trigram needs both.",
    "options.shuiKou": "On which of the 24 mountains does the water leave (水口)? San He water methods set the frame by it.",
    "options.sectors": "For each of the eight directions: high ground / buildings (sand), or road / river / low ground (water)?",
    "options.jy": "On which mountains are the incoming dragon and the water? Jing Yin Jing Yang needs dragon, facing and water.",
    "degree": "What is the exact facing degree? In Xuan Kong Da Gua one line off gives another hexagram.",
    "options": "This school judges the actual landform; describe the site (see options_keys in horosa_agent_guidance).",
}


class FengshuiRunners:
    def _run_fengshui_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        keys = ("school", "facing", "sitting", "degree", "builtYear", "yun", "ownerBirth", "ownerGender", "year", "month", "targetDate", "options")
        js_payload = {key: payload[key] for key in keys if payload.get(key) not in (None, "")}
        js_payload["today"] = _clock.now().strftime("%Y-%m-%d")
        js_result = self.js_client.run("fengshui", js_payload)
        data = js_result.get("data") if isinstance(js_result.get("data"), dict) else {}
        if data.get("ok") is False:
            raise _fengshui_failure(data)
        snapshot_text = require_js_snapshot("fengshui", js_result.get("snapshot_text"), data or None)
        result: dict[str, Any] = {
            "fengshui": data,
            "settings_applied": _settings_applied(data),
            "params_ignored": data.get("params_ignored") or [],
            "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="fengshui", snapshot_text=snapshot_text),
        }
        warnings = _warnings(data)
        if warnings:
            result["_warnings"] = warnings
        return result


def _fengshui_failure(data: dict[str, Any]) -> ToolValidationError:
    """tools/fengshui.js 的 ok=false → 逐字段的结构化错误：缺事实的去问用户，写错的列出能用的值。"""
    if data.get("reason") == "missing_facts":
        asked: dict[str, dict[str, Any]] = {}
        for item in data.get("missing") or []:
            entry = asked.setdefault(str(item.get("field")), {**item, "schools": []})
            entry["schools"].append(str(item.get("label")))
        issues = []
        for field, item in asked.items():
            schools = "、".join(item["schools"])
            english = FENGSHUI_ASK_EN.get(field, f"{field} is needed.")
            issues.append({
                "field": field, "code": tool_code("fengshui", "missing_inputs"), "got": None,
                "expected": bilingual(item["ask"], english), "example": _EXAMPLES.get(field), "ask_user": True,
                **({"options": item["allowed"]} if item.get("allowed") else {}),
                "message": bilingual(f"{schools}：{item['ask']}", english),
            })
        return field_issues_error(issues, tool_name="fengshui")
    error = data.get("error") if isinstance(data.get("error"), dict) else {}
    field = str(error.get("field") or "options")
    message = str(data.get("message") or "")
    return field_issues_error([{
        "field": field, "code": tool_code("fengshui", "invalid_option"), "got": error.get("value"),
        "expected": bilingual(message, f"a valid value for {field}"), "example": _EXAMPLES.get(field), "ask_user": False,
        **({"options": error["allowed"]} if error.get("allowed") else {}),
        "message": bilingual(message, f"`{field}`: {error.get('value')!r} is not usable here."),
    }], tool_name="fengshui")


_EXAMPLES: dict[str, Any] = {
    "facing": "坐北朝南", "sitting": "子", "degree": 175.5, "builtYear": 2015, "yun": 9, "ownerBirth/ownerGender": "1990-05-03 / 男", "ownerBirth": "1990-05-03",
    "ownerGender": "男", "targetDate": "2026-12-28", "year": 2026, "month": 1, "school": "玄空飞星", "options.shuiKou": "戌",
    "options.sectors": {"北": "sand", "南": "water"}, "options.jy": {"long": "乾", "water": "坤"},
}


def _settings_applied(data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """盘是按什么起的：流派、坐向、元运、流年——其中没点名而由本工具定下的写明来历。"""
    applied: dict[str, dict[str, Any]] = {
        "school": {"label": "流派（没点名，取常用的几派）" if data.get("schools_defaulted") else "流派",
                   "value": "、".join(str(row.get("label")) for row in data.get("schools") or [])},
        "year": {"label": {"today": "流年（未指定→取今年，立春换年）", "targetDate": "流年（取自拟用日期，立春换年）"}.get(str(data.get("year_source")), "流年"),
                 "value": data.get("year")},
    }
    orientation = data.get("orientation")
    if isinstance(orientation, dict):
        applied["orientation"] = {"label": "坐向", "value": f"坐{orientation.get('zuoShan')}向{orientation.get('xiangShan')}"}
    period = data.get("period") if isinstance(data.get("period"), dict) else {}
    if period.get("yun"):
        applied["yun"] = {"label": "元运（按建成 / 入住年）" if period.get("builtYear") else "元运", "value": f"{period['yun']}运"}
    return applied


def _warnings(data: dict[str, Any]) -> list[str]:
    rows = {str(row.get("school")): row for row in data.get("schools") or [] if isinstance(row, dict)}
    orientation = data.get("orientation") if isinstance(data.get("orientation"), dict) else {}
    owner = data.get("owner") if isinstance(data.get("owner"), dict) else {}
    jian = data.get("jian_by_degree") if isinstance(data.get("jian_by_degree"), dict) else {}
    target = data.get("target_date") if isinstance(data.get("target_date"), dict) else {}
    out: list[str] = []
    if orientation.get("precision") == "direction":
        shan = f"坐{orientation.get('zuoShan')}向{orientation.get('xiangShan')}"
        out.append(bilingual(
            f"只给了八方，按该方正中的{shan}起；同一方有三山，玄空、六法、大卦、罗经换一山盘就不同——量出向首度数后请重起。",
            f"Only a compass direction was given, so the middle mountain ({shan}) was used. Each direction holds three mountains and the Xuan "
            "Kong family, Da Gua and the luopan reading change between them: measure the facing degree and cast again.",
        ))
    xuankong = rows.get("xuankong", {}).get("settings") or {}
    if jian.get("jian") and "xuankong" in rows and not xuankong.get("jian"):
        out.append(bilingual(
            f"向首偏离山心 {abs(float(jian.get('dist') or 0)):g}°，属「{jian.get('mode')}」：玄空飞星这里仍按下卦起，要用替卦请传 options.jian=true。",
            f"The facing is {abs(float(jian.get('dist') or 0)):g}° off the mountain's centre (兼向). The flying-star chart above is the regular "
            "one; pass options.jian=true for the replacement-star (替卦) chart.",
        ))
    period = data.get("period") if isinstance(data.get("period"), dict) else {}
    if period.get("boundary"):
        out.append(bilingual(
            f"{period['builtYear']} 年正好换运：立春（2 月 4 日前后）之前建成 / 入住的仍属上一运，请把 builtYear 写成完整日期再起。",
            f"The period changed in {period['builtYear']}: a building finished before 立春 (about 4 February) still belongs to the previous "
            "period — give builtYear as a full date in that case.",
        ))
    if owner.get("yearOnly") and owner.get("isMale") is not None:
        out.append(bilingual(
            "命主只给了出生年：1 月到立春（2 月 4 日前后）之间出生的人命卦要按前一年算，请给完整生日。",
            "Only the owner's birth year was given: anyone born between 1 January and 立春 (about 4 February) takes the previous year's life "
            "trigram, so give the full birth date.",
        ))
    if owner.get("shiftedFrom"):
        out.append(bilingual(
            f"命主生于 {owner['shiftedFrom']} 年立春之前，命卦按 {owner.get('year')} 年算。",
            f"The owner was born before 立春 of {owner['shiftedFrom']}, so the life trigram uses {owner.get('year')}.",
        ))
    if "zibai" in rows and target and target.get("y") != data.get("year"):
        out.append(bilingual(
            f"紫白飞星的年盘按公历 {target.get('y')} 年排，而这一天在立春前、仍属 {data.get('year')} 年；要当时的年盘请只传 year={data.get('year')}。日盘不受影响。",
            f"The annual zi-bai chart above is for {target.get('y')}, but the date falls before 立春 and still belongs to {data.get('year')}; "
            f"pass year={data.get('year')} alone for that annual chart. The day chart is unaffected.",
        ))
    if data.get("params_ignored"):
        keys = "、".join(data["params_ignored"])
        out.append(bilingual(f"这些 options 键该派不读，已忽略：{keys}。", f"These options keys are not read by that school and were ignored: {keys}."))
    if data.get("options_without_effect"):
        keys = "、".join(data["options_without_effect"])
        out.append(bilingual(f"这些设置没有改变这一盘的结果：{keys}。", f"These settings did not change this chart: {keys}."))
    return out
