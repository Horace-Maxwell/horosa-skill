"""Unit tests for the re-vendor transform (scripts/revendor_core_js.py).

Four defects pinned here, all shipped in v0.26.0 and all of the same family: a batch of regex
matches was materialized up front, then the text was re-spliced using those now-stale offsets.
Deleting the first match shortens the string, so every later `match.start()/end()` points at the
wrong place. The mildest symptom is a silently-skipped removal; the worst is a **destroyed file**.

`horosa-core-js/src/vendor/` is git-tracked, so a corrupted re-vendor lands in the repo — and
`loadcheck.mjs` only catches it if the wreckage happens to break an import.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "revendor_core_js.py"
_spec = importlib.util.spec_from_file_location("revendor_core_js", _SCRIPT)
rv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rv)


# --- stale offsets: orphaned imports -----------------------------------------------------------


def test_two_orphaned_namespace_imports_do_not_destroy_the_file() -> None:
    """The reproduction: v0.26.0 turned this into `\\nimport * as lodash from 'urn 1; }`."""
    src = "import * as d3 from 'd3';\nimport * as lodash from 'lodash';\nexport function f(){ return 1; }\n"
    out, notes = rv._drop_orphaned_imports(src)
    assert "export function f(){ return 1; }" in out, f"module body was destroyed: {out!r}"
    assert "d3" not in out and "lodash" not in out
    assert len(notes) == 2


def test_second_orphaned_named_import_is_also_dropped() -> None:
    """`utils/kentangCache` is the case the function's own docstring names; it used to survive."""
    src = (
        "import { aa } from './x.js';\n"
        "import { cachedKentangFetch, someHelper } from './utils/kentangCache.js';\n"
        "const K = 1;\nexport function real(){ return K; }\n"
    )
    out, _ = rv._drop_orphaned_imports(src)
    assert "kentangCache" not in out, "2nd orphaned import survived — ERR_rvNOT_FOUND at load"
    assert "export function real" in out


def test_imports_actually_in_use_are_kept() -> None:
    src = "import * as AstroConst from './progConst.js';\nexport const X = AstroConst.SUN;\n"
    assert rv._drop_orphaned_imports(src)[0] == src


# --- stale offsets + head selection: export lists ----------------------------------------------


def test_two_export_lists_do_not_produce_invalid_js() -> None:
    """v0.26.0 produced `export {export { q };` — the module stopped parsing entirely."""
    src = "const a = 1;\nexport { p, fetchA };\nconst IMPORTANT = 42;\nexport { q, fetchB };\n"
    out, _ = rv._prune_default_export(src, ["fetchA", "fetchB"])
    assert "export {export" not in out, f"invalid JS emitted: {out!r}"
    assert "const IMPORTANT = 42;" in out, "code between the two export lists was eaten"
    assert "export { p };" in out and "export { q };" in out


def test_a_named_list_containing_the_substring_default_stays_named() -> None:
    """Head was picked with `"default" in match.group(0)`, so `defaultRules` flipped the whole
    list to `export default { … }` and every `import { keeper }` broke."""
    src = "export { fetchThing, defaultRules, keeper };\n"
    out, _ = rv._prune_default_export(src, ["fetchThing"])
    assert not out.strip().startswith("export default"), f"named list turned into a default export: {out!r}"
    assert out.strip() == "export { defaultRules, keeper };"


def test_a_real_default_export_is_still_pruned_as_default() -> None:
    src = "export default { fetchX, keep };\n"
    out, _ = rv._prune_default_export(src, ["fetchX"])
    assert out.strip() == "export default { keep };"


def test_a_bare_default_export_of_a_stripped_symbol_is_dropped() -> None:
    """v3.11.0 returnCharts.js ends with `export default fetchReturnSet;` — a bare identifier, not an
    aggregate object. Neither aggregate pattern matched it, so the stripped name stayed and the module
    threw ReferenceError at load."""
    src = "export function judge(){ return 1; }\nexport default fetchReturnSet;\n"
    out, notes = rv._prune_default_export(src, ["fetchReturnSet"])
    assert "export default" not in out, f"stale default export left behind: {out!r}"
    assert "export function judge()" in out
    assert notes == ["pruned bare default export fetchReturnSet"]


