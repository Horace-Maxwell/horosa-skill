"""灵签与姓名学 runner（FolkRunners）：纯本地 JS（上游 components/lingqian 与 components/xingming），不需要后端。"""
from __future__ import annotations

from typing import Any

from horosa_skill.cn_vocab import CN_VOCABULARIES
from horosa_skill.errors import ToolValidationError, bilingual, tool_code
from horosa_skill.input_normalization import field_issues_error
from horosa_skill.service._context import _degrade, require_js_snapshot
from horosa_skill.service.options_cn import _ken_datetime_parts
from horosa_skill.true_random import cast_record, normalized_entropy_seed


def _issue(tool: str, field: str, got: Any, zh: str, en: str, *, family: str = "invalid_option", example: Any = None, ask_user: bool = False,
           options: list[Any] | None = None) -> ToolValidationError:
    return field_issues_error([{
        "field": field, "code": tool_code(tool, family), "got": got, "expected": bilingual(zh, en), "example": example, "ask_user": ask_user,
        **({"options": options} if options else {}), "message": bilingual(zh, en),
    }], tool_name=tool)


def _label(tool: str, field: str, value: Any) -> str:
    return CN_VOCABULARIES[tool][field].labels.get(value, str(value)).removesuffix("（缺省）")


class FolkRunners:
    def _run_lingqian_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        js_payload: dict[str, Any] = {key: payload[key] for key in ("set", "no", "jiao", "category", "question") if payload.get(key) not in (None, "")}
        if payload.get("show"):
            js_payload["visible"] = payload["show"]
        if payload.get("seed") not in (None, ""):
            js_payload["seed"] = normalized_entropy_seed(payload["seed"]) or f"{payload['seed']}".strip()
        elif payload.get("seedMode"):
            js_payload["seedMode"] = payload["seedMode"]
        if payload.get("date") and payload.get("time"):
            parts = _ken_datetime_parts(payload)
            js_payload["when"] = {key: parts[key] for key in ("year", "month", "day", "hour", "minute")}
            js_payload["timeLines"] = self._lingqi_time_lines(payload, parts)
        elif js_payload.get("seedMode") == "time_seed":
            raise _issue("lingqian", "date", None, "按占时求签（seedMode=time_seed）要给求签的日期与时间。", "seedMode=time_seed needs the date and time of the draw.",
                         family="missing_inputs", ask_user=True)
        result = self.js_client.run("lingqian", js_payload)
        data = result.get("data") if isinstance(result.get("data"), dict) else {}
        if data.get("ok") is False:
            error = data.get("error") or {}
            allowed = error.get("allowed") or []
            if error.get("field") == "no":
                label = _label("lingqian", "set", js_payload.get("set", "guandi"))
                raise _issue("lingqian", "no", error.get("value"), f"{label}只有 {allowed[1]} 签，签号要在 1–{allowed[1]} 之间；请核对签号或签谱。",
                             f"This set has {allowed[1]} lots; the number must be 1–{allowed[1]}. Check the number or the set.", example=23, ask_user=True)
            raise _issue("lingqian", str(error.get("field")), error.get("value"), f"可选：{'、'.join(map(str, allowed))}", f"one of: {', '.join(map(str, allowed))}", options=allowed)
        snapshot_text = require_js_snapshot("lingqian", result.get("snapshot_text"), data or None)
        method = {"number": "number", "random": "random", "time_seed": "time", "manual": "seed"}[data["seed_mode"]]
        replay = {"set": data["set"], "no": data["no"]} if method == "number" else {"set": data["set"], "jiao": data["jiao"], "seed": data["seed"]}
        settings = {"set": {"label": "签谱", "value": data["set"], "text": data["set_label"]}}
        if method != "number":
            settings["jiao"] = {"label": "掷筊确认", "value": data["jiao"], "text": _label("lingqian", "jiao", data["jiao"])}
        return {
            "lingqian": data, "cast_method": method, "seed": data["seed"], "cast": cast_record(method, random=method == "random", replay=replay),
            "settings_applied": settings, "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="lingqian", snapshot_text=snapshot_text),
            **({"_warnings": [bilingual("按已求得的签号查签文，没有重新摇签。", "The lot was looked up by its number; nothing was drawn.")]} if method == "number" else {}),
        }

    def _run_xingming_tool(self, payload: dict[str, Any]) -> dict[str, Any]:
        name, surname = (f"{payload.get(key) or ''}".strip() for key in ("name", "surname"))
        candidates = [f"{item}".strip() for item in payload.get("candidates") or [] if f"{item}".strip()]
        if not name and surname and candidates:
            name = candidates[0] if candidates[0].startswith(surname) else f"{surname}{candidates[0]}"
        if not name and not (surname and payload.get("pickLen")):
            if surname:
                raise _issue("xingming", "pickLen", None, "只有姓的话，名想起一个字还是两个字？（已有想好的名字就直接给全名）",
                             "With only the surname given: should the given name have one character or two? (Or give the full name.)",
                             family="missing_inputs", example=2, ask_user=True, options=[1, 2])
            raise _issue("xingming", "name", None, "要看哪个名字？请给中文姓名（含姓）；还没定名、想起名就给姓。",
                         "Which name? Give the full Chinese name; to look for a name, give the surname.", family="missing_inputs", example="王小明", ask_user=True)
        js_payload = {
            key: value for key, value in {
                "name": name or None, "surname": surname or None, "gender": payload.get("gender"), "candidates": candidates or None, "split": payload.get("surnameLength"),
                "trad": payload.get("trad"), "overrides": payload.get("strokes"), "surnameMode": payload.get("surnameMode"), "detail": payload.get("detail"),
                "pickLen": payload.get("pickLen"), "pickSancai": payload.get("pickSancai"), "pickFrom": payload.get("pickFrom"),
            }.items() if value not in (None, "", {})
        }
        result = self.js_client.run("xingming", js_payload)
        data = result.get("data") if isinstance(result.get("data"), dict) else {}
        if data.get("ok") is False:
            raise _name_failure(data)
        snapshot_text = require_js_snapshot("xingming", result.get("snapshot_text"), data or None)
        for field, items in (data.get("dropped") or {}).items():
            if items:
                given = {"overrides": "strokes"}.get(field, field)
                _degrade("xingming %s dropped: %s", field, items, note=bilingual(
                    f"姓名学的 {given} 里这几项没有用上（不是单个汉字 / 名字超过 4 个字 / 重复）：{'、'.join(map(str, items))}。",
                    f"xingming ignored these {given} entries (not a single Han character, a name over 4 characters, or a duplicate): {', '.join(map(str, items))}."))
        settings = {
            "gender": {"label": "性别", "value": data.get("gender"), "text": data.get("gender_label")},
            "surnameMode": {"label": "复姓识别", "value": data["settings"]["surnameMode"], "text": _label("xingming", "surnameMode", data["settings"]["surnameMode"])},
        }
        return {
            "xingming": data, "settings_applied": settings, "snapshot_text": snapshot_text,
            "export_snapshot": self._augment_export_payload(technique="xingming", snapshot_text=snapshot_text),
        }


