"""玄史的筛选值认库里的写法，认不出就报、列出可用值；以前「唐朝」「占夢」一律回「命中 0 条」（上游 search_xuanshi 早就这样做）。

负向对照：settle_filters 直接原样返回 → 本文件除最后一条外全红。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from test_fix314_xuanshi_query import _service

FACETS = {
    "正史": {"dynasty": ["唐", "宋"], "technique": ["占梦"], "history": ["舊唐書"], "evidence": ["高", "中"]},
    "野载": {"dynasty": ["志怪笔记"], "technique": ["梦占"], "history": ["太平廣記"], "evidence": ["高", "中"]},
}


def _library(sent: list[tuple[str, dict[str, Any]]]):
    """按库里的原文精确比的后端替身。"""
    def call(endpoint: str, body: dict[str, Any]) -> dict[str, Any]:
        sent.append((endpoint, body))
        if endpoint == "/xuanshi/facets":
            key = body.get("tradition") or "正史"
            return {"tradition": key, "traditions": [{"key": k} for k in FACETS], "options": {d: [{"name": n, "count": 1} for n in names] for d, names in FACETS[key].items()}}
        summary = {"by_dynasty": [["唐", 5]], "by_history": [["舊唐書", 5]], "by_omen": [["日食", 5]]}
        if endpoint == "/xuanshi/celestial":
            ok = body.get("omen", "日食") == "日食" and body.get("dynasty", "唐") == "唐"
            return {"events": [{"event_id": "T-1", "omen": "日食"}] if ok else [], "total": int(ok), "global_summary": summary}
        ok = body.get("dynasty", "唐") in ("唐", "太平") and body.get("technique", "占梦") == "占梦" and body.get("history", "舊唐書") in ("舊唐書", "太平廣記")
        ok = ok and body.get("evidence", "高") in ("高", "中") and ("dynasties" not in body or "唐" in body["dynasties"])
        return {"items": [{"event_id": "X-1", "title": "梦"}] if ok else [], "total": int(ok)}
    return call


def _run(tmp_path: Path, payload: dict[str, Any]) -> tuple[Any, list[tuple[str, dict[str, Any]]]]:
    sent: list[tuple[str, dict[str, Any]]] = []
    service = _service(tmp_path, [])
    service._call_remote = _library(sent)  # type: ignore[attr-defined]
    return service.run_tool("xuanshi", payload, save_result=False), sent


@pytest.mark.parametrize(("payload", "used"), [
    ({"action": "events", "dynasty": "唐朝"}, {"dynasty": "唐"}),
    ({"action": "events", "technique": "占夢"}, {"technique": "占梦"}),
    ({"action": "events", "history": "旧唐书", "dynasty": "唐代"}, {"history": "舊唐書", "dynasty": "唐"}),
    ({"action": "events", "history": "太平广记"}, {"history": "太平廣記"}),   # 没指明正史 / 野载：两套都认
    ({"action": "celestial", "omen": "日蝕"}, {"omen": "日食"}),
])
def test_the_librarys_own_spelling_is_used(tmp_path: Path, payload: dict[str, Any], used: dict[str, str]) -> None:
    result, sent = _run(tmp_path, payload)
    assert result.ok, result.error
    assert result.data["xuanshi"]["total"] == 1 and used.items() <= sent[-1][1].items()


@pytest.mark.parametrize("payload", [{"action": "events", "dynasty": "火星"}, {"action": "celestial", "omen": "UFO"}, {"action": "events", "evidence": "zzz"}])
def test_an_unknown_value_is_refused_with_the_list(tmp_path: Path, payload: dict[str, Any]) -> None:
    result, _ = _run(tmp_path, payload)
    assert result.ok is False and result.error.code == "tool.invalid_option"
    assert result.error.details["options"] and result.error.details["options"][0] in result.error.message


def test_one_bad_value_among_several_is_said(tmp_path: Path) -> None:
    result, sent = _run(tmp_path, {"action": "events", "dynasties": ["唐朝", "火星"]})
    assert result.ok and result.data["xuanshi"]["total"] == 1 and sent[-1][1]["dynasties"] == ["唐", "火星"]
    assert any("「火星」" in line and "没有用上" in line for line in result.warnings), result.warnings


def test_a_rare_technique_is_only_noted(tmp_path: Path) -> None:
    """门类的分面只有前 24 名：不在表里不等于库里没有。"""
    result, _ = _run(tmp_path, {"action": "events", "technique": "冷门术"})
    assert result.ok and any("「冷门术」" in line for line in result.warnings)


def test_a_hit_costs_no_extra_call(tmp_path: Path) -> None:
    _, sent = _run(tmp_path, {"action": "events", "dynasty": "唐"})
    assert [endpoint for endpoint, _ in sent] == ["/xuanshi/events"]