def test_a_bare_default_export_that_was_not_stripped_is_kept() -> None:
    src = "function keeper(){}\nexport default keeper;\n"
    out, notes = rv._prune_default_export(src, ["fetchSomethingElse"])
    assert out == src and notes == []


# --- stub_import must not be treated as a regex replacement template ---------------------------


def test_stub_import_stub_is_inserted_literally() -> None:
    """A JS stub containing a regex literal or an escape is normal. As an `re.sub` template, `\\1`
    silently splices the captured import back in and `\\c` raises `re.error`, killing the run."""
    src = "import { x } from './helper.js';\nconst y = 1;\n"
    stub = "const x = (s) => s.replace(/\\d+/g, '\\\\1');"
    out, notes = rv.apply_deviations(src, [{"kind": "stub_import", "specifier": "./helper.js", "stub": stub}])
    assert stub in out, f"stub was reinterpreted as a template: {out!r}"
    assert "import {" not in out
    assert notes == ["stubbed ./helper.js"]


def test_dead_prune_helper_is_gone() -> None:
    assert not hasattr(rv, "_prune_default_export_unused"), "dead near-duplicate should stay deleted"


# --- stub audit: a stubbed binding the kept code still uses ------------------------------------


def _warnings(notes: list[str]) -> list[str]:
    return [n for n in notes if n.startswith("⚠")]


def test_stub_audit_flags_a_stubbed_binding_the_kept_code_still_uses() -> None:
    """v0.40.0: LiuRengMain.js stubbed `ChuangChart` to '' while the kept `buildSanChuanData` does
    `new ChuangChart(...)` → swallowed ReferenceError → 六壬择时 zero hits for every condition."""
    src = "import ChuangChart from '../liureng/ChuangChart.js';\nexport function build(){ return new ChuangChart({}); }\n"
    _out, notes = rv.apply_deviations(src, [{"kind": "stub_import", "specifier": "../liureng/ChuangChart.js", "stub": ""}])
    assert _warnings(notes) and "ChuangChart" in _warnings(notes)[0]
    named = "import { buildXiangContext as bx } from './LRXiangDoc.js';\nexport const f = () => bx();\n"
    _out, notes = rv.apply_deviations(named, [{"kind": "stub_import", "specifier": "./LRXiangDoc.js", "stub": ""}])
    assert _warnings(notes) and ": bx " in _warnings(notes)[0]


def test_stub_audit_is_quiet_for_unused_defined_or_non_code_mentions() -> None:
    unused = "import LiuRengChart from './LiuRengChart.js';\nexport const X = 1;\n"
    _out, notes = rv.apply_deviations(unused, [{"kind": "stub_import", "specifier": "./LiuRengChart.js", "stub": ""}])
    assert not _warnings(notes)
    defined = "import { drawPath } from '../graph/GraphHelper.js';\nexport function f(){ drawPath(); }\n"
    stub = "const drawPath = () => {};"
    _out, notes = rv.apply_deviations(defined, [{"kind": "stub_import", "specifier": "../graph/GraphHelper.js", "stub": stub}])
    assert not _warnings(notes)
    mentions = (
        "import DateTime from '../comp/DateTime.js';\n// DateTime is UI-only\n"
        "export const s = 'DateTime'; export function g(o){ return o.DateTime; }\n"
    )
    _out, notes = rv.apply_deviations(mentions, [{"kind": "stub_import", "specifier": "../comp/DateTime.js", "stub": ""}])
    assert not _warnings(notes)


def test_imported_locals_covers_every_import_form() -> None:
    assert rv._imported_locals("import A from 'x';") == {"A"}
    assert rv._imported_locals("import A, { b, c as d } from 'x';") == {"A", "b", "d"}
    assert rv._imported_locals("import * as ns from 'x';") == {"ns"}
    assert rv._imported_locals("import A, * as ns from 'x';") == {"A", "ns"}
    assert rv._imported_locals("import 'x';") == set()


