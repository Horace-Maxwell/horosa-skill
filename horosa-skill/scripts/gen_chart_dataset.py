"""Exhaustive engine-computed chart dataset: every 时辰 of every day in a year range, cast by the real Horosa engine.

    uv run python scripts/gen_chart_dataset.py bazi_birth --start 1900 --end 2099 --out <dir> --workers 6

What a record is
- One chart per (date, 时辰, gender). Each 时辰 is cast at its midpoint clock time (子 00:00, 丑 02:00 … 亥 22:00), zone +08:00
  at 120°E / 30°N, with Horosa's default settings (true solar time, 晚子时归次日). Midpoints keep every slot clear of the
  时辰 boundaries, so the equation of time (±16 min) never moves a chart into the neighbouring hour.
- Nothing here computes a chart: every value is what `HorosaSkillService.run_tool` returned. The script only selects which
  parts of the result to keep (the per-year flow tables are dropped; they are derivable by casting again).
- Flat columns are for filtering (`year_pillar` … `life_palace`); `data` holds the kept structured result as JSON.

Output: `<out>/<technique>/year=<Y>.jsonl.gz` (one JSON record per line; standard library only), written once a year is complete (a rerun skips finished years), plus
`<out>/<technique>/failures.jsonl` for slots the engine refused. `<out>/<technique>/meta.json` records the engine versions.
Needs the vendored backends running (scripts/start_vendored_instance.sh) and HOROSA_*_SERVER_ROOT pointing at them.
"""
from __future__ import annotations

import argparse
import gzip
import datetime as dt
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

SHICHEN = ("子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥")
PLACE = {"zone": "+08:00", "lon": "120e00", "lat": "30n00", "gpsLon": 120.0, "gpsLat": 30.0}
GENDERS = {"male": "male", "female": "female"}
TECHNIQUES = ("bazi_birth", "ziwei_birth")

_SERVICE = None


def _service():
    global _SERVICE
    if _SERVICE is None:
        from horosa_skill.config import Settings
        from horosa_skill.service import HorosaSkillService

        _SERVICE = HorosaSkillService(Settings.from_env())
    return _SERVICE


