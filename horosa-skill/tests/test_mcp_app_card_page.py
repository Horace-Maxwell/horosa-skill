"""查看器页面画好盘之后的每一项功能（LESSONS v0.57.1-dev，2026-12-21）。

`mcp_app_card_page.mjs` 用 node 跑页面自己的脚本：七种盘都用 app 原版画法画出来（夹具），每个能点的字都点一遍；查字、全文、复制、
发问、存图、缩放、键盘、记住位置、告诉 AI 在看哪、切语言、全屏，每项一条用例。每条用例都配了「把那一行改坏」的对照，漏抓就红。
DOM 用随包 `app-charts.cjs` 里的那份（CI 不装开发依赖）；真浏览器的排版不在这里验。
"""
from __future__ import annotations

import copy
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from test_mcp_app_cards import FIXTURE, FIXTURE_KEY, PKG_ROOT, _SourceTreeJs

from horosa_skill.surfaces import mcp_apps
from horosa_skill.textscript import TRADITIONAL

PAGE = Path(__file__).with_name("mcp_app_card_page.mjs")
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="[host] node not on PATH")
PARTS = 3


@pytest.fixture(scope="module")
def outcome(tmp_path_factory: pytest.TempPathFactory) -> dict[str, dict[str, str]]:
    room = tmp_path_factory.mktemp("card-page")
    js = _SourceTreeJs()
    cards = {card["kind"]: card for tool, key in FIXTURE_KEY.items()
             if (card := mcp_apps.build_card(tool, {"ok": True, "data": copy.deepcopy(FIXTURE[key])}, js))}
    cards["ziwei_hant"] = mcp_apps.build_card("horosa_cn_ziwei_birth", {"ok": True, "data": FIXTURE["ziwei_birth"]}, js, TRADITIONAL)
    (room / "cards.json").write_text(json.dumps(cards, ensure_ascii=False), encoding="utf-8", newline="\n")
    (room / "page.html").write_text(mcp_apps.card_html(), encoding="utf-8", newline="\n")
    (room / "hant.html").write_text(mcp_apps.card_html(TRADITIONAL), encoding="utf-8", newline="\n")
    files = [str(room / name) for name in ("page.html", "hant.html", "cards.json")]
    dom = str(PKG_ROOT / "horosa-core-js" / "dist" / "app-charts.cjs")
    runs = [subprocess.Popen(["node", str(PAGE), *files, dom, f"{part}/{PARTS}"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
            for part in range(PARTS)]
    merged: dict[str, dict[str, str]] = {"scenarios": {}, "controls": {}}
    for run in runs:
        out, err = run.communicate(timeout=300)
        assert run.returncode == 0, err[-2000:]
        for kind, found in json.loads(out).items():
            merged[kind].update(found)
    return merged


def test_every_feature_of_the_page_works(outcome: dict[str, dict[str, str]]) -> None:
    assert len(outcome["scenarios"]) == 28  # 一条没跑也算绿，要数
    assert {name: said for name, said in outcome["scenarios"].items() if said != "ok"} == {}


def test_breaking_any_one_line_is_caught(outcome: dict[str, dict[str, str]]) -> None:
    assert len(outcome["controls"]) == 44
    assert {name: said for name, said in outcome["controls"].items() if said != "caught"} == {}
