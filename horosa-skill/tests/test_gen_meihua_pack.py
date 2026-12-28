"""梅花易数参考表（上游 v3.18.0 get_reference 的三张表）进知识库：正文就是引擎用的那份数据，查得到、读得全。

负向对照：改 vendored leixiang.js 里一个字而不重跑生成脚本 → 第一条红；生成脚本漏掉一张表 → 第二条红。
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from node_esm import run_node_esm

from horosa_skill.knowledge.store import load_knowledge_bundles, read_knowledge_entry, search_knowledge

PKG = Path(__file__).resolve().parents[1]
DATA = PKG / "horosa-core-js" / "src" / "vendor" / "gua" / "meihua" / "data"
requires_node = pytest.mark.skipif(shutil.which("node") is None, reason="[host] node not on PATH")


@requires_node
def test_the_pack_is_generated_from_the_engines_data() -> None:
    done = subprocess.run([sys.executable, "scripts/gen_meihua_pack.py", "--check"], cwd=PKG, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr


@requires_node
def test_no_line_of_the_tables_is_lost() -> None:
    script = """
const [lx, bu, lun, zhan, more] = await Promise.all(process.argv.slice(1).map((path) => import(path)));
const strings = (value) => (typeof value === 'string' ? [value] : value && typeof value === 'object' ? Object.values(value).flatMap(strings) : []);
console.log(JSON.stringify([...strings(lx.LEIXIANG), ...strings(bu.BU), ...lun.TIYONG_LUN.flatMap((r) => [r.name, r.text, r.say]), ...strings(zhan.SHIBAZHAN), ...strings(more.ZHAN_BU)].filter(Boolean)));
"""
    lines = json.loads(run_node_esm(script, *[DATA / f"{n}.js" for n in ("leixiang", "leixiangBu", "tiyongLun", "shibazhan", "zhanBu")], cwd=PKG / "horosa-core-js"))
    pack = load_knowledge_bundles()["meihua"]
    text = "\n".join(entry["text"] for category in pack["categories"] for entry in category["entries"])
    assert len(lines) > 1500 and not [line for line in lines if line not in text][:5]


@pytest.mark.parametrize(("query", "category", "key"), [
    ("坤卦类象", "八卦类象", "坤"), ("疾病占", "十八占", "疾病"), ("真生真克", "体用诀", "真生真克"),
])
def test_the_tables_are_found_and_read(query: str, category: str, key: str) -> None:
    top = search_knowledge({"query": query, "limit": 1})["matches"][0]
    assert (top["domain"], top["category"], top["key"]) == ("meihua", category, key)
    assert "梅花易数" in read_knowledge_entry({"domain": "meihua", "category": category, "key": key})["citation"]
