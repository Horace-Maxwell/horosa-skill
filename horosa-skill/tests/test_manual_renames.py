"""手册换了章名之后，旧章名仍读得到、搜得到；小节标题与「交给 AI」章在检索里怎么算分（星阙 v3.18.0 把 40 本手册的章名改成了口语短句）。

负向对照（实跑过）：
- `_helpdoc_find` 不看 former_names → 旧名用例红；
- `_SECTION_BONUS = 0` 且标题不按 heading 计分 → 小节标题用例红；
- `_rank` 里「交给 AI」章不降 → 合盘那条红（第一条变成 relative/ai）。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from horosa_skill.knowledge import store

DATA = Path(store.__file__).parent / "data"
FORMER = json.loads((DATA / "manual_former_names.json").read_text(encoding="utf-8"))
PACKS = {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in sorted((DATA / "helpdocs").glob("*.json"))}


def _chapters(domain: str) -> dict[str, str]:
    return {entry["key"]: f"{entry['label']}" for category in PACKS[domain]["categories"] for entry in category["entries"]}


def test_every_former_name_points_at_a_real_chapter_and_shadows_nothing() -> None:
    """旧名指向的章真的在；旧名不许与本手册现有的键 / 章名撞（撞了就会读到别的章），一个旧名只归一章。"""
    assert FORMER["names"] and FORMER["moved"]
    for domain, names in FORMER["names"].items():
        chapters = _chapters(domain)
        seen: dict[str, str] = {}
        for key, old_names in names.items():
            assert key in chapters, f"{domain}/{key}"
            for old in old_names:
                assert old not in chapters.values() or chapters[key] == old, f"{domain}: 旧名「{old}」现在是别的章的章名"
                assert seen.setdefault(old, key) == key, f"{domain}: 旧名「{old}」同时给了 {seen[old]} 和 {key}"
    for domain, moved in FORMER["moved"].items():
        chapters = _chapters(domain)
        for old, target in moved.items():
            assert target in chapters, f"{domain}: 「{old}」→ {target} 不在了"
            assert old not in chapters, f"{domain}: 「{old}」还是现有的键，不该算搬走"


@pytest.mark.parametrize("domain", sorted({*FORMER["names"], *FORMER["moved"]}))
def test_former_names_still_read(domain: str) -> None:
    for key, old_names in FORMER["names"].get(domain, {}).items():
        for old in old_names:
            assert store.read_knowledge_entry({"domain": domain, "key": old})["key"] == key, (domain, old)
    for old, target in FORMER["moved"].get(domain, {}).items():
        assert store.read_knowledge_entry({"domain": domain, "key": old})["key"] == target, (domain, old)


@pytest.mark.parametrize(("query", "domain", "key"), [
    ("算法与口径 八字", "bazi", "algo"),           # 旧章名（章名现在是「和别处排的不一样」）
    ("太乙怎么看胜负", "taiyi", "victory"),         # 讲胜负的那一章，不是总览
    ("什么是空亡", "astro_manual", "sunmoon"),     # 小节「月亮空亡」
    ("飞星四化怎么看", "ziwei", "luck"),           # 小节「飞星四化」；别的书只在正文里提到
    ("比较盘和组合盘有什么区别", "relative", "comp"),  # 「交给 AI」章把两个词都列了一遍，却一个也不讲
])
def test_the_chapter_about_it_comes_first(query: str, domain: str, key: str) -> None:
    first = store.search_knowledge({"query": query, "limit": 5})["matches"][0]
    assert (first["domain"], first["key"]) == (domain, key)
