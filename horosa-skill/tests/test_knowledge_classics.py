"""典籍（domain="classics"）：上游 /dianji 的 186 本古籍接到 horosa_knowledge_search / horosa_knowledge_read。

检索与正文由上游的 `astrostudy.dianji` 出。能拿到钉住的上游检出时（CI 就是），直接在进程里跑它那份真库；
拆句、报错、出处这些本仓自己的逻辑用小书架测，不要引擎。"""
from __future__ import annotations

import importlib
import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest

from horosa_skill.errors import ToolTransportError, ToolValidationError
from horosa_skill.knowledge import classics, store
from horosa_skill.service import _PYTHON_CHART_ENDPOINTS

SHELF = [
    {"id": "smth", "title": "三命通會", "author": "萬民英", "dynasty": "明", "category": "八字", "charCount": 480000, "chapterCount": 13},
    {"id": "bj", "title": "冰鑑", "author": "舊題羅祖真人", "dynasty": "清", "category": "相法", "charCount": 3428, "chapterCount": 9},
    {"id": "qm", "title": "奇門遁甲彙編（《古今圖書集成》輯錄本）", "author": "", "dynasty": "清", "category": "奇门遁甲", "charCount": 9000, "chapterCount": 2},
    {"id": "scan-a", "title": "重校正地理新書", "author": "舊題王洙", "dynasty": "宋", "category": "堪舆", "charCount": 0, "chapterCount": 1},
    {"id": "scan-b", "title": "戎事類占", "author": "", "dynasty": "明", "category": "兵阴阳", "charCount": 0, "chapterCount": 1},
    {"id": "scan-c", "title": "戎事類占（別本）", "author": "", "dynasty": "明", "category": "兵阴阳", "charCount": 0, "chapterCount": 1},
]


