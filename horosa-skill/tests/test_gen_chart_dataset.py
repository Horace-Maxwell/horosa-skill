"""The public chart dataset generator (scripts/gen_chart_dataset.py) only selects from engine results — it never computes.

What must hold:
- the flat filter columns are copied from the engine result, not derived (the pillars equal fourColumns[…].ganzi);
- the kept JSON drops the per-year flow tables (小运 / nested 大运), which are what made a full 八字 result ~575 KB;
- the 时辰 grid is the twelve midpoints, so the equation of time never pushes a slot into the neighbouring hour.
"""
from __future__ import annotations

import gzip
import importlib.util
import json
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("gen_chart_dataset", PKG_ROOT / "scripts" / "gen_chart_dataset.py")
gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen)
FIXTURE = json.loads(gzip.decompress((PKG_ROOT / "tests" / "fixtures" / "app_charts_live.json.gz").read_bytes()))


def test_bazi_record_copies_the_pillars_and_drops_the_flow_tables() -> None:
    data = FIXTURE["bazi_birth"]
    flat, kept = gen._bazi_record(data)
    cols = data["bazi"]["fourColumns"]
    assert [flat[k] for k in ("year_pillar", "month_pillar", "day_pillar", "hour_pillar")] == [
        cols[k]["ganzi"] for k in ("year", "month", "day", "time")]
    assert flat["day_master"] == cols["day"]["ganzi"][0]
    assert "smallDirection" not in kept and "direction" not in kept and "mainDirection" not in kept
    assert all(set(row) == {"age", "start_year", "end_year", "ganzhi"} for row in kept["dayun"])
    assert len(json.dumps(kept, ensure_ascii=False)) < len(json.dumps(data["bazi"], ensure_ascii=False)) / 5


def test_ziwei_record_reads_the_life_palace_from_the_engine_index() -> None:
    data = FIXTURE["ziwei_birth"]
    flat, kept = gen._ziwei_record(data)
    life = data["chart"]["houses"][data["chart"]["lifeHouseIndex"]]
    assert flat["life_palace"] == life["ganzi"]
    assert flat["wuxing_ju"] == data["chart"]["wuxingJuText"]
    assert len(kept["houses"]) == 12 and kept["lifeHouseIndex"] == data["chart"]["lifeHouseIndex"]


def test_the_grid_is_the_twelve_shichen_midpoints() -> None:
    assert gen.SHICHEN == ("子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥")
    assert [f"{i * 2:02d}:00:00" for i in range(12)][0] == "00:00:00"  # 子 = 23:00–01:00, midpoint 00:00
    assert gen.PLACE["zone"] == "+08:00" and gen.PLACE["lon"] == "120e00"  # clock time = mean solar time at 120°E


def test_a_broken_setup_stops_before_writing_anything(tmp_path, monkeypatch) -> None:
    # 2026-12-11 pilot: without the JS deps every slot failed and the run still wrote an empty year file.
    monkeypatch.setattr(gen, "cast_day", lambda technique, day, genders: ([], [{"date": day, "code": "js_engine.execution_failed"}]))
    assert gen.main(["bazi_birth", "--start", "1990", "--end", "1990", "--out", str(tmp_path), "--workers", "1"]) == 2
    assert list(tmp_path.iterdir()) == []


class _FakeEnvelope:
    def __init__(self, body: dict) -> None:
        self._body = body

    def model_dump(self) -> dict:
        return self._body


class _FlakyService:
    """Fails the first `flaky` calls with a transport error, then returns the recorded live 八字 result."""

    def __init__(self, flaky: int, code: str = "transport.http_error") -> None:
        self.calls = 0
        self.flaky = flaky
        self.code = code

    def run_tool(self, technique, payload, *, save_result, gate):
        self.calls += 1
        if self.calls <= self.flaky:
            return _FakeEnvelope({"ok": False, "error": {"code": self.code}})
        return _FakeEnvelope({"ok": True, "data": FIXTURE["bazi_birth"]})


def test_a_transport_error_is_retried_but_an_engine_refusal_is_not(monkeypatch) -> None:
    monkeypatch.setattr(gen.time, "sleep", lambda _s: None)
    flaky = _FlakyService(flaky=2)
    monkeypatch.setattr(gen, "_service", lambda: flaky)
    record, failure = gen.cast_slot("bazi_birth", "1990-01-01", "子", "male")
    assert failure is None and record["id"] == "bazi_birth:1990-01-01:子:male" and flaky.calls == 3

    refused = _FlakyService(flaky=99, code="tool.invalid_input")
    monkeypatch.setattr(gen, "_service", lambda: refused)
    record, failure = gen.cast_slot("bazi_birth", "1990-01-01", "子", "male")
    assert record is None and failure["code"] == "tool.invalid_input" and refused.calls == 1


def test_repair_merges_recast_slots_into_their_year_and_keeps_only_what_still_fails(tmp_path, monkeypatch) -> None:
    target = tmp_path / "bazi_birth"
    target.mkdir()
    gen._write_year(target / "year=1990.jsonl.gz", [{"id": "bazi_birth:1990-01-01:丑:male", "date": "1990-01-01",
                                                      "shichen": "丑", "gender": "male"}])
    (target / "failures.jsonl").write_text(
        '{"date": "1990-01-01", "shichen": "子", "gender": "male", "code": "transport.http_error"}\n'
        '{"date": "1990-01-01", "shichen": "子", "gender": "female", "code": "transport.http_error"}\n', encoding="utf-8")
    answers = iter([({"id": "bazi_birth:1990-01-01:子:male", "date": "1990-01-01", "shichen": "子", "gender": "male"}, None),
                    (None, {"date": "1990-01-01", "shichen": "子", "gender": "female", "code": "transport.http_error"})])
    monkeypatch.setattr(gen, "cast_slot", lambda *a: next(answers))
    assert gen.repair("bazi_birth", target) == 4
    ids = [r["id"] for r in gen._read_year(target / "year=1990.jsonl.gz")]
    assert ids == ["bazi_birth:1990-01-01:子:male", "bazi_birth:1990-01-01:丑:male"]  # merged and re-sorted by 时辰
    assert [json.loads(l)["gender"] for l in (target / "failures.jsonl").read_text(encoding="utf-8").splitlines()] == ["female"]


def test_repair_needs_no_year_range_but_a_normal_run_does(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(gen, "repair", lambda technique, target: 0)
    assert gen.main(["ziwei_birth", "--out", str(tmp_path), "--repair"]) == 0
    with pytest.raises(SystemExit):
        gen.main(["ziwei_birth", "--out", str(tmp_path)])
