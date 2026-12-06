"""官方 MCP Registry 上架（v0.41.0）：发布后自动登记；v0.54.0 起条目含 mcpb + pypi（注册表等 PyPI 先到）。

**为什么旧检查抓不到**：`verify_server_json.py` 与注册表的 `/v0/validate`（`mcp-publisher validate`）对旧的 pypi+mcpb 文件
都说 valid——而真发布会被拒两次：命名空间小写（OIDC 授予 `io.github.Horace-Maxwell/*`，前缀比较区分大小写，issue #689）、
pypi 包不存在。两条都只在 publish 时才执行，没人发过所以没人见过。另：mcpb 的 sha 在 tag 之后才回填，tag 处的 server.json
带的是旧 sha——注册表版本不可变，发错一次就永远错。本文件锁：守卫抓得住这几条（负向对照）；渲染只信发布页的 SHA256SUMS；
工作流在 publish 之后、幂等、钉版本的 publisher。
"""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = PKG_ROOT.parent


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, PKG_ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


guard = _load("verify_server_json")
render_mod = _load("render_registry_server_json")
SERVER = json.loads((REPO_ROOT / "server.json").read_text(encoding="utf-8"))
SHA = "ab" * 32


def test_checked_in_server_json_passes_the_publish_time_rules() -> None:
    pyproject = (PKG_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert guard.server_json_problems(SERVER, pyproject_text=pyproject) == []
    assert SERVER["name"] == "io.github.Horace-Maxwell/horosa-skill"
    assert [p["registryType"] for p in SERVER["packages"]] == ["mcpb", "pypi"]
    workflow = (REPO_ROOT / ".github" / "workflows" / "publish-mcp-registry.yml").read_text(encoding="utf-8")
    assert guard.registry_workflow_problems(SERVER, workflow) == []


@pytest.mark.parametrize(
    ("mutate", "needle"),
    [
        (lambda d: d.update(name="io.github.horace-maxwell/horosa-skill"), "case-sensitive"),
        (lambda d: d["packages"][1].update(version="0.0.1"), "must equal the server version"),
        (lambda d: d["packages"][1].update(identifier="horosa_skill"), "PyPI project `horosa-skill`"),
        (lambda d: d["packages"][1].update(runtimeHint="npx"), "runtimeHint must be 'uvx'"),
        (lambda d: d["packages"][1].update(packageArguments=[{"type": "positional", "value": "install"}]), "serve --transport stdio"),
        (lambda d: d["_meta"]["io.modelcontextprotocol.registry/publisher-provided"].update(blob="x" * 5000), "exceeds 4KB"),
        (lambda d: d["packages"][0].update(identifier="https://github.com/Horace-Maxwell/horosa-skill/releases/latest/download/horosa-skill.mcpb"), "tag-pinned"),
        (lambda d: d["packages"][0].update(fileSha256="ABC"), "64-char"),
        (lambda d: d.update(description="x" * 101), "≤100"),
    ],
)
def test_guard_catches_each_publish_time_rejection(mutate, needle: str) -> None:
    payload = copy.deepcopy(SERVER)
    mutate(payload)
    problems = guard.server_json_problems(payload)
    assert any(needle in p for p in problems), problems


def _sums(version: str, sha: str = SHA) -> str:
    return f"{'cd' * 32}  horosa-runtime-darwin-arm64-v{version}.tar.gz\n{sha}  horosa-skill-{version}.mcpb\n"


def test_render_takes_the_digest_from_the_release_not_from_main() -> None:
    older = copy.deepcopy(SERVER)  # main still describes the previous release
    payload, problems = render_mod.render(older, tag="v9.9.9", sums_text=_sums("9.9.9"))
    assert problems == []
    package = payload["packages"][0]
    assert payload["version"] == "9.9.9"
    assert package["identifier"] == "https://github.com/Horace-Maxwell/horosa-skill/releases/download/v9.9.9/horosa-skill-9.9.9.mcpb"
    assert package["fileSha256"] == SHA
    assert "/v9.9.9/" in json.dumps(payload["_meta"]), "publisher-provided 里的 wheel 命令也要指向同一个 tag"
    assert SERVER["packages"][0]["fileSha256"] != SHA, "渲染不许改动传入的 checked-in 对象"


def test_render_refuses_a_missing_sums_line_and_a_drifted_backfill() -> None:
    _payload, missing = render_mod.render(SERVER, tag="v9.9.9", sums_text="")
    assert any("no line for horosa-skill-9.9.9.mcpb" in p for p in missing)
    same_version = SERVER["version"]
    _payload, drifted = render_mod.render(SERVER, tag=f"v{same_version}", sums_text=_sums(same_version, sha="ef" * 32))
    assert any("checked-in fileSha256" in p for p in drifted), "main 的回填 ≠ 发布资产：先修 main，别把错 sha 写进不可变的注册表"
    _payload, bad_tag = render_mod.render(SERVER, tag="0.40.2", sums_text=_sums("0.40.2"))
    assert bad_tag and "vX.Y.Z" in bad_tag[0]


def test_sums_parser_accepts_binary_mode_marker_and_ignores_other_files() -> None:
    assert render_mod.sums_digest(f"{SHA} *horosa-skill-1.0.0.mcpb\n", "horosa-skill-1.0.0.mcpb") == SHA
    assert render_mod.sums_digest(f"{SHA}  horosa-skill-1.0.0.mcpb.sig\n", "horosa-skill-1.0.0.mcpb") is None


def test_render_moves_the_wheel_commands_to_the_listed_tag() -> None:
    payload, problems = render_mod.render(SERVER, tag="v0.0.9", sums_text=_sums("0.0.9"))
    assert problems == []
    meta = payload["_meta"]["io.modelcontextprotocol.registry/publisher-provided"]
    assert all("/v0.0.9/horosa_skill-0.0.9-py3" in line for line in meta["install"] + meta["start"])


def test_registry_workflow_runs_after_publish_idempotently_with_a_pinned_publisher() -> None:
    """文本级（venv 里没有 PyYAML）：发布后才登记、已登记跳过、OIDC、publisher 钉版本 + sha。"""
    import re

    release = (REPO_ROOT / ".github" / "workflows" / "release-runtime.yml").read_text(encoding="utf-8")
    job = release[release.index("\n  mcp-registry:"):]
    assert re.search(r"needs: \[resolve, publish\]", job) and "needs.publish.result == 'success'" in job
    assert "uses: ./.github/workflows/publish-mcp-registry.yml" in job and "id-token: write" in job

    text = (REPO_ROOT / ".github" / "workflows" / "publish-mcp-registry.yml").read_text(encoding="utf-8")
    assert "workflow_dispatch:" in text and "workflow_call:" in text and "id-token: write" in text
    steps = text[text.index("    steps:"):]  # 头部注释也提到这些词；只看步骤区
    render_at = steps.index("render_registry_server_json.py")
    probe_at = steps.index('listed=$(')
    login_at = steps.index("login github-oidc")
    publish_at = steps.index('mcp-publisher" publish')
    assert render_at < probe_at < login_at < publish_at, "渲染 → 已登记则跳过 → 登录 → 发布，顺序不能乱"
    # v0.54.0 加了 PyPI 等待步，也被「已登记」短路（已登记的版本不必再等 PyPI）
    assert text.count("if: steps.probe.outputs.listed != 'true'") == 3, "等 PyPI、安装、发布三步都要被「已登记」短路"
    assert re.search(r'MCP_PUBLISHER_VERSION: "\d+\.\d+\.\d+"', text)
    assert re.search(r'MCP_PUBLISHER_SHA256: "[a-f0-9]{64}"', text) and "sha256sum -c" in text
    assert "releases/latest/download/mcp-publisher" not in text, "publisher 必须钉版本 + 校验 sha"


# ── v0.54.0：pypi 条目 + 「PyPI 先到、注册表后登」 ────────────────────────────────────────────────────────────


def _workflow() -> str:
    return (REPO_ROOT / ".github" / "workflows" / "publish-mcp-registry.yml").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("edit", "needle"),
    [
        (lambda w: w.replace("Wait until PyPI serves this version", "Look at PyPI"), "no 'Wait until PyPI serves this version' step"),
        (lambda w: w.replace("time.monotonic() + 600", "time.monotonic() + 6000"), "give up after 10 minutes"),
        (lambda w: w.replace("mcp-name: ", "mcp_name "), "`mcp-name:` README marker"),
        (lambda w: w.replace('sys.exit(f"::error::PyPI still has no', 'print(f"PyPI still has no'), "a timeout must fail the step"),
    ],
)
def test_registry_workflow_must_wait_for_pypi_before_publishing(edit, needle: str) -> None:
    """注册表拒收「PyPI 上还没有那一版」的 pypi 条目；release-runtime 只异步 dispatch publish-pypi（Trusted Publisher 绑定
    publish-pypi.yml 文件，不能当 reusable job 调）→ 等待步是唯一的排序保证。负向对照：逐项改坏工作流 → 守卫红。"""
    workflow = _workflow()
    assert guard.registry_workflow_problems(SERVER, workflow) == []
    problems = guard.registry_workflow_problems(SERVER, edit(workflow))
    assert any(needle in p for p in problems), problems


