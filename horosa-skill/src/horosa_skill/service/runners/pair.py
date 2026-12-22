"""双人中式合参（relative 的 modes = bazi / ziwei）：八字合婚对照 + 紫微合盘对照。

上游 utils/pairChineseData.js（AI 助手 cast_relative 的后两种 modes）只列对照事实、不打分。两个人各走单人盘的同一条参数装配
（MingliRunners._bazi_params / _ziwei_params），所以合婚里的四柱与各自的 bazi_birth 一致；纯本地 JS，不需要后端。
"""
from __future__ import annotations

from typing import Any

from horosa_skill.engine.pair_modes import PAIR_SECTIONS, WESTERN, relative_modes
from horosa_skill.errors import ToolTransportError, ToolValidationError, bilingual
from horosa_skill.service._context import _degrade

_PAIR_TOOLS = {"bazi": "bazi_birth", "ziwei": "ziwei_birth"}
# 单人盘才有意义的键：合参不读（上游两个构造都不看）→ 给了就拒，不让人以为生效
_SINGLE_ONLY = frozenset({"period", "date", "time", "zone", "lat", "lon", "gpsLat", "gpsLon", "ad", "gender", "name", "place", "schools",
                          "agent_confirmed_settings", "defaults_accepted", "clarification_notes", "knowledge", "profile", "response_view"})
_PERSON_KEYS = ("date", "time", "zone", "lat", "lon", "gpsLat", "gpsLon", "ad", "gender")


