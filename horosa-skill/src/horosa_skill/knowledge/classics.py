"""典籍：星阙自带的古籍书库（186 本，136 本有全文）接到检索与精读两个知识工具上，域名 `classics`。

正文、检索、排序都在上游 chart 服务（`/dianji/*`，只读 SQLite，随离线 runtime 走）；这里只做三件事：把一句话拆成「哪本书 + 哪几个词」、
把结果整理成与别的知识域同形的条目、把出处与许可带上。古籍文本按 CC BY-SA 4.0 收录，引用必须署来源，所以每次都回 `source_note`。

要本地引擎在运行：缺省检索（不带 domain）不碰它，只有点名 `classics`、写了《书名》或问「古籍原文」时才查。
"""
from __future__ import annotations

import itertools
import re
from collections.abc import Callable
from typing import Any

from horosa_skill.errors import ToolTransportError, ToolValidationError, bilingual
from horosa_skill.knowledge import retrieval
from horosa_skill.textscript import TRADITIONAL, fold_to_simplified, to_traditional

DOMAIN = "classics"
LABEL = "典籍 · 古籍原文"
NAMES = ("典籍", "典籍库", "古籍", "古籍原文", "古籍书库", "古书", "书库", "classic texts", "classical texts", "books")
Call = Callable[[str, dict[str, Any]], dict[str, Any]]

READ_MAX_CHARS = 6000
OUTLINE_MAX = 40
MORE_BOOKS = 8
WORDS_MAX = 5
ASIDE_LIMIT = 3  # 没点名典籍域时顺带给的条数
_TITLE_MARKS = re.compile(r"《([^《》]{1,30})》")
_WANTS_CLASSICS = re.compile(r"《[^《》]{1,30}》|古籍|古书|古書|典籍|(?:原|古)文(?:怎|是|出|在|怎么|里)|书里怎么|classic(?:al)? texts?", re.I)
# 「三命通会怎么讲羊刃」里不是检索词的那些话（与 retrieval 的问句外壳合用），以及切开后留在词头词尾的虚字
_ASKING = ("古籍原文", "古籍里", "古籍", "古书里", "古书", "典籍里", "典籍", "原文是什么", "原文", "怎么说的", "怎么讲的", "怎么说", "怎么讲", "怎么论", "如何论", "如何说",
           "论述", "讲的", "说的", "出自哪里", "出自哪本书", "出自", "出处", "哪本书", "哪些书", "书里", "书中", "里面", "是怎样", "对于")
_SHELL = tuple(sorted({*_ASKING, *retrieval._QUESTION_SHELL}, key=len, reverse=True))
_LEADING, _TRAILING = "里中对讲说论的在", "里中的吗呢"
_SPLIT = re.compile(r"[\s,，、;；。.?？!！:：/|“”\"'‘’()（）\[\]【】]+")
_PAREN = re.compile(r"[（(].*?[）)]")
_KEY = re.compile(r"^\s*([^/]+?)\s*(?:/\s*(.+?)\s*)?$")


def fold(text: Any) -> str:
    """书名 / 卷名比较用的键：繁简、全半角、大小写归一，去书名号与空白。"""
    return re.sub(r"[\s《》〈〉·・]+", "", retrieval.normalize(fold_to_simplified(f"{text or ''}")))


def spellings(word: str) -> list[str]:
    """同一个词在库里可能的写法：原样、简体、繁体，加上术语自己的异写（羊刃 / 阳刃）。库里繁简混存，只搜一种会漏掉大半。"""
    simplified = fold_to_simplified(word)
    bases = [word, simplified, *(simplified.replace(one, other) for one, other in retrieval._VARIANT_OF.items() if one in simplified)]
    return list(dict.fromkeys(form for base in bases for form in (base, to_traditional(base, TRADITIONAL)) if form))


def asked_for(query: str) -> bool:
    """这句话是不是在找古籍原文（写了《书名》，或直接说古籍 / 典籍 / 原文怎么说）。"""
    return bool(_WANTS_CLASSICS.search(query or ""))


