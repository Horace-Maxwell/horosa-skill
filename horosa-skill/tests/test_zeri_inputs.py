"""择日入口：条件组的「或」真的是「或」、用事人本命给出生日期就行、参数写错会说。

发现于逐条对照星阙自己的 AI 择日工具（tests/test_upstream_page_parity.py）：
- 按 schema 写 {kind:'group', joiner:'any', children:[…]}，引擎悄悄按「且」搜（工作台的树里 joiner 是行与行的连法，不是组内连法）；
- `natal` 只认引擎内部的形状，给出生日期等于没给，本命类条件全部判「不成立」；
- `options` 里拼错的键、不存在的值一声不吭按缺省搜。
负向对照：zeriTree 把组内连法改回行内 → 前三条红；zeriNatal 原样放行 natal → 本命两条红；readZeriOptions 不报 → 参数两条红。
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from node_esm import run_node_esm
from test_local_js_tools import make_service, requires_runtime
from test_zeri_conditions import CLI, TEN, _js, _service, requires_node

from horosa_skill import input_fields as F
from horosa_skill.agent_guidance import build_agent_guidance
from horosa_skill.service import HorosaSkillService
from horosa_skill.service.api.option_notes import _QUIET_OPTIONS, _documented_keys, note_unknown_options, note_unread_target
from horosa_skill.testing_payloads import build_sample_payloads
from horosa_skill.western_options_doc import ELECTION_PARAMS

CORE = CLI.parents[1]
WINDOW = {"zone": "+08:00", "lat": "30n16", "lon": "120e09", "startDate": "2026-12-01", "endDate": "2026-12-31", "agent_confirmed_settings": True}


@pytest.fixture()
def service(tmp_path: Path) -> HorosaSkillService:
    made = _service(tmp_path, js_client=None)
    made.js_client = HorosaSkillService(made.settings).js_client   # 真 JS 引擎；黄历两步都在本地
    return made


def _days(service: HorosaSkillService, tree: dict[str, Any]) -> set[str]:
    result = service.run_tool("huanglizeri", {**WINDOW, "date": "2026-12-01", "time": "12:00:00", "conditions": tree}, save_result=False)
    assert result.ok, result.error
    out = set()
    for row in result.data["intervals"]:
        first, last = date.fromisoformat(row["start"][:10]), date.fromisoformat(row["end"][:10])
        out |= {(first + timedelta(days=n)).isoformat() for n in range((last - first).days + 1)}
    return out


WED = {"type": "yi_has", "params": {"values": ["嫁娶"]}}
MOVE = {"type": "yi_has", "params": {"values": ["入宅"]}}


@requires_node
@pytest.mark.parametrize("group", [
    lambda how, rows: {"op": how, "conditions": rows},
    lambda how, rows: {"kind": "group", "joiner": how, "children": rows},
], ids=["op", "joiner"])
def test_any_and_xor_groups_mean_what_they_say(service: HorosaSkillService, group: Any) -> None:
    wed, move = _days(service, group("all", [WED])), _days(service, group("all", [MOVE]))
    assert wed - move and wed & move, "这个月得有只宜嫁娶、也有两样都宜的日子，否则测不出"
    assert _days(service, group("any", [WED, MOVE])) == wed | move
    assert _days(service, group("all", [WED, MOVE])) == wed & move
    assert _days(service, group("xor", [WED, MOVE])) == wed ^ move
    everything = {(date(2026, 12, 1) + timedelta(days=n)).isoformat() for n in range(31)}
    assert _days(service, {**group("any", [WED, MOVE]), "negate": True}) == everything - (wed | move)


@requires_node
def test_the_echo_reads_a_group_the_same_way_as_the_search() -> None:
    lines = _js({"action": "echo", "technique": "huanglizeri", "tree": {"kind": "group", "joiner": "any", "children": [WED, MOVE]}})["lines"]
    assert lines[1]["zh"].startswith("或 ") and lines[1]["en"].startswith("OR ")


@requires_node
@pytest.mark.parametrize("tool", TEN)
def test_every_school_accepts_a_leaf_without_params(tool: str) -> None:
    """参数只写与缺省不同的：上游 AI 工具同（缺的补这一类的缺省）。"""
    script = """