class Shelf:
    """小书架：记下每次请求；段落按「全部词都在同一段」回。"""

    def __init__(self, paragraphs: dict[str, list[str]] | None = None) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.paragraphs = paragraphs or {}

    def __call__(self, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((endpoint, payload))
        if endpoint == "/dianji/catalog":
            return {"books": SHELF}
        assert endpoint == "/dianji/search", endpoint
        groups = [[payload["q"], *payload.get("q_any", [])], *payload.get("also", [])]
        wanted = payload.get("books") or list(self.paragraphs)
        rows = [(book, at, text) for book in wanted for at, text in enumerate(self.paragraphs.get(book, [])) if all(any(form in text for form in group) for group in groups)]
        titles = {book["id"]: book for book in SHELF}
        hits = [{"bookId": book, "bookTitle": titles[book]["title"], "category": titles[book]["category"], "dynasty": titles[book]["dynasty"], "author": titles[book]["author"],
                 "chapter": 1, "chapterTitle": "卷一", "paragraph": at, "head": "論⦅注⦆", "page": "001-1a", "before": "", "match": text, "after": "", "count": 1}
                for book, at, text in rows[payload["offset"] : payload["offset"] + payload["limit"]]]
        return {"totalParas": len(rows), "hits": hits, "facets": {"book": [{"id": "smth", "title": "三命通會", "count": len(rows)}]}}

    def searches(self) -> list[dict[str, Any]]:
        return [payload for endpoint, payload in self.calls if endpoint == "/dianji/search"]


@pytest.mark.parametrize(("query", "books", "words"), [
    ("羊刃", [], ["羊刃"]),
    ("七杀 羊刃", [], ["七杀", "羊刃"]),
    ("三命通会怎么讲羊刃", ["smth"], ["羊刃"]),
    ("《三命通会》怎么讲羊刃？", ["smth"], ["羊刃"]),
    ("《三命通會》裡的羊刃", ["smth"], ["羊刃"]),
    ("冰鑑里怎么说骨", ["bj"], ["骨"]),
    ("古籍里怎么讲天乙贵人", [], ["天乙贵人"]),
    ("青龙返首出自哪本书", [], ["青龙返首"]),
    ("奇门遁甲汇编 青龙返首", ["qm"], ["青龙返首"]),
    ("what do the classics say about 空亡", [], ["空亡"]),
    ("冰鉴", ["bj"], []),
    ("《三命通会》", ["smth"], []),
])
def test_a_sentence_becomes_books_and_words(query: str, books: list[str], words: list[str]) -> None:
    named, rest, absent = classics.books_named(SHELF, query)
    assert [book["id"] for book in named] == books and not absent
    assert classics.words_in(rest) == words


def test_a_two_character_title_inside_other_words_is_not_a_book() -> None:
    named, rest, _ = classics.books_named(SHELF, "水冰鉴人")
    assert not named and rest == "水冰鉴人"


def test_every_spelling_of_a_word_is_searched() -> None:
    """库里简繁混存、羊刃 / 阳刃并用：只搜一种会漏掉大半。"""
    assert set(classics.spellings("羊刃")) == {"羊刃", "阳刃", "陽刃"}
    assert {"七杀", "七殺"} <= set(classics.spellings("七殺"))
    shelf = Shelf({"smth": ["論陽刃"]})
    assert classics.search(shelf, "羊刃", limit=5)["total_matched"] == 1


def test_a_named_book_is_the_only_one_searched() -> None:
    shelf = Shelf({"smth": ["羊刃一"], "bj": ["羊刃二"]})
    found = classics.search(shelf, "三命通会怎么讲羊刃", limit=5)
    assert shelf.searches()[0]["books"] == ["smth"] and found["total_matched"] == 1
    assert found["expanded_query"] == "羊刃" and found["books_named"] == [{"title": "《三命通會》", "key": "smth"}]


def test_a_match_carries_book_volume_page_and_how_to_read_it() -> None:
    found = classics.search(Shelf({"smth": ["甲", "羊刃"]}), "羊刃", limit=5)
    match = found["matches"][0]
    assert match["citation"] == "《三命通會》卷一 · 論（注） · 明 萬民英 · 001-1a"
    assert match["read"] == {"domain": "classics", "key": "smth/1", "from_line": 2}
    assert "CC BY-SA 4.0" in found["source_note"] and "Kanripo" in found["source_note"]


def test_only_a_title_gives_the_book_not_passages() -> None:
    shelf = Shelf({"smth": ["三命通會"]})
    found = classics.search(shelf, "《三命通会》", limit=5)
    assert not shelf.searches() and [match["read"] for match in found["matches"]] == [{"domain": "classics", "key": "smth"}]


def test_a_missing_book_and_a_scan_are_said_out_loud() -> None:
    found = classics.search(Shelf({"smth": ["羊刃"]}), "《没有这本》羊刃", limit=5)
    assert found["total_matched"] == 1 and "《没有这本》" in found["warnings"][0]
    scan = classics.search(Shelf(), "《重校正地理新书》五音", limit=5)
    assert "影印本" in scan["warnings"][0] and scan["matches"][0]["key"] == "scan-a"


def test_when_no_passage_has_every_word_the_best_group_is_kept() -> None:
    """放宽成「任一词」时，满篇都是的「奇门」会把真正要找的「青龙返首」淹掉。留能同段的最大一组；一样多时留少见的。"""
    pages = ["奇门甲", "奇门乙", "奇门 白虎一", "奇门 白虎二", "奇门 青龙返首"]
    found = classics.search(Shelf({"qm": pages}), "奇门 白虎 青龙返首", limit=5)
    assert found["expanded_query"] == "奇门 青龙返首" and [match["snippet"] for match in found["matches"]] == ["奇门 青龙返首"]
    assert "没用上的词：白虎" in found["warnings"][0]
    # 谁和谁都不同段：留最少见的那一个
    alone = classics.search(Shelf({"qm": ["奇门甲", "奇门乙", "白虎一", "白虎二", "青龙返首"]}), "奇门 白虎 青龙返首", limit=5)
    assert alone["expanded_query"] == "青龙返首" and alone["total_matched"] == 1


def test_a_sixth_word_is_not_dropped_in_silence() -> None:
    found = classics.search(Shelf({"qm": ["甲乙丙丁戊己"]}), "甲 乙 丙 丁 戊 己", limit=5)
    assert found["total_matched"] == 1 and "没用上的：己" in found["warnings"][0]


def test_paging_goes_through_every_passage_once() -> None:
    shelf = Shelf({"smth": [f"羊刃{n}" for n in range(7)]})
    seen, offset = [], 0
    while offset is not None:
        page = classics.search(shelf, "羊刃", limit=3, offset=offset)
        seen += [match["read"]["from_line"] for match in page["matches"]]
        offset = page["next_offset"]
    assert seen == list(range(1, 8))


@pytest.mark.parametrize("key", ["戎事类占", "《戎事類占》"])
def test_an_ambiguous_title_lists_the_candidates(key: str) -> None:
    with pytest.raises(ToolValidationError) as caught:
        classics.read(Shelf(), {"key": key})
    assert caught.value.code == "knowledge.classics_ambiguous_book"
    assert [one["key"] for one in caught.value.details["candidates"]] == ["scan-b", "scan-c"]


@pytest.mark.parametrize(("body", "status"), [("", 404), ('{"err": "dianji.data.missing"}', 200)])
def test_an_engine_without_the_library_says_upgrade(body: str, status: int) -> None:
    def old_engine(endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
        raise ToolTransportError("x", code="transport.http_error", details={"endpoint": endpoint, "status_code": status, "body": body})

    with pytest.raises(ToolTransportError) as caught:
        classics.search(old_engine, "羊刃", limit=5)
    assert caught.value.code == "knowledge.classics_unavailable" and "upgrade" in str(caught.value)
    # 没点名典籍时顺带查的那一格：失败只写进自己的提示，不抛
    assert classics.aside(old_engine, "羊刃")["matches"] == [] and classics.aside(old_engine, "羊刃")["warnings"]


def test_an_engine_that_is_down_keeps_its_own_error() -> None:
    def down(endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
        raise ToolTransportError("没开", code="transport.connection_error", details={"endpoint": endpoint})

    with pytest.raises(ToolTransportError) as caught:
        classics.search(down, "羊刃", limit=5)
    assert caught.value.code == "transport.connection_error"


@pytest.mark.parametrize(("name", "domain"), [("classics", "classics"), ("典籍", "classics"), ("古籍", "classics"), ("Classics", "classics"), ("user", "user")])
def test_the_domain_answers_to_its_names(name: str, domain: str) -> None:
    assert store.canonical_domain(name, with_user=True) == domain
    with pytest.raises(ToolValidationError):
        store.canonical_domain(name)


@pytest.mark.parametrize(("query", "asked"), [
    ("《三命通会》怎么讲羊刃", True), ("古籍里怎么说", True), ("羊刃原文是什么", True), ("what do the classic texts say", True),
    ("羊刃", False), ("什么是空亡", False), ("七杀 羊刃", False), ("我的笔记里关于七杀的内容", False),
])
def test_the_default_search_only_touches_the_engine_when_asked(query: str, asked: bool) -> None:
    assert classics.asked_for(query) is asked


class _Service:
    """只借 service 的检索 / 精读 / 目录三个方法；引擎换成给定的 call。"""

    def __new__(cls, call: Any, tmp_path: Path) -> Any:
        from horosa_skill.config import Settings
        from horosa_skill.memory.store import MemoryStore
        from horosa_skill.service import HorosaSkillService

        settings = Settings(server_root="http://127.0.0.1:9", chart_server_root="http://127.0.0.1:9", data_dir=tmp_path, runtime_root=tmp_path / "r",
                            db_path=tmp_path / "m.db", output_dir=tmp_path / "o", trace_enabled=False)
        service = HorosaSkillService(settings, store=MemoryStore(settings))
        service._call_remote = lambda endpoint, payload, **_: call(endpoint, payload)
        return service


def test_the_service_routes_the_domain(tmp_path: Path) -> None:
    shelf = Shelf({"smth": ["羊刃"]})
    service = _Service(shelf, tmp_path)
    assert service.knowledge_search({"query": "羊刃", "domain": "典籍"})["matches"][0]["domain"] == "classics"
    assert service.knowledge_search({"query": "羊刃", "domain": "classics", "limit": 500})["warnings"]
    before = len(shelf.calls)
    plain = service.knowledge_search({"query": "羊刃"})
    assert "classics" not in plain and len(shelf.calls) == before, "缺省检索不碰引擎"
    asked = service.knowledge_search({"query": "《三命通会》怎么讲羊刃"})
    assert asked["classics"]["matches"][0]["citation"].startswith("《三命通會》") and asked["matches"], "内置知识照旧在前面，古籍单独一格"
    listing = service._local_knowledge_registry({"domain": "classics"})
    assert listing["count"] == 6 and listing["readable"] == 3
    assert service._local_knowledge_registry({})["classics"]["domain"] == "classics"


def test_the_endpoints_go_to_the_chart_service() -> None:
    assert {"/dianji/catalog", "/dianji/book", "/dianji/chapter", "/dianji/search"} <= set(_PYTHON_CHART_ENDPOINTS)


# —— 上游那份真库 ——————————————————————————————————————————————

_SOURCE = os.environ.get("HOROSA_SOURCE_ROOT")
_ENGINE = Path(_SOURCE or "/nonexistent") / "Horosa-Web" / "astropy"
needs_library = pytest.mark.skipif(not (_ENGINE / "astrostudy" / "dianji" / "data" / "dianji.sqlite").is_file(),
                                   reason="[upstream-checkout] HOROSA_SOURCE_ROOT 没有典籍库")


@pytest.fixture(scope="module")
def library() -> Any:
    before = set(sys.modules)
    sys.path.insert(0, str(_ENGINE))
    try:
        queries = importlib.import_module("astrostudy.dianji.queries")

        def call(endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
            if endpoint == "/dianji/catalog":
                result = queries.catalog()
            elif endpoint == "/dianji/book":
                result = queries.book(payload["id"])
            elif endpoint == "/dianji/chapter":
                result = queries.chapter(payload["id"], payload["idx"])
            else:
                result = queries.search(payload["q"], payload.get("q_any"), books=payload.get("books"), offset=payload["offset"], limit=payload["limit"],
                                        per_book=payload["per_book"], also=payload.get("also"))
            assert result is not None, (endpoint, payload)
            return json.loads(json.dumps(result, ensure_ascii=False))

        yield call
    finally:
        sys.path.remove(str(_ENGINE))
        for name in set(sys.modules) - before:
            if name.split(".")[0] == "astrostudy":
                del sys.modules[name]


@needs_library
def test_every_match_reads_back_to_the_same_passage(library: Any) -> None:
    """命中给的 read 照着读，第一段必须就是命中的那一段。"""
    for query in ("羊刃", "七杀 羊刃", "滴天髓里怎么论甲木", "《增删卜易》用神 旬空", "青龙返首"):
        found = classics.search(library, query, limit=6)
        assert found["matches"], query
        for match in found["matches"]:
            page = classics.read(library, match["read"])
            opening = page["text"].split("\n")[0].replace("\u3000", "").replace(" ", "")
            clue = match["snippet"].replace("\u3000", "").replace(" ", "")[:12]
            assert clue in page["text"].replace("\u3000", "").replace(" ", "").replace("\n", ""), (query, match["citation"], opening[:40])
            assert page["text_source"]["license"] and page["citation"].startswith("《")


@needs_library
def test_every_book_opens(library: Any) -> None:
    """186 本逐本读：有字的给目录或正文，只有影印本的说清楚、给来源地址。"""
    shelf = classics.catalog(library)
    assert len(shelf) >= 186
    for book in shelf:
        page = classics.read(library, {"key": book["id"]})
        assert page["text"] and page["text_source"].get("url"), book["title"]
        if book["charCount"]:
            assert page.get("chapters") or page["total_lines"], book["title"]
        else:
            assert "影印本" in page["text"] and not page["chapters"], book["title"]


@needs_library
def test_paging_a_long_volume_loses_nothing(library: Any) -> None:
    whole = library("/dianji/chapter", {"id": "kr3g0042", "idx": 3})["reading"]
    got, line = [], 1
    while line:
        page = classics.read(library, {"key": "三命通会/卷三", "from_line": line})
        assert len(page["text"]) <= classics.READ_MAX_CHARS + 2000 and len(page["outline"]) <= classics.OUTLINE_MAX
        got += page["text"].split("\n")
        line = page.get("next_from_line")
    assert got == [part for text in whole for part in text.split("\n")]


@needs_library
def test_a_volume_can_be_named_in_words(library: Any) -> None:
    keys = {classics.read(library, {"key": key})["key"] for key in ("kr3g0042/3", "三命通会/卷三", "《三命通会》卷三", "三命通会卷三", "三命通會 / 3")}
    assert keys == {"kr3g0042/3"}
    with pytest.raises(ToolValidationError) as caught:
        classics.read(library, {"key": "三命通会/卷九九"})
    assert caught.value.code == "knowledge.classics_unknown_chapter" and len(caught.value.details["candidates"]) == 13
    with pytest.raises(ToolValidationError) as caught:
        classics.read(library, {"key": "没有这本书"})
    assert caught.value.code == "knowledge.classics_unknown_book"
