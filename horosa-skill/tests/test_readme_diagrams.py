"""README diagrams are build output (`scripts/gen_readme_diagrams.py`): the numbers they draw must follow the registry.

The guard is `verify_docs_sync.check_readme_diagrams_generated`. These tests prove it can fail: a hand-edited SVG,
a stray SVG nobody renders, a README table that stops partitioning the registry, and a README that drops a figure.
"""
from __future__ import annotations

import importlib.util
import re
import shutil
from pathlib import Path

import pytest

PKG_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = PKG_ROOT.parent

_spec = importlib.util.spec_from_file_location("gen_readme_diagrams", PKG_ROOT / "scripts" / "gen_readme_diagrams.py")
gen = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(gen)


@pytest.fixture(scope="module")
def rendered() -> dict[str, str]:
    return gen.render_all()


def _fake_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rendered: dict[str, str]) -> Path:
    for rel, body in rendered.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(body, encoding="utf-8")
    monkeypatch.setattr(gen, "ROOT", tmp_path)
    monkeypatch.setattr(gen, "OUT", tmp_path / gen.OUT_REL)
    return tmp_path


def test_committed_diagrams_match_the_render(rendered: dict[str, str]) -> None:
    assert gen.drift(rendered) == []
    per_lang = len(gen.FIGURES) - len(gen.BILINGUAL)
    assert len(rendered) == (per_lang * len(gen.LANGS) + len(gen.BILINGUAL)) * len(gen.THEME_NAMES)


def test_render_is_byte_stable() -> None:
    assert gen.render_all() == gen.render_all()


def test_hand_edited_svg_is_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rendered: dict[str, str]) -> None:
    root = _fake_root(tmp_path, monkeypatch, rendered)
    target = f"{gen.OUT_REL}/hero-zh-light.svg"
    (root / target).write_text(rendered[target].replace("114", "110"), encoding="utf-8")
    assert gen.drift(rendered) == [target]


def test_stray_svg_is_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rendered: dict[str, str]) -> None:
    root = _fake_root(tmp_path, monkeypatch, rendered)
    (root / gen.OUT_REL / "old-banner.svg").write_text("<svg/>", encoding="utf-8")
    assert gen.drift(rendered) == [f"{gen.OUT_REL}/old-banner.svg"]


def test_family_counts_partition_the_registry() -> None:
    facts = gen.collect_facts()
    assert sum(facts["families"].values()) == facts["tools"]