def _bazi_record(data: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    bazi = data["bazi"]
    cols = bazi["fourColumns"]
    dayun = [{"age": row.get("age"), "start_year": row.get("startYear"), "end_year": row.get("endYear"),
              "ganzhi": (row.get("mainDirect") or {}).get("ganzi")} for row in bazi.get("direction") or []]
    kept = {key: bazi.get(key) for key in ("nongli", "fourColumns", "wuxingStat", "gejuYongShen", "mangpai", "fenYe", "tiaohou",
                                           "directTime", "directInfo")}
    kept["dayun"] = dayun
    flat = {"year_pillar": cols["year"]["ganzi"], "month_pillar": cols["month"]["ganzi"], "day_pillar": cols["day"]["ganzi"],
            "hour_pillar": cols["time"]["ganzi"], "day_master": cols["day"]["ganzi"][:1]}
    return flat, kept


def _ziwei_record(data: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    chart = data["chart"]
    houses = chart["houses"]
    life = houses[chart["lifeHouseIndex"]]
    kept = {key: chart.get(key) for key in ("nongli", "houses", "lifeHouseIndex", "bodyHouseIndex", "wuxingJu", "wuxingJuText",
                                            "lifeMaster", "bodyMaster", "zidou", "doujun", "yearGan", "yearZi", "timeZi")}
    kept["patterns"] = [{key: p.get(key) for key in ("name", "category", "broken")} for p in data.get("patterns") or []]
    stars = life.get("starsMain") or []
    flat = {"life_palace": life.get("ganzi"), "life_palace_main_stars": ",".join(s.get("name", "") if isinstance(s, dict) else str(s) for s in stars),
            "wuxing_ju": chart.get("wuxingJuText"), "life_master": chart.get("lifeMaster"), "body_master": chart.get("bodyMaster")}
    return flat, kept


_EXTRACT = {"bazi_birth": _bazi_record, "ziwei_birth": _ziwei_record}


def cast_day(technique: str, day: str, genders: tuple[str, ...]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """All 时辰 × genders of one day. Returns (records, failures)."""
    service = _service()
    records: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    for index, shichen in enumerate(SHICHEN):
        clock = f"{index * 2:02d}:00:00"
        for gender in genders:
            payload = {"agent_confirmed_settings": True, "clarification_notes": "dataset: 时辰 midpoint, Horosa defaults",
                       "date": day, "time": clock, "gender": GENDERS[gender], **PLACE}
            envelope = service.run_tool(technique, payload, save_result=False, gate="checked")  # settings fixed above, on purpose
            body = envelope.model_dump() if hasattr(envelope, "model_dump") else dict(envelope)
            if not body.get("ok"):
                failures.append({"date": day, "shichen": shichen, "gender": gender,
                                 "code": (body.get("error") or {}).get("code") if isinstance(body.get("error"), dict) else body.get("code")})
                continue
            flat, kept = _EXTRACT[technique](body["data"])
            records.append({"id": f"{technique}:{day}:{shichen}:{gender}", "date": day, "shichen": shichen, "clock_time": clock,
                            "gender": gender, **flat, "data": json.dumps(kept, ensure_ascii=False, sort_keys=True, separators=(",", ":"))})
    return records, failures


def _days(year: int) -> list[str]:
    day = dt.date(year, 1, 1)
    out = []
    while day.year == year:
        out.append(day.isoformat())
        day += dt.timedelta(days=1)
    return out


def _write_meta(target: Path, technique: str, args: argparse.Namespace) -> None:
    from horosa_skill import __version__

    root = Path(__file__).resolve().parents[1]
    provenance = json.loads((root / "contracts" / "upstream_provenance.json").read_text(encoding="utf-8"))
    meta = {"technique": technique, "horosa_skill_version": __version__, "upstream_version": provenance.get("upstream_version"),
            "upstream_git_sha": provenance.get("upstream_git_sha"), "place": PLACE, "shichen_clock": "midpoint (子 00:00 … 亥 22:00)",
            "settings": "Horosa defaults (true solar time; 晚子时归次日)", "years": [args.start, args.end], "genders": args.gender}
    (target / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("technique", choices=TECHNIQUES)
    parser.add_argument("--start", type=int, required=True)
    parser.add_argument("--end", type=int, required=True)
    parser.add_argument("--gender", choices=("male", "female", "both"), default="both")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    parser.add_argument("--limit-days", type=int, default=0, help="pilot: only the first N days of each year")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8", errors="replace")

    genders = ("male", "female") if args.gender == "both" else (args.gender,)
    # One slot first: a broken setup (no JS deps, backends down) must stop here, not write a year of empty files.
    _, probe_failures = cast_day(args.technique, f"{args.start}-01-01", genders[:1])
    if probe_failures:
        print(f"probe failed on {args.start}-01-01: {probe_failures[0]['code']} — fix the setup first", file=sys.stderr)
        return 2
    target = args.out / args.technique
    target.mkdir(parents=True, exist_ok=True)
    _write_meta(target, args.technique, args)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for year in range(args.start, args.end + 1):
            path = target / f"year={year}.jsonl.gz"
            if path.exists():
                continue
            days = _days(year)[: args.limit_days or None]
            started = time.time()
            futures = [pool.submit(cast_day, args.technique, day, genders) for day in days]
            records: list[dict[str, Any]] = []
            failures: list[dict[str, Any]] = []
            for future in as_completed(futures):
                got, failed = future.result()
                records.extend(got)
                failures.extend(failed)
            if failures and not records:
                print(f"{args.technique} {year}: every slot failed ({failures[0]['code']}); stopping", file=sys.stderr)
                return 3
            records.sort(key=lambda r: (r["date"], SHICHEN.index(r["shichen"]), r["gender"]))
            tmp = path.with_name(path.name + ".tmp")
            with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=9) as fh:
                for row in records:
                    fh.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
            tmp.replace(path)
            if failures:
                with (target / "failures.jsonl").open("a", encoding="utf-8") as fh:
                    for row in failures:
                        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            elapsed = time.time() - started
            print(f"{args.technique} {year}: {len(records)} charts, {len(failures)} failed, {elapsed:.0f}s "
                  f"({len(records) / max(elapsed, 1e-9):.1f}/s), {path.stat().st_size / 1e6:.1f} MB", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