def test_dynamic_relative_imports_get_the_js_suffix_too() -> None:
    """`import('./tianjiDoctrine')` loads under a bundler but not under native Node ESM (ERR_rvNOT_FOUND);
    it is lazy, so loadcheck stays green and only the first call explodes."""
    src = "export function load(){ return import('./tianjiDoctrine').then((m)=>m); }\n"
    out, notes = rv.transform(src)
    assert "import('./tianjiDoctrine.js')" in out and any("dynamic relative" in n for n in notes)
    kept = "export const a = () => import('./x.js'); export const b = () => import('lodash');\n"
    out, _ = rv.transform(kept)
    assert "import('./x.js')" in out and "import('lodash')" in out


def test_a_json_dynamic_import_after_other_commented_imports_swallows_nothing() -> None:
    r"""v3.17.0 scriptMode.js: three `import(/* webpackChunkName */ './x')` loaders, only the last one a `.json`. The old
    `/\*.*?\*/` (re.S) let the first comment stretch to the LAST `*/` and replaced all three declarations with one —
    the module then failed to load (`importEnHelp is not defined`) and took 65 modules with it."""
    src = (
        "const importConverter = ()=>import(/* webpackChunkName: \"script-hant\" */ './scriptConvert/hantConverter');\n"
        "let converterLoader = importConverter;\n"
        "const importEnConverter = ()=>import(/* webpackChunkName: \"ui-en\" */ './scriptConvert/enConverter');\n"
        "// a comment with no star-slash in it\n"
        "const importEnHelp = ()=>import(/* webpackChunkName: \"ui-en-help\" */ './scriptConvert/en/help.json');\n"
        "let enHelpLoader = importEnHelp;\n"
    )
    out, _ = rv.transform(src)
    for name in ("importConverter", "converterLoader", "importEnConverter", "importEnHelp", "enHelpLoader"):
        assert f"{name} =" in out, name
    assert "import('./scriptConvert/hantConverter.js')" in out or "'./scriptConvert/hantConverter.js'" in out
    assert "'./scriptConvert/enConverter.js'" in out
    assert "const importEnHelp = ()=>import('./scriptConvert/en/help.json', { with: { type: 'json' } });" in out


def test_bare_side_effect_imports_get_the_js_suffix_too() -> None:
    """上游 v3.12.0 的 LiuRengMain 用 `import '../../utils/pageSettingsStore';` 只为执行模块顶层的设置登记。没有 `from`，
    旧正则抓不到：不补 `.js`、也不重指 vendor 位置，整个六壬 / 三式合一 / 六壬择日链加载失败。"""
    src = "import '../../utils/pageSettingsStore';\nimport { a } from './b';\nexport const c = a;\n"
    out, notes = rv.transform(src)
    assert "import '../../utils/pageSettingsStore.js';" in out and "from './b.js'" in out
    assert any("bare side-effect" in n for n in notes)
    kept = "import 'lodash';\nimport './x.js';\n"
    out, _ = rv.transform(kept)
    assert "import 'lodash';" in out and "import './x.js';" in out


def test_truncation_keeps_tail_reexports_of_head_imports() -> None:
    """LiuRengMain（上游 v3.12.0）把纯逻辑拆到 main/*.js，文件尾的 `export { … }` 里有只在头部 import 的名字；
    截断时只留「头部定义的」会丢掉它们，三式合一按名从 LiuRengMain 导入时链接失败。"""
    src = ("import { QIZHENG_PLANET_COLOR, buildQiZhengItems } from './main/ganzhiHelpers';\n"
           "export function head(){ return 1; }\n"
           "class LiuRengMain extends Component{ render(){ return QIZHENG_PLANET_COLOR; } }\n"
           "export {\n\tbuildQiZhengItems,\n\tQIZHENG_PLANET_COLOR,\n\tonlyInTail,\n};\n")
    out, _ = rv.apply_deviations(src, [{"kind": "truncate_before", "anchor": "^class LiuRengMain extends Component"}])
    assert "export {\n\tbuildQiZhengItems,\n\tQIZHENG_PLANET_COLOR,\n};" in out and "onlyInTail" not in out