def _unavailable(exc: ToolTransportError) -> ToolTransportError:
    """书库这一路的失败说成书库的事：上游的错误码是 dianji.*，套用排盘那套「出生参数不对」会把人带偏。"""
    details = exc.details or {}
    body = f"{details.get('body') or ''}"
    missing = "dianji.data.missing" in body or details.get("status_code") == 404
    if not missing and "dianji." not in body:
        return exc
    return ToolTransportError(
        bilingual("本机的离线引擎里没有典籍库：升级 runtime（horosa-skill upgrade）后再查。" if missing else "典籍库这次没取成，稍后重试。",
                  "This machine's offline engine has no classics library: run `horosa-skill upgrade`, then search again." if missing
                  else "The classics library did not answer this time; try again shortly."),
        code="knowledge.classics_unavailable", details={"endpoint": details.get("endpoint"), "body": body[:200]})


def _fetch(call: Call, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
    try:
        return call(endpoint, payload)
    except ToolTransportError as exc:
        raise _unavailable(exc) from exc


def catalog(call: Call) -> list[dict[str, Any]]:
    return [book for book in _fetch(call, "/dianji/catalog", {}).get("books") or [] if isinstance(book, dict) and book.get("id")]


def _name(book: dict[str, Any]) -> str:
    return f"《{book.get('title') or book.get('bookTitle') or book.get('id')}》"


def _plain(text: Any) -> str:
    """篇名里的双行小注在库里用 ⦅⦆ 括着：显示成普通括号。"""
    return f"{text or ''}".replace("⦅", "（").replace("⦆", "）").strip()


def _by(book: dict[str, Any]) -> str:
    """「明 萬民英」；年代与作者各自可能空缺。"""
    return " ".join(f"{part}".strip() for part in (book.get("dynasty") or book.get("era"), book.get("author")) if f"{part or ''}".strip())


def books_named(books: list[dict[str, Any]], text: str) -> tuple[list[dict[str, Any]], str, list[str]]:
    """一句话里点名的书 → (书, 去掉书名后的话, 库里没有的书名)。《》里的按书名含有匹配；没加书名号的要写全名、且至少三个字
    （「冰鑑」两个字会误中正文），除非整句就是书名。"""
    titles = [(fold(_PAREN.sub("", book["title"])), book) for book in books if book.get("title")]
    found: dict[str, dict[str, Any]] = {}
    absent: list[str] = []
    rest = text
    for marked in _TITLE_MARKS.findall(text):
        wanted = fold(marked)
        hits = [book for title, book in titles if title == wanted] or [book for title, book in titles if wanted and wanted in title]
        found.update({book["id"]: book for book in hits})
        if not hits:
            absent.append(f"《{marked}》")
        rest = rest.replace(f"《{marked}》", " ")
    whole = [book for title, book in titles if title == fold(rest)]
    if whole and not found:
        return whole, "", absent
    if not found and not absent:
        folded = fold_to_simplified(rest)
        for title, _book in sorted(titles, key=lambda row: -len(row[0])):
            # 两个字的书名只在开头、且紧跟「里 / 怎么说 / 论」时才算点名
            if (len(title) >= 3 and title in folded) or (len(title) == 2 and re.match(re.escape(title) + "[里中怎如论说讲云曰]", folded)):
                found.update({one["id"]: one for name, one in titles if name == title})
                folded = folded.replace(title, " ")
                rest = folded
    return list(found.values()), rest, absent


def words_in(text: str) -> list[str]:
    """去掉书名之后剩下的话 → 检索词。先剥问法（「怎么讲」「出处」）；话里有中文时，英文词不算（库里只有中文）。"""
    words: list[str] = []
    for piece in _SPLIT.split(fold_to_simplified(text)):
        for asking in _SHELL:
            piece = piece.replace(asking, " ")
        for part in piece.split():
            while len(part) > 1 and part[0] in _LEADING:
                part = part[1:]
            while len(part) > 1 and part[-1] in _TRAILING:
                part = part[:-1]
            if part and part not in _LEADING:
                words.append(part)
    chinese = [word for word in words if retrieval.CJK_RUN.search(word)]
    return list(dict.fromkeys(chinese or words))


def source_note() -> str:
    return bilingual("引古籍请写出书名与卷次。正文依来源录入，句读多由机器初加、未逐字校对。文本来自漢籍リポジトリ（Kanripo）与中文维基文库，CC BY-SA 4.0：转载须署来源、以同样许可共享。",
                     "Cite the book and volume. Texts follow their source; much of the punctuation was added by machine and not proofread. "
                     "From Kanripo and Chinese Wikisource, CC BY-SA 4.0: credit the source and share alike when republishing.")


def _match(hit: dict[str, Any]) -> dict[str, Any]:
    chapter, line = int(hit.get("chapter") or 0), int(hit.get("paragraph") or 0) + 1
    head = _plain(hit.get("head"))
    volume = f"{hit.get('chapterTitle') or ''}".strip()
    before, after = f"{hit.get('before') or ''}", f"{hit.get('after') or ''}"
    key = f"{hit['bookId']}/{chapter}"
    count = int(hit.get("count") or 1)
    return {
        "domain": DOMAIN, "category": hit.get("category"), "key": key,
        "title": " · ".join(part for part in (f"{_name(hit)}{volume}", head) if part),
        "snippet": f"{before}{hit.get('match') or ''}{after}",
        "citation": " · ".join(part for part in (f"{_name(hit)}{volume}", head, _by(hit), f"{hit.get('page') or ''}") if part),
        **({"mentions": count} if count > 1 else {}),
        **({"in_note": True} if hit.get("inNote") else {}),
        **({"heading": True} if hit.get("inHeading") else {}),  # 命中的是篇名：正文在它后面，照 read 读
        "read": {"domain": DOMAIN, "key": key, "from_line": line},
    }


def _find(call: Call, words: list[str], books: list[dict[str, Any]], limit: int, offset: int = 0) -> dict[str, Any]:
    """几个词都在同一段里的段落。每个词连同它的别种写法一起找。"""
    first, *others = [spellings(word) for word in words]
    return _fetch(call, "/dianji/search", {
        "q": first[0], "limit": limit, "offset": offset, "per_book": 1,
        **({"q_any": first[1:]} if first[1:] else {}), **({"also": others} if others else {}),
        **({"books": [book["id"] for book in books]} if books else {}),
    })


def _loosen(call: Call, words: list[str], books: list[dict[str, Any]]) -> list[str]:
    """没有一段把词都写全时，留下哪几个词：能同段的词越多越好，一样多时留少见的。
    （放宽成「任一词」时，「奇门」这种满篇都是的词会把真正要找的「青龙返首」淹掉。）词至多 WORDS_MAX 个，逐组试得过来。"""
    counted = {word: int(_find(call, [word], books, 1).get("totalParas") or 0) for word in words}
    present = sorted((word for word in words if counted[word]), key=lambda word: counted[word])  # 少见的在前，组合也就先试少见的
    for size in range(min(len(present), len(words) - 1), 1, -1):
        for group in itertools.combinations(present, size):
            if _find(call, list(group), books, 1).get("totalParas"):
                return [word for word in words if word in group]
    return present[:1]


def _empty(query: str, limit: int, offset: int) -> dict[str, Any]:
    return {"mode": "search", "query": query, "domain": DOMAIN, "limit": limit, "offset": offset, "total_matched": 0, "next_offset": None, "matches": []}


def search(call: Call, query: str, *, limit: int, offset: int = 0) -> dict[str, Any]:
    """在古籍里找。话里点了书名就只在那几本里找；几个词要在同一段里都出现，一段都没有时放宽成任一词并说出来。"""
    shelf = catalog(call)
    books, rest, absent = books_named(shelf, query)
    asked = words_in(rest)
    words = asked[:WORDS_MAX]
    readable = [book for book in books if book.get("charCount")]
    warnings: list[str] = []
    scans = [book for book in books if not book.get("charCount")]
    if scans:
        warnings.append(bilingual(f"{'、'.join(_name(book) for book in scans)}只有影印本，正文没有录入，搜不到里面的字。",
                                  f"{', '.join(_name(book) for book in scans)}: scanned pages only, with no typed text to search."))
    if asked[WORDS_MAX:]:
        warnings.append(bilingual(f"一次最多用 {WORDS_MAX} 个词，没用上的：{'、'.join(asked[WORDS_MAX:])}。",
                                  f"At most {WORDS_MAX} words are used at once; left out: {', '.join(asked[WORDS_MAX:])}."))
    if absent:
        warnings.append(bilingual(f"典籍库里没有{'、'.join(absent)}" + ("；下面是在全部古籍里找的结果。" if words and not books else "。"),
                                  f"The classics library has no {', '.join(absent)}" + ("; the results below come from every other book." if words and not books else ".")))
    if not words or (books and not readable):
        # 只点了书名：给书本身（照 read 读目录），不拿书名去正文里找
        rows = [{"domain": DOMAIN, "category": book.get("category"), "key": book["id"], "title": _name(book),
                 "snippet": f"{_by(book)} · {book.get('completenessLabel') or ''} · {book.get('charCount') or 0} 字 · {book.get('chapterCount') or 0} 卷",
                 "citation": " · ".join(part for part in (_name(book), _by(book)) if part), "exact": True, "read": {"domain": DOMAIN, "key": book["id"]}} for book in books]
        page = rows[offset : offset + limit]
        return {**_empty(query, limit, offset), "total_matched": len(rows), "next_offset": offset + limit if offset + limit < len(rows) else None, "matches": page,
                **({"warnings": warnings} if warnings else {}), "source_note": source_note()}
    found = _find(call, words, readable, limit, offset)
    if not found.get("totalParas") and len(words) > 1:
        kept = _loosen(call, words, readable)
        if kept:
            dropped = [word for word in words if word not in kept]
            warnings.append(bilingual(f"没有哪一段同时写到 {'、'.join(words)}；下面按「{' '.join(kept)}」找，没用上的词：{'、'.join(dropped)}。",
                                      f"No single passage mentions all of {', '.join(words)}; these match \"{' '.join(kept)}\", leaving out {', '.join(dropped)}."))
            words = kept
            found = _find(call, words, readable, limit, offset)
    total = int(found.get("totalParas") or 0)
    matches = [_match(hit) for hit in found.get("hits") or [] if isinstance(hit, dict) and hit.get("bookId")]
    end = offset + len(matches)
    facets = found.get("facets") or {}
    searched = " ".join(words)
    result = {
        **_empty(query, limit, offset), "engine": "fulltext", "total_matched": total, "next_offset": end if matches and end < total else None,
        **({"expanded_query": searched} if searched != query else {}),
        "matches": matches,
        # 同一个词在哪些书里讲得多：换书再搜时用得上
        "books": [{"key": row.get("id"), "title": f"《{row.get('title')}》", "passages": row.get("count")} for row in (facets.get("book") or [])[:MORE_BOOKS]],
        **({"books_named": [{"title": _name(book), "key": book["id"]} for book in books]} if books else {}),
        "source_note": source_note(),
    }
    if not total:
        where = f"{'、'.join(_name(book) for book in readable)}里" if readable else "典籍库里"
        result["no_match"] = bilingual(f"{where}没有找到「{searched}」：换成书里的说法，或拆成更短的词。",
                                       f"Nothing found for \"{searched}\": try the wording the books use, or shorter terms.")
    if warnings:
        result["warnings"] = warnings
    return result


def aside(call: Call, query: str) -> dict[str, Any]:
    """没点名典籍域、但话里在找古籍：把前几条单独放一格，不混进内置知识的排序与翻页。引擎没开也不能带累内置结果。"""
    try:
        found = search(call, query, limit=ASIDE_LIMIT)
    except (ToolTransportError, ToolValidationError) as exc:
        return {"matches": [], "warnings": [bilingual(f"典籍库这次没查成：{exc}", f"The classics library could not be searched: {exc}")]}
    kept = {key: found[key] for key in ("total_matched", "expanded_query", "matches", "books_named", "warnings", "no_match", "source_note") if key in found}
    return {**kept, "more": {"query": query, "domain": DOMAIN}}


def _resolve(call: Call, raw: Any) -> tuple[dict[str, Any], str]:
    """`key` → (书, 卷的写法)。认 `kr3g0042/3`、`三命通会/卷三`、`《三命通会》卷三`、只写书名。"""
    text = f"{raw or ''}".strip()
    if not text:
        raise ToolValidationError(bilingual("读古籍要给 key：书名或检索结果里的 read.key。", "Reading a classic needs `key`: a title, or read.key from a search result."),
                                  code="knowledge.classics_unknown_book", details={"key": text})
    shelf = catalog(call)
    matched = _KEY.match(text)
    name, volume = (matched.group(1), matched.group(2) or "") if matched else (text, "")
    by_id = {book["id"]: book for book in shelf}
    if name in by_id:
        return by_id[name], volume
    marked = _TITLE_MARKS.search(name)
    if marked:
        volume = volume or name[marked.end():].strip()
        name = marked.group(1)
    wanted = fold(name)
    titles = [(fold(book.get("title")), fold(_PAREN.sub("", f"{book.get('title') or ''}")), book) for book in shelf]
    hits = [book for full, bare, book in titles if wanted in (full, bare)]
    if not hits and not volume:
        # 「三命通会卷三」连着写
        heads = sorted(((bare, book) for _, bare, book in titles if bare and wanted.startswith(bare)), key=lambda row: -len(row[0]))
        if heads:
            hits, volume = [heads[0][1]], wanted[len(heads[0][0]):]
    hits = hits or [book for full, _, book in titles if wanted and wanted in full]
    # 同一部书又有全文又有影印本时，读的是有字的那一本
    typed = [book for book in hits if book.get("charCount")]
    hits = typed or hits
    if len(hits) == 1:
        return hits[0], volume
    candidates = [{"key": book["id"], "title": _name(book), "by": _by(book), "chars": book.get("charCount")} for book in hits[:12]]
    if hits:
        raise ToolValidationError(bilingual(f"「{name}」对得上 {len(hits)} 本书，用 key 指定一本：{'、'.join(one['title'] + ' ' + one['key'] for one in candidates)}。",
                                            f"\"{name}\" matches {len(hits)} books; pass one key: {', '.join(one['key'] for one in candidates)}."),
                                  code="knowledge.classics_ambiguous_book", details={"key": text, "candidates": candidates})
    raise ToolValidationError(bilingual(f"典籍库里没有「{name}」：用 horosa_knowledge_search（domain=\"classics\"）按书名或词查，全部书目见 horosa_knowledge_registry（domain=\"classics\"）。",
                                        f"The classics library has no \"{name}\": search it with horosa_knowledge_search (domain=\"classics\"), "
                                        "or list every book with horosa_knowledge_registry (domain=\"classics\")."),
                              code="knowledge.classics_unknown_book", details={"key": text, "candidates": []})


def _chapter_index(chapters: list[dict[str, Any]], wanted: str, book: dict[str, Any]) -> int:
    if re.fullmatch(r"\d+", wanted) and any(int(row.get("idx", -1)) == int(wanted) for row in chapters):
        return int(wanted)
    name = fold(wanted)
    hits = [row for row in chapters if fold(row.get("title")) == name] or [row for row in chapters if name and name in fold(row.get("title"))]
    if len(hits) == 1:
        return int(hits[0]["idx"])
    rows = [{"key": f"{book['id']}/{row.get('idx')}", "title": row.get("title")} for row in (hits or chapters)[:60]]
    raise ToolValidationError(bilingual(f"{_name(book)}没有唯一对得上「{wanted}」的卷：从 details.candidates 里选一个 key。",
                                        f"{_name(book)} has no single volume matching \"{wanted}\": pick a key from details.candidates."),
                              code="knowledge.classics_unknown_chapter", details={"key": wanted, "book": book["id"], "candidates": rows})


def _whole(value: Any, name: str) -> int | None:
    if value in (None, ""):
        return None
    try:
        return max(1, int(value))
    except (TypeError, ValueError) as exc:
        raise ToolValidationError(bilingual("from_line / max_lines 要是整数", "from_line / max_lines must be integers"),
                                  code="knowledge.user_bad_range", details={name: value}) from exc


def _source(detail: dict[str, Any]) -> dict[str, Any]:
    source = detail.get("source") or {}
    return {key: source.get(key) for key in ("name", "url", "license") if source.get(key)}


def _contents(book: dict[str, Any], detail: dict[str, Any]) -> dict[str, Any]:
    """只点了书名：给目录。篇目多的卷只列前几个，读那一卷时有全的。"""
    chapters = detail.get("chapters") or []
    typed = bool(detail.get("charCount"))
    lines = [f"{row.get('title') or '正文'}（{row.get('charCount') or 0} 字）" + ("：" + "、".join(_plain(head.get("t")) for head in (row.get("heads") or [])[:6]) if row.get("heads") else "")
             for row in chapters]
    return {
        "domain": DOMAIN, "category": book.get("category"), "key": book["id"], "title": _name(book),
        "by": _by(book), "edition": detail.get("edition"), "completeness": detail.get("completenessLabel"), "chars": detail.get("charCount"),
        "chapters": [{"key": f"{book['id']}/{row.get('idx')}", "title": row.get("title") or "正文", "chars": row.get("charCount")} for row in chapters] if typed else [],
        "text": "\n".join(lines) if typed else bilingual("这本只有影印本，正文没有录入；原书影像见 text_source.url。", "Scanned pages only, with no typed text; see text_source.url for the images."),
        **({"caveats": detail["caveats"]} if detail.get("caveats") else {}),
        "citation": " · ".join(part for part in (_name(book), _by(book)) if part), "source": "xingque_classics", "text_source": _source(detail), "source_note": source_note(),
    }


def _page_at(blocks: list[dict[str, Any]], upto: int) -> str:
    """第 upto 段开头所在的原书页（四库本页码之类）；没有页码的书是空串。"""
    page = ""
    for index, block in enumerate(blocks[: upto + 1]):
        for at, name in block.get("pb") or []:
            if index < upto or int(at or 0) == 0:
                page = f"{name}"
    return page


def read(call: Call, payload: dict[str, Any]) -> dict[str, Any]:
    """读一卷（按段翻页）或一本书的目录。段号从 1 起，与检索结果的 read.from_line 是同一套。"""
    book, volume = _resolve(call, payload.get("key") or payload.get("category"))
    detail = _fetch(call, "/dianji/book", {"id": book["id"]})
    chapters = detail.get("chapters") or []
    start, wanted = _whole(payload.get("from_line"), "from_line"), _whole(payload.get("max_lines"), "max_lines")
    if not detail.get("charCount") or (not volume and len(chapters) != 1):
        return _contents(book, detail)
    index = _chapter_index(chapters, volume, book) if volume else int(chapters[0]["idx"])
    chapter = _fetch(call, "/dianji/chapter", {"id": book["id"], "idx": index})
    paragraphs = [f"{line}" for line in chapter.get("reading") or []]
    total = len(paragraphs)
    first = min(start or 1, max(total, 1))
    picked: list[str] = []
    used = 0
    for line in paragraphs[first - 1 :]:
        if (wanted and len(picked) >= wanted) or (picked and used + len(line) > READ_MAX_CHARS):
            break
        picked.append(line)
        used += len(line)
    last = first + len(picked) - 1
    name = f"{_name(book)}{chapter.get('title') or ''}"
    blocks = chapter.get("blocks") or []
    page = _page_at(blocks, first - 1)
    heads = [(int(head.get("para") or 0) + 1, _plain(head["t"])) for head in chapter.get("outline") or [] if head.get("t")]
    here = next((title for line, title in reversed(heads) if line <= first), "")
    # 篇目多的卷（三命通會一卷有百余篇）只列当前位置附近的
    near = next((at for at, (line, _) in enumerate(heads) if line >= first), len(heads))
    window = heads[max(0, min(near - 5, len(heads) - OUTLINE_MAX)) :][:OUTLINE_MAX]
    result: dict[str, Any] = {
        "domain": DOMAIN, "category": book.get("category"), "key": f"{book['id']}/{index}", "title": name, "by": _by(book),
        "text": "\n".join(picked), "line_range": f"{first}-{last}", "total_lines": total,
        "citation": " · ".join(part for part in (name, here, _by(book), page) if part),
        "outline": [{"line": line, "title": title} for line, title in window],
        **({"outline_total": len(heads)} if len(heads) > len(window) else {}),
        **({"previous": f"{book['id']}/{chapter['prev']}"} if chapter.get("prev") is not None else {}),
        **({"next": f"{book['id']}/{chapter['next']}"} if chapter.get("next") is not None else {}),
        **({"caveats": detail["caveats"]} if detail.get("caveats") else {}),
        "source": "xingque_classics", "text_source": _source(detail), "source_note": source_note(),
    }
    if last < total:
        result.update(truncated=True, next_from_line=last + 1,
                      hint=bilingual(f"只返回了第 {first}–{last} 段（共 {total} 段）；继续读用 from_line={last + 1}。",
                                     f"Paragraphs {first}–{last} of {total}; continue with from_line={last + 1}."))
    return result


def registry(call: Call) -> dict[str, Any]:
    """全部书目，按门类。有全文的给 key；只有影印本的只列书名。"""
    grouped: dict[str, dict[str, list[Any]]] = {}
    shelf = catalog(call)
    for book in shelf:
        group = grouped.setdefault(f"{book.get('category') or '其他'}", {"books": [], "scans_only": []})
        if book.get("charCount"):
            group["books"].append({"key": book["id"], "title": _name(book), "by": _by(book), "chars": book["charCount"]})
        else:
            group["scans_only"].append(_name(book))
    return {"domain": DOMAIN, "label": LABEL, "count": len(shelf), "readable": sum(1 for book in shelf if book.get("charCount")),
            "categories": [{"name": name, **{key: rows for key, rows in group.items() if rows}} for name, group in grouped.items()],
            "supports": ["search", "read"], "source_note": source_note()}