class PairRunners:
    def _attach_relative_pair(self, tool_name: str, input_normalized: dict[str, Any], response_data: dict[str, Any]) -> dict[str, Any]:
        if tool_name != "relative" or not isinstance(response_data, dict):
            return response_data
        modes = [mode for mode in relative_modes(input_normalized) if mode in PAIR_SECTIONS]
        unused = [f"{mode}Options" for mode in PAIR_SECTIONS if input_normalized.get(f"{mode}Options") and mode not in modes]
        if unused:
            _degrade("relative pair options without their mode: %s", unused, note=bilingual(
                f"{'、'.join(unused)} 这次没有用到：modes 里没有对应的那一门。", f"{', '.join(unused)} had no effect: modes does not include that system."))
        if not modes:
            return response_data
        inner, outer = input_normalized["inner"], input_normalized["outer"]
        for side, person in (("inner", inner), ("outer", outer)):
            # 上游 chartZiweiBirthOf 把 ad 写死 1，公元前的人会被当成公元后同号年排——本地历法也到不了，拒掉
            if f"{person.get('ad', 1)}" == "-1" or f"{person.get('date') or ''}".startswith("-"):
                raise ToolValidationError(
                    bilingual("八字合婚 / 紫微合盘排不了公元前的出生年份。", "The BaZi / Zi Wei comparison cannot take a BC birth year."),
                    code="tool.invalid_option", details={"field": f"{side}.date", "value": person.get("date")},
                )
        request: dict[str, Any] = {"selfName": inner.get("name"), "otherName": outer.get("name")}
        for mode in modes:
            request[mode] = {"self": self._pair_params(mode, inner, input_normalized), "other": self._pair_params(mode, outer, input_normalized)}
        people = request.get("bazi") or {}
        if any(f"{person.get('timeAlg', 0)}" == "0" for person in people.values()):
            request["baziClock"] = {side: {**person, "timeAlg": 1} for side, person in people.items()}
        js = self.js_client.run("pair_chinese", request) or {}
        data = js.get("data") if isinstance(js.get("data"), dict) else {}
        self._ziwei_warn(js.get("warnings"))
        texts: dict[str, str] = {}
        for mode in modes:
            result = data.get(mode) if isinstance(data.get(mode), dict) else {}
            if result.get("text"):
                texts[mode] = f"{result['text']}"
                continue
            title = PAIR_SECTIONS[mode]
            _degrade("relative %s pair failed: %s", mode, result.get("error"), note=bilingual(
                f"[{title}] 本次未产出：{result.get('error') or '引擎没有返回'}（常见原因：有人的出生年份超出本地历法的可靠范围）。",
                f"The {mode} comparison was not produced: {result.get('error') or 'the engine returned nothing'} "
                "(usually a birth year outside the local calendar's reliable range)."))
        if texts.get("bazi"):
            self._note_pair_clock(texts["bazi"], f"{(data.get('baziClock') or {}).get('text') or ''}")
        if not texts and WESTERN not in relative_modes(input_normalized):
            raise ToolTransportError(
                bilingual("两个人的中式合参都没有排出来。", "Neither Chinese comparison could be computed."),
                code="tool.pair_chinese_failed",
                details={mode: (data.get(mode) or {}).get("error") for mode in modes},
            )
        if not texts:
            return response_data
        western = WESTERN in relative_modes(input_normalized)
        applied = {**(response_data.get("settings_applied") or {}), **self._pair_settings(request, texts, western=western)}
        out = {**response_data, "pair_chinese": texts, "settings_applied": applied}
        if not western:
            # 没起西洋盘：盘型 / 黄道 / 宫制 / 岁差 / 容许度都没参与，技法卡不印
            out["settings_not_applicable"] = ["relative", "zodiacal", "hsys", "siderealAyanamsa", "orbs", "orbScale", "ashtakootaMaleSide"]
        return out

    @staticmethod
    def _pair_settings(request: dict[str, Any], texts: dict[str, str], *, western: bool) -> dict[str, Any]:
        """技法卡：中式合参实际用的口径（两人同一套，取本人那份）。"""
        from horosa_skill.reports.technique_card import setting_text

        names = {WESTERN: "西洋合盘", **PAIR_SECTIONS}
        done = [mode for mode in names if mode in texts or (western and mode == WESTERN)]
        out: dict[str, Any] = {"modes": {"label": "合盘门类", "value": done, "text": "、".join(names[mode] for mode in done)}}
        for mode, keys in (("bazi", (("timeAlg", "时间算法"), ("after23NewDay", "子时换日"), ("school", "用神流派"))),
                           ("ziwei", (("timeAlg", "时间算法"), ("sihuaSchool", "四化流派"), ("yearBoundary", "定年界线")))):
            for key, label in keys:
                value = request.get(mode, {}).get("self", {}).get(key) if mode in texts else None
                if value is not None and value != "":
                    out[f"{mode}Options.{key}"] = {"label": f"{PAIR_SECTIONS[mode]}·{label}", "value": value, "text": setting_text(key, value)}
        return out

    @staticmethod
    def _note_pair_clock(text: str, clock_text: str) -> None:
        """四柱按真太阳时（缺省）：换成钟表时会不同的那几柱说出来——与单人八字的提醒同一件事（mingli._note_clock_reading）。"""
        def pillars(body: str) -> dict[str, str]:
            return {line[:2]: line[3:].split("：")[0].split(":")[0] for line in body.splitlines() if line[:2] in ("年柱", "月柱", "日柱", "时柱") and "×" in line}

        now, then = pillars(text), pillars(clock_text)
        moved = [f"{name} {now[name]}（钟表时 {then[name]}）" for name in now if then.get(name) and then[name] != now[name]]
        if moved:
            _degrade("pair bazi pillars differ by clock reading: %s", moved, note=bilingual(
                f"两人的四柱按真太阳时排；换成钟表时会不同：{'；'.join(moved)}。要按钟表时请传 baziOptions={{\"timeAlg\": 1}}。",
                f"Pillars use true solar time; by clock time these differ: {'; '.join(moved)}. For clock time pass baziOptions={{\"timeAlg\": 1}}."))

    def _pair_params(self, mode: str, person: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
        """一个人 → 上游那一门的起盘参数：出生资料 + 该门的设置，过该单人技法的同一套归一与校验。"""
        from horosa_skill.engine.registry import TOOL_DEFINITIONS
        from horosa_skill.input_normalization import normalize_request_payload

        options = payload.get(f"{mode}Options") or {}
        tool = _PAIR_TOOLS[mode]
        model = TOOL_DEFINITIONS[tool].input_model
        known = sorted(set(model.model_fields) - _SINGLE_ONLY)
        for key in options:
            if key not in known:
                raise ToolValidationError(
                    bilingual(f"{mode}Options 里没有「{key}」这一项（与 {tool} 同名的起盘设置才行）。", f"{mode}Options has no '{key}' (use the chart settings of {tool})."),
                    code="tool.invalid_option", details={"field": f"{mode}Options.{key}", "value": options[key], "options": known},
                )
        fields = {**{key: person[key] for key in _PERSON_KEYS if person.get(key) is not None}, **options}
        clean = model.model_validate(normalize_request_payload(fields, model=model, tool_name=tool)).model_dump(exclude_none=True)
        if mode == "ziwei":
            return self._ziwei_params(clean)
        params, extra = self._bazi_params(clean)
        return {**params, **({"school": extra["school"]} if extra.get("school") else {})}   # 喜忌按所选用神流派取（riziEngine.pickYongshen）
