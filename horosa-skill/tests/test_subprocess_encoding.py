"""子进程文本解码必须显式：`subprocess.run(..., text=True)` 而不带 `encoding=` 在 Windows 上按控制台代码页解。

v0.37.0 CI 上 `text=True` 解 CJK 子进程输出炸成 UnicodeDecodeError（cp1252），v0.38.1 复审又发现归属判定
按 UTF-8 解 OEM 代码页的 PowerShell 输出（非 ASCII 用户名的健康机器被判 foreign）。两次的根因同一个：
Python 在 Windows 上的默认文本编码不是 UTF-8。AST 扫描 src/，基线 0；合成负向对照证明守卫抓得住。
"""
from __future__ import annotations

import ast
import re

import pytest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "horosa_skill"
_SUBPROCESS_CALLS = {"run", "Popen", "check_output", "check_call", "call"}


def text_mode_calls_without_encoding(source: str, filename: str = "<memory>") -> list[str]:
    hits: list[str] = []
    for node in ast.walk(ast.parse(source, filename=filename)):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else (func.id if isinstance(func, ast.Name) else "")
        if name not in _SUBPROCESS_CALLS:
            continue
        keywords = {kw.arg for kw in node.keywords}
        text_mode = any(
            kw.arg in {"text", "universal_newlines"} and isinstance(kw.value, ast.Constant) and kw.value.value is True
            for kw in node.keywords
        )
        if text_mode and "encoding" not in keywords:
            hits.append(f"{filename}:{node.lineno}")
    return hits


def test_no_text_mode_subprocess_call_relies_on_the_console_code_page() -> None:
    hits: list[str] = []
    for path in sorted(SRC.rglob("*.py")):
        hits.extend(text_mode_calls_without_encoding(path.read_text(encoding="utf-8"), path.relative_to(SRC.parent).as_posix()))
    assert hits == [], "这些子进程调用 text=True 却没写 encoding=：Windows 上会按 cp1252/cp936 解码 → " + ", ".join(hits)


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def test_no_script_subprocess_call_relies_on_the_console_code_page() -> None:
    # 维护脚本同理：gen_knowledge_packs 的 `git show HEAD:…HelpDoc.js` 在 cp1252 控制台上解 CJK 时读线程抛
    # UnicodeDecodeError、stdout 变 None，被当成「没有 HelpDoc 组件」静默吞掉；gen_bazi_pithy_pack 直接崩。
    hits: list[str] = []
    for path in sorted(SCRIPTS.glob("*.py")):
        hits.extend(text_mode_calls_without_encoding(path.read_text(encoding="utf-8"), f"scripts/{path.name}"))
    assert hits == [], "这些脚本的子进程调用 text=True 却没写 encoding=：" + ", ".join(hits)


def test_guard_catches_the_old_shape() -> None:
    """负向对照：把一处旧写法放回去必红；带 encoding= 或非文本模式的调用不误报。"""
    bad = "import subprocess\nsubprocess.run(['x'], capture_output=True, text=True, timeout=5)\n"
    assert len(text_mode_calls_without_encoding(bad)) == 1
    bad2 = "import subprocess\nsubprocess.Popen(['x'], universal_newlines=True)\n"
    assert len(text_mode_calls_without_encoding(bad2)) == 1
    good = "import subprocess\nsubprocess.run(['x'], text=True, encoding='utf-8', errors='replace')\n"
    assert text_mode_calls_without_encoding(good) == []
    binary = "import subprocess\nsubprocess.run(['x'], capture_output=True)\n"
    assert text_mode_calls_without_encoding(binary) == []


# ── v0.40.0 首推 CI（windows-smoke）：tests/ 里 7 处 `subprocess.run(["node", …], text=True)` 没给 encoding，node 吐 CJK 的
# JSON 按 cp1252 解 → UnicodeDecodeError（读线程里炸成 stdout=None → 再炸 json.loads）。src/ 的守卫盯不到 tests/，而这类
# 「测试自己起 node 复算金标」的用例是 v0.40.0 同步新增的主要测试形态。守卫只盯 node 调用（node 恒 UTF-8 输出）。
TESTS_DIR = Path(__file__).resolve().parent


