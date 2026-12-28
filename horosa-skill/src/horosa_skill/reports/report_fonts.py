"""报告用的字体：找本机中文字体、嵌入、缺字形时的补字链与符号替换。"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from horosa_skill.errors import bilingual
from horosa_skill.textscript import SIMPLIFIED


def _drawing_font_files(script: str) -> dict[str, Any] | None:
    """DOCX 位图要的字体：注册 PDF 用的那一对字体，取回它们的文件路径与子字体序号；拿不到（CID 回退字体）返回 None。"""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.pdfbase.ttfonts import TTFont

    try:
        regular, bold = _register_pdf_fonts(pdfmetrics, UnicodeCIDFont, TTFont, script)
    except RuntimeError:
        return None
    files = {name: getattr(pdfmetrics.getFont(name), "horosa_source", None) for name in (regular, bold)}
    if not all(files.values()):
        return None
    return {"names": (regular, bold), "files": files}


# ── PDF 里的 emoji 与符号────────────────────────────────
# PDF 只能嵌 TrueType 轮廓字体，彩色 emoji（Apple Color Emoji / Segoe UI Emoji 是位图或 COLR）一个都画不出来。此前只把
# U+1F300–1FAFF 一段换成 ▸：✅ ❌ ⚠️ ⭐ 1️⃣ 不在这一段，印成方块；🔴 / 🟢、👍 / 👎 全成 ▸，意思反了也看不出。
# 现在：先去掉不占位的修饰（变体选择符、零宽连接、肤色），键帽数字成圈码，常见的按含义换（不同含义换成不同符号，红绿灯保留颜色）；
# 其余符号由 _wrap_missing_glyphs_chain 按真实字体的 cmap 判：主字体和补字链都画不了才换成 ▸。DOCX 不经这里，原样保留 emoji。
_INVISIBLE_MARKS = frozenset([0xFE0E, 0xFE0F, 0x200D, *range(0x1F3FB, 0x1F400), *range(0xE0020, 0xE0080)])
_KEYCAP = 0x20E3
_KEYCAP_DIGITS = {"0": "⓪", "1": "①", "2": "②", "3": "③", "4": "④", "5": "⑤", "6": "⑥", "7": "⑦", "8": "⑧", "9": "⑨", "#": "#", "*": "*"}
_RED, _ORANGE, _AMBER, _GREEN, _BLUE, _PURPLE, _BROWN = "#c53030", "#dd6b20", "#b7791f", "#2f855a", "#2b6cb0", "#6b46c1", "#8b5a2b"
_PDF_SYMBOLS: dict[str, tuple[str, str | None]] = {
    # 对 / 错
    "✅": ("✓", _GREEN), "✔": ("✓", None), "☑": ("✓", None), "🆗": ("✓", None),
    "❌": ("✗", _RED), "❎": ("✗", None), "✖": ("✗", None), "🚫": ("✗", _RED), "⛔": ("✗", _RED),
    # 星 / 提示
    "⭐": ("★", _AMBER), "🌟": ("★", _AMBER), "✨": ("✦", _AMBER), "💫": ("✦", None),
    "❗": ("!", _RED), "❕": ("!", None), "‼": ("!!", _RED), "❓": ("?", None), "❔": ("?", None), "⁉": ("!?", None),
    "💡": ("◆", _AMBER), "📌": ("▸", None), "📍": ("▸", None), "👉": ("▸", None), "🔹": ("◆", _BLUE), "🔸": ("◆", _ORANGE),
    "🔺": ("▲", _RED), "🔻": ("▼", _RED), "📈": ("↗", _GREEN), "📉": ("↘", _RED),
    "👍": ("⊕", _GREEN), "👎": ("⊖", _RED),
    # 方向
    "➡": ("→", None), "⬅": ("←", None), "⬆": ("↑", None), "⬇": ("↓", None), "↗": ("↗", None), "↘": ("↘", None),
    "🔄": ("⟳", None), "🔁": ("⟳", None),
    # 红绿灯：同一个圆点，颜色不同（意思不同就印得不同）
    "🔴": ("●", _RED), "🟠": ("●", _ORANGE), "🟡": ("●", _AMBER), "🟢": ("●", _GREEN), "🔵": ("●", _BLUE),
    "🟣": ("●", _PURPLE), "🟤": ("●", _BROWN), "⚫": ("●", None), "⚪": ("○", None),
    "🟥": ("■", _RED), "🟧": ("■", _ORANGE), "🟨": ("■", _AMBER), "🟩": ("■", _GREEN), "🟦": ("■", _BLUE),
    "🟪": ("■", _PURPLE), "🟫": ("■", _BROWN), "⬛": ("■", None), "⬜": ("□", None),
    "🔟": ("⑩", None),
}


def _pdf_symbols(markup: str) -> str:
    """PDF 段落标记里的 emoji → 画得出的符号（只动标签外的文字）。见上方表的说明。"""
    if markup.isascii():
        return markup
    out: list[str] = []
    in_tag = False
    index, size = 0, len(markup)
    while index < size:
        ch = markup[index]
        if in_tag:
            out.append(ch)
            in_tag = ch != ">"
            index += 1
            continue
        if ch == "<":
            in_tag = True
            out.append(ch)
            index += 1
            continue
        code = ord(ch)
        # 键帽：数字 / # / * + (FE0F) + U+20E3
        if ch in _KEYCAP_DIGITS:
            follow = index + 1
            if follow < size and ord(markup[follow]) == 0xFE0F:
                follow += 1
            if follow < size and ord(markup[follow]) == _KEYCAP:
                out.append(_KEYCAP_DIGITS[ch])
                index = follow + 1
                continue
        if code in _INVISIBLE_MARKS or code == _KEYCAP:
            index += 1
            continue
        mapped = _PDF_SYMBOLS.get(ch)
        if mapped is not None:
            text, color = mapped
            out.append(f'<font color="{color}">{text}</font>' if color else text)
        else:
            out.append(ch)
        index += 1
    return "".join(out)


def _is_symbol(ch: str) -> bool:
    """会被「画不了就换 ▸」的字：符号（So）与 emoji 区。字母、汉字从不换（v0.43 起的规矩：正文文字补不了就原样留）。"""
    import unicodedata

    code = ord(ch)
    return unicodedata.category(ch) == "So" or 0x1F000 <= code <= 0x1FAFF or 0x2600 <= code <= 0x27BF


# 补字字体：系统正文字体（微软雅黑 / 正黑 / 宋体）只收到 CJK 基本区 + 扩展 A，扩展 B 起的古籍字（《灵棋经》《天机》条文里实有 13 个）
# 画出来是方块。Windows 自带的 SimSun-ExtB / MingLiU-ExtB 正好收这些字（2026-10-23 本机实测：13 个里微软雅黑缺 12、SimSun-ExtB 缺 0）。
# 按文字族挑：繁体先用细明体 ExtB（台港字形）。没有任何候选的平台（macOS / Linux 默认装）行为不变。
# 补字链：主字体缺的字按顺序找第一款画得了的。扩展 B 古籍字（Windows SimSun-ExtB / MingLiU-ExtB）在前；
# 其后是符号与拉丁扩展——埃及历转写 ḥ ṭ、梵文转写 ṇ ṃ、卦符 ䷀ ☰、行星符 ♃ ☿、✓ ✗ ⚠ ⟷ ▶（v0.43 评审：110 份里
# 十几份印成方块）。macOS 用 Arial Unicode + Apple Symbols，Windows 用 Segoe UI Symbol + Arial，Linux 用 DejaVu。
_SYMBOL_FALLBACKS = (
    "C:/Windows/Fonts/seguisym.ttf", "C:/Windows/Fonts/arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf", "/System/Library/Fonts/Apple Symbols.ttf",
    "/System/Library/Fonts/Geneva.ttf",  # ȧ ᵢ ₋₂（埃及历 / 巴比伦转写；前两款都缺）
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
)
# macOS 的华文黑体 / 冬青黑体收了一部分扩展 B（𠮷 等；审计 O-17：本机 fc-list :charset=20bb7 有它们，补字链以前没列）。
_MAC_EXT_B = ("/System/Library/Fonts/STHeiti Light.ttc", "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc")
_PDF_GLYPH_FALLBACK_CANDIDATES: dict[str, tuple[str, ...]] = {
    "sc": ("C:/Windows/Fonts/simsunb.ttf", "C:/Windows/Fonts/mingliub.ttc", *_MAC_EXT_B, *_SYMBOL_FALLBACKS),
    "tc": ("C:/Windows/Fonts/mingliub.ttc", "C:/Windows/Fonts/simsunb.ttf", *_MAC_EXT_B, *_SYMBOL_FALLBACKS),
}
_GLYPH_FALLBACK_FROM = 0x80  # ASCII（含标记 <b>、&amp;、href 键）永远不会被包
_SYMBOL_PLACEHOLDERS = ("▸", "•", "·")  # 画不了的符号换成第一个画得出的


# 「画得出」= cmap 指向的不是 0 号字形（.notdef，印出来就是方块）且那个字形有轮廓。reportlab 的 charToGlyph 把指向 0 号、
# 指向空字形的码位也收着：宋体 SC 有 296 个这样的字（藏文、蒙文、彝文…），Windows 的回退字体对 emoji 也可能这样。
# 空白与不占位的字本来就没有轮廓，只要不是 0 号就算。
_BLANK_CATEGORIES = frozenset({"Zs", "Zl", "Zp", "Cc", "Cf", "Mn", "Me"})
_BLANK_CODES = frozenset({0x115F, 0x1160, 0x2800, 0x3164, 0xFFA0})  # 韩文填充符、盲文空格：画出来本就是空的


def _drawable_codes(face: Any) -> frozenset[int]:
    """这款字体真画得出的码位（按字形表核过，不只看 cmap）。按字体对象缓存：同一款字体每份 PDF 都要问。"""
    cached = getattr(face, "_horosa_drawable", None)
    if cached is not None:
        return cached
    import unicodedata

    positions = getattr(face, "glyphPos", None) or []
    drawable: set[int] = set()
    for code, glyph in face.charToGlyph.items():
        if not glyph:
            continue
        outlined = glyph + 1 >= len(positions) or positions[glyph + 1] > positions[glyph]
        if outlined or code in _BLANK_CODES or unicodedata.category(chr(code)) in _BLANK_CATEGORIES:
            drawable.add(code)
    result = frozenset(drawable)
    try:
        face._horosa_drawable = result
    except AttributeError:  # 替身对象不让加属性：不缓存，结果照样对
        pass
    return result


def _wrap_missing_glyphs(markup: str, primary: Any, fallback: Any, fallback_font: str) -> str:
    """单款补字字体的写法（保留给调用方 / 测试）：等价于只有一环的补字链。"""
    return _wrap_missing_glyphs_chain(markup, primary, [(fallback_font, fallback)])


def _wrap_missing_glyphs_chain(markup: str, primary: Any, chain: list[tuple[str, Any]], missing: set[str] | None = None) -> str:
    """把主字体画不了的字按补字链找第一款画得了的字体，同字体的相邻字连成段包进 `<font name=…>`；

    补不了的文字、主字体有的字原样留着（正文文字从不替换）；**符号**（So / emoji 区）主字体与补字链都画不了时换成 ▸
    （v0.50.0，评审 R-02：按真实 cmap 判，不按码位段猜）。标签内不动。primary / 链上的码位集合都只需支持 `in`。
    一个例外照星阙 app（v3.14.0 `rareChars.js`，v3.15.0 扩成 `pdfSafeText` 整条链）：哪款字体都画不出的字换写法——不占位的字不画、
    符号换等价字（˚→°）、兼容分解、去附加符号、希腊字母名、繁体 / 异体换通行写法、罕见字换通行写法或〔拆字说明〕；
    换不了的仍旧原样（reports/rare_chars.py `pdf_fallback`）。
    """
    from horosa_skill.reports import rare_chars

    out: list[str] = []
    run: list[str] = []
    run_font: str | None = None
    in_tag = False

    def flush() -> None:
        nonlocal run, run_font
        if run:
            out.append(f'<font name="{run_font}">{"".join(run)}</font>')
        run, run_font = [], None

    def drawable(code: int) -> bool:
        return code in primary or any(code in covered for _, covered in chain)

    placeholder = next((c for c in _SYMBOL_PLACEHOLDERS if drawable(ord(c))), "")
    pending: list[str] = []  # 罕见字的回退写法：逐字接着走下面同一套补字
    source = iter(rare_chars.keep_name_only(markup, drawable))
    while True:
        ch = pending.pop(0) if pending else next(source, "")
        if not ch:
            break
        code = ord(ch)
        if in_tag or ch == "<":
            flush()
            out.append(ch)
            in_tag = ch != ">"
            continue
        if code >= _GLYPH_FALLBACK_FROM and not drawable(code):
            # 整条补字链都画不了：照上游 v3.15.0 pdfSafeText 换写法（"" = 不占位的字直接不画；None = 没写法，往下照旧）
            replacement = rare_chars.pdf_fallback(ch, drawable)
            if replacement is not None:
                pending = list(replacement) + pending
                continue
        if code >= _GLYPH_FALLBACK_FROM and not drawable(code) and _is_symbol(ch):
            ch = placeholder
            if not ch:
                continue
            code = ord(ch)
        font = None
        if code >= _GLYPH_FALLBACK_FROM and code not in primary:
            font = next((name for name, covered in chain if code in covered), None)
            if font is None and missing is not None and not _is_blank(code):
                missing.add(ch)   # 哪款字体都画不出：印出来是空白 / 方块
        if font is None:
            flush()
            out.append(ch)
            continue
        if font != run_font:
            flush()
            run_font = font
        run.append(ch)
    flush()
    return "".join(out)


def _is_blank(code: int) -> bool:
    import unicodedata

    return code in _BLANK_CODES or unicodedata.category(chr(code)) in _BLANK_CATEGORIES


class _GlyphPatcher:
    """给 Paragraph 标记补字的函数；顺手记下哪些字哪款字体都画不出（`missing`）。"""

    def __init__(self, drawable: Any, chain: list[tuple[str, Any]]) -> None:
        self.drawable, self.chain, self.missing = drawable, chain, set()

    def __call__(self, markup: str) -> str:
        return _wrap_missing_glyphs_chain(markup, self.drawable, self.chain, self.missing)


class _AllOf:
    """几份覆盖都含这个码位（`in`）。"""

    __slots__ = ("parts",)

    def __init__(self, *parts: Any) -> None:
        self.parts = parts

    def __contains__(self, code: object) -> bool:
        return all(code in part for part in self.parts)


class _EncodableCoverage:
    """CID 字体的「能画哪些字」：码位能用该字符集合对应的国标编码编出来（`code in coverage`，与 TTF 的 cmap 集合同用法）。"""

    __slots__ = ("codec",)

    def __init__(self, codec: str) -> None:
        self.codec = codec

    def __contains__(self, code: object) -> bool:
        try:
            chr(code).encode(self.codec)  # type: ignore[arg-type]
        except (TypeError, ValueError):  # UnicodeEncodeError 是 ValueError；代理码位 / 非整数同样「画不了」
            return False
        return True


# reportlab 自带的两款 CID 字体（本机没有中文 TrueType 时的回退，CI 的 ubuntu 就是）不嵌入、也不带 cmap，
# face 上没有 charToGlyph。它们的字符集合 Adobe-GB1 / Adobe-CNS1 是照 GBK（GB 18030）/ 大五码 + HKSCS 收字的：
# 用对应编码编得出来 = 阅读器有字形。此前这一支直接「不补字」，✓ ☯ 🎉 这类符号原样进 PDF，印成方块或乱码（v0.50.0-dev，CI Linux 红）。
_CID_FONT_CHARSETS = {"STSong-Light": "gbk", "MSung-Light": "big5hkscs"}


def _font_coverage(font: Any) -> Any | None:
    """字体画得出的码位（支持 `in`）：TrueType 用真实 cmap；reportlab 自带 CID 字体按字符集合；都不是返回 None。"""
    face = getattr(font, "face", None)
    if getattr(face, "charToGlyph", None) is not None:
        return _drawable_codes(face)  # 按字形表核过（指向 .notdef / 空字形的码位不算）
    codec = _CID_FONT_CHARSETS.get(str(getattr(font, "fontName", "")))
    return _EncodableCoverage(codec) if codec else None


def _pdf_glyph_fallback(pdfmetrics: Any, TTFont: Any, font_name: str, bold_font_name: str, script: str) -> Any:
    """返回给 Paragraph 标记补字的函数；量不出主字体能画哪些字时返回原样函数。"""
    identity = lambda markup: markup  # noqa: E731
    try:
        primary = _font_coverage(pdfmetrics.getFont(font_name))
        bold = primary if bold_font_name == font_name else _font_coverage(pdfmetrics.getFont(bold_font_name))
    except Exception:  # noqa: BLE001 - 字体没注册：不补字（探针，原样即答案）
        return identity
    if primary is None or bold is None:
        return identity
    kind = "sc" if script == SIMPLIFIED else "tc"
    # 常规体与粗体都有的字才不需要补（CID 回退时两者是同一款）
    drawable = primary if bold is primary else (primary & bold if isinstance(primary, frozenset) and isinstance(bold, frozenset)
                                                else _AllOf(primary, bold))
    chain: list[tuple[str, Any]] = []
    for index, path in enumerate(_PDF_GLYPH_FALLBACK_CANDIDATES[kind]):
        font = _load_ttf(TTFont, f"HorosaGlyph{kind.upper()}{index}", path, None)
        if font is None:
            continue
        pdfmetrics.registerFont(font)
        # `<b>` 里的补字段同样落在补字字体上（它没有粗体），否则 reportlab 找不到该族的粗体映射直接抛错。
        pdfmetrics.registerFontFamily(font.fontName, normal=font.fontName, bold=font.fontName,
                                      italic=font.fontName, boldItalic=font.fontName)
        chain.append((font.fontName, _drawable_codes(font.face)))
    # 没有补字字体时也要过一遍：画不了的符号照样换掉（文字仍原样，逐字节不变）
    return _GlyphPatcher(drawable, chain)


# PDF 字体候选：(常规体路径, 常规体字面名, 粗体路径, 粗体字面名)。字面名 None = 取第 0 号子字体。
# 正文用常规体、标题与 **强调** 用粗体。
# TTC 里的子字体顺序随系统版本会变，所以按字面名找，不写死序号。
_PDF_FONT_CANDIDATES: dict[str, list[tuple[str, tuple[str, ...] | None, str | None, tuple[str, ...] | None]]] = {
    "sc": [
        ("C:/Windows/Fonts/msyh.ttc", None, "C:/Windows/Fonts/msyhbd.ttc", None),
        ("C:/Windows/Fonts/msyh.ttf", None, "C:/Windows/Fonts/msyhbd.ttf", None),
        ("C:/Windows/Fonts/simhei.ttf", None, None, None),
        ("C:/Windows/Fonts/simsun.ttc", None, None, None),
        ("/System/Library/Fonts/Supplemental/Songti.ttc", ("STSongti-SC-Regular", "STSongti-SC-Light"),
         "/System/Library/Fonts/Supplemental/Songti.ttc", ("STSongti-SC-Bold", "STSongti-SC-Black")),
        ("/System/Library/Fonts/STHeiti Light.ttc", ("STHeitiSC-Light",),
         "/System/Library/Fonts/STHeiti Medium.ttc", ("STHeitiSC-Medium",)),
        ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", None, None, None),
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", ("NotoSansCJKsc-Regular",),
         "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", ("NotoSansCJKsc-Bold",)),
        ("/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc", ("NotoSansCJKsc-Regular",),
         "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc", ("NotoSansCJKsc-Bold",)),
    ],
    "tc": [
        ("C:/Windows/Fonts/msjh.ttc", None, "C:/Windows/Fonts/msjhbd.ttc", None),
        ("C:/Windows/Fonts/msjh.ttf", None, "C:/Windows/Fonts/msjhbd.ttf", None),
        ("C:/Windows/Fonts/mingliu.ttc", None, None, None),
        ("/System/Library/Fonts/Supplemental/Songti.ttc", ("STSongti-TC-Regular", "STSongti-TC-Light"),
         "/System/Library/Fonts/Supplemental/Songti.ttc", ("STSongti-TC-Bold",)),
        ("/System/Library/Fonts/STHeiti Light.ttc", ("STHeitiTC-Light",),
         "/System/Library/Fonts/STHeiti Medium.ttc", ("STHeitiTC-Medium",)),
        ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", None, None, None),
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", ("NotoSansCJKtc-Regular", "NotoSansCJKhk-Regular"),
         "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", ("NotoSansCJKtc-Bold", "NotoSansCJKhk-Bold")),
        ("/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc", ("NotoSansCJKtc-Regular", "NotoSansCJKhk-Regular"),
         "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc", ("NotoSansCJKtc-Bold", "NotoSansCJKhk-Bold")),
    ],
}


# 字体集的「字面名 → 序号」表。枚举要把 .ttc 里每个子字体都解析一遍（Songti.ttc 约 0.3 秒），一份 PDF 要查好几次，
# 长命的 MCP server 每份报告都重来，占了渲染约七成的时间。键带 mtime / 大小：系统更新字体后序号可能变，文件变了就重新枚举。
_FACE_NAMES: dict[tuple[str, int, int], dict[str, int]] = {}


def _face_names(TTFont: Any, path: str) -> dict[str, int]:
    stat = os.stat(path)
    key = (path, stat.st_mtime_ns, stat.st_size)
    cached = _FACE_NAMES.get(key)
    if cached is not None:
        return cached
    found: dict[str, int] = {}
    for index in range(32):
        try:
            face = TTFont(f"HorosaProbe{index}", path, subfontIndex=index).face
        except Exception:  # noqa: BLE001 - 越界或 reportlab 读不了这个子字体：探测到此为止（探针，None 即答案）
            break
        name = face.name.decode("utf-8", "replace") if isinstance(face.name, bytes) else str(face.name)
        found.setdefault(name, index)
    if found:  # 一个子字体都读不出来时不记：可能只是这一次读失败
        _FACE_NAMES[key] = found
    return found


def _face_index(TTFont: Any, path: str, names: tuple[str, ...] | None) -> int | None:
    """TTC 里按字面名（按偏好顺序）找子字体序号；names 为 None 取 0；找不到返回 None。"""
    if names is None or not path.lower().endswith(".ttc"):
        return 0
    found = _face_names(TTFont, path)
    return next((found[n] for n in names if n in found), None)


# 解析好的 TTFont，按注册名 + 文件 mtime / 大小缓存。一份 PDF 要载常规体、粗体和补字字体，Windows 上这几款都是
# 十几 MB 的雅黑 / 宋体 ExtB，每款解析约 0.15 秒；同名再注册 reportlab 本来就丢掉新对象，所以重解析纯属白费
# （v0.48.0 Windows 原生复验：110 份 PDF 解析了 728 次、106 秒）。
_TTF_CACHE: dict[tuple[Any, str, int, int], Any] = {}

# reportlab（4.4.10 仍如此）的 ToUnicode CMap 把码位写成 `<%04X>`：基本平面以外的字（扩展 B 生僻字、Segoe UI Symbol 画的 emoji）
# 写成 5 位十六进制，不是合法的 UTF-16BE——PDF 照样显示，复制 / 检索 / 读屏拿到的是乱码（pypdf 报 Odd-length string）。
# 只改写这些条目为代理对；基本平面的条目逐字节不变（v0.50.2-dev Windows 原生复验）。
_ASTRAL_CMAP_ENTRY = re.compile(r"^(<[0-9A-F]{2}>) <([0-9A-F]{5,6})>$", re.M)


def _patch_to_unicode_cmap() -> None:
    from reportlab.pdfbase import ttfonts

    upstream = ttfonts.makeToUnicodeCMap
    if getattr(upstream, "horosa_utf16", False):
        return

    def make_to_unicode_cmap(fontname: str, subset: list[int]) -> str:
        return _ASTRAL_CMAP_ENTRY.sub(
            lambda match: f"{match.group(1)} <{chr(int(match.group(2), 16)).encode('utf-16-be').hex().upper()}>",
            upstream(fontname, subset))

    make_to_unicode_cmap.horosa_utf16 = True  # type: ignore[attr-defined]
    ttfonts.makeToUnicodeCMap = make_to_unicode_cmap


def _load_ttf(TTFont: Any, prefix: str, path: str, names: tuple[str, ...] | None) -> Any | None:
    """注册名 = 前缀 + 字体文件身份（路径 + 子字体序号）的短摘要。reportlab 的 registerFont 对 TrueType **只认第一次**：
    同名再注册静默忽略、getFont 仍回旧字体。此前注册名只看候选表序号（HorosaSC0…），候选表一变（测试钉字体、
    或 Windows 上序号 0 恰是真字体）就拿回别的文件——v0.48.0 windows-smoke 因此两条红。"""
    _patch_to_unicode_cmap()  # 所有嵌进 PDF 的 TrueType 都从这里载入
    if not Path(path).exists():
        return None
    index = _face_index(TTFont, path, names)
    if index is None:
        return None
    import hashlib

    font_name = f"{prefix}-{hashlib.sha1(f'{Path(path).resolve()}|{index}'.encode('utf-8')).hexdigest()[:10]}"
    stat = os.stat(path)
    key = (TTFont, font_name, stat.st_mtime_ns, stat.st_size)  # 带上类：测试会换成替身类
    cached = _TTF_CACHE.get(key)
    if cached is not None:
        return cached
    try:
        font = TTFont(font_name, path, subfontIndex=index) if path.lower().endswith(".ttc") else TTFont(font_name, path)
    except Exception:  # noqa: BLE001 - 这一款载不了就换下一款（探针，None 即答案）
        return None
    font.horosa_source = (path, index)  # DOCX 的星盘位图（figures.drawing_to_png）用同一款字体文件
    _TTF_CACHE[key] = font
    return font


def _register_pdf_fonts(pdfmetrics: Any, UnicodeCIDFont: Any, TTFont: Any, script: str = SIMPLIFIED) -> tuple[str, str]:
    """返回 (正文字体, 粗体字体) 并登记字体族（<b> 才能真的变粗）。繁体只选繁体字形字体（简体字体缺上千个繁体字）。"""
    kind = "sc" if script == SIMPLIFIED else "tc"
    for index, (regular_path, regular_names, bold_path, bold_names) in enumerate(_PDF_FONT_CANDIDATES[kind]):
        regular = _load_ttf(TTFont, f"Horosa{kind.upper()}{index}", regular_path, regular_names)
        if regular is None:
            continue
        pdfmetrics.registerFont(regular)
        bold_name = regular.fontName
        if bold_path:
            bold = _load_ttf(TTFont, f"Horosa{kind.upper()}{index}B", bold_path, bold_names)
            if bold is not None:
                pdfmetrics.registerFont(bold)
                bold_name = bold.fontName
        pdfmetrics.registerFontFamily(regular.fontName, normal=regular.fontName, bold=bold_name,
                                      italic=regular.fontName, boldItalic=bold_name)
        return regular.fontName, bold_name
    fallback = "STSong-Light" if kind == "sc" else "MSung-Light"  # reportlab 自带 CID 字体（Adobe-GB1 / Adobe-CNS1）
    try:
        pdfmetrics.registerFont(UnicodeCIDFont(fallback))
        return fallback, fallback
    except Exception as exc:  # noqa: BLE001 - reportlab raises various errors for a missing CID resource
        # 此前静默退到 Helvetica——它画不了中文，结果是一份整页方块却标着 format: pdf 的「成功」报告。
        # 抛出去交给 render_report：降级成全文 TXT，并在 degrade_reason 里写清原因。
        raise RuntimeError(
            bilingual(
                f"PDF 注册不到任何能显示中文的字体（{fallback} 不可用）。",
                f"No CJK-capable font could be registered for the PDF ({fallback} unavailable).",
            )
        ) from exc
