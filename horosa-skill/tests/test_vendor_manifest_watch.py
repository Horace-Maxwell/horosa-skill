"""手工件（curated / 自上游抽出的 bespoke）的源 sha 守卫（scripts/revendor_core_js.py）。

v3.9.4 真值校准的两处修正静默滞留了四轮同步：`liureng/LRConst.js`（curated）六亲表两格、
`ziwei/zwLuckItems.js`（bespoke，抽自 ZWLuckPanel.js）的干支年基准。`--from-manifest` 对非 verbatim
条目只断言「名字还在」（extracts 仍导出 / 上游无同名文件），内容漂移零信号；`manifest_drift()`
更是直接跳过它们，于是 `verify_upstream_sync` 对手工件永远是绿的。现在每个手工件都记最近一次
人工核对时上游源文件的 sha256：源一动即红，复核后 `--restamp` 才灭。
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "revendor_core_js.py"
_spec = importlib.util.spec_from_file_location("revendor_core_js", _SCRIPT)
rv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rv)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_curated_entry_without_a_stamp_is_a_problem(tmp_path: Path) -> None:
    (tmp_path / "a.js").write_text("export const X = 1;\n", encoding="utf-8")
    problem = rv.hand_made_drift(tmp_path, "v/a.js", {"mode": "curated", "upstream": "a.js", "extracts": []})
    assert problem and "unstamped" in problem and "--restamp v/a.js" in problem


def test_curated_entry_with_a_matching_stamp_is_quiet(tmp_path: Path) -> None:
    (tmp_path / "a.js").write_text("export const X = 1;\n", encoding="utf-8")
    entry = {"mode": "curated", "upstream": "a.js", "extracts": [], "upstream_sha256": _sha("export const X = 1;\n")}
    assert rv.hand_made_drift(tmp_path, "v/a.js", entry) is None


def test_curated_entry_goes_red_when_the_upstream_source_moves(tmp_path: Path) -> None:
    """LRConst.js 的形状：上游改了两格常量，vendored 子集还是旧值——必须有人被叫去复核。"""
    entry = {"mode": "curated", "upstream": "a.js", "extracts": [], "upstream_sha256": _sha("'乙': '父母',\n")}
    (tmp_path / "a.js").write_text("'乙': '子孙',\n", encoding="utf-8")
    problem = rv.hand_made_drift(tmp_path, "v/a.js", entry)
    assert problem and "changed upstream since the last audit" in problem and "--restamp v/a.js" in problem


def test_bespoke_without_derived_from_is_unwatched_by_declaration(tmp_path: Path) -> None:
    assert rv.hand_made_drift(tmp_path, "v/b.js", {"mode": "bespoke", "why": "skill-authored"}) is None
    assert rv.watched_source({"mode": "verbatim", "upstream": "x.js"}) is None


def test_bespoke_with_derived_from_is_watched_like_curated(tmp_path: Path) -> None:
    """zwLuckItems.js 的形状：bespoke 的 basename 检查永远过（上游没有同名文件），但它抽出的
    ZWLuckPanel.js 一动，抽出件就可能落后——derived_from 把这条边接上。"""
    (tmp_path / "Panel.js").write_text("old\n", encoding="utf-8")
    entry = {"mode": "bespoke", "derived_from": "Panel.js", "derived_sha256": _sha("old\n")}
    assert rv.hand_made_drift(tmp_path, "v/items.js", entry) is None
    (tmp_path / "Panel.js").write_text("new\n", encoding="utf-8")
    problem = rv.hand_made_drift(tmp_path, "v/items.js", entry)
    assert problem and problem.startswith("v/items.js: BESPOKE source Panel.js changed upstream")


def test_a_vanished_upstream_source_is_reported_not_ignored(tmp_path: Path) -> None:
    problem = rv.hand_made_drift(tmp_path, "v/a.js", {"mode": "curated", "upstream": "gone.js", "upstream_sha256": "x"})
    assert problem and "gone upstream" in problem


def test_manifest_drift_no_longer_skips_hand_made_entries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """以前 `manifest_drift()` 对非 verbatim 直接 continue —— verify_upstream_sync 的 check 3 对它们恒绿。"""
    (tmp_path / "a.js").write_text("export const X = 1;\n", encoding="utf-8")
    monkeypatch.setattr(rv, "load_manifest", lambda: {"v/a.js": {"mode": "curated", "upstream": "a.js", "extracts": []}})
    out = rv.manifest_drift(tmp_path)
    assert out and "v/a.js: CURATED entry is unstamped" in out[0]


def test_real_manifest_stamps_every_hand_made_entry() -> None:
    """守卫只对「声明了源」的条目起作用；本仓的 6 个 curated 与 7 个抽出型 bespoke 必须全部打上戳。"""
    files = json.loads(rv.MANIFEST.read_text(encoding="utf-8"))["files"]
    hand_made = {k: e for k, e in files.items() if rv.watched_source(e)}
    assert {k for k, e in files.items() if e.get("mode") == "curated"} <= set(hand_made)
    for vendor_rel, entry in hand_made.items():
        _rel, field = rv.watched_source(entry)
        stamp = entry.get(field) or ""
        assert len(stamp) == 64 and all(c in "0123456789abcdef" for c in stamp), f"{vendor_rel}: {field} 未打戳"
    # 两个真事故的当事文件必须在受看守之列。
    # sanshi chunk（v3.11）：LRConst.js 由 curated 改 verbatim —— curated 期间戳一直等于上游而内容停在旧版
    # （缺贵人 3/4 两张表与阳阴系互换），「sha 看守不比内容」；verbatim 由流水线逐字复现（--from-manifest --check），
    # 看守更严。故这里钉 verbatim 且无蓄意偏离。
    assert files["liureng/LRConst.js"]["mode"] == "verbatim"
    assert not files["liureng/LRConst.js"].get("deviations")
    assert files["ziwei/zwLuckItems.js"].get("derived_from") == "components/ziwei/ZWLuckPanel.js"


def test_stamp_is_line_ending_independent(tmp_path: Path) -> None:
    """Stamps are written on the mac side over LF sources; on Windows the same file shows up as CRLF
    (core.autocrlf=true checkouts, write_text in text mode). A raw-bytes digest can then never match,
    and the guard cries wolf on exactly the platform it protects — windows-smoke went red twice on
    v0.35.0 with the two tests above. Write CRLF *explicitly* so this holds on every OS, not only
    where write_text happens to translate newlines.
    """
    source = tmp_path / "a.js"
    with source.open("w", encoding="utf-8", newline="\r\n") as fh:
        fh.write("export const X = 1;\n")
    assert b"\r\n" in source.read_bytes()
    entry = {"mode": "curated", "upstream": "a.js", "extracts": [], "upstream_sha256": _sha("export const X = 1;\n")}
    assert rv.hand_made_drift(tmp_path, "v/a.js", entry) is None


def test_also_derived_from_sources_are_watched_and_restamped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """v3.13.0：印占快照除 IndiaChart.js 外还逐字搬 indiaMain/jyotishData.js + dasha.js —— 只看主源时，
    次源上游再修一处零信号。also_derived_from 的每个源各自比戳；--restamp 一并重记。
    负向对照：去掉 hand_made_drift 里对 also_derived_from 的遍历 → 第二个断言（次源改动）不再红。"""
    (tmp_path / "main.js").write_text("export const A = 1;\n", encoding="utf-8")
    (tmp_path / "extra.js").write_text("export const B = 1;\n", encoding="utf-8")
    entry = {
        "mode": "bespoke", "derived_from": "main.js", "derived_sha256": _sha("export const A = 1;\n"),
        "also_derived_from": {"extra.js": _sha("export const B = 1;\n")},
    }
    assert rv.hand_made_drift(tmp_path, "v/snap.js", entry) is None
    (tmp_path / "extra.js").write_text("export const B = 2;\n", encoding="utf-8")
    problem = rv.hand_made_drift(tmp_path, "v/snap.js", entry)
    assert problem and "source extra.js changed upstream" in problem and "main.js" not in problem
    (tmp_path / "extra.js").unlink()
    assert "source extra.js is gone upstream" in rv.hand_made_drift(tmp_path, "v/snap.js", entry)
    (tmp_path / "extra.js").write_text("export const B = 2;\n", encoding="utf-8")
    files = {"v/snap.js": entry}
    monkeypatch.setattr(rv, "load_manifest", lambda: files)
    monkeypatch.setattr(rv, "_write_manifest", lambda _files: None)
    monkeypatch.setattr(rv, "MANIFEST", rv.REPO_ROOT / "contracts" / "vendor_manifest.json")
    assert rv.restamp(tmp_path, ["v/snap.js"]) == 0
    assert entry["also_derived_from"]["extra.js"] == _sha("export const B = 2;\n")
    assert rv.hand_made_drift(tmp_path, "v/snap.js", entry) is None


def test_every_vendored_js_and_json_file_is_in_the_manifest() -> None:
    """JSON 数据同样是上游产物，必须与 .js 一样逐文件登记、逐字节比对。

    v3.11.0 把 `divination/data/hellenisticData.json` 的日/月中年从 39.5 改成 69.5/66.5；manifest 当时只登记
    `.js`（32 份 JSON 里只有 1 份在册），`--check` 与 verify_upstream_sync 对另外 31 份零信号，vendored
    副本滞留旧值——行星年四档表日、月两行整列错值。登记后 verbatim 模式对 JSON 即逐字节比对。
    """
    files = json.loads(rv.MANIFEST.read_text(encoding="utf-8"))["files"]
    on_disk = {
        path.relative_to(rv.VENDOR_ROOT).as_posix()
        for pattern in ("*.js", "*.json")
        for path in rv.VENDOR_ROOT.rglob(pattern)
    }
    assert sorted(on_disk - set(files)) == [], "vendored 文件未登记 contracts/vendor_manifest.json"
    assert sorted(set(files) - on_disk) == [], "manifest 条目在 vendor 树里不存在"


def test_only_the_declared_shims_have_no_source() -> None:
    """自上游抽出却没写 derived_from 的手工件，上游怎么改都不会红。没有源的只许是 skill 自己写的转出口（v3.18.0 同步）。
    负向对照（实跑过）：删掉 ziwei/zwLuckItems.js 的 derived_from → 红。"""
    files = json.loads(rv.MANIFEST.read_text(encoding="utf-8"))["files"]
    unwatched = {name for name, entry in files.items() if entry["mode"] == "bespoke" and not entry.get("derived_from")}
    assert unwatched == {"guolao/moiraWheelDefs.js", "india/indiaAstroConst.js"}
    for name in unwatched:
        code = [line for line in (Path(__file__).resolve().parents[1] / "horosa-core-js" / "src" / "vendor" / name).read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.startswith("//")]
        assert code and all(line.startswith("export ") and " from './" in line for line in code), (name, code)