const { ZERI_REGISTRIES } = await import(process.argv[1]); const { checkConditionValues } = await import(process.argv[2]);
const registry = ZERI_REGISTRIES[process.argv[3]]; const bad = [];
for (const [type, spec] of Object.entries(registry)) {
  const read = checkConditionValues(registry, { type }).tree.children[0].params;
  if (JSON.stringify(read) !== JSON.stringify(spec.defaults || {})) { bad.push(type); }
}
console.log(JSON.stringify(bad));
"""
    tools = CORE / "src" / "tools"
    assert json.loads(run_node_esm(script, tools / "zeriConditions.js", tools / "zeriParamCheck.js", tool, cwd=CORE)) == []


NATAL_TREE = {"liurengzeri": "bm_in_chuan", "bazizeri": "bm_bu_chong", "sanshizeri": "lr_bm_in_chuan"}


@requires_node
@pytest.mark.parametrize("tool", list(NATAL_TREE))
def test_a_natal_condition_without_a_person_asks_for_one(service: HorosaSkillService, tool: str) -> None:
    base = {**WINDOW, "date": "2026-12-01", "time": "12:00:00", "endDate": "2026-12-02", "conditions": {"op": "all", "conditions": [{"type": NATAL_TREE[tool]}]}}
    for natal in (None, {"who": "me"}):
        result = service.run_tool(tool, {**base, **({"natal": natal} if natal else {})}, save_result=False)
        assert result.error and result.error.code == f"tool.{tool}_invalid_natal", result.error
        assert "1990-05-04" in result.error.message or result.error.details["fix_fields"], result.error
    if tool != "bazizeri":   # 行年男顺女逆：没给性别不许按男命算
        no_gender = service.run_tool(tool, {**base, "natal": {"date": "1990-05-04", "time": "12:30"}}, save_result=False)
        assert no_gender.error and "性别" in no_gender.error.message


def test_natal_errors_stay_in_their_family() -> None:
    from horosa_skill.errors import TOOL_CODE_FAMILIES, classify_code

    assert "invalid_natal" in TOOL_CODE_FAMILIES and classify_code("tool.liurengzeri_invalid_natal")[0] == "input"


@requires_node
def test_an_unknown_option_value_lists_the_choices(service: HorosaSkillService) -> None:
    base = {**WINDOW, "date": "2026-12-01", "time": "12:00:00", "endDate": "2026-12-02", "conditions": {"type": "ke_name", "params": {"values": ["元首课"]}}}
    result = service.run_tool("liurengzeri", {**base, "options": {"guirengType": 9}}, save_result=False)
    assert result.error and result.error.code == "tool.liurengzeri_invalid_option" and "2=星占法贵人" in result.error.message


@requires_node
def test_an_unknown_option_key_is_reported(service: HorosaSkillService) -> None:
    result = service.run_tool("huanglizeri", {**WINDOW, "date": "2026-12-01", "time": "12:00:00", "conditions": WED, "options": {"timeAlg": 1}}, save_result=False)
    assert result.ok and any("「timeAlg」" in line and "没有用上" in line for line in result.warnings), result.warnings


@requires_node
@pytest.mark.parametrize("tool", [t for t in TEN if t not in ("tianxing", "qimenzeri", "huanglizeri")])
def test_the_guidance_lists_every_workbench_option(tool: str) -> None:
    entry = _js({"action": "catalog"})["options"][tool]
    docs = build_agent_guidance(tool_name=tool)["tools"][tool]["options_keys"]
    assert {f"options.{field['key']}" for field in entry["fields"]} <= set(docs)


# ── 其余几门：引擎对不认识的键一声不吭，靠指引的键表说 ──

@pytest.mark.parametrize(("tool", "field"), [(tool, field) for tool, fields in _QUIET_OPTIONS.items() for field in fields])
def test_a_misspelt_setting_is_reported(tool: str, field: str) -> None:
    known = {"qimen_options": "qijuMethod", "taiyi_options": "yearBound"}.get(
        field, {"qimen": "qijuMethod", "qimenzeri": "qijuMethod", "taiyi": "tn", "jinkou": "diFen", "horary": "vocMode", "election": "zrLot", "tianxing": "vocMode"}.get(tool))
    with F.input_notes_scope(fresh=True) as notes:
        note_unknown_options(tool, {field: {known: 1}})
        assert notes == []
        note_unknown_options(tool, {field: {known: 1, f"{known}s": 1}})
    assert len(notes) == 1 and f"「{known}s」" in notes[0] and "it had no effect" in notes[0]


@requires_node
def test_every_setting_the_engines_read_is_documented() -> None:
    """键表就是指引那段文字：引擎认得而指引没写的键，会被误说成「没有用上」。"""
    script = """
