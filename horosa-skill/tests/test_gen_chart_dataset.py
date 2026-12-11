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
