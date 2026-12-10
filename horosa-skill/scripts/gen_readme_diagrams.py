#!/usr/bin/env python3
"""Render the README diagrams (`docs/assets/readme/*.svg`) from the registry, so the numbers they print never drift.

Five figures, each in a light and a dark theme:

    hero · techniques · repo      ×   zh / en   ×   light / dark   (`{fig}-{lang}-{theme}.svg`)
    architecture · flow           ×   bilingual ×   light / dark   (`{fig}-{theme}.svg`, shared by both READMEs)

The two bilingual figures (English first, Chinese under it) are drawn by `readme_dd.py` in the diagram-design grammar
(github.com/cathrynlavery/diagram-design); the other three keep this file's own glass style.
The READMEs show them through `<picture>` (GitHub swaps the dark file in when the reader's theme is dark).
Every number drawn — technique count, MCP surface size, client count, knowledge domains, per-family counts — is
read here from the same sources `verify_docs_sync.py` locks the prose to; the per-family counts come from the zh
README's own technique tables (their headers are already locked to their rows by `check_group_headers`).

Brand: the official Horosa (星阙) app icon — `docs/assets/brand/horosa-icon-{256,96}.png`, resized from the
open-source tree's `Horosa_Desktop_Installer/web/horosa-icon.png` — is embedded as a data URI (an SVG shown through
`<img>` may not load anything external). The palette follows the icon: obsidian, ivory and a warm gold glow.

    uv run python scripts/gen_readme_diagrams.py           # (re)write the SVGs
    uv run python scripts/gen_readme_diagrams.py --check   # exit 1 when a committed SVG differs from the render

The SVGs are build output: edit this file, never the SVGs. `verify_docs_sync.check_readme_diagrams_generated`
fails CI when they drift (e.g. a technique was added and nobody re-rendered).
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
PKG = ROOT / "horosa-skill"
OUT_REL = "docs/assets/readme"
OUT = ROOT / OUT_REL
BRAND_REL = "docs/assets/brand"

FIGURES = ("hero", "architecture", "flow", "techniques", "repo")
BILINGUAL = ("architecture", "flow")  # one file per theme, English + Chinese on the same figure (readme_dd.py)
LANGS = ("zh", "en")
THEME_NAMES = ("light", "dark")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import readme_dd  # sibling module: the diagram-design figures


def svg_name(fig: str, lang: str, theme: str) -> str:
    """File name a README shows for `fig` in its language and theme (bilingual figures ignore `lang`)."""
    return f"{fig}-{theme}.svg" if fig in BILINGUAL else f"{fig}-{lang}-{theme}.svg"

SANS = (
    "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', "
    "'Noto Sans CJK SC', 'Noto Sans SC', Helvetica, Arial, sans-serif"
)
MONO = "ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
SERIF = "'Songti SC', STSong, 'Noto Serif CJK SC', 'Noto Serif SC', 'Source Han Serif SC', SimSun, serif"

# Obsidian / ivory / warm gold (the icon), with low-saturation accents so eight families stay distinguishable
# without turning into a rainbow.
THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "name": "dark",
        "bg0": "#0A0A0A", "bg1": "#141210", "card": "#1A1917", "cardb": "#121110", "line": "#2D2A26", "line2": "#201E1B",
        "text": "#F5F0E6", "sub": "#BEB6A9", "muted": "#7F786E", "on": "#0C0B0E",
        "gold": "#E8C486", "gold2": "#FAEAC6", "golddeep": "#A87C38",
        "teal": "#8DC5B6", "violet": "#B8A8E6", "rose": "#E6A291", "blue": "#9DB6D8",
        "green": "#AFC68E", "orange": "#E3AB6E", "slate": "#A8A29A",
        "glow": "0.30", "shadow": "0.55", "grid": "0.55", "star": "#FFF6E4", "hi": "0.07",
    },
    "light": {
        "name": "light",
        "bg0": "#FFFFFF", "bg1": "#F6F1E7", "card": "#FFFFFF", "cardb": "#FAF7F1", "line": "#E4DCCD", "line2": "#EEE8DD",
        "text": "#15130F", "sub": "#4F483F", "muted": "#8A8276", "on": "#FFFFFF",
        "gold": "#9A6A1E", "gold2": "#C79A4E", "golddeep": "#7A5114",
        "teal": "#3E7C6F", "violet": "#6A56AE", "rose": "#AE5845", "blue": "#3F658E",
        "green": "#5E7A39", "orange": "#AD6923", "slate": "#6F695F",
        "glow": "0.22", "shadow": "0.10", "grid": "0.75", "star": "#B98A3E", "hi": "0",
    },
}

# key, probe tool (locates the family's table in README.md), zh name, en name, zh examples, en examples, accent
FAMILIES: tuple[tuple[str, str, str, str, str, str, str], ...] = (
    ("natal", "chart", "西洋 · 本命与派生盘", "Western · natal & derived",
     "标准星盘 · 印度盘 · 七政四余 · 合盘 · 汉堡学派", "natal · Vedic · Qi Zheng · synastry · Uranian", "gold"),
    ("predict", "solarreturn", "西洋 · 推运 / 返照 / 时运", "Western · predictive",
     "主限 · 黄道释放 · 法达 · 返照 · 占星地图", "directions · ZR · firdaria · returns · ACG", "orange"),
    ("divination", "horary", "西洋占卜 · 卜卦 / 择日", "Horary & elections",
     "卜卦 · 择日 · 天星 / 奇门 / 黄历 / 八字等择时", "horary · electional · Qi Men / almanac / BaZi searches", "rose"),
    ("sanshi", "qimen", "中文术数主干 · 三式合一", "Chinese core · Three Styles",
     "八字 · 紫微 · 大六壬 · 奇门 · 太乙 · 金口诀", "BaZi · Zi Wei · Liu Ren · Qi Men · Tai Yi · Jin Kou", "violet"),
    ("local", "sixyao", "本地术数 · 数算 · 占卜", "Numerology & divination",
     "六爻 · 河洛理数 · 塔罗 · 天文地占 · 小六壬", "Liu Yao · He Luo · tarot · geomancy · Xiao Liu Ren", "blue"),
    ("shenshu", "tieban", "神数 · 全 14 路", "Shen Shu · all 14 systems",
     "铁板 · 邵子 · 皇极经世 · 太玄 · 演禽", "Tie Ban · Shao Zi · Huang Ji · Tai Xuan · Yan Qin", "teal"),
    ("calendar", "huangli", "节气 / 农历 / 黄历", "Calendar & almanac",
     "节气 · 农历换算 · 老黄历 · 通书", "solar terms · lunar date · almanac · Tong Shu", "green"),
    ("protocol", "knowledge_read", "协议 / 知识", "Protocol & knowledge",
     "卦义 · 导出注册表 · 知识库", "hexagram texts · export registry · knowledge", "slate"),
)


# --------------------------------------------------------------------------- facts


def readme_family_counts(tool_ids: set[str]) -> dict[str, int]:
    """Count the technique IDs in each `<summary>` table of README.md; every registry tool must land in exactly one family."""
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    groups: list[set[str]] = []
    current: set[str] | None = None
    for line in text.splitlines():
        if line.startswith("<summary>"):
            current = set()
            groups.append(current)
        elif line.startswith("</details>"):
            current = None
        elif current is not None and line.startswith("|"):
            current.update(t for t in re.findall(r"`([^`]+)`", line) if t in tool_ids)
    counts: dict[str, int] = {}
    covered: set[str] = set()
    for key, probe, *_ in FAMILIES:
        hits = [g for g in groups if probe in g]
        if len(hits) != 1:
            raise SystemExit(f"gen_readme_diagrams: README.md must have exactly one technique table containing `{probe}` (found {len(hits)})")
        counts[key] = len(hits[0])
        covered |= hits[0]
    if covered != tool_ids or sum(counts.values()) != len(tool_ids):
        missing = sorted(tool_ids - covered)
        raise SystemExit(
            "gen_readme_diagrams: README.md technique tables do not partition the registry "
            f"(sum {sum(counts.values())} vs {len(tool_ids)}; missing: {', '.join(missing) or '—'})"
        )
    return counts


def collect_facts() -> dict:
    sys.path.insert(0, str(PKG / "src"))
    from horosa_skill.client_config.locations import _CLIENT_NAMES
    from horosa_skill.engine.registry import TOOL_DEFINITIONS
    from horosa_skill.knowledge.store import load_knowledge_bundles

    budget = json.loads((PKG / "contracts" / "mcp_list_budget.json").read_text(encoding="utf-8"))
    tool_ids = set(TOOL_DEFINITIONS)
    return {
        "tools": len(tool_ids),
        "full": int(budget["full_tools"]),
        "compact": int(budget["compact_tools"]),
        "clients": len(_CLIENT_NAMES),
        "domains": len(load_knowledge_bundles()),
        "families": readme_family_counts(tool_ids),
    }


def icon_uri(size: int) -> str:
    data = (ROOT / BRAND_REL / f"horosa-icon-{size}.png").read_bytes()
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


# --------------------------------------------------------------------------- svg primitives


def n(v: float) -> str:
    """Stable number formatting: one decimal, no trailing `.0`."""
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def tw(s: str, size: float, mono: bool = False) -> float:
    """Rough rendered width — CJK full-width, Latin by class. Good enough to size chips with padding to spare."""
    w = 0.0
    for ch in s:
        o = ord(ch)
        if o >= 0x2E80 or ch in "，。：；（）「」、":
            w += 1.0
        elif mono:
            w += 0.61
        elif ch in "il.,:;'|!·()[]/":
            w += 0.32
        elif ch == " ":
            w += 0.28
        elif ch.isupper() or ch in "mwMW":
            w += 0.68
        else:
            w += 0.56
    return w * size


class Svg:
    def __init__(self, w: int, h: int, t: dict[str, str], title: str, desc: str) -> None:
        self.w, self.h, self.t = w, h, t
        self.title, self.desc = title, desc
        self.defs: list[str] = []
        self.body: list[str] = []
        self.glow_spots: list[tuple[float, float, float, str]] = [(0.12, 0.0, 0.55, "gold")]

    def add(self, s: str) -> None:
        self.body.append(s)

    def text(self, x: float, y: float, s: str, *, size: float, fill: str, weight: int = 400, anchor: str = "start",
             family: str = "sans", spacing: float = 0, opacity: float = 1) -> None:
        attrs = [f'x="{n(x)}"', f'y="{n(y)}"', f'font-size="{n(size)}"', f'fill="{fill}"']
        if weight != 400:
            attrs.append(f'font-weight="{weight}"')
        if anchor != "start":
            attrs.append(f'text-anchor="{anchor}"')
        if family != "sans":
            attrs.append(f'class="{family}"')
        if spacing:
            attrs.append(f'letter-spacing="{n(spacing)}"')
        if opacity != 1:
            attrs.append(f'opacity="{opacity:.2f}"')
        self.add(f"<text {' '.join(attrs)}>{escape(s)}</text>")

    def rect(self, x: float, y: float, w: float, h: float, *, rx: float = 0, fill: str = "none", stroke: str = "none",
             sw: float = 1, opacity: float = 1, extra: str = "") -> None:
        attrs = f'x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}"'
        if rx:
            attrs += f' rx="{n(rx)}"'
        attrs += f' fill="{fill}"'
        if stroke != "none":
            attrs += f' stroke="{stroke}" stroke-width="{n(sw)}"'
        if opacity != 1:
            attrs += f' opacity="{opacity:.2f}"'
        self.add(f"<rect {attrs}{extra}/>")

    def line(self, x1: float, y1: float, x2: float, y2: float, *, stroke: str, sw: float = 1, opacity: float = 1,
             extra: str = "") -> None:
        op = f' opacity="{opacity:.2f}"' if opacity != 1 else ""
        self.add(f'<line x1="{n(x1)}" y1="{n(y1)}" x2="{n(x2)}" y2="{n(y2)}" stroke="{stroke}" stroke-width="{n(sw)}"{op}{extra}/>')

    def circle(self, cx: float, cy: float, r: float, *, fill: str = "none", stroke: str = "none", sw: float = 1,
               opacity: float = 1, extra: str = "") -> None:
        attrs = f'cx="{n(cx)}" cy="{n(cy)}" r="{n(r)}" fill="{fill}"'
        if stroke != "none":
            attrs += f' stroke="{stroke}" stroke-width="{n(sw)}"'
        if opacity != 1:
            attrs += f' opacity="{opacity:.2f}"'
        self.add(f"<circle {attrs}{extra}/>")

    def render(self) -> str:
        t = self.t
        head = (
            f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {self.w} {self.h}" '
            f'width="{self.w}" height="{self.h}" role="img" aria-labelledby="title desc">\n'
            f"<title id=\"title\">{escape(self.title)}</title>\n<desc id=\"desc\">{escape(self.desc)}</desc>\n"
            f"<!-- Generated by horosa-skill/scripts/gen_readme_diagrams.py — do not edit by hand. -->\n"
            f"<style>text{{font-family:{SANS}}}.mono{{font-family:{MONO}}}.serif{{font-family:{SERIF}}}</style>\n"
        )
        glows = "".join(
            f'<radialGradient id="glow{i}" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="{t[c]}" stop-opacity="{t["glow"]}"/>'
            f'<stop offset="1" stop-color="{t[c]}" stop-opacity="0"/></radialGradient>\n'
            for i, (_x, _y, _r, c) in enumerate(self.glow_spots)
        )
        defs = (
            "<defs>\n"
            f'<linearGradient id="bg" x1="0" y1="0" x2="0.6" y2="1"><stop offset="0" stop-color="{t["bg1"]}"/>'
            f'<stop offset="1" stop-color="{t["bg0"]}"/></linearGradient>\n'
            f'<linearGradient id="card" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{t["card"]}"/>'
            f'<stop offset="1" stop-color="{t["cardb"]}"/></linearGradient>\n'
            f'<linearGradient id="ink" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{t["gold2"]}"/>'
            f'<stop offset="1" stop-color="{t["gold"]}"/></linearGradient>\n'
            f'<linearGradient id="goldEdge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{t["gold"]}"/>'
            f'<stop offset="0.55" stop-color="{t["gold"]}" stop-opacity="0.25"/><stop offset="1" stop-color="{t["gold"]}" stop-opacity="0.75"/></linearGradient>\n'
            f'<linearGradient id="hair" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{self.w}" y2="0">'
            f'<stop offset="0" stop-color="{t["gold"]}" stop-opacity="0"/><stop offset="0.12" stop-color="{t["gold"]}" stop-opacity="0.9"/>'
            f'<stop offset="0.6" stop-color="{t["gold"]}" stop-opacity="0.25"/><stop offset="1" stop-color="{t["gold"]}" stop-opacity="0"/></linearGradient>\n'
            f'<pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="0.9" fill="{t["line"]}"/></pattern>\n'
            f'<radialGradient id="fade" cx="0.5" cy="0.35" r="0.75"><stop offset="0" stop-color="#fff" stop-opacity="1"/>'
            f'<stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>\n'
            f'<mask id="gridMask"><rect width="{self.w}" height="{self.h}" fill="url(#fade)"/></mask>\n'
            f'<filter id="shadow" x="-10%" y="-10%" width="120%" height="140%"><feDropShadow dx="0" dy="8" stdDeviation="12" '
            f'flood-color="#000" flood-opacity="{t["shadow"]}"/></filter>\n'
            f'<filter id="blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="10"/></filter>\n'
            f'<filter id="spark" x="-200%" y="-200%" width="500%" height="500%"><feGaussianBlur stdDeviation="2.2" result="b"/>'
            f'<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>\n'
            f'<marker id="arrow" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">'
            f'<path d="M0,1 L10,5 L0,9 z" fill="{t["muted"]}"/></marker>\n'
            + glows
            + "".join(d + "\n" for d in self.defs)
            + "</defs>\n"
        )
        frame = (
            f'<rect x="0.5" y="0.5" width="{self.w - 1}" height="{self.h - 1}" rx="26" fill="url(#bg)" stroke="{t["line"]}"/>\n'
            + "".join(
                f'<circle cx="{n(x * self.w)}" cy="{n(y * self.h)}" r="{n(r * self.w)}" fill="url(#glow{i})"/>\n'
                for i, (x, y, r, _c) in enumerate(self.glow_spots)
            )
            + f'<rect x="1" y="1" width="{self.w - 2}" height="{self.h - 2}" rx="25" fill="url(#grid)" opacity="{t["grid"]}" mask="url(#gridMask)"/>\n'
        )
        body = "\n".join(self.body)
        if t["name"] == "dark":
            # A drop shadow is invisible on obsidian, and large filtered rects band into colour casts in Chromium.
            body = body.replace(' filter="url(#shadow)"', "")
        return head + defs + frame + body + "\n</svg>\n"


def glass(s: Svg, x: float, y: float, w: float, h: float, *, rx: float = 14, stroke: str | None = None, shadow: bool = True) -> None:
    """A card: soft drop shadow, vertical gradient, hairline border, a faint top highlight (dark theme)."""
    t = s.t
    sh = ' filter="url(#shadow)"' if shadow else ""
    s.rect(x, y, w, h, rx=rx, fill="url(#card)", stroke=stroke or t["line"], extra=sh)
    if float(t["hi"]):
        s.add(f'<path d="M{n(x + rx)} {n(y + 0.8)}H{n(x + w - rx)}" stroke="#FFFFFF" stroke-opacity="{t["hi"]}" stroke-width="1"/>')


def chip(s: Svg, x: float, y: float, label: str, *, size: float = 14, h: float = 32, color: str, pad: float = 15,
         weight: int = 500, mono: bool = False, solid: bool = False) -> float:
    """Draw a pill; return its width."""
    t = s.t
    w = tw(label, size, mono) + 2 * pad
    if solid:
        s.rect(x, y, w, h, rx=h / 2, fill="url(#ink)")
    else:
        s.rect(x, y, w, h, rx=h / 2, fill="url(#card)", stroke=t["line"])
    s.text(x + w / 2, y + h / 2 + size * 0.36, label, size=size, fill=t["on"] if solid else color, weight=weight,
           anchor="middle", family="mono" if mono else "sans")
    return w


def brand_mark(s: Svg, x: float, y: float, size: float) -> None:
    s.add(f'<image x="{n(x)}" y="{n(y)}" width="{n(size)}" height="{n(size)}" href="{icon_uri(96)}"/>')


def header(s: Svg, eyebrow: str, title: str, *, x: float = 48, y: float = 46) -> None:
    t = s.t
    brand_mark(s, x - 4, y - 6, 46)
    s.text(x + 54, y + 12, eyebrow, size=12, fill=t["gold"], weight=600, family="mono", spacing=3)
    s.text(x + 54, y + 40, title, size=24, fill=t["text"], weight=700)
    s.add(f'<path d="M{x} {n(y + 64)}H{s.w - 48}" stroke="url(#hair)" stroke-width="1"/>')


def pulse(s: Svg, path: str, *, dur: float, begin: float = 0, color: str | None = None, r: float = 2.6) -> None:
    """A spark that travels along `path` and fades in/out — the data-flow motif (SMIL; plays inside GitHub's <img>)."""
    c = color or s.t["gold"]
    s.add(
        f'<circle r="{n(r)}" fill="{c}" filter="url(#spark)" opacity="0">'
        f'<animateMotion dur="{n(dur)}s" begin="{n(begin)}s" repeatCount="indefinite" path="{path}"/>'
        f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.15;0.8;1" dur="{n(dur)}s" begin="{n(begin)}s" repeatCount="indefinite"/>'
        "</circle>"
    )


def stars(s: Svg, count: int, box: tuple[float, float, float, float], seed: int, *, max_op: float = 0.7) -> None:
    """Deterministic star field (LCG) — the render must be byte-stable for --check."""
    x0, y0, x1, y1 = box
    state = seed
    out: list[str] = []
    for _ in range(count):
        vals = []
        for _ in range(4):
            state = (1103515245 * state + 12345) % (2**31)
            vals.append(state / 2**31)
        x = x0 + vals[0] * (x1 - x0)
        y = y0 + vals[1] * (y1 - y0)
        r = 0.4 + vals[2] * 1.1
        op = 0.1 + vals[3] * (max_op - 0.1)
        out.append(f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" opacity="{op:.2f}"/>')
    s.add(f'<g fill="{s.t["star"]}">' + "".join(out) + "</g>")


def polar(cx: float, cy: float, r: float, deg: float) -> tuple[float, float]:
    """deg measured clockwise from 12 o'clock."""
    a = math.radians(deg - 90)
    return cx + r * math.cos(a), cy + r * math.sin(a)


# --------------------------------------------------------------------------- figure: hero

BRANCHES = "子丑寅卯辰巳午未申酉戌亥"


def hero_orrery(s: Svg, cx: float, cy: float) -> None:
    """Concentric rings around the official icon: 72 ticks, the twelve branches, 28 lunar-mansion beads, one orbiting body."""
    t = s.t
    s.circle(cx, cy, 175, fill=t["gold"], opacity=0.16 if t["name"] == "dark" else 0.10, extra=' filter="url(#blur)"')
    for r, op, dash in ((236, 0.35, ""), (205, 0.55, ""), (150, 0.4, ' stroke-dasharray="1 7"')):
        s.circle(cx, cy, r, stroke=t["gold"], sw=1, opacity=op, extra=dash)
    ticks = []
    for i in range(72):
        deg = i * 5
        length = 12 if i % 6 == 0 else 5
        x1, y1 = polar(cx, cy, 205, deg)
        x2, y2 = polar(cx, cy, 205 + length, deg)
        ticks.append(f"M{n(x1)} {n(y1)}L{n(x2)} {n(y2)}")
    s.add(f'<g><path d="{"".join(ticks)}" stroke="{t["gold"]}" stroke-width="1" opacity="0.6"/>'
          f'<animateTransform attributeName="transform" type="rotate" from="0 {n(cx)} {n(cy)}" to="360 {n(cx)} {n(cy)}" '
          f'dur="240s" repeatCount="indefinite"/></g>')
    for i, ch in enumerate(BRANCHES):
        x, y = polar(cx, cy, 182, i * 30)
        s.text(x, y + 5.5, ch, size=15, fill=t["gold"], anchor="middle", family="serif", opacity=0.85)
    beads = []
    for i in range(28):
        x, y = polar(cx, cy, 150, i * 360 / 28)
        beads.append(f'<circle cx="{n(x)}" cy="{n(y)}" r="{1.9 if i % 7 == 0 else 1.1}"/>')
    s.add(f'<g fill="{t["gold2"]}" opacity="0.7">' + "".join(beads) + "</g>")
    orbit = f"M{n(cx - 236)} {n(cy)}A236 236 0 1 1 {n(cx + 236)} {n(cy)}A236 236 0 1 1 {n(cx - 236)} {n(cy)}"
    s.add(f'<circle r="4.5" fill="{t["gold2"]}" filter="url(#spark)"><animateMotion dur="60s" repeatCount="indefinite" path="{orbit}"/></circle>')
    s.add(f'<image x="{n(cx - 110)}" y="{n(cy - 110)}" width="220" height="220" href="{icon_uri(256)}" filter="url(#shadow)"/>')


def fig_hero(t: dict[str, str], lang: str, f: dict) -> Svg:
    zh = lang == "zh"
    title = f"Horosa Skill — 把星阙 {f['tools']} 个术数 / 占星技法做成任何 AI 都能本地调用的 MCP server 与 CLI" if zh else \
        f"Horosa Skill — {f['tools']} real astrology & metaphysics techniques, callable by any AI on your own machine"
    s = Svg(1280, 460, t, title, "Banner: the official Horosa app icon inside an orrery of the twelve earthly branches, next to the project name and headline numbers.")
    s.glow_spots = [(0.24, 0.5, 0.36, "gold"), (0.95, 0.0, 0.3, "gold")]
    stars(s, 80, (24, 24, 1256, 436), seed=11, max_op=0.6 if t["name"] == "dark" else 0.45)
    hero_orrery(s, 300, 230)

    x0 = 600
    s.text(x0, 112, "HOROSA  ·  星阙", size=14, fill=t["gold"], weight=600, family="mono", spacing=5)
    s.add(f'<text x="{x0 - 4}" y="190" font-size="80" font-weight="700" fill="{t["text"]}" letter-spacing="-2">Horosa '
          f'<tspan fill="url(#ink)">Skill</tspan></text>')
    if zh:
        s.text(x0, 240, f"把星阙 {f['tools']} 个术数 / 占星技法，", size=27, fill=t["text"], weight=600)
        s.text(x0, 278, "做成任何 AI 都能在本机调用的 MCP server 与 CLI。", size=20, fill=t["sub"])
        stats = ((str(f["tools"]), "个真实技法"), (str(f["full"]), "MCP 工具"), (str(f["clients"]), "客户端一条命令接入"), ("100%", "本机计算 · 可断网"))
    else:
        s.text(x0, 240, f"{f['tools']} real astrology & metaphysics techniques —", size=26, fill=t["text"], weight=600)
        s.text(x0, 278, "an MCP server and CLI any AI can call, on your own machine.", size=20, fill=t["sub"])
        stats = ((str(f["tools"]), "real techniques"), (str(f["full"]), "MCP tools"), (str(f["clients"]), "clients, one command"), ("100%", "local · offline"))
    s.add(f'<path d="M{x0} 314H1220" stroke="url(#hair)" stroke-width="1"/>')
    for i, (num, label) in enumerate(stats):
        x = x0 + i * 156
        if i:
            s.line(x - 22, 338, x - 22, 396, stroke=t["line"])
        s.text(x, 372, num, size=40, fill="url(#ink)", weight=600)
        s.text(x, 398, label, size=13.5, fill=t["muted"])
    return s


# --------------------------------------------------------------------------- figure: techniques


def arc_path(cx: float, cy: float, r1: float, r2: float, a0: float, a1: float) -> str:
    large = 1 if a1 - a0 > 180 else 0
    p0, p1 = polar(cx, cy, r2, a0), polar(cx, cy, r2, a1)
    q1, q0 = polar(cx, cy, r1, a1), polar(cx, cy, r1, a0)
    return (f"M{n(p0[0])} {n(p0[1])}A{r2} {r2} 0 {large} 1 {n(p1[0])} {n(p1[1])}"
            f"L{n(q1[0])} {n(q1[1])}A{r1} {r1} 0 {large} 0 {n(q0[0])} {n(q0[1])}Z")


def fig_techniques(t: dict[str, str], lang: str, f: dict) -> Svg:
    zh = lang == "zh"
    fam = f["families"]
    total = sum(fam.values())
    title = f"{total} 个技法的门类分布" if zh else f"The {total} techniques by family"
    desc = "; ".join(f"{(z if zh else e)}: {fam[k]}" for k, _p, z, e, *_ in FAMILIES)
    s = Svg(1000, 600, t, title, desc)
    s.glow_spots = [(0.25, 0.58, 0.32, "gold")]
    header(s, "TECHNIQUES  ·  技法图谱" if zh else "TECHNIQUES", f"{total} 个真实技法，八大门类" if zh else f"{total} real techniques in eight families")
    cx, cy, r1, r2 = 250, 350, 114, 174
    for r, op, dash in ((206, 0.5, ' stroke-dasharray="1 6"'), (188, 0.25, "")):
        s.circle(cx, cy, r, stroke=t["gold"], sw=1, opacity=op, extra=dash)
    ticks = []
    for i in range(72):
        x1, y1 = polar(cx, cy, 188, i * 5)
        x2, y2 = polar(cx, cy, 188 + (7 if i % 6 == 0 else 3), i * 5)
        ticks.append(f"M{n(x1)} {n(y1)}L{n(x2)} {n(y2)}")
    s.add(f'<path d="{"".join(ticks)}" stroke="{t["gold"]}" stroke-width="1" opacity="0.45"/>')
    gap = 1.6
    a = 0.0
    arcs = []
    for key, _probe, _z, _e, _zx, _ex, accent in FAMILIES:
        sweep = fam[key] / total * 360
        arcs.append(f'<path d="{arc_path(cx, cy, r1, r2, a + gap / 2, a + sweep - gap / 2)}" fill="{t[accent]}"/>')
        a += sweep
    s.add('<g filter="url(#shadow)">' + "".join(arcs) + "</g>")
    a = 0.0
    for key, *_rest in FAMILIES:
        sweep = fam[key] / total * 360
        mx, my = polar(cx, cy, (r1 + r2) / 2, a + sweep / 2)
        s.text(mx, my + 5.5, str(fam[key]), size=15.5, fill=t["on"], weight=700, anchor="middle")
        a += sweep
    s.circle(cx, cy, r1 - 12, fill="url(#card)", stroke=t["line"], extra=' filter="url(#shadow)"')
    s.text(cx, cy + 14, str(total), size=60, fill="url(#ink)", weight=700, anchor="middle")
    s.text(cx, cy + 42, "个技法 · 全部离线" if zh else "techniques · offline", size=13.5, fill=t["muted"], anchor="middle")
    brand_mark(s, cx - 15, cy - 72, 30)

    lx, rx, y = 500, 952, 170
    for key, _probe, zname, ename, zex, eex, accent in FAMILIES:
        s.rect(lx, y - 12, 4, 30, rx=2, fill=t[accent])
        s.text(lx + 18, y, zname if zh else ename, size=16, fill=t["text"], weight=600)
        s.text(rx, y + 2, str(fam[key]), size=20, fill=t[accent], weight=600, anchor="end")
        s.text(lx + 18, y + 21, zex if zh else eex, size=12.5, fill=t["muted"])
        s.line(lx + 18, y + 35, rx, y + 35, stroke=t["line2"])
        y += 52
    return s


# --------------------------------------------------------------------------- figure: repo


def fig_repo(t: dict[str, str], lang: str, f: dict) -> Svg:
    zh = lang == "zh"
    rows = (
        (0, "horosa-skill/", "Python 包：MCP server · CLI · 门禁与测试（uv 项目）", "Python package: MCP server · CLI · gates & tests (uv)", "gold"),
        (1, "src/horosa_skill/", "主程序", "the application", ""),
        (2, "surfaces/", "MCP server 与 CLI 两个入口", "the two entry points: MCP server and CLI", ""),
        (2, "service/", "调度 · 各族技法 runner · 合参 · 报告与记忆 API", "dispatch · per-family runners · synthesis · report & memory APIs", ""),
        (2, "engine/", f"{f['tools']} 个技法的注册表 · 路由 · 引擎客户端", f"registry of the {f['tools']} techniques · router · engine clients", ""),
        (2, "agent_guidance/", "澄清闸：哪些设置必须先问用户", "the clarification gate: which settings must be asked", ""),
        (2, "runtime/", "离线 runtime 安装 · doctor · 启停", "offline runtime install · doctor · start / stop", ""),
        (2, "exports/  knowledge/", "导出契约 · 知识库检索", "export contract · knowledge retrieval", ""),
        (2, "memory/  reports/", "SQLite 记忆 · DOCX / PDF / PNG / ICS 报告", "SQLite memory · DOCX / PDF / PNG / ICS reports", ""),
        (1, "horosa-core-js/", "headless JS：aiExport 段结构 · 城市库 · 本地引擎", "headless JS: aiExport sections · city atlas · local engines", ""),
        (1, "contracts/", "机读契约与守卫基线（JSON）", "machine-readable contracts & guard baselines (JSON)", ""),
        (1, "scripts/  tests/", "CI 门禁镜像 · 发版脚本 · 测试", "CI gate mirror · release scripts · tests", ""),
        (0, "skills/horosa-agent/", "给 AI 客户端的行为规则（策略唯一源）", "behaviour rules for AI clients (single policy source)", "violet"),
        (0, "vendor/", "从星阙开源仓单向同步的 runtime 源", "runtime sources synced one-way from the open-source Horosa tree", "orange"),
        (0, "docs/", "架构 · 输入 / 输出契约 · 运维 · 经验台账", "architecture · input / output contracts · operations · lessons", "blue"),
        (0, ".claude-plugin/  plugin.json  mcp.json", "Claude Code 插件与 Agent Plugins 清单", "Claude Code plugin & Agent Plugins manifests", "teal"),
        (0, "server.json", "MCP Registry 元数据", "MCP Registry metadata", "teal"),
    )
    top, row_h = 150, 32
    h = top + len(rows) * row_h + 26
    s = Svg(1000, h, t, "仓库结构" if zh else "Repository layout",
            "; ".join(f"{r[1]} — {r[2] if zh else r[3]}" for r in rows))
    s.glow_spots = [(0.1, 0.2, 0.4, "gold")]
    header(s, "REPOSITORY  ·  仓库结构" if zh else "REPOSITORY",
           "代码与文档在 Git，离线 runtime 走 GitHub Releases" if zh else "Code and docs in Git — the offline runtime ships via GitHub Releases")
    glass(s, 36, top - 26, 928, len(rows) * row_h + 20, rx=18)
    base_x, indent, desc_x = 64, 28, 520
    ys = [top + i * row_h for i in range(len(rows))]
    for i in range(len(rows)):
        if i % 2 == 1:
            s.rect(44, ys[i] - 21, 912, row_h, rx=8, fill=t["gold"], opacity=0.035 if t["name"] == "dark" else 0.045)
    guides: list[str] = []
    for i, (level, *_rest) in enumerate(rows):
        children = []
        for j in range(i + 1, len(rows)):
            if rows[j][0] <= level:
                break
            if rows[j][0] == level + 1:
                children.append(j)
        if not children:
            continue
        vx = base_x + level * indent + 7
        guides.append(f"M{n(vx)} {n(ys[i] + 8)}V{n(ys[children[-1]] - 5)}")
        for j in children:
            guides.append(f"M{n(vx)} {n(ys[j] - 5)}H{n(vx + indent - 12)}")
    s.add(f'<path d="{"".join(guides)}" fill="none" stroke="{t["line"]}" stroke-width="1.2"/>')
    for i, (level, name, zdesc, edesc, accent) in enumerate(rows):
        x, y = base_x + level * indent, ys[i]
        if level == 0:
            s.rect(x - 4, y - 14, 14, 14, rx=4, fill=t[accent], opacity=0.22)
            s.rect(x - 0.5, y - 10.5, 7, 7, rx=2, fill=t[accent])
            nx = x + 18
        else:
            nx = x + 6
        weight = 700 if level == 0 else 500
        color = t["text"] if level < 2 else t["sub"]
        s.text(nx, y, name, size=14.5, fill=color, weight=weight, family="mono")
        end = nx + tw(name, 14.5, mono=True) + 12
        if end < desc_x - 14:
            s.line(end, y - 4, desc_x - 14, y - 4, stroke=t["line"], sw=1, extra=' stroke-dasharray="1 5" stroke-linecap="round"')
        s.text(desc_x, y, zdesc if zh else edesc, size=13.5, fill=t["sub"] if level == 0 else t["muted"])
    return s


# --------------------------------------------------------------------------- driver

RENDERERS = {"hero": fig_hero, "techniques": fig_techniques, "repo": fig_repo}


def render_all(facts: dict | None = None) -> dict[str, str]:
    facts = facts or collect_facts()
    out: dict[str, str] = {}
    for fig in FIGURES:
        for theme in THEME_NAMES:
            if fig in BILINGUAL:
                out[f"{OUT_REL}/{svg_name(fig, '', theme)}"] = readme_dd.FIGURES[fig](theme, facts, f"{fig}-{theme}")
                continue
            for lang in LANGS:
                out[f"{OUT_REL}/{svg_name(fig, lang, theme)}"] = RENDERERS[fig](THEMES[theme], lang, facts).render()
    return out


def drift(rendered: dict[str, str] | None = None) -> list[str]:
    """Repo-relative paths whose committed bytes differ from the render (plus stray SVGs nobody renders)."""
    rendered = rendered or render_all()
    bad = [rel for rel, body in rendered.items()
           if not (ROOT / rel).exists() or (ROOT / rel).read_text(encoding="utf-8") != body]
    if OUT.exists():
        bad += sorted(p.relative_to(ROOT).as_posix() for p in OUT.glob("*.svg") if p.relative_to(ROOT).as_posix() not in rendered)
    return bad


def main() -> None:
    # Windows consoles default to cp1252 / cp936; keep any non-ASCII in the report printable.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="exit 1 when a committed SVG differs from the render")
    args = parser.parse_args()
    rendered = render_all()
    if args.check:
        bad = drift(rendered)
        if bad:
            print("readme-diagrams: out of date — rerun `uv run python scripts/gen_readme_diagrams.py`:\n  " + "\n  ".join(bad))
            raise SystemExit(1)
        print(f"readme-diagrams: {len(rendered)} SVGs up to date")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    for rel, body in rendered.items():
        (ROOT / rel).write_text(body, encoding="utf-8", newline="\n")
    for stray in drift(rendered):
        (ROOT / stray).unlink()
    print(f"readme-diagrams: wrote {len(rendered)} SVGs to {OUT_REL}/")


if __name__ == "__main__":
    main()