def _name_failure(data: dict[str, Any]) -> ToolValidationError:
    """tools/xingming.js 的 ok=false → 说清哪里不行、怎么改。"""
    error = data.get("error") or {}
    got, reason = error.get("value"), data.get("reason")
    if reason == "noGiven":
        return _issue("xingming", "name", got, f"「{got}」只有一个汉字，看不出名：请给全名（含姓），如 王小明。", f"'{got}' has a single Han character; give the full name.",
                      example="王小明", ask_user=True)
    if reason == "noSurname":
        return _issue("xingming", "name", got, f"「{got}」里没有汉字：姓名学按康熙笔画算，只能看中文姓名。", f"'{got}' has no Han characters; this method counts Kangxi strokes, so it needs a Chinese name.",
                      example="王小明", ask_user=True)
    if reason == "foreign":
        letters = "、".join(error.get("foreign") or [])
        return _issue("xingming", "name", got, f"名字里有非汉字（{letters}）：原书的算法不收，整名不算。", f"The name contains non-Han letters ({letters}), which this method does not cover.", ask_user=True)
    if reason == "unknownChar":
        unknown = error.get("unknown") or []
        example = {f"g:{unknown[0]}": 10} if unknown else None
        return _issue("xingming", "strokes", got, f"查不到笔画的字：{'、'.join(unknown)}。知道康熙笔画就用 strokes 手填（姓里的字写 s:，名里的字写 g:）。",
                      f"No stroke count for: {', '.join(unknown)}. If you know the Kangxi strokes pass them in `strokes` (s: for surname, g: for given name).", example=example, ask_user=True)
    allowed = error.get("allowed") or []
    return _issue("xingming", str(error.get("field") or "name"), got, f"可选：{'、'.join(map(str, allowed))}", f"one of: {', '.join(map(str, allowed))}", options=allowed)