def test_wait_must_come_before_publish_and_mcpb_only_entries_need_no_wait() -> None:
    workflow = _workflow()
    wait = workflow[workflow.index("      - name: Wait until PyPI serves this version"):workflow.index("      - name: Install the pinned mcp-publisher")]
    moved = workflow.replace(wait, "") + "\n" + wait
    assert any("only AFTER publishing" in p for p in guard.registry_workflow_problems(SERVER, moved))
    mcpb_only = copy.deepcopy(SERVER)
    mcpb_only["packages"] = [p for p in mcpb_only["packages"] if p["registryType"] != "pypi"]
    assert guard.registry_workflow_problems(mcpb_only, "") == []


def test_render_pins_the_pypi_version_to_the_tag() -> None:
    sums = f"{SHA}  horosa-skill-9.9.9.mcpb\n"
    payload, problems = render_mod.render(SERVER, tag="v9.9.9", sums_text=sums)
    assert problems == [], problems
    [pypi] = [p for p in payload["packages"] if p["registryType"] == "pypi"]
    assert pypi["version"] == "9.9.9" and pypi["identifier"] == "horosa-skill"



def test_head_probe_skips_the_pypi_name_and_still_checks_the_mcpb_url() -> None:
    """v0.54.0 真发布红在这里：HEAD 循环把 pypi 的 identifier（项目名，不是 url）也拿去 urlopen → unknown url type。
    离线测试一律 --no-head，所以从没跑到。负向对照：探针对非 url 抛错，旧循环必红。"""
    sums = f"{SHA}  horosa-skill-9.9.9.mcpb\n"
    payload, problems = render_mod.render(SERVER, tag="v9.9.9", sums_text=sums)
    assert problems == [], problems
    assert {p["registryType"] for p in payload["packages"]} == {"mcpb", "pypi"}
    probed: list[str] = []

    def fake_head(url: str):
        if not url.startswith("https://"):
            raise ValueError(f"unknown url type: {url!r}")
        probed.append(url)
        return 302, "https://objects.githubusercontent.com/x"

    assert render_mod.head_problems(payload, head=fake_head) == []
    assert probed == ["https://github.com/Horace-Maxwell/horosa-skill/releases/download/v9.9.9/horosa-skill-9.9.9.mcpb"]
    assert render_mod.head_problems(payload, head=lambda url: (404, None)) != []  # a draft asset still fails
