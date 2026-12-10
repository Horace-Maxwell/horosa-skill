"""README architecture figures in the diagram-design grammar (github.com/cathrynlavery/diagram-design, MIT).

Two bilingual figures — English first, Chinese under it — shared by README.md and README_EN.md. They are imported
by `gen_readme_diagrams.py`, which owns the facts, the output paths and the drift check:

    architecture  — the overview: AI clients → access surfaces → gate → techniques → offline runtime, plus storage
    flow          — the detail: one call inside the process, as a flowchart (two decisions, two early exits)

Grammar kept from diagram-design (SKILL.md, references/type-architecture.md, type-flowchart.md, primitives-core.md,
style-guide.md); its own checkers (`self_check.py`, `verify_geometry.py`) passed on every render when this landed:

- ≤ 9 nodes, ≤ 12 arrows, ≤ 2 accent elements, ≤ 2 italic-serif callouts per figure; legend as a bottom strip.
- Orthogonal connectors only (rounded elbows r=8), arrows painted before boxes, every arrow label on an opaque
  paper mask 8 px from its stroke, fanned attach points, no connector behind a box it does not connect.
- Structural geometry on the 4 px grid; node = paper mask + styled box (rx 6) + rectangular type tag (rx 2) +
  English name (12 px sans 600) + Chinese name (12 px sans) + mono sublabel. Text with Chinese never goes below
  12 px, so labels, eyebrows and the legend use the 12 px sans register with 16 px masks.
- Font source `system`: an SVG shown through `<img>` cannot load web fonts, so every stack falls through to local
  faces (Geist / Instrument Serif first, for viewers who have them).
- Accessible SVG: role="img", aria-labelledby → `<slug>-title` / `<slug>-desc`, `<title>` first.

Skin: Horosa — ivory / obsidian / warm gold, from the app icon (chosen 2026-12-10 over diagram-design's default,
graphite, blueprint and mono-print). Every text token clears 4.5:1 on its paper.
"""

from __future__ import annotations

import unicodedata
from xml.sax.saxutils import escape

SANS = "'Geist', 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', 'Noto Sans SC', system-ui, sans-serif"
MONO = "'Geist Mono', ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, monospace"
SERIF = "'Instrument Serif', 'Songti SC', STSong, 'Noto Serif SC', 'Source Han Serif SC', serif"

# role → colour. `backend` is the backend-node fill (white on light paper, paper-2 on dark).
SKIN: dict[str, dict[str, str]] = {
    "light": {"paper": "#F6F1E7", "backend": "#FFFFFF", "ink": "#15130F", "muted": "#4F483F",
              "soft": "#6B6357", "accent": "#8A5A12", "link": "#3F658E"},
    "dark": {"paper": "#15130F", "backend": "#24201B", "ink": "#F5F0E6", "muted": "#BEB6A9",
             "soft": "#9A9286", "accent": "#E8C486", "link": "#9DB6D8"},
}


def rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha:g})"


def is_wide(ch: str) -> bool:
    return unicodedata.east_asian_width(ch) in ("W", "F")


def has_cjk(s: str) -> bool:
    return any(is_wide(ch) for ch in s)


def text_width(s: str, size: float, *, mono: bool = False, spacing_em: float = 0.0) -> float:
    """diagram-design's width budget: a wide / full-width char costs 1em, anything else 0.60em sans / 0.62em mono."""
    adv = 0.62 if mono else 0.60
    return sum(size if is_wide(ch) else size * adv for ch in s) + size * spacing_em * max(len(s) - 1, 0)