def test_readme_table_missing_a_tool_fails_the_render(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    row = next(line for line in readme.splitlines() if line.startswith("| `babylon`"))
    (tmp_path / "README.md").write_text(readme.replace(row + "\n", ""), encoding="utf-8")
    monkeypatch.setattr(gen, "ROOT", tmp_path)
    from horosa_skill.engine.registry import TOOL_DEFINITIONS

    with pytest.raises(SystemExit, match="babylon"):
        gen.readme_family_counts(set(TOOL_DEFINITIONS))


def test_docs_sync_flags_a_readme_that_drops_a_figure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A figure missing from either README fails; so does a relative dark <source srcset> (mcpservers.org rewrites
    relative <img src> but not srcset, so dark-mode visitors got a broken hero on 2026-12-02)."""
    spec = importlib.util.spec_from_file_location("verify_docs_sync", PKG_ROOT / "scripts" / "verify_docs_sync.py")
    ds = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(ds)
    for name in ("README.md", "README_EN.md"):
        shutil.copy(REPO_ROOT / name, tmp_path / name)
    monkeypatch.setattr(ds, "ROOT", tmp_path)
    ds.ERRORS.clear()
    ds.check_readme_diagrams_generated()
    assert ds.ERRORS == [], ds.ERRORS

    zh = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert "/docs/assets/readme/repo-zh-dark.svg" in zh
    (tmp_path / "README.md").write_text(zh.replace("/docs/assets/readme/repo-zh-dark.svg", "/docs/assets/readme/gone.svg"), encoding="utf-8")
    en = (tmp_path / "README_EN.md").read_text(encoding="utf-8")
    raw = "https://raw.githubusercontent.com/Horace-Maxwell/horosa-skill/main/docs/assets/readme/hero-en-dark.svg"
    assert raw in en
    (tmp_path / "README_EN.md").write_text(en.replace(raw, "./docs/assets/readme/hero-en-dark.svg"), encoding="utf-8")
    ds.ERRORS.clear()
    ds.check_readme_diagrams_generated()
    assert any("README.md" in e and "repo-zh-dark.svg" in e for e in ds.ERRORS), ds.ERRORS
    assert any("README_EN.md: relative srcset" in e for e in ds.ERRORS), ds.ERRORS
    assert not any("README_EN.md" in e and "does not show" in e for e in ds.ERRORS), ds.ERRORS


def test_official_icon_is_the_brand_everywhere(rendered: dict[str, str]) -> None:
    """The hero and every glass-style diagram header embed the official Horosa icon; both READMEs show it in the footer.
    The two diagram-design figures (architecture / flow) carry no header, so no icon."""
    for rel, body in rendered.items():
        if any(f"/{fig}-" in rel for fig in gen.BILINGUAL):
            continue
        assert "data:image/png;base64," in body, f"{rel}: the official icon is not embedded"
    for size in (256, 96):
        assert gen.icon_uri(size) in "".join(rendered.values()), f"horosa-icon-{size}.png is unused"
    for readme in ("README.md", "README_EN.md"):
        assert "./docs/assets/brand/horosa-icon-96.png" in (REPO_ROOT / readme).read_text(encoding="utf-8"), readme


# ---- the two diagram-design figures (scripts/readme_dd.py) ------------------------------------------------------

_RECT = re.compile(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)" rx="(\d+)"')
_TEXT = re.compile(r'<text [^>]*font-size="([\d.]+)"[^>]*>([^<]*)</text>')


def bilingual_problems(svg: str) -> list[str]:
    """Rules diagram-design's own checkers do not enforce here: verify_geometry only treats 8–14 px-tall rects as
    label masks, so a 16 px Chinese label mask sliding under a node goes unseen; and Chinese text must stay ≥ 12 px."""
    rects = [tuple(float(v) for v in m.groups()) for m in _RECT.finditer(svg)]
    masks = [r for r in rects if r[4] == 2 and r[3] == 16]
    nodes = [r for r in rects if r[4] in (6, 20)]
    out = []
    for mx, my, mw, mh, _ in masks:
        for nx, ny, nw, nh, _ in nodes:
            if mx < nx + nw and nx < mx + mw and my < ny + nh and ny < my + mh:
                out.append(f"label mask at {mx:g},{my:g} overlaps the node at {nx:g},{ny:g}")
    for size, body in _TEXT.findall(svg):
        if any("一" <= ch <= "鿿" for ch in body) and float(size) < 12:
            out.append(f"Chinese text below 12 px: {body!r} at {size}px")
    return out


def test_bilingual_figures_keep_labels_off_nodes(rendered: dict[str, str]) -> None:
    bilingual = {rel: body for rel, body in rendered.items() if any(f"/{fig}-" in rel for fig in gen.BILINGUAL)}
    assert len(bilingual) == len(gen.BILINGUAL) * len(gen.THEME_NAMES)
    for rel, body in bilingual.items():
        assert bilingual_problems(body) == [], rel
        assert "<title id=" in body and 'role="img"' in body, rel
    # negative controls: the same checks catch a label pushed onto a node and a shrunken Chinese line
    body = rendered[f"{gen.OUT_REL}/architecture-light.svg"]
    mask = re.search(r'<rect x="([\d.]+)" y="([\d.]+)" width="(\d+)" height="16" rx="2"[^>]*/>\n<text[^>]*>Archive', body)
    assert mask is not None
    moved = body.replace(f'<rect x="{mask.group(1)}" y="{mask.group(2)}"', f'<rect x="{mask.group(1)}" y="500"', 1)
    assert any("overlaps the node" in p for p in bilingual_problems(moved))
    shrunk = body.replace('font-size="12" font-family="' + gen.readme_dd.SANS + '" text-anchor="middle">本地存储', 'font-size="9" font-family="' + gen.readme_dd.SANS + '" text-anchor="middle">本地存储', 1)
    assert shrunk != body and any("below 12 px" in p for p in bilingual_problems(shrunk))


def test_both_readmes_show_the_shared_bilingual_figures() -> None:
    for readme in ("README.md", "README_EN.md"):
        text = (REPO_ROOT / readme).read_text(encoding="utf-8")
        for fig in gen.BILINGUAL:
            for theme in gen.THEME_NAMES:
                assert gen.svg_name(fig, "en", theme) == f"{fig}-{theme}.svg"
                assert f"/{gen.OUT_REL}/{fig}-{theme}.svg" in text, (readme, fig, theme)
