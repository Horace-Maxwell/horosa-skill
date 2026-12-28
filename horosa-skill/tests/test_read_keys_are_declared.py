"""runner 读的顶层键必须是那个技法声明过的入参（v3.18.0 同步）。

修前两处：三式合一读 gender / hsys / zodiacal / siderealAyanamsa / taiyiTimeBasis / taiyiYearBound / taiyiDayConst，模型没声明，
入口照样告诉调用方「没有哪个设置读它们」——一句假话，AI 会把有用的设置删掉再调一次；行星年龄读 `targetDate`，而入口早把它改名成
`datetime`，用户给的日期没有人读，标的仍是今天的年龄带。
负向对照（实跑过）：去掉 SanShiUnitedInput 的这七个字段 → 第一条红；去掉 `_own_target` → 第二条红。
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

import horosa_skill.service as service_package
from horosa_skill import input_fields as F
from horosa_skill.engine import time_roles
from horosa_skill.engine.registry import TOOL_DEFINITIONS
from horosa_skill.input_normalization import NON_TECHNIQUE_KEYS, normalize_collecting_issues

BIRTH = {"date": "1990-05-03", "time": "08:00:00", "zone": "+08:00", "lat": "31n13", "lon": "121e28"}
# (技法, 键) → 为什么 runner 读一个不许外面给的键
INTERNAL = {
    ("qimen", "jieqi_year_next"): "择日批量起局时 runner 之间传的下一年节气表",
    ("tianxing", "chart"): "择日动盘内部回传的星盘",
}


def _looped(target: ast.expr, items: ast.expr) -> dict[str, set[str]]:
    """循环变量 → 它走过的字面字符串：`for a, b in (("x", "y"), …)`、`for k in ("x", "y")`。"""
    out: dict[str, set[str]] = {}
    if isinstance(items, (ast.Tuple, ast.List, ast.Set)):
        targets = target.elts if isinstance(target, ast.Tuple) else [target]
        for item in items.elts:
            values = item.elts if isinstance(target, ast.Tuple) and isinstance(item, ast.Tuple) else [item]
            for name, value in zip(targets, values, strict=False):
                if isinstance(name, ast.Name) and isinstance(value, ast.Constant) and isinstance(value.value, str):
                    out.setdefault(name.id, set()).add(value.value)
    return out


def _read_keys(function: ast.FunctionDef) -> set[str]:
    payload = next((arg.arg for arg in function.args.args if arg.arg not in ("self", "cls")), None)
    keys: set[str] = set()

    def visit(node: ast.AST, loops: dict[str, set[str]]) -> None:
        if isinstance(node, ast.For):
            loops = {**loops, **_looped(node.target, node.iter)}
        for made in getattr(node, "generators", ()):
            loops = {**loops, **_looped(made.target, made.iter)}
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get" and node.args:
            source, key = node.func.value, node.args[0]
        elif isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Load):
            source, key = node.value, node.slice
        else:
            source = key = node
        if isinstance(source, ast.Name) and source.id == payload:
            if isinstance(key, ast.Constant) and isinstance(key.value, str):
                keys.add(key.value)
            elif isinstance(key, ast.Name):
                keys.update(loops.get(key.id, ()))
        for child in ast.iter_child_nodes(node):
            visit(child, loops)

    visit(function, {})
    return keys


def test_every_top_level_key_a_runner_reads_is_declared() -> None:
    runners = {node.name: node for path in Path(service_package.__file__).parent.rglob("*.py")
               for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))) if isinstance(node, ast.FunctionDef)}
    checked, problems = 0, []
    for name, definition in TOOL_DEFINITIONS.items():
        runner = runners.get(f"_run_{name}_tool")
        if runner is None:
            continue
        checked += 1
        undeclared = _read_keys(runner) - set(definition.input_model.model_fields) - NON_TECHNIQUE_KEYS
        problems += [f"{name}.{key}" for key in sorted(undeclared) if not key.startswith("_") and (name, key) not in INTERNAL]
    assert checked > 60 and problems == []


@pytest.mark.parametrize("tool", [name for name, style in time_roles.TARGET_STYLE.items() if style != "guaDate"])
@pytest.mark.parametrize("key", ["datetime", "target_date"])
def test_a_target_date_lands_on_the_key_the_technique_reads(tool: str, key: str) -> None:
    out, issues = normalize_collecting_issues({**BIRTH, key: "2031-03-04 09:10:00"}, model=TOOL_DEFINITIONS[tool].input_model)
    own = time_roles.target_fields(tool)
    assert issues == [] and str(out[own[0]]).startswith("2031"), out
    if own == ("targetDate", "targetTime"):
        assert out["targetTime"] == "09:10:00"


def test_an_explicit_target_wins() -> None:
    out, _ = normalize_collecting_issues({**BIRTH, "asOf": "2030-01-01", "datetime": "2031-03-04"}, model=TOOL_DEFINITIONS["planetaryages"].input_model)
    assert out["asOf"] == "2030-01-01"


@pytest.mark.parametrize(("tool", "key", "value"), [("qizhengkin", "timeAlg", 1), ("qizhengkin", "qizhengKinCurrentYear", 2030), ("wuzhao", "mode", "qian")])
def test_a_shenshu_option_at_the_top_level_is_not_called_unread(tool: str, key: str, value: object) -> None:
    """神数的细项写在顶层一样生效，提示却说「没有哪个设置读它们」。"""
    with F.input_notes_scope(fresh=True) as notes:
        normalize_collecting_issues({**BIRTH, key: value}, model=TOOL_DEFINITIONS[tool].input_model)
        assert not [note for note in notes if key in note], notes
        normalize_collecting_issues({**BIRTH, "noSuchKnob": 1}, model=TOOL_DEFINITIONS[tool].input_model)
        assert [note for note in notes if "noSuchKnob" in note]