const spec = await import(process.argv[1]); const horary = await import(process.argv[2]);
console.log(JSON.stringify({ election: spec.ELECTION_PARAM_SPEC, horary: horary.HORARY_PARAM_SPEC.map((row) => row.key) }));
"""
    vendor = CORE / "src" / "vendor" / "divination"
    out = json.loads(run_node_esm(script, vendor / "election" / "electionParams.js", vendor / "horary" / "horarySchools.js", cwd=CORE))
    assert {row["key"] for row in out["election"]} <= _documented_keys(_QUIET_OPTIONS["election"]["options"])
    assert set(out["horary"]) <= _documented_keys(_QUIET_OPTIONS["horary"]["options"])
    for row in out["election"]:   # 每一档的值都写了，首项是缺省
        part = next(part for part in ELECTION_PARAMS.rstrip("。").split("；") if part.startswith(f"{row['key']} "))
        values = [f"{option['value']}" for option in row["options"]]
        assert values[0] == f"{row['default']}" and all(value in part for value in values), (row["key"], part)


@requires_node
@pytest.mark.parametrize("tool", ["tianxing", "qizhengzeri", "indiazeri"])
def test_remote_scans_name_the_bad_condition(service: HorosaSkillService, tool: str) -> None:
    """这三家的条件树在本地先编译再发给后端：报错与本地扫描的七家同一种样子（哪一条、给个合法的例子、后端认得哪些）。"""
    service._call_remote = lambda path, payload, **_: {"types": ["day_night"]}
    result = service.run_tool(tool, {**WINDOW, "date": "2026-12-01", "time": "12:00:00", "endDate": "2026-12-02", "conditions": {"op": "any", "conditions": [{"type": "no_such"}]}}, save_result=False)
    assert result.error and result.error.code == f"tool.{tool}_invalid_conditions", result.error
    details = result.error.details
    assert details["structural"][0]["path"] == "conditions[0]" and details["server_condition_types"] == ["day_night"]
    assert '"op": "all"' in json.dumps(details, ensure_ascii=False)


@pytest.mark.parametrize(("tool", "noted"), [
    ("chart", True), ("firdaria", True), ("horary", True), ("qimen", True), ("timelords", True),
    ("solarreturn", False), ("pdchart", False), ("tarot", False), ("planetaryarc", False),
])
def test_an_unread_target_moment_is_said(tool: str, noted: bool) -> None:
    with F.input_notes_scope(fresh=True) as notes:
        note_unread_target(tool, {"date": "1990-05-04"})
        assert notes == []
        note_unread_target(tool, {"date": "1990-05-04", "datetime": "2030-01-01 12:00:00"})
    assert bool(notes) is noted, notes


@requires_runtime
@pytest.mark.parametrize("tool", ["huanglizeri", "bazizeri", "ziweizeri", "liurengzeri", "sanshizeri"])
def test_a_target_moment_does_not_break_the_selected_chart(tmp_path: Path, tool: str) -> None:
    """择日工具收得下 datetime 却不读；它以前一路带进选中时刻的展示盘，在那里报「datetime 与 date 不是同一天」，整次扫描白做。"""
    payload = {**build_sample_payloads()[tool], "datetime": "2030-01-01 10:00:00", "gender": 1, "agent_confirmed_settings": True}
    env = make_service(tmp_path).run_tool(tool, payload, save_result=False)
    assert env.ok, env.error
    assert any("`datetime`" in note and "startDate" in note for note in env.warnings), env.warnings


# ───────────────────────────── 顶到搜索范围两头的段（v0.58.1-dev） ─────────────────────────────
#
# 引擎在第一段 / 末段标了 openStart / openEnd，页面在时刻旁边写「实际开始得更早」；正文与挂载都没有这一句，AI 会把搜索范围的起点当成吉时的起点。
# 负向对照：删掉任一处 `_note_open_ends(intervals)` → 对应那一家的用例红（四处各一家，实测）。

_EDGE = {
    "tianxing": {"type": "in_sign", "params": {"planet": "Sun", "signs": [0]}},
    "qimenzeri": {"type": "pattern_ji", "params": {"names": ["青龙回首"]}, "negate": True},
    "taiyizeri": {"type": "yinyang_ju", "params": {"value": "阳"}}, "qizhengzeri": {"type": "day_night", "params": {"value": "day"}},
}


@requires_runtime
@pytest.mark.parametrize("tool", list(_EDGE))
def test_an_interval_cut_by_the_window_says_so(tmp_path: Path, tool: str) -> None:
    out = make_service(tmp_path).run_tool(tool, {
        "zone": "+08:00", "lat": "31n13", "lon": "121e28", "gpsLat": 31.2167, "gpsLon": 121.4667, "startDate": "2028-04-01", "startTime": "12:00",
        "endDate": "2028-04-01", "endTime": "15:30", "conditions": _EDGE[tool], "agent_confirmed_settings": True}, save_result=False)
    assert out.ok, out.error
    rows = out.data["intervals"]
    assert rows[0].get("openStart") and rows[-1].get("openEnd"), rows
    assert any("从所找时间的开头就已经符合" in w for w in out.warnings) and any("到所找时间的末尾还符合" in w for w in out.warnings), out.warnings