def test_inline_requires_of_declared_packages_become_one_top_level_import() -> None:
    """上游 v3.12.0 utils/civilMoment.js 在三个函数里各 `const moment = require('moment');`：ESM 下 require 未定义，
    Balbillus / 三分主星 / 月相推运一跑就炸。声明了的依赖提成一条顶层默认导入；没声明的包不动（留给人工）。"""
    src = ("import { a } from './a.js';\n"
           "export function f(){\n\tconst moment = require('moment');\n\treturn moment();\n}\n"
           "export function g(){\n\tconst moment = require('moment');\n\tconst x = require('left-pad');\n\treturn x(moment());\n}\n")
    out, notes = rv._rewrite_package_requires(src, {"moment"})
    assert out.count("import moment from 'moment';") == 1 and "require('moment')" not in out
    assert "const x = require('left-pad');" in out  # 未声明的包留着
    assert any("package require→import moment" in n for n in notes)


# --- facade re-exports of stripped fetch helpers (v0.53.0, upstream v3.15.0 split DunJiaCalc / JinKouCalc) ------------


def test_a_facade_reexport_of_a_stripped_fetch_helper_is_pruned() -> None:
    """`export { …, fetchQimenPan } from './calc/kinqimen'` would fail at link time once kinqimen.js loses fetchQimenPan."""
    src = ("export { isKinqimenMode, normalizeKinqimenData, fetchQimenPan } from './calc/kinqimen';\n"
           "export { fetchJinKouPan } from './calc/backend';\nexport { a as fetchy, b } from './x';\n")
    out, notes = rv.transform(src)
    assert "fetchQimenPan" not in out and "fetchJinKouPan" not in out
    assert "isKinqimenMode, normalizeKinqimenData" in out and "./calc/kinqimen.js" in out
    assert "a as fetchy, b" in out   # 本地名不是 fetch* —— 只看被导出的源名
    assert any("pruned re-export" in n for n in notes)


def test_without_the_pruning_the_facade_keeps_the_dead_name() -> None:
    """Negative control: strip alone leaves the re-export list untouched."""
    src = "export { x, fetchQimenPan } from './calc/kinqimen';\n"
    stripped, _ = rv._strip_fetch_helpers(src)
    assert "fetchQimenPan" in stripped
    assert "fetchQimenPan" not in rv._prune_fetch_reexports(stripped)[0]


def test_reexport_lists_count_as_exports_for_curated_checks() -> None:
    """v3.15.0 AstroConst facade: `export { SUN, MC } from './AstroConst/bodies';` still exports SUN / MC."""
    facade = "export { SUN, MC as MIDHEAVEN } from './AstroConst/bodies';\nexport { X } from './y';\nexport const LOCAL = 1;\n"
    assert rv._top_level_exports(facade) == {"SUN", "MIDHEAVEN", "X", "LOCAL"}
    # Negative control: the declaration-only rule (pre-v0.53.0) saw only LOCAL.
    import re
    assert {m.group(1) for m in re.finditer(r"^export\s+(?:async\s+)?(?:const|let|var|function|class)\s+([A-Za-z_$][\w$]*)", facade, re.M)} == {"LOCAL"}


def test_relocated_import_specifiers_use_forward_slashes() -> None:
    """v0.53.2-dev Windows 复验：`os.path.relpath` 在 Windows 给反斜杠路径（`..` + 反斜杠 + `utils`…），写进 JS 的 import 即坏，
    `verify_upstream_sync` 在 Windows 上报 112 条 core-js 漂移。ES 说明符只认 `/`，与平台无关。"""
    target = rv.VENDOR_ROOT / "bazi" / "dateStrSafe.js"
    out, notes = rv._relocate_imports("import { civilWallMs } from './civilCalendar.js';\n", target)
    assert out == "import { civilWallMs } from '../utils/civilCalendar.js';\n", (out, notes)
    assert notes == ["relocated ./civilCalendar.js → ../utils/civilCalendar.js"]


