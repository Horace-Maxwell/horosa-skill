#!/usr/bin/env python3
"""把星体符号字体（data/fonts/ywastro.ttf）的字形轮廓导成 SVG 路径表，给交互盘面卡片的查看器用（v0.57.0-dev）。

为什么不直接内联字体：MCP Apps 规范要求宿主在工具没声明 `_meta.ui.csp` 时用最严的缺省 CSP（`default-src 'none'`，
没有 `font-src`），data URI 字体会被拦，星盘上的行星 / 星座符号就回落成普通字母。查看器改为把这个字体的 `<text>`
换成同一字形的 `<path>`，不依赖加载任何字体。

只在维护机上跑（要 fontTools，不进运行依赖）：
    uv run --with fonttools python scripts/gen_mcp_app_glyph_paths.py
字体换了（sha256 变了）而表没重生成，tests/test_mcp_app_cards.py 会红。
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    _reconfigure = getattr(_stream, "reconfigure", None)
    if _reconfigure is not None:
        _reconfigure(encoding="utf-8", errors="replace")

PKG_ROOT = Path(__file__).resolve().parents[1]
FONT = PKG_ROOT / "src" / "horosa_skill" / "data" / "fonts" / "ywastro.ttf"
TARGET = PKG_ROOT / "src" / "horosa_skill" / "data" / "mcp_apps" / "ywastro_paths.json"


def main() -> int:
    try:
        from fontTools.pens.svgPathPen import SVGPathPen
        from fontTools.ttLib import TTFont
    except ImportError:
        print("需要 fontTools：uv run --with fonttools python scripts/gen_mcp_app_glyph_paths.py", file=sys.stderr)
        return 2
    font = TTFont(str(FONT))
    cmap = font.getBestCmap()
    glyph_set = font.getGlyphSet()
    hhea = font["hhea"]
    glyphs: dict[str, dict[str, object]] = {}
    for code in range(0x21, 0x7F):  # 可打印 ASCII：app 用这些字母代表星体、星座、相位
        name = cmap.get(code)
        if name is None:
            continue
        pen = SVGPathPen(glyph_set, lambda value: f"{value:.0f}" if float(value).is_integer() else f"{value:.1f}")
        glyph_set[name].draw(pen)
        path = pen.getCommands()
        if path:
            glyphs[chr(code)] = {"d": path, "adv": glyph_set[name].width}
    table = {
        "_comment": "ywastro.ttf 的字形轮廓（字体单位，y 轴向上），交互盘面卡片查看器用来把这个字体的 <text> 换成 <path>。"
                    "scripts/gen_mcp_app_glyph_paths.py 生成；font_sha256 与随包字体不符时 tests/test_mcp_app_cards.py 红。",
        "font_sha256": hashlib.sha256(FONT.read_bytes()).hexdigest(),
        "units_per_em": font["head"].unitsPerEm,
        "ascent": hhea.ascent,
        "descent": hhea.descent,
        "glyphs": glyphs,
    }
    TARGET.write_text(json.dumps(table, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {TARGET.relative_to(PKG_ROOT)}: {len(glyphs)} glyphs, {TARGET.stat().st_size} B")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
