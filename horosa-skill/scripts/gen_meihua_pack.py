#!/usr/bin/env python
"""梅花易数的参考表 → 知识包 `knowledge/data/helpdocs/meihua.json`（八卦万物类象、别的书所载的类象、体用各诀、十八占）。

上游 v3.18.0 在辅助页「八卦类象」与六爻页梅花盘加了这几张表，它自己的 AI 工具 get_reference 也能查
（table = meihua_leixiang / meihua_leixiang_bu / meihua_tiyong）。数据就是仓里 vendored 的 `gua/meihua/data/*.js`
（引擎出断语用的同一份），所以这里直接读它们，不需要上游检出：re-vendor 之后重跑一次即可。

正文不改写；每条带出处（卷次篇名 + 数据文件）。条目粒度：类象一卦一条、体用诀一类一条、十八占一占一条。

用法：uv run python scripts/gen_meihua_pack.py [--check]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    _reconfigure = getattr(_stream, "reconfigure", None)
    if _reconfigure is not None:
        _reconfigure(encoding="utf-8", errors="replace")

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "src" / "horosa_skill" / "knowledge" / "data" / "helpdocs" / "meihua.json"
DATA = REPO / "horosa-core-js" / "src" / "vendor" / "gua" / "meihua" / "data"
PIN = json.loads((REPO / "contracts" / "upstream_provenance.json").read_text(encoding="utf-8"))
UPSTREAM_DIR = "Horosa-Web/astrostudyui/src/components/gua/meihua/data"
READ = """
const [lx, bu, lun, zhan, more] = await Promise.all(process.argv.slice(1).map((path) => import(path)));
process.stdout.write(JSON.stringify({ lx: lx.LEIXIANG, order: lx.LEIXIANG_ORDER, src: lx.LEIXIANG_SRC, bu: bu.BU, books: bu.BU_BOOKS, buOrder: bu.BU_ORDER,
  groups: lun.LUN_GROUPS, lun: lun.TIYONG_LUN, zhan: zhan.SHIBAZHAN, zhanBu: more.ZHAN_BU, geSrc: more.GE_SRC, fawei: more.FAWEI_BOOK }));
"""


def _data() -> dict:
    files = [(DATA / f"{name}.js").as_uri() for name in ("leixiang", "leixiangBu", "tiyongLun", "shibazhan", "zhanBu")]
    out = subprocess.run(["node", "--input-type=module", "-e", READ, *files], capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(out.stdout)


def _entry(key: str, label: str, file: str, category: str, body: list[str], aliases: tuple[str, ...] = ()) -> dict:
    return {"key": key, "label": label, **({"aliases": list(aliases)} if aliases else {}), "text": "\n".join(body).strip(),
            "source": {"file": f"{UPSTREAM_DIR}/{file}.js", "tab": category, "category": category, "key": key}}


def _items(order: list[str], one: dict[str, str]) -> list[str]:
    return [f"- **{name}**：{one[name]}" for name in order if one.get(name)]


def _by_gua(one: dict) -> list[str]:
    """按卦细分的几行：用卦为某卦 / 变卦为某卦 / 见某卦。"""
    out: list[str] = []
    for field, head in (("byYong", "看用卦是哪一卦"), ("byBian", "看变卦是哪一卦"), ("byGua", "看见的是哪一卦")):
        if one.get(field):
            out += ["", f"### {one.get(f'{field}Head') or head}", *(f"- **{gua}**：{text}" for gua, text in one[field].items())]
    return out


def _zhan(one: dict, more: dict, d: dict) -> list[str]:
    body = [f"出处：《梅花易数》{one['src']}", ""]
    body += [f"- **{relation}**：{text}" for relation, text in (one.get("lines") or {}).items()]
    body += [f"- {note}" for note in one.get("notes") or []]
    body += _by_gua(one)
    if one.get("full"):
        body += ["", "### 原文", *(f"- {row}" for row in one["full"])]
    if more.get("more"):
        body += ["", "## 同篇其余", *(f"- {row}" for row in more["more"])]
    if more.get("ge"):
        body += ["", f"## 诸事响应歌（{d['geSrc']}）", *(f"- {row}" for row in more["ge"])]
    if more.get("fawei"):
        fawei = more["fawei"]
        body += ["", f"## {d['fawei']}{fawei.get('pian') or ''}", *(f"- **{k}**：{v}" for k, v in (fawei.get("rel") or {}).items()), *(f"- {row}" for row in fawei.get("notes") or []), *_by_gua(fawei)]
    return body


def build() -> dict:
    d = _data()
    own = [_entry(gua, f"{gua}卦类象", "leixiang", "八卦类象", [f"出处：《梅花易数》{d['src']}", "", *_items(d["order"], one)], (f"{gua}类象", f"{gua}卦万物类象"))
           for gua, one in d["lx"].items()]
    other = []
    for gua in d["lx"]:
        body = []
        for book in d["books"]:
            rows = _items(d["buOrder"], (d["bu"].get(book["key"]) or {}).get(gua) or {})
            if rows:
                body += ["", f"## {book['name']}", *rows]
        other.append(_entry(gua, f"{gua}卦类象 · 别书所载", "leixiangBu", "别书类象", body))
    lun = []
    for group in d["groups"]:
        body = []
        for row in (row for row in d["lun"] if row["group"] == group["key"]):
            body += ["", f"## {row['name']}（{row['src']}）", row["text"], *([f"白话：{row['say']}"] if row.get("say") else [])]
        lun.append(_entry(group["name"], group["name"], "tiyongLun", "体用诀", body))
    zhan = [_entry(one["name"], f"梅花{one['name']}占", "shibazhan", "十八占", _zhan(one, d["zhanBu"].get(key) or {}, d), (f"{one['name']}占",))
            for key, one in d["zhan"].items()]
    return {
        "schema": "horosa.knowledge.helpdoc.v1", "domain": "meihua", "label": "梅花易数 · 类象 / 体用诀 / 十八占",
        "source": {"file": UPSTREAM_DIR, "upstream_source_marker": "xingque_meihua_reference",
                   "upstream_app_version": PIN["upstream_app_version"], "upstream_git_sha": PIN["upstream_git_sha"][:12]},
        "categories": [{"name": name, "entries": rows} for name, rows in (("八卦类象", own), ("别书类象", other), ("体用诀", lun), ("十八占", zhan))],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="只比对，不写文件（vendored 数据变了即红）")
    args = parser.parse_args()
    payload = build()
    rendered = json.dumps(payload, ensure_ascii=False, indent=1) + "\n"
    total = sum(len(category["entries"]) for category in payload["categories"])
    if args.check:
        if not OUT.is_file() or OUT.read_text(encoding="utf-8") != rendered:
            print(f"gen-meihua-pack: {OUT.name} is stale vs the vendored data — rerun without --check", file=sys.stderr)
            return 1
        print(f"gen-meihua-pack: up to date ({total} entries)")
        return 0
    OUT.write_text(rendered, encoding="utf-8", newline="\n")
    print(f"gen-meihua-pack: wrote {OUT.relative_to(REPO)} ({total} entries)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