_SCHOOL_MODULE = """import { XQClamp } from '../../xq-ui';
import React from 'react';
import Disk from '../charts/Disk';
import { calc } from '../calc';

export const defaults = { yun: 9 };

export function compute(p) { return calc(p); }

export function Params({ p }) {
\treturn <XQClamp>{p.yun}</XQClamp>;
}

function Chart({ result }) {
\tif (!result) {
\t\treturn null;
\t}
\treturn <Disk items={result.items} />;
}

export function snapshotLines(r) {
\treturn [`${r.yun}运`];
}

export default { defaults, compute, Params, Chart, snapshotLines };
"""


def test_drop_functions_removes_named_renderers_and_keeps_what_follows_them() -> None:
    """v0.58.0-dev 风水流派模块：纯函数 snapshotLines 排在 React 渲染函数后面，truncate_before 会把它一起砍掉。

    负向对照：同一份输入用 truncate_before 剪，snapshotLines 就没了。"""
    out, notes = rv._drop_functions(_SCHOOL_MODULE, ["Params", "Chart"])
    out, _ = rv.transform(out)
    assert "export function snapshotLines(r)" in out and "export function compute(p)" in out
    assert "React" not in out and "Disk" not in out and "XQClamp" not in out, out
    assert "export default { defaults, compute, snapshotLines };" in out
    assert "import { calc } from '../calc.js';" in out
    assert not [n for n in notes if n.startswith("⚠")]
    cut, _ = rv.apply_deviations(_SCHOOL_MODULE, [{"kind": "truncate_before", "anchor": "^export function Params"}])
    assert "function snapshotLines" not in cut


def test_drop_functions_reports_a_name_it_cannot_find() -> None:
    out, notes = rv._drop_functions(_SCHOOL_MODULE, ["Params", "Panel"])
    assert [n for n in notes if n.startswith("⚠")] == ["⚠ drop_functions 命中 0 次（需恰好 1 次）: Panel"]
    assert "function Chart" in out and "function Params" not in out


def _relocation_tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, files: dict[str, dict], on_disk: list[str]) -> Path:
    root = tmp_path / "vendor"
    root.mkdir()
    for rel in on_disk:
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text("export const x = 1;\n", encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"files": files}), encoding="utf-8")
    monkeypatch.setattr(rv, "VENDOR_ROOT", root)
    monkeypatch.setattr(rv, "MANIFEST", manifest)
    return root


def test_relocation_never_rewires_to_a_namesake_while_the_sibling_is_still_unwritten(tmp_path, monkeypatch) -> None:
    """v0.58.0-dev：同一批新文件逐个落盘，`fengshui/huasha.js` 先写、`fengshui/xuankong.js` 还没写，
    旧逻辑把 `./xuankong.js` 改接到黄历的 `tongshu/xuankong.js`（加载得了、算的是别的东西），重跑一次又变回来。"""
    root = _relocation_tree(tmp_path, monkeypatch, {
        "fengshui/huasha.js": {"mode": "verbatim", "upstream": "components/fengshui/huasha.js"},
        "fengshui/xuankong.js": {"mode": "verbatim", "upstream": "components/fengshui/xuankong.js"},
        "tongshu/xuankong.js": {"mode": "verbatim", "upstream": "components/calendar/tongshu/xuankong.js"},
    }, on_disk=["tongshu/xuankong.js"])
    source = "import { xuankong } from './xuankong.js';\n"
    out, notes = rv._relocate_imports(source, root / "fengshui/huasha.js", "components/fengshui/huasha.js")
    assert (out, notes) == (source, [])