def up4(v: float) -> int:
    return int(-(-v // 4) * 4)


def fmt(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return s if s != "-0" else "0"


class Fig:
    """One diagram: z-order is background → zones → arrows → arrow labels → nodes → callouts → legend."""

    def __init__(self, w: int, h: int, theme: str, slug: str, title: str, desc: str) -> None:
        self.w, self.h, self.theme, self.slug, self.title, self.desc = w, h, theme, slug, title, desc
        self.t = SKIN[theme]
        self.zones: list[str] = []
        self.arrows: list[str] = []
        self.labels: list[str] = []
        self.nodes: list[str] = []
        self.notes: list[str] = []
        self.legend: list[str] = []

    # ---------------------------------------------------------------- treatments

    def treatment(self, kind: str) -> tuple[str, str, str, str]:
        """(fill, stroke, tag stroke, tag text) per style-guide.md § Node type → treatment."""
        t = self.t
        if kind == "focal":
            return rgba(t["accent"], 0.08 if self.theme == "light" else 0.10), t["accent"], rgba(t["accent"], 0.5), t["accent"]
        if kind == "backend":
            return t["backend"], t["ink"], rgba(t["ink"], 0.4), t["ink"]
        if kind == "store":
            return rgba(t["ink"], 0.05), t["muted"], rgba(t["muted"], 0.5), t["muted"]
        if kind == "input":
            return rgba(t["muted"], 0.10), t["soft"], rgba(t["soft"], 0.4), t["soft"]
        return rgba(t["ink"], 0.03), rgba(t["ink"], 0.30), rgba(t["ink"], 0.22), t["soft"]  # external

    # ---------------------------------------------------------------- text

    def text(self, x: float, y: float, s: str, *, size: float, fill: str, family: str = SANS, weight: int = 400,
             anchor: str = "middle", spacing: str = "", italic: bool = False) -> str:
        extra = f' letter-spacing="{spacing}"' if spacing else ""
        if italic:
            extra += ' font-style="italic"'
        if weight != 400:
            extra += f' font-weight="{weight}"'
        return (f'<text x="{fmt(x)}" y="{fmt(y)}" fill="{fill}" font-size="{fmt(size)}" font-family="{family}"'
                f' text-anchor="{anchor}"{extra}>{escape(s)}</text>')

    # ---------------------------------------------------------------- zones

    def zone(self, x: int, y: int, w: int, h: int, label: str) -> None:
        t = self.t
        self.zones.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{rgba(t["ink"], 0.02)}" '
                          f'stroke="{rgba(t["ink"], 0.10)}" stroke-width="0.8"/>')
        mw = up4(text_width(label, 12) + 8)
        self.zones.append(f'<rect x="{x + 12}" y="{y + 4}" width="{mw}" height="16" rx="2" fill="{t["paper"]}"/>')
        self.zones.append(self.text(x + 12 + mw / 2, y + 16, label, size=12, fill=t["soft"], weight=500))

    # ---------------------------------------------------------------- nodes

    def _tag(self, x: float, y: float, tag: str, stroke: str, color: str) -> None:
        tw_ = up4(text_width(tag, 7, mono=True, spacing_em=0.08) + 8)
        self.nodes.append(f'<rect x="{fmt(x)}" y="{fmt(y)}" width="{tw_}" height="12" rx="2" fill="transparent" '
                          f'stroke="{stroke}" stroke-width="0.8"/>')
        self.nodes.append(self.text(x + tw_ / 2, y + 9, tag, size=7, fill=color, family=MONO, spacing="0.08em"))

    def _names(self, cx: float, cy: float, en: str, zh: str, sub: str | None) -> None:
        """English name, Chinese name under it, then the mono sublabel — the block centred on cy."""
        t = self.t
        y_en = cy - (13 if sub else 5)
        self.nodes.append(self.text(cx, y_en, en, size=12, fill=t["ink"], weight=600))
        self.nodes.append(self.text(cx, y_en + 18, zh, size=12, fill=t["ink"]))
        if sub:
            self.nodes.append(self.text(cx, y_en + 33, sub, size=9, fill=t["muted"], family=MONO))

    def _plate(self, shape: str, kind: str) -> None:
        fill, stroke, *_ = self.treatment(kind)
        self.nodes.append(shape.format(fill=self.t["paper"], stroke="none"))
        self.nodes.append(shape.format(fill=fill, stroke=stroke))

    def box(self, x: int, y: int, w: int, h: int, kind: str, tag: str, en: str, zh: str, sub: str | None = None) -> None:
        self._plate(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{{fill}}" stroke="{{stroke}}" stroke-width="1"/>', kind)
        _, _, tag_stroke, tag_color = self.treatment(kind)
        self._tag(x + 8, y + 6, tag, tag_stroke, tag_color)
        self._names(x + w / 2, y + h / 2 + 4, en, zh, sub)

    def oval(self, x: int, y: int, w: int, h: int, kind: str, en: str, zh: str, sub: str | None = None) -> None:
        self._plate(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="20" fill="{{fill}}" stroke="{{stroke}}" stroke-width="1"/>', kind)
        self._names(x + w / 2, y + h / 2, en, zh, sub)

    def diamond(self, cx: int, cy: int, hw: int, hh: int, kind: str, en: str, zh: str, sub: str | None = None) -> None:
        pts = f"{cx},{cy - hh} {cx + hw},{cy} {cx},{cy + hh} {cx - hw},{cy}"
        self._plate(f'<polygon points="{pts}" fill="{{fill}}" stroke="{{stroke}}" stroke-width="1"/>', kind)
        self._names(cx, cy, en, zh, sub)

    # ---------------------------------------------------------------- connectors

    def arrow(self, d: str, *, role: str = "muted", dashed: bool = False) -> None:
        t = self.t
        color = {"muted": t["muted"], "accent": t["accent"], "link": t["link"]}[role]
        marker = {"muted": "arrow", "accent": "arrow-accent", "link": "arrow-link"}[role]
        sw = "1" if dashed else ("1.4" if role == "accent" else "1.2")
        dash = ' stroke-dasharray="4,3"' if dashed else ""
        self.arrows.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"{dash} '
                           f'marker-end="url(#{self.slug}-{marker})"/>')

    @staticmethod
    def mask_size(s: str) -> tuple[int, int]:
        return up4(text_width(s, 12) + 8), 16

    def label_above(self, cx: float, y: float, s: str) -> None:
        """Label over a horizontal segment at height y: mask bottom 8 px above the stroke."""
        self.label(cx, y - 8 - 8, s)

    def label_right(self, x: float, cy: float, s: str) -> None:
        """Label beside a vertical segment at x: mask left edge 8 px right of the stroke."""
        mw, _ = self.mask_size(s)
        self.label(x + 8 + mw / 2, cy, s)

    def label(self, cx: float, cy: float, s: str) -> None:
        """An arrow label centred at (cx, cy) on its own opaque mask (12 px sans register: labels carry Chinese)."""
        t = self.t
        mw, mh = self.mask_size(s)
        self.labels.append(f'<rect x="{fmt(cx - mw / 2)}" y="{fmt(cy - mh / 2)}" width="{mw}" height="{mh}" rx="2" fill="{t["paper"]}"/>')
        self.labels.append(self.text(cx, cy + 4.5, s, size=12, fill=t["soft"], weight=500))

    # ---------------------------------------------------------------- callouts & legend

    def callout(self, lines: list[tuple[float, float, str]], anchor: str, leader: str, dot: tuple[float, float]) -> None:
        t = self.t
        for x, y, s in lines:
            self.notes.append(self.text(x, y, s, size=14, fill=t["ink"], family=SERIF, anchor=anchor, italic=True))
        self.notes.append(f'<path d="{leader}" fill="none" stroke="{rgba(t["ink"], 0.40)}" stroke-width="1" stroke-dasharray="4,3"/>')
        self.notes.append(f'<circle cx="{fmt(dot[0])}" cy="{fmt(dot[1])}" r="2" fill="{t["ink"]}"/>')

    def legend_strip(self, y: int, rows: list[list[tuple[str, str]]]) -> None:
        """rows of (key, text). key = a node treatment, `oval` / `rect` / `diamond`, or an arrow role
        (`a:muted`, `a:accent`, `a:link`, `a:dashed`)."""
        t = self.t
        self.legend.append(f'<line x1="32" y1="{y - 8}" x2="{self.w - 32}" y2="{y - 8}" stroke="{rgba(t["ink"], 0.10)}" stroke-width="0.8"/>')
        self.legend.append(self.text(32, y + 10, "Legend · 图例", size=12, fill=t["muted"], weight=500, anchor="start"))
        for r, items in enumerate(rows):
            x, ky = 32, y + 32 + 24 * r
            for key, s in items:
                if key.startswith("a:"):
                    role = key[2:]
                    color = t["accent"] if role == "accent" else t["link"] if role == "link" else t["muted"]
                    marker = {"accent": "arrow-accent", "link": "arrow-link"}.get(role, "arrow")
                    dash = ' stroke-dasharray="4,3"' if role == "dashed" else ""
                    self.legend.append(f'<line x1="{x}" y1="{ky}" x2="{x + 28}" y2="{ky}" stroke="{color}" '
                                       f'stroke-width="{"1.4" if role == "accent" else "1.2"}"{dash} marker-end="url(#{self.slug}-{marker})"/>')
                    tx = x + 36
                elif key == "diamond":
                    self.legend.append(f'<polygon points="{x + 7},{ky - 7} {x + 14},{ky} {x + 7},{ky + 7} {x},{ky}" fill="none" stroke="{t["ink"]}" stroke-width="1"/>')
                    tx = x + 22
                elif key in ("oval", "rect"):
                    self.legend.append(f'<rect x="{x}" y="{ky - 5}" width="20" height="10" rx="{5 if key == "oval" else 2}" '
                                       f'fill="none" stroke="{t["ink"]}" stroke-width="1"/>')
                    tx = x + 28
                else:
                    fill, stroke, *_ = self.treatment(key)
                    self.legend.append(f'<rect x="{x}" y="{ky - 5}" width="14" height="10" rx="2" fill="{fill}" stroke="{stroke}" stroke-width="1"/>')
                    tx = x + 22
                self.legend.append(self.text(tx, ky + 4, s, size=12, fill=t["muted"], anchor="start"))
                x = int(tx + text_width(s, 12) + 24)

    # ---------------------------------------------------------------- output

    def render(self) -> str:
        t = self.t
        markers = "".join(
            f'<marker id="{self.slug}-{mid}" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">'
            f'<polygon points="0 0, 8 3, 0 6" fill="{color}"/></marker>'
            for mid, color in (("arrow", t["muted"]), ("arrow-accent", t["accent"]), ("arrow-link", t["link"])))
        body = "\n".join(
            [f'<rect width="100%" height="100%" fill="{t["paper"]}"/>'] + self.zones + self.arrows + self.labels
            + self.nodes + self.notes + self.legend)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" '
            f'role="img" aria-labelledby="{self.slug}-title {self.slug}-desc">\n'
            f'<title id="{self.slug}-title">{escape(self.title)}</title>\n'
            f'<desc id="{self.slug}-desc">{escape(self.desc)}</desc>\n'
            f'<!-- Generated by horosa-skill/scripts/gen_readme_diagrams.py (readme_dd.py, diagram-design grammar) — do not edit by hand. -->\n'
            f'<defs>{markers}</defs>\n{body}\n</svg>\n'
        )


# ---------------------------------------------------------------------- path helpers (r = 8 elbows)


def elbow(x1: float, y1: float, x2: float, y2: float, mid: float, r: int = 8) -> str:
    """Horizontal → vertical at `mid` → horizontal, left to right."""
    s = 1 if y2 > y1 else -1
    return (f"M {fmt(x1)},{fmt(y1)} H {fmt(mid - r)} Q {fmt(mid)},{fmt(y1)} {fmt(mid)},{fmt(y1 + s * r)} "
            f"V {fmt(y2 - s * r)} Q {fmt(mid)},{fmt(y2)} {fmt(mid + r)},{fmt(y2)} H {fmt(x2)}")


def line(x1: float, y1: float, x2: float, y2: float) -> str:
    return f"M {fmt(x1)},{fmt(y1)} {'H ' + fmt(x2) if y1 == y2 else 'V ' + fmt(y2)}"


# ---------------------------------------------------------------------- figure: architecture (overview)


def fig_architecture(theme: str, facts: dict, slug: str) -> str:
    n, c = facts["tools"], facts["clients"]
    title = "Horosa Skill architecture · Horosa Skill 架构"
    desc = (f"AI clients reach the local Horosa Skill process over MCP or the CLI; calls pass the clarification gate and "
            f"dispatch, then {n} techniques compute on the offline runtime (Java backend, Python chart service, "
            f"horosa-core-js) and every run is archived to local storage. "
            f"AI 客户端经 MCP 或命令行接入本机进程：先过澄清闸与调度，再由 {n} 个技法调用离线 runtime 计算，每次调用归档到本地存储。")
    f = Fig(960, 696, theme, slug, title, desc)

    f.zone(188, 136, 552, 232, "Local process · 本地进程")
    f.zone(756, 92, 184, 316, "Runtime · 离线运行时")

    # client → surfaces (external calls), surfaces → gate, gate → techniques (headline), techniques → the three
    # engines (fanned ports 244 / 260 / 276), techniques → storage
    f.arrow(elbow(160, 248, 200, 208, 180), role="link")
    f.arrow(elbow(160, 272, 200, 312, 180), role="link")
    f.arrow(elbow(360, 208, 400, 248, 380))
    f.arrow(elbow(360, 312, 400, 272, 380))
    f.arrow(line(544, 260, 584, 260), role="accent")
    f.arrow(elbow(728, 244, 768, 164, 748))
    f.arrow(line(728, 260, 768, 260))
    f.arrow(elbow(728, 276, 768, 356, 748))
    f.arrow(line(656, 300, 656, 440))
    f.label_right(656, 420, "Archive · 归档")

    f.box(32, 220, 128, 80, "input", "EXT", "AI clients", "AI 客户端", f"{c} one-step setups")
    f.box(200, 168, 160, 80, "backend", "MCP", "MCP server", "MCP 服务", "stdio · streamable-http")
    f.box(200, 272, 160, 80, "backend", "CLI", "CLI", "命令行", "JSON-first")
    f.box(400, 220, 144, 80, "backend", "GATE", "Gate · dispatch", "澄清闸 · 调度", "dispatch · hecan")
    f.box(584, 220, 144, 80, "focal", "CORE", f"{n} techniques", f"{n} 个技法", "export_snapshot")
    f.box(768, 124, 160, 80, "backend", "JVM", "Java backend", "Java 后端", "bazi · ziwei · liureng")
    f.box(768, 220, 160, 80, "backend", "PY", "Python chart service", "Python 起盘服务", "astro · sanshi · shenshu")
    f.box(768, 316, 160, 80, "backend", "NODE", "horosa-core-js", "JS 核心引擎", "aiExport sections")
    f.box(584, 440, 144, 80, "store", "DB", "Local storage", "本地存储", "SQLite · JSON · trace")

    f.callout([(32, 72, "By default everything stays on this machine — works offline"),
               (32, 92, "默认一切都在本机，断网可用")],
              "start", "M 120 100 Q 132 140 188 160", (188, 160))
    f.callout([(928, 560, "Upstream Horosa syncs in one way; the runtime ships via GitHub Releases"),
               (928, 580, "上游星阙开源仓只单向同步进来；runtime 随 GitHub Releases 分发")],
              "end", "M 912 544 Q 920 480 904 408", (904, 408))

    f.legend_strip(616, [
        [("focal", "Focal 焦点"), ("backend", "Process / engine 进程 / 引擎"), ("store", "Store 存储"),
         ("input", "External 外部")],
        [("a:accent", "Primary path 主路径"), ("a:link", "Client call 客户端调用"), ("a:muted", "Local call 本机调用")],
    ])
    return f.render()


# ---------------------------------------------------------------------- figure: one call (detail flowchart)


def fig_flow(theme: str, facts: dict, slug: str) -> str:
    title = "One call, inside the process · 一次调用：进程内部"
    desc = ("A call is parsed field by field (unreadable input is refused with a structured error), merged with the saved "
            "profile and resolved place, then passes the clarification gate (a missing setting or fact goes back to the "
            "user first); it then computes locally, produces the export snapshot and provenance card, archives the run "
            "and returns a reading view. "
            "一次调用先逐字段校验（读不懂即结构化拒绝），并入档案并解析地名，再过澄清闸（缺设置或事实即先问用户、补齐后重调），"
            "然后本机起盘，产出导出快照与依据卡并归档，最后以阅读视图返回。")
    f = Fig(960, 856, theme, slug, title, desc)
    cx = 420

    f.arrow(line(cx, 72, cx, 100))                    # start → fields?
    f.arrow(line(292, 160, 224, 160))                 # fields? → refusal (left)
    f.arrow(line(cx, 220, cx, 244))                   # fields? → profile (yes)
    f.arrow(line(cx, 324, cx, 348))                   # profile → gate
    f.arrow(line(548, 408, 620, 408))                 # gate → ask (right)
    f.arrow(line(cx, 468, cx, 492))                   # gate → compute (yes)
    f.arrow(line(cx, 572, cx, 596))                   # compute → snapshot
    f.arrow(line(cx, 676, cx, 700))                   # snapshot → reading view
    f.arrow("M 720,376 V 56 Q 720,48 712,48 H 520", dashed=True)  # ask → re-call

    f.label_above(258, 160, "No · 否")
    f.label_right(cx, 232, "Yes · 是")
    f.label_above(584, 408, "No · 否")
    f.label_right(cx, 480, "Yes · 是")
    f.label_above(620, 48, "Answer, retry · 补齐后重调")

    f.oval(320, 24, 200, 48, "backend", "A call (MCP / CLI)", "一次调用（MCP / CLI）")
    f.diamond(cx, 160, 128, 60, "backend", "Fields readable?", "字段都读得懂？", "precheck")
    f.oval(48, 128, 176, 64, "external", "Structured refusal", "结构化拒绝", "tool.invalid_*")
    f.box(320, 244, 200, 80, "backend", "IN", "Profile · place", "并入档案 · 解析地名", "lat · lon · zone")
    f.diamond(cx, 408, 128, 60, "focal", "Everything answered?", "设置与事实都齐？", "agent_guidance")
    f.oval(620, 376, 200, 64, "input", "Ask the user", "先问用户", "agent_guidance.required")
    f.box(320, 492, 200, 80, "backend", "RUN", "Compute locally", "本机起盘", "Java · chart · core-js")
    f.box(320, 596, 200, 80, "focal", "OUT", "Snapshot · card · archive", "快照 · 依据卡 · 归档", "export_snapshot · card")
    f.oval(320, 700, 200, 48, "backend", "Reading view → client", "以阅读视图返回")

    f.callout([(620, 476, "A flag never stands in for a fact"), (620, 496, "确认标记代替不了事实")],
              "start", "M 680 460 Q 700 452 720 440", (720, 440))
    f.callout([(296, 628, "Read the snapshot; no hand math"), (296, 648, "只读这份快照，绝不手算")],
              "end", "M 300 636 Q 308 636 320 636", (320, 636))

    f.legend_strip(788, [[
        ("oval", "Start / end 起止"), ("rect", "Step 步骤"), ("diamond", "Decision 判断"), ("focal", "Focal 焦点"),
        ("a:muted", "Flow 流向"), ("a:dashed", "Back to the client 回到客户端"),
    ]])
    return f.render()


FIGURES = {"architecture": fig_architecture, "flow": fig_flow}
