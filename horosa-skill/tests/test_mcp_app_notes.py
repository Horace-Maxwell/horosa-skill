"""交互盘面卡片的释义表（data/mcp_apps/notes.json，scripts/gen_mcp_app_notes.py 生成）。

释义有两半：随包知识那一半在这里逐条重算比对；上游那一半（紫微规则库、六爻取象、神煞、英文转换器）要上游检出才能重生成，
这里锁它出自 provenance 记的那个提交。负向对照写成用例：表里改一个字、换一个 sha 都要被认出来。
"""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest

from horosa_skill.surfaces import mcp_apps
from horosa_skill.textscript import TRADITIONAL

PKG_ROOT = Path(__file__).resolve().parents[1]
TABLE = json.loads((PKG_ROOT / "src" / "horosa_skill" / "data" / "mcp_apps" / "notes.json").read_text(encoding="utf-8"))
REBUILD = "python scripts/gen_mcp_app_notes.py --source-root <钉住 sha 的 Horosa-Public 检出>"


def _generator():
    spec = importlib.util.spec_from_file_location("gen_mcp_app_notes", PKG_ROOT / "scripts" / "gen_mcp_app_notes.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GEN = _generator()


def _stale(table: dict) -> list[str]:
    """表与随包知识、与记下的上游提交对不上的地方。"""
    provenance = json.loads((PKG_ROOT / "contracts" / "upstream_provenance.json").read_text(encoding="utf-8"))["upstream_git_sha"]
    out = [] if table["upstream_git_sha"] == provenance else [f"upstream {table['upstream_git_sha'][:8]} != {provenance[:8]}"]
    for kind, entries in GEN.knowledge_notes().items():
        out += [f"{kind}/{term}" for term, entry in entries.items() if {key: (table["notes"][kind].get(term) or {}).get(key) for key in ("t", "p")} != entry]
    for kind, rows in GEN.GENERAL.items():
        out += [f"{kind}/{term}" for term, (_name, zh, en) in rows.items() if table["notes"][kind][term]["p"] != [zh] or table["notes"][kind][term]["e"] != [en]]
    return out


def test_the_table_is_current() -> None:
    assert _stale(TABLE) == [], REBUILD


@pytest.mark.parametrize("spoil", ["a word", "the upstream commit"])
def test_a_stale_table_is_recognised(spoil: str) -> None:
    table = json.loads(json.dumps(TABLE))
    if spoil == "a word":
        table["notes"]["astro"]["太阳"]["p"][0] += "。"
    else:
        table["upstream_git_sha"] = "0" * 40
    assert len(_stale(table)) == 1


def test_every_note_can_be_printed() -> None:
    for kind, entries in TABLE["notes"].items():
        for term, note in entries.items():
            assert note["t"] and note["p"] and all(line.strip() for line in note["p"]), f"{kind}/{term}"
            assert not re.search(r"</?\w+>|undefined|None", "".join(note["p"] + note.get("e", []))), f"{kind}/{term}"
            if "e" in note:  # 英文与中文逐行对应，写英文就不夹汉字；空串＝这一行没有英文
                assert len(note["e"]) == len(note["p"]) and not GEN.HAN.search("".join(note["e"])), f"{kind}/{term}"
                assert sum(map(bool, note["e"])) * 2 >= len(note["p"]), f"{kind}/{term}: mostly Chinese, keep it whole"
        assert not GEN.HAN.search("".join(TABLE["names"][kind].values())), kind
    assert len(TABLE["notes"]["common"]) == 10 + 12 + 60  # 干、支、六十甲子
    assert len(TABLE["aspects"]) == 9 and set(TABLE["aspects"].values()) <= set(TABLE["notes"]["astro"])


def test_the_page_carries_the_table_in_its_own_script() -> None:
    page = mcp_apps.card_html()
    assert TABLE["upstream_git_sha"] not in page  # 只带用得上的部分
    for script, palace in (("", "命宫"), (TRADITIONAL, "命宮")):
        html = mcp_apps.card_html(script) if script else page
        assert f'"{palace}": {{"t"' in html or f'"{palace}":{{"t"' in html, palace