def test_relocation_prefers_the_manifest_upstream_path_over_the_basename(tmp_path, monkeypatch) -> None:
    root = _relocation_tree(tmp_path, monkeypatch, {
        "divination/zeri/types.js": {"mode": "verbatim", "upstream": "divination/zeri/types.js"},
        "fengshui/xuankong.js": {"mode": "verbatim", "upstream": "components/fengshui/xuankong.js"},
        "tongshu/xuankong.js": {"mode": "verbatim", "upstream": "components/calendar/tongshu/xuankong.js"},
    }, on_disk=["tongshu/xuankong.js", "fengshui/xuankong.js"])
    source = "import { a } from '../../components/calendar/tongshu/xuankong.js';\n"
    out, _ = rv._relocate_imports(source, root / "divination/zeri/types.js", "divination/zeri/types.js")
    assert out == "import { a } from '../../tongshu/xuankong.js';\n"
    # 不知道上游路径时两个同名候选仍然报出来，不猜
    _, notes = rv._relocate_imports(source, root / "divination/zeri/types.js")
    assert notes and notes[0].startswith("⚠ UNRESOLVED")


# ── ahead_ref：只先接 pin 之后某个公开提交里的几个文件 ──

def _two_commit_upstream(tmp_path: Path) -> tuple[Path, str, str]:
    """一份 pin → ahead 两个提交的上游：x.js 在 ahead 里改过。返回 (src 根, pin, ahead)，检出停在 pin。"""
    import subprocess

    repo = tmp_path / "up"
    (repo / "src").mkdir(parents=True)

    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false", *args],
                              check=True, capture_output=True, text=True).stdout.strip()

    git("init", "-q")
    commits = []
    for body in ("export const v = 1;\n", "export const v = 2;\n"):
        (repo / "src" / "x.js").write_text(body, encoding="utf-8", newline="\n")
        git("add", "-A")
        git("commit", "-qm", body)
        commits.append(git("rev-parse", "HEAD"))
    git("checkout", "-q", commits[0])
    return repo / "src", commits[0], commits[1]


def test_an_ahead_ref_entry_is_checked_against_its_own_commit(tmp_path, monkeypatch) -> None:
    """负向对照（实跑过）：_upstream_text 忽略 ahead_ref → 读到 pin 的旧文件，本例红；ahead_ref_problem 恒 None → 过期那一条红。"""
    import subprocess

    src, pin, ahead = _two_commit_upstream(tmp_path)
    vendor = tmp_path / "vendor"
    vendor.mkdir()
    (vendor / "x.js").write_text("export const v = 2;\n", encoding="utf-8", newline="\n")
    entry = {"upstream": "x.js", "mode": "verbatim", "ahead_ref": ahead}
    monkeypatch.setattr(rv, "VENDOR_ROOT", vendor)
    monkeypatch.setattr(rv, "load_manifest", lambda: {"x.js": entry})
    assert rv.manifest_drift(src) == []
    # 不写 ahead_ref 就是跟 pin：旧文件，报漂移
    monkeypatch.setattr(rv, "load_manifest", lambda: {"x.js": {"upstream": "x.js", "mode": "verbatim"}})
    assert rv.manifest_drift(src) == ["x.js"]
    # 检出里没有那个提交：说清要取哪个，不当成一致
    monkeypatch.setattr(rv, "load_manifest", lambda: {"x.js": {**entry, "ahead_ref": "f" * 40}})
    assert "lacks ahead_ref" in rv.manifest_drift(src)[0]
    # pin 前移到包含它：提醒删掉这个键
    subprocess.run(["git", "-C", str(src), "checkout", "-q", ahead], check=True)
    monkeypatch.setattr(rv, "load_manifest", lambda: {"x.js": entry})
    assert "drop the key" in rv.manifest_drift(src)[0]


def test_ci_fetches_the_ahead_refs_next_to_the_pin() -> None:
    ci = (Path(__file__).resolve().parents[2] / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert 'entry["ahead_ref"]' in ci and "fetch -q --depth 1 origin" in ci