def node_spawns_without_encoding(source: str, filename: str = "<memory>") -> list[str]:
    hits: list[str] = []
    for node in ast.walk(ast.parse(source, filename=filename)):
        if not isinstance(node, ast.Call) or not node.args:
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else (func.id if isinstance(func, ast.Name) else "")
        if name not in _SUBPROCESS_CALLS:
            continue
        argv = node.args[0]
        spawns_node = isinstance(argv, (ast.List, ast.Tuple)) and any(
            isinstance(el, ast.Constant) and el.value == "node" for el in argv.elts
        )
        if not spawns_node:
            continue
        keywords = {kw.arg for kw in node.keywords}
        text_mode = any(
            kw.arg in {"text", "universal_newlines"} and isinstance(kw.value, ast.Constant) and kw.value.value is True
            for kw in node.keywords
        )
        if text_mode and "encoding" not in keywords:
            hits.append(f"{filename}:{node.lineno}: subprocess.{name}([\"node\", …], text=True) without encoding=")
    return hits


def test_tests_that_spawn_node_decode_its_output_as_utf8() -> None:
    hits: list[str] = []
    for path in sorted(TESTS_DIR.glob("*.py")):
        hits.extend(node_spawns_without_encoding(path.read_text(encoding="utf-8"), path.name))
    assert hits == [], "\n".join(hits)


def test_node_spawn_guard_catches_the_old_shape() -> None:
    old = 'import subprocess\nout = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout\n'
    assert node_spawns_without_encoding(old, "x.py") == ['x.py:2: subprocess.run(["node", …], text=True) without encoding=']
    fixed = old.replace("text=True", 'text=True, encoding="utf-8"')
    assert node_spawns_without_encoding(fixed, "x.py") == []
    # 不是 node 的子进程（python 自身、bash）不在本守卫范围（由 src 守卫与各自测试负责）。
    assert node_spawns_without_encoding('subprocess.run(["bash", "-c", "x"], text=True)', "y.py") == []


# ── v0.40.0 首推 windows-smoke 第二轮：node ESM `import(process.argv[1])` 在 Windows 上不接受裸盘符绝对路径
# （ERR_UNSUPPORTED_ESM_URL_SCHEME ×18），只认 file:// URL；macOS / Linux 的 /abs/x.js 恰好能过 → 本机全绿。
# 统一走 tests/node_esm.py（Path → as_uri），并禁止别处再写 --input-type=module。
from pathlib import PureWindowsPath, PurePosixPath  # noqa: E402

import node_esm  # noqa: E402


def test_esm_spawns_in_tests_all_go_through_the_node_esm_helper() -> None:
    offenders = [
        f"{path.name}:{lineno}"
        for path in sorted(TESTS_DIR.glob("*.py"))
        if path.name not in {"node_esm.py", Path(__file__).name}
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if "--input-type=module" in line
    ]
    assert offenders == [], f"use node_esm.run_node_esm(...) instead of spawning node ESM by hand: {offenders}"


# v0.53.2-dev 同一个坑的另一种形状：测试把模块路径拼进现写的 .mjs（`from '{路径}'` / `import('{路径}')`），绕开 node_esm，
# 裸盘符路径进了 import 说明符。[upstream-checkout] 用例只在有上游 checkout 时跑，Windows 上从没跑过，五条一直是坏的。
_IMPORT_SPECIFIER_FSTRING = re.compile(r"""(?:\bfrom\s+|\bimport\s*\(\s*)['"]\{([^{}]+)\}['"]""")
_URL_HELPERS = ("module_url(", "_vurl(")


def test_generated_esm_import_specifiers_in_tests_are_file_urls() -> None:
    offenders = [
        f"{path.name}:{lineno}: {match.group(1).strip()}"
        for path in sorted(TESTS_DIR.glob("*.py"))
        if path.name != Path(__file__).name
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        for match in _IMPORT_SPECIFIER_FSTRING.finditer(line)
        # `spec` = 上游原文里的相对说明符（被替换的那一半），不是本机路径
        if not match.group(1).strip().startswith(_URL_HELPERS) and match.group(1).strip() != "spec"
    ]
    assert offenders == [], f"interpolate module paths into ESM sources via node_esm.module_url(...): {offenders}"


def test_node_esm_helper_turns_module_paths_into_file_urls_and_rejects_bare_strings(tmp_path: Path) -> None:
    module = tmp_path / "m.js"
    module.write_text("export const x = 1;", encoding="utf-8")
    argv = node_esm.esm_argv("import(process.argv[1])", module, "plain-arg", "42")
    assert argv[:3] == ["node", "--input-type=module", "-e"] and argv[4] == module.resolve().as_uri()
    assert argv[4].startswith("file:///") and argv[5:] == ["plain-arg", "42"]
    # Windows 盘符路径 → file:///D:/… （as_uri 的规范形）；POSIX 同理。
    assert PureWindowsPath("D:/a/horosa-skill/x.js").as_uri() == "file:///D:/a/horosa-skill/x.js"
    assert PurePosixPath("/Users/x/y.mjs").as_uri() == "file:///Users/x/y.mjs"
    # 负向对照：Windows 上会炸的形状（字符串形式的绝对 .js 路径）在三平台都直接拒绝。
    for bad in ("/Users/x/vendor/GuaZhanMain.js", "D:\\a\\horosa-skill\\x.js", "C:/a/b.mjs"):
        with pytest.raises(ValueError):
            node_esm.esm_argv("import(process.argv[1])", bad)
    # 目录拼进 import 同样会炸（v0.58.0 首推 windows-smoke 红）；只当数据读的目录 / 文件照常放行。
    joined = "import(process.argv[2] + '/src/x.js')"
    for bad in ("/Users/x/horosa-core-js", "D:\\a\\horosa-core-js"):
        with pytest.raises(ValueError):
            node_esm.esm_argv(joined, "plain", bad)
        assert node_esm.esm_argv(joined, bad, "plain")[4:] == [bad, "plain"]
    assert node_esm.esm_argv(joined, "plain", tmp_path)[5] == tmp_path.resolve().as_uri()



# ── 生成件 / 基线 / 发布资产按 LF 写（AGENTS §9.3）。`Path.write_text` 不给 newline 时 Windows 上按 CRLF 写：维护机上
# 每次重生成都把镜像、基线、契约弄成「已修改」，Windows 构建出的载荷 runtime-manifest.json / 发布清单也带 CRLF。
def write_text_calls_without_newline(source: str, filename: str = "<memory>") -> list[str]:
    hits: list[str] = []
    for node in ast.walk(ast.parse(source, filename=filename)):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "write_text"
            and "newline" not in {kw.arg for kw in node.keywords}
        ):
            hits.append(f"{filename}:{node.lineno}")
    return hits


def test_scripts_write_text_with_explicit_lf() -> None:
    hits: list[str] = []
    for path in sorted(SCRIPTS.glob("*.py")):
        hits.extend(write_text_calls_without_newline(path.read_text(encoding="utf-8"), f"scripts/{path.name}"))
    assert hits == [], "这些 write_text 没写 newline=（Windows 上会写成 CRLF）：" + ", ".join(hits)


def test_lf_guard_catches_the_old_shape() -> None:
    assert len(write_text_calls_without_newline("p.write_text(s, encoding='utf-8')\n")) == 1
    assert write_text_calls_without_newline("p.write_text(s, encoding='utf-8', newline='\\n')\n") == []


def test_node_argv_size_is_capped_on_every_platform() -> None:
    """v0.46.0 windows-smoke：整盘 JSON 进 node argv → WinError 206，只在 Windows 红。esm_argv 在所有平台上拦超长 argv。
    负向对照：去掉 esm_argv 的长度检查 → 这条红。"""
    from node_esm import ARGV_CHAR_LIMIT, esm_argv

    esm_argv("1", "x" * 100)  # 小参数照常
    with pytest.raises(ValueError, match="temp file"):
        esm_argv("1", "x" * (ARGV_CHAR_LIMIT + 1))


def test_time_tzset_is_guarded_for_windows() -> None:
    """time.tzset 只在 POSIX 上有（v0.46.0 windows-smoke 实红）：用到它的测试必须带 `hasattr(time, "tzset")` 的 skipif。"""
    import ast

    hits = []
    for path in sorted(Path(__file__).parent.glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for fn in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
            calls = [c for c in ast.walk(fn) if isinstance(c, ast.Call) and getattr(c.func, "attr", "") == "tzset"]
            guards = "".join(ast.unparse(d) for d in fn.decorator_list)
            if calls and "hasattr(time, 'tzset')" not in guards:   # 只认条件本身（reason 文案里写了 tzset 不算）
                hits.append(f"{path.name}::{fn.name}")
    assert hits == [], hits
