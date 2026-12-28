from __future__ import annotations

import difflib
import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from typing import Any

from horosa_skill.errors import ToolValidationError, bilingual
from horosa_skill.knowledge import classics, retrieval
from horosa_skill.textscript import fold_to_simplified, looks_traditional


ASTRO_LABELS = {
    "Sun": "太阳",
    "Moon": "月亮",
    "Mercury": "水星",
    "Venus": "金星",
    "Mars": "火星",
    "Jupiter": "木星",
    "Saturn": "土星",
    "Uranus": "天王星",
    "Neptune": "海王星",
    "Pluto": "冥王星",
    "North Node": "北交",
    "South Node": "南交",
    "Pars Fortuna": "福点",
    "Pars Spirit": "精神点",   # 上游 v3.16.0 AstroText：全站统一叫「精神点」
    "Pars Venus": "爱点",
    "Pars Mercury": "弱点",
    "Pars Mars": "勇点",
    "Pars Jupiter": "赢点",
    "Pars Saturn": "罪点",
    "Pars Father": "父权点",
    "Pars Mother": "母爱点",
    "Pars Brothers": "友情点",
    "Pars Wedding [Male]": "婚姻点（男性）",
    "Pars Wedding [Female]": "婚姻点（女性）",
    "Pars Sons": "子嗣点",
    "Pars Diseases": "灾厄点",
    # 上游 v3.16.0：「希腊点释义挂对点」——生命点 / 光耀点此前挂的其实是擢升点 / 根基点的释义，悬停知识里这两条已撤（没有正确的条目可读）。
    "Aries": "牡羊",
    "Taurus": "金牛",
    "Gemini": "双子",
    "Cancer": "巨蟹",
    "Leo": "狮子",
    "Virgo": "室女",
    "Libra": "天秤",
    "Scorpio": "天蝎",
    "Sagittarius": "射手",
    "Capricorn": "摩羯",
    "Aquarius": "宝瓶",
    "Pisces": "双鱼",
}

QIMEN_GOD_ALIASES = {
    "腾蛇": "螣蛇",
    "符": "值符",
    "蛇": "螣蛇",
    "阴": "太阴",
    "合": "六合",
    "虎": "白虎",
    "玄": "玄武",
    "地": "九地",
    "天": "九天",
}

QIMEN_STAR_ALIASES = {
    "蓬": "天蓬",
    "任": "天任",
    "冲": "天冲",
    "辅": "天辅",
    "英": "天英",
    "芮": "天芮",
    "禽": "天禽",
    "柱": "天柱",
    "心": "天心",
    "天内": "天芮",
}


def _data_path(name: str):
    return files("horosa_skill.knowledge.data").joinpath(name)


def _load_json(name: str) -> dict[str, Any]:
    return json.loads(_data_path(name).read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_knowledge_bundles() -> dict[str, dict[str, Any]]:
    bundles = {
        "astro": _load_json("astro.json"),
        "liureng": _load_json("liureng.json"),
        "qimen": _load_json("qimen.json"),
    }
    bundles.update(load_helpdoc_bundles())
    return bundles


@lru_cache(maxsize=1)
def load_helpdoc_bundles() -> dict[str, dict[str, Any]]:
    """方法论手册知识包（v0.28.0，`scripts/gen_knowledge_packs.py` 从上游 HelpDoc 收割）。

    统一 schema `horosa.knowledge.helpdoc.v1`：{domain, label, source, categories:[{name,
    entries:[{key, text, source}]}]}——按目录自动发现，新增域零代码（三个 hover 域仍走各自的
    专用渲染分支，不动）。每条自带出处（组件文件 + tab + 上游版本/commit），是 SKILL.md
    「引教义必带出处」策略的机器前提。
    """
    out: dict[str, dict[str, Any]] = {}
    try:
        root = files("horosa_skill.knowledge.data").joinpath("helpdocs")
        for item in root.iterdir():
            if not item.name.endswith(".json"):
                continue
            try:
                bundle = json.loads(item.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            domain = f"{bundle.get('domain') or ''}".strip()
            if domain and bundle.get("schema") == "horosa.knowledge.helpdoc.v1":
                out[domain] = bundle
    except (FileNotFoundError, OSError):
        return {}
    former = _load_json("manual_former_names.json")   # 改版前的章名：老叫法照样读得到、搜得到
    for domain, bundle in out.items():
        names = former["names"].get(domain) or {}
        bundle["moved_chapters"] = former["moved"].get(domain) or {}
        for cat in bundle.get("categories") or []:
            for entry in cat.get("entries") or []:
                if entry.get("key") in names:
                    entry["former_names"] = names[entry["key"]]
    return out


@lru_cache(maxsize=1)
def load_knowledge_index() -> dict[str, Any]:
    try:
        return _load_json("index.json")
    except FileNotFoundError:
        bundles = load_knowledge_bundles()
        return {
            "schema_version": 1,
            "bundle_version": 1,
            "source": "xingque_hover_docs",
            "build_timestamp": None,
            "upstream_source_marker": "xingque_hover_docs",
            "domains": [
                {
                    "domain": "astro",
                    "categories": [
                        {"name": key, "count": len(value), "keys_sample": sorted(value)[:20]}
                        for key, value in bundles["astro"].get("categories", {}).items()
                    ],
                    "missing_categories": [],
                    "fallback_categories": [],
                },
                {
                    "domain": "liureng",
                    "categories": [
                        {"name": "shen", "count": len(bundles["liureng"].get("shen_entries", {})), "keys_sample": sorted(bundles["liureng"].get("shen_entries", {}))[:20]},
                        {"name": "house", "count": len(bundles["liureng"].get("jiang_info", {})), "keys_sample": sorted(bundles["liureng"].get("jiang_info", {}))[:20]},
                    ],
                    "missing_categories": [],
                    "fallback_categories": [],
                },
                {
                    "domain": "qimen",
                    "categories": [
                        {"name": key, "count": len(value), "keys_sample": sorted(value)[:20]}
                        for key, value in bundles["qimen"].get("categories", {}).items()
                    ],
                    "missing_categories": [],
                    "fallback_categories": [],
                },
            ],
        }


def _domain_index(domain: str) -> dict[str, Any]:
    for item in load_knowledge_index().get("domains", []):
        if item.get("domain") == domain:
            return item
    return {}


def _knowledge_provenance(*, domain: str, category: str | None = None, key: str | None = None) -> dict[str, Any]:
    index = load_knowledge_index()
    return {
        "source_domain": "xingque_hover_docs",
        "domain": domain,
        "category": category,
        "key": key,
        "bundle_version": index.get("bundle_version"),
        "build_timestamp": index.get("build_timestamp"),
        "upstream_source_marker": index.get("upstream_source_marker", "xingque_hover_docs"),
        "coverage": _domain_index(domain),
    }


def _normalize_house_key(key: str) -> str:
    text = (key or "").strip()
    if not text:
        return ""
    match = re.search(r"(\d+)", text)
    if match:
        number = int(match.group(1))
        if 1 <= number <= 12:
            return f"House{number}"
    normalized = text.replace("第", "").replace("宫", "").replace("房", "").strip().lower()
    aliases = {
        "asc": "House1",
        "命宫": "House1",
    }
    return aliases.get(normalized, text)


def _normalize_astro_key(category: str, key: str) -> str:
    text = (key or "").strip()
    if category == "house":
        return _normalize_house_key(text)
    if category == "aspect":
        return text
    bundle = load_knowledge_bundles()["astro"]
    labels = bundle.get("labels", {})
    reverse_labels = {value: one for one, value in labels.items() if isinstance(value, str)}
    return reverse_labels.get(text, text)


def _normalize_qimen_key(category: str, key: str) -> str:
    text = (key or "").strip()
    if category == "stem":
        return text[:1]
    if category == "door":
        return text if text.endswith("门") else f"{text}门"
    if category == "star":
        return QIMEN_STAR_ALIASES.get(text, text)
    if category == "god":
        return QIMEN_GOD_ALIASES.get(text, text)
    return text


def _normalize_liureng_branch(key: str) -> str:
    match = re.search(r"[子丑寅卯辰巳午未申酉戌亥]", key or "")
    return match.group(0) if match else ""


def _tips_to_rendered_text(title: str, tips: list[str]) -> str:
    lines = [f"[{title}]"]
    for tip in tips:
        tip_text = f"{tip}".strip()
        if not tip_text:
            continue
        if tip_text == "==":
            lines.append("")
            continue
        lines.append(f"- {tip_text}")
    return "\n".join(lines).strip()


def _strip_qimen_html(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text or "").strip()


def _render_qimen_blocks(title: str, blocks: list[dict[str, Any]]) -> tuple[list[str], str]:
    lines = [f"[{title}]"]
    flat_lines: list[str] = []
    for block in blocks:
        block_type = block.get("type")
        if block_type == "blank":
            lines.append("")
            flat_lines.append("")
            continue
        if block_type == "divider":
            lines.append("==")
            flat_lines.append("==")
            continue
        if block_type == "subTitle":
            text = _strip_qimen_html(block.get("text", ""))
            if text:
                lines.append(f"## {text}")
                flat_lines.append(f"## {text}")
            continue
        text = _strip_qimen_html(block.get("text", ""))
        if text:
            lines.append(text)
            flat_lines.append(text)
    rendered = "\n".join(line for line in lines if line is not None).strip()
    normalized_lines = [line for line in flat_lines if line.strip()]
    return normalized_lines, rendered


def _liureng_jiang_overview(bundle: dict[str, Any], jiang_name: str, normalized_name: str, info: dict[str, Any]) -> dict[str, Any]:
    """没给天盘 / 地盘地支：读这一将本身，十二支下的注语逐支列出（检索结果给的 read 就是这个形状）。"""
    notes = bundle.get("jiang_branch_note", {}).get(normalized_name, {})
    tips = [*info.get("intros", []), *(f"**{line}**" for line in info.get("verses", [])), *info.get("extra", [])]
    if notes:
        tips.append("==")
        tips.extend(f"{branch}——{note}。" for branch, note in notes.items())
    return {
        "domain": "liureng",
        "category": "house",
        "key": normalized_name,
        "query_normalized": {"jiang_name": normalized_name, "tian_branch": "", "di_branch": ""},
        "title": f"十二天将 · {normalized_name}",
        "tips": tips,
        "lines": [line for line in tips if line and line != "=="],
        "rendered_text": _tips_to_rendered_text(jiang_name or normalized_name, tips),
        "source": "xingque_hover_docs",
        "bundle_version": load_knowledge_index().get("bundle_version"),
        "provenance": _knowledge_provenance(domain="liureng", category="house", key=normalized_name),
        "citation": f"Xingque hover knowledge · liureng/house/{normalized_name}",
    }


def _build_liureng_house_entry(bundle: dict[str, Any], jiang_name: str, tian_branch: str, di_branch: str) -> dict[str, Any]:
    aliases = bundle.get("jiang_aliases", {})
    jiang_info = bundle.get("jiang_info", {})
    jiang_branch_note = bundle.get("jiang_branch_note", {})
    normalized_name = aliases.get(jiang_name, jiang_name)
    info = jiang_info.get(normalized_name)
    if not info:
        raise ToolValidationError(
            f"Unknown 六壬将神: {jiang_name}",
            code="knowledge.liureng.unknown_jiang",
            details={"jiang_name": jiang_name},
        )
    tian = _normalize_liureng_branch(tian_branch)
    di = _normalize_liureng_branch(di_branch)
    if not (tian_branch or di_branch):
        return _liureng_jiang_overview(bundle, jiang_name, normalized_name, info)
    if not tian or not di:
        raise ToolValidationError(
            "六壬将盘悬浮知识需要有效的天盘地支与地盘地支。",
            code="knowledge.liureng.invalid_branch",
            details={"tian_branch": tian_branch, "di_branch": di_branch},
        )
    shen_entries = bundle.get("shen_entries", {})
    tian_entry = shen_entries.get(tian, {"title": f"{tian}神", "tips": []})
    di_entry = shen_entries.get(di, {"title": f"{di}神", "tips": []})
    notes = jiang_branch_note.get(normalized_name, {})
    tips: list[str] = []
    for line in info.get("intros", []):
        tips.append(line)
    for line in info.get("verses", []):
        tips.append(f"**{line}**")
    for line in info.get("extra", []):
        tips.append(line)
    tips.extend(
        [
            "==",
            f"**天盘神：**{tian_entry.get('title', tian)}",
            f"{tian}——{notes.get(tian, '未载于《将》文。')}。",
            "==",
            f"**地盘神：**{di_entry.get('title', di)}",
            f"{di}——{notes.get(di, '未载于《将》文。')}。",
        ]
    )
    return {
        "domain": "liureng",
        "category": "house",
        "key": normalized_name,
        "query_normalized": {
            "jiang_name": normalized_name,
            "tian_branch": tian,
            "di_branch": di,
        },
        "title": jiang_name or normalized_name,
        "tips": tips,
        "lines": [line for line in tips if line and line != "=="],
        "rendered_text": _tips_to_rendered_text(jiang_name or normalized_name, tips),
        "source": "xingque_hover_docs",
        "bundle_version": load_knowledge_index().get("bundle_version"),
        "provenance": _knowledge_provenance(domain="liureng", category="house", key=normalized_name),
        "citation": f"Xingque hover knowledge · liureng/house/{normalized_name}",
    }


def build_knowledge_registry(domain: str | None = None) -> dict[str, Any]:
    bundles = load_knowledge_bundles()
    index = load_knowledge_index()
    domains = [canonical_domain(domain)] if domain else sorted(bundles)
    result_domains: list[dict[str, Any]] = []
    for name in domains:
        bundle = bundles[name]
        if bundle.get("schema") == "horosa.knowledge.helpdoc.v1":
            result_domains.append(
                {
                    "domain": name,
                    "label": bundle.get("label"),
                    "source": "xingque_help_docs",
                    "bundle_version": (bundle.get("source") or {}).get("upstream_app_version"),
                    "provenance": bundle.get("source") or {},
                    "categories": [
                        {
                            "name": cat.get("name"),
                            "count": len(cat.get("entries") or []),
                            "keys": [e.get("key") for e in (cat.get("entries") or [])][:24],
                            # 手册的章节键是页面子页签的运行时键（primarydirect）；章名在这里，read 两种都认
                            **({"labels": [e.get("label") or e.get("key") for e in (cat.get("entries") or [])][:24]}
                               if any(e.get("label") for e in (cat.get("entries") or [])) else {}),
                            "supports": ["read"],
                        }
                        for cat in bundle.get("categories") or []
                    ],
                    # 点名一个域时给全书目录（分组 → 章），取自别册的章标出本家；列全部域时不给，33 章的星运手册一册就 2 KB
                    **({"groups": _helpdoc_contents(bundle)} if domain and bundle.get("groups") else {}),
                }
            )
            continue
        if name == "astro":
            categories = [
                {
                    "name": category,
                    "count": len(entries),
                    "keys": sorted(entries)[:20],
                    "supports": ["read"],
                }
                for category, entries in bundle.get("categories", {}).items()
            ]
        elif name == "qimen":
            categories = [
                {
                    "name": category,
                    "count": len(entries),
                    "keys": sorted(entries)[:20],
                    "supports": ["read"],
                }
                for category, entries in bundle.get("categories", {}).items()
            ]
        else:
            categories = [
                {
                    "name": "shen",
                    "count": len(bundle.get("shen_entries", {})),
                    "keys": sorted(bundle.get("shen_entries", {})),
                    "supports": ["read"],
                },
                {
                    "name": "house",
                    "count": len(bundle.get("jiang_info", {})),
                    "keys": sorted(bundle.get("jiang_info", {})),
                    "supports": ["read", "jiang_name+tian_branch+di_branch"],
                },
            ]
        result_domains.append(
            {
                "domain": name,
                "source": "xingque_hover_docs",
                "bundle_version": index.get("bundle_version"),
                "provenance": _knowledge_provenance(domain=name),
                "categories": categories,
            }
        )
    return {
        "source": "xingque_hover_docs",
        "bundle_version": index.get("bundle_version"),
        "provenance": {
            "source_domain": "xingque_hover_docs",
            "bundle_version": index.get("bundle_version"),
            "build_timestamp": index.get("build_timestamp"),
            "upstream_source_marker": index.get("upstream_source_marker", "xingque_hover_docs"),
        },
        "domains": result_domains,
    }


def read_knowledge_entry(payload: dict[str, Any]) -> dict[str, Any]:
    """按原值查；查不到、且类目 / 键里有繁体专用字时，折回简体**再查一次**（繁体输出模式下 AI 会把看到的繁体键原样送回）。

    只在原值失败后才折：知识库里本来就有繁体原名的键（上游古籍条目）照旧按原名命中，简体输入的行为逐字不变。
    """
    try:
        return _read_knowledge_entry(payload)
    except ToolValidationError as exc:
        if not str(exc.code or "").startswith("knowledge."):
            raise
        found = _read_across_categories(payload, exc)
        if found is not None:
            return found
        folded = {
            **payload,
            **{field: fold_to_simplified(str(payload[field])) for field in ("domain", "category", "key")
               if isinstance(payload.get(field), str) and looks_traditional(payload[field])},
        }
        if folded == payload:
            raise
        try:
            return _read_knowledge_entry(folded)
        except ToolValidationError:
            raise exc from None


def _read_across_categories(payload: dict[str, Any], exc: ToolValidationError) -> dict[str, Any] | None:
    """没给 category 时跨类找键（审计 O-20：{"domain":"qimen","key":"休门"} 以前报「Unknown 奇门 knowledge key」，该键就在 door 类下）。
    唯一命中直接读、结果写明取的是哪一类；多个类都有 → 列候选（不替调用方挑）；都没有 → 返回 None，照原错误报。"""
    if f"{payload.get('category') or ''}".strip() or not f"{payload.get('key') or ''}".strip():
        return None
    try:
        domain = canonical_domain(payload.get("domain"), with_user=True)
    except ToolValidationError:
        return None
    categories = load_knowledge_bundles().get(domain, {}).get("categories")
    if not isinstance(categories, dict):
        return None
    hits: list[tuple[str, dict[str, Any]]] = []
    for name in categories:
        try:
            hits.append((name, _read_knowledge_entry({**payload, "category": name})))
        except ToolValidationError:
            continue
    if len(hits) == 1:
        name, entry = hits[0]
        return {**entry, "resolved_category": name}
    if len(hits) > 1:
        raise ToolValidationError(
            bilingual(f"「{payload.get('key')}」在 {domain} 的几个类里都有：{'、'.join(name for name, _ in hits)}；请带上 category。",
                      f"'{payload.get('key')}' exists in several {domain} categories ({', '.join(name for name, _ in hits)}); pass category."),
            code=exc.code, details={**(exc.details or {}), "candidates": [{"category": name, "key": payload.get("key")} for name, _ in hits]},
        ) from exc
    return None


def _read_knowledge_entry(payload: dict[str, Any]) -> dict[str, Any]:
    bundles = load_knowledge_bundles()
    # with_user=True：horosa_knowledge_read 的 domain 也收 user（service 层先接走自备知识库），认不出时可用清单要把它列上。
    domain = canonical_domain(payload.get("domain"), with_user=True)
    if domain in _SERVICE_DOMAINS:
        raise unknown_domain_error(payload.get("domain"), with_user=False)  # 直接调本函数读不了自备知识库与典籍：只有 service 入口能
    category = f"{payload.get('category') or ''}".strip()
    key = f"{payload.get('key') or ''}".strip()
    if bundles[domain].get("schema") == "horosa.knowledge.helpdoc.v1":
        return _read_helpdoc_entry(bundles[domain], domain=domain, category=category, key=key)
    if domain == "astro":
        bundle = bundles["astro"]
        categories = bundle.get("categories", {})
        if category == "aspect":
            aspect_key = str(payload.get("aspect_degree") if payload.get("aspect_degree") is not None else key).strip()
            entry = categories.get("aspect", {}).get(aspect_key)
            if not entry:
                raise ToolValidationError(
                    f"Unknown astro aspect: {aspect_key}",
                    code="knowledge.astro.unknown_key",
                    details={"category": category, "key": aspect_key},
                )
            object_a = f"{payload.get('object_a') or ''}".strip()
            object_b = f"{payload.get('object_b') or ''}".strip()
            title = entry.get("title", "")
            tips = list(entry.get("tips", []))
            if object_a and object_b:
                title = f"{ASTRO_LABELS.get(object_a, object_a)} - {ASTRO_LABELS.get(object_b, object_b)}：{entry.get('title', '')}"
                if tips and not tips[0].startswith("对象："):
                    tips.insert(0, f"对象：{ASTRO_LABELS.get(object_a, object_a)} 与 {ASTRO_LABELS.get(object_b, object_b)}")
            return {
                "domain": domain,
                "category": category,
                "key": aspect_key,
                "query_normalized": {"key": aspect_key, "object_a": object_a or None, "object_b": object_b or None},
                "title": title,
                "tips": tips,
                "lines": [tip for tip in tips if tip and tip != "=="],
                "rendered_text": _tips_to_rendered_text(title, tips),
                "source": "xingque_hover_docs",
                "bundle_version": load_knowledge_index().get("bundle_version"),
                "provenance": _knowledge_provenance(domain=domain, category=category, key=aspect_key),
                "citation": f"Xingque hover knowledge · {domain}/{category}/{aspect_key}",
            }
        normalized_key = _normalize_astro_key(category, key)
        entry = categories.get(category, {}).get(normalized_key)
        if not entry:
            raise ToolValidationError(
                f"Unknown astro knowledge key: {key}",
                code="knowledge.astro.unknown_key",
                details={"category": category, "key": key, "normalized_key": normalized_key},
            )
        tips = list(entry.get("tips", []))
        return {
            "domain": domain,
            "category": category,
            "key": normalized_key,
            "query_normalized": {"key": normalized_key},
            "title": entry.get("title", normalized_key),
            "tips": tips,
            "lines": [tip for tip in tips if tip and tip != "=="],
            "rendered_text": _tips_to_rendered_text(entry.get("title", normalized_key), tips),
            "source": "xingque_hover_docs",
            "bundle_version": load_knowledge_index().get("bundle_version"),
            "provenance": _knowledge_provenance(domain=domain, category=category, key=normalized_key),
            "citation": f"Xingque hover knowledge · {domain}/{category}/{normalized_key}",
        }

    if domain == "liureng":
        bundle = bundles["liureng"]
        if category == "shen":
            normalized_key = _normalize_liureng_branch(key)
            entry = bundle.get("shen_entries", {}).get(normalized_key)
            if not entry:
                raise ToolValidationError(
                    f"Unknown 六壬地支 knowledge key: {key}",
                    code="knowledge.liureng.unknown_key",
                    details={"category": category, "key": key},
                )
            tips = list(entry.get("tips", []))
            return {
                "domain": domain,
                "category": category,
                "key": normalized_key,
                "query_normalized": {"key": normalized_key},
                "title": entry.get("title", normalized_key),
                "tips": tips,
                "lines": [tip for tip in tips if tip and tip != "=="],
                "rendered_text": _tips_to_rendered_text(entry.get("title", normalized_key), tips),
                "source": "xingque_hover_docs",
                "bundle_version": load_knowledge_index().get("bundle_version"),
                "provenance": _knowledge_provenance(domain=domain, category=category, key=normalized_key),
                "citation": f"Xingque hover knowledge · {domain}/{category}/{normalized_key}",
            }
        if category == "house":
            return _build_liureng_house_entry(
                bundle,
                jiang_name=f"{payload.get('jiang_name') or key or ''}".strip(),
                tian_branch=f"{payload.get('tian_branch') or ''}".strip(),
                di_branch=f"{payload.get('di_branch') or ''}".strip(),
            )
        raise ToolValidationError(
            f"Unknown 六壬 knowledge category: {category}",
            code="knowledge.liureng.unknown_category",
            details={"category": category},
        )

    bundle = bundles["qimen"]
    normalized_key = _normalize_qimen_key(category, key)
    entry = bundle.get("categories", {}).get(category, {}).get(normalized_key)
    if not entry:
        raise ToolValidationError(
            f"Unknown 奇门 knowledge key: {key}",
            code="knowledge.qimen.unknown_key",
            details={"category": category, "key": key, "normalized_key": normalized_key},
        )
    lines, rendered_text = _render_qimen_blocks(entry.get("title", normalized_key), entry.get("blocks", []))
    return {
        "domain": domain,
        "category": category,
        "key": normalized_key,
        "query_normalized": {"key": normalized_key},
        "title": entry.get("title", normalized_key),
        "blocks": entry.get("blocks", []),
        "lines": lines,
        "rendered_text": rendered_text,
        "source": "xingque_hover_docs",
        "bundle_version": load_knowledge_index().get("bundle_version"),
        "provenance": _knowledge_provenance(domain=domain, category=category, key=normalized_key),
        "citation": f"Xingque hover knowledge · {domain}/{category}/{normalized_key}",
    }


def _helpdoc_contents(bundle: dict[str, Any]) -> list[dict[str, Any]]:
    """全书目录：上游左栏菜单的同一份分组。取自别册的章带 `from`（本家的域与键）。"""
    heads = {f"{entry.get('key')}": entry for cat in bundle.get("categories") or [] for entry in cat.get("entries") or []}
    heads.update({f"{entry.get('key')}": entry for entry in bundle.get("includes") or []})
    return [
        {
            "label": group.get("label"),
            **({"hint": group["hint"]} if group.get("hint") else {}),
            "chapters": [
                {"key": key, "label": heads[key].get("label") or key, **({"from": heads[key]["ref"]} if heads[key].get("ref") else {})}
                for key in group.get("chapters") or [] if key in heads
            ],
        }
        for group in bundle.get("groups") or []
    ]


def _helpdoc_find(items: list[dict[str, Any]], key: str) -> dict[str, Any] | None:
    """按「键 → 不分大小写的键 → 别名 → 章名 → 改版前的章名 → 唯一包含」找一条；每一步只认唯一命中。

    章节键是上游页面子页签的运行时键（`primarydirect`、`suzhan`），章名（「主限法」「宿盘」）在 label：AI 从检索结果里拿到的是键，
    人说的是章名，旧包的键（`Suzhan`、`排盘设置`）也都落在这几步里。"""
    folded = key.casefold()
    steps = (
        lambda e: f"{e.get('key')}" == key,
        lambda e: f"{e.get('key')}".casefold() == folded,
        lambda e: any(f"{alias}".casefold() == folded for alias in e.get("aliases") or ()),
        lambda e: f"{e.get('label') or ''}" == key,
        lambda e: key in (e.get("former_names") or ()),
        lambda e: key in f"{e.get('key')}" or key in f"{e.get('label') or ''}" or any(key in name for name in e.get("former_names") or ()),  # 「排盘」命中「排盘设置」
    )
    for step in steps:
        found = [entry for entry in items if step(entry)]
        if len(found) == 1:
            return found[0]
        if found and step is not steps[-1]:
            return None  # 同一步里有两条：有歧义，交给调用方列出可用的键
    return None


def _helpdoc_combined(entries: list[dict[str, Any]]) -> str:
    """整册合排成一章（上游「命 · 其他」把演禽 / 一掌经整本排成一章）：首章正文，其后每章先章名再正文。"""
    parts = [f"{entries[0].get('text') or ''}"]
    parts += [f"# {entry.get('label') or entry.get('key')}\n\n{entry.get('text') or ''}" for entry in entries[1:]]
    return "\n\n".join(parts)


def _read_helpdoc_entry(bundle: dict[str, Any], *, domain: str, category: str, key: str) -> dict[str, Any]:
    """手册域通用读取：category 缺省取首类（多数域只有「手册」一类）；key 认章节键 / 别名 / 章名（见 `_helpdoc_find`）。

    返回体与 hover 域同形（rendered_text + provenance + citation），citation 逐条落到
    组件文件 + 章 + 上游版本——「引教义必带出处」在这里闭环。合订本里取自别册的章（`includes`）读本家那一条，
    返回体的 domain / key 是本家的，`via` 记下是从哪本书的哪一章找过来的。
    """
    cats = bundle.get("categories") or []
    cat = next((c for c in cats if c.get("name") == category), None) if category else (cats[0] if cats else None)
    if cat is None:
        raise ToolValidationError(
            f"Unknown knowledge category: {domain}/{category}",
            code="knowledge.unknown_category",
            details={"domain": domain, "category": category, "available": [c.get("name") for c in cats]},
        )
    entries = cat.get("entries") or []
    includes = (bundle.get("includes") or []) if cat is cats[0] else []
    listing = [e.get("key") for e in [*entries, *includes]]
    if not key:
        raise ToolValidationError(
            f"knowledge_read({domain}) 需要 key（条目名）。",
            code="knowledge.helpdoc.key_required",
            details={"domain": domain, "category": cat.get("name"), "keys": listing,
                     **({"labels": [e.get("label") or e.get("key") for e in [*entries, *includes]]}
                        if any(e.get("label") for e in entries) else {})},
        )
    entry = _helpdoc_find([*entries, *includes], key)
    if entry is None and key in (bundle.get("moved_chapters") or {}):   # 这一章并进别的章了
        entry = _helpdoc_find(entries, bundle["moved_chapters"][key])
    if entry is None:
        raise ToolValidationError(
            f"Unknown knowledge key: {domain}/{cat.get('name')}/{key}",
            code="knowledge.helpdoc.unknown_key",
            details={"domain": domain, "category": cat.get("name"), "key": key, "available": listing},
        )
    src = bundle.get("source") or {}
    if entry.get("ref"):
        return _read_borrowed_chapter(bundle, domain=domain, entry=entry)
    entry_src = entry.get("source") or {}
    name = entry.get("label") or entry.get("key")
    return {
        "domain": domain,
        "category": cat.get("name"),
        "key": entry.get("key"),
        "query_normalized": {"key": entry.get("key")},
        "title": f"{bundle.get('label')} · {name}",
        "rendered_text": entry.get("text", ""),
        "source": "xingque_help_docs",
        "bundle_version": src.get("upstream_app_version"),
        "provenance": {**src, **entry_src},
        "citation": (
            f"星阙操作手册 · {bundle.get('label')} · {name}"
            f"（{entry_src.get('file')} @ 星阙 {src.get('upstream_app_version')}）"
        ),
    }


def _read_borrowed_chapter(bundle: dict[str, Any], *, domain: str, entry: dict[str, Any]) -> dict[str, Any]:
    ref = entry["ref"]
    home = load_helpdoc_bundles().get(f"{ref.get('domain')}")
    via = {"domain": domain, "key": entry.get("key"), "label": entry.get("label") or entry.get("key")}
    if home is None:  # 生成器只在本家也收割了的时候才写 ref；包被手改 / 只装了一半才会到这里
        raise ToolValidationError(
            bilingual(f"知识条目找不到：{domain}/{entry.get('key')}（借自的别册 {ref.get('domain')} 不在）。",
                      f"Unknown knowledge key: {domain}/{entry.get('key')} (borrowed from missing domain {ref.get('domain')})."),
            code="knowledge.helpdoc.unknown_key",
            details={"domain": domain, "key": entry.get("key"), "missing_domain": ref.get("domain")},
        )
    if ref.get("key"):
        return {**_read_helpdoc_entry(home, domain=f"{ref['domain']}", category="", key=f"{ref['key']}"), "via": via}
    wanted = [f"{key}" for key in ref.get("keys") or []]
    chapters = [e for key in wanted for e in (home.get("categories") or [{}])[0].get("entries") or [] if e.get("key") == key]
    if not chapters or len(chapters) != len(wanted):
        raise ToolValidationError(
            bilingual(f"知识条目找不到：{domain}/{entry.get('key')}（章节登记里的章不在包内）。",
                      f"Unknown knowledge key: {domain}/{entry.get('key')} (chapters listed but missing from the pack)."),
            code="knowledge.helpdoc.unknown_key",
            details={"domain": domain, "key": entry.get("key"), "missing_keys": sorted(set(wanted) - {f"{e.get('key')}" for e in chapters})},
        )
    src = home.get("source") or {}
    return {
        "domain": f"{ref['domain']}",
        "category": (home.get("categories") or [{}])[0].get("name"),
        "key": chapters[0].get("key"),
        "keys": wanted,
        "query_normalized": {"key": chapters[0].get("key")},
        "title": f"{home.get('label')}（全册 {len(chapters)} 章）",
        "rendered_text": _helpdoc_combined(chapters),
        "source": "xingque_help_docs",
        "bundle_version": src.get("upstream_app_version"),
        "provenance": {**src, "tab": wanted},
        "citation": f"星阙操作手册 · {home.get('label')}（全册 {len(chapters)} 章；{src.get('file')} @ 星阙 {src.get('upstream_app_version')}）",
        "via": via,
    }


# --- 全文检索：跨全部知识域；检索的文本就是 knowledge_read 返回的文本 ----------------------------

# 星座的通行异名。read 的键是英文、标签各家译法不同；搜索要让用户说哪个都能到。
_SIGN_VARIANTS = {
    "Aries": ("白羊", "牡羊"), "Virgo": ("处女", "室女"), "Libra": ("天秤", "天平"), "Sagittarius": ("射手", "人马"),
    "Capricorn": ("摩羯", "魔羯", "山羊"), "Aquarius": ("水瓶", "宝瓶"),
}
_NODE_NAMES = {"North Node": ("北交点",), "South Node": ("南交点",)}
_ASPECT_NAMES = {
    "0": ("合相", "合"), "60": ("六分相", "六合相"), "90": ("四分相", "刑相"), "120": ("三分相", "拱相", "三合相"),
    "180": ("对分相", "冲相", "对冲"),
}
_MANUAL_ALIASES = {"suzhan": ("宿占",)}  # 上游页面叫「宿盘」，技法与工具都叫宿占
_CN_NUMERALS = ("一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一", "十二")
_SHEN_SUFFIX = re.compile(r"[子丑寅卯辰巳午未申酉戌亥]神$")
_PARENTHETICAL = re.compile(r"[（(].*?[）)]$")
_CJK_TEXT = re.compile(r"[㐀-鿿]")
# 查询里点名的领域：「六爻起卦」的「六爻」是在说去哪本手册找，别的手册提到「起卦」不该排到前面。
_DOMAIN_WORDS = {
    "八字": ("bazi", "bazi_pithy"), "紫微": ("ziwei",), "紫微斗数": ("ziwei",), "奇门": ("dunjia", "qimen"), "奇门遁甲": ("dunjia", "qimen"),
    "遁甲": ("dunjia", "qimen"), "六壬": ("liureng_manual", "liureng"), "大六壬": ("liureng_manual", "liureng"), "太乙": ("taiyi",),
    "六爻": ("guazhan",), "梅花易数": ("meihua", "guazhan"), "梅花": ("meihua", "guazhan"), "塔罗": ("tarot",), "印度": ("india",), "印度占星": ("india",), "合盘": ("relative",), "择日": ("zeri",),
    "节气": ("jieqi",), "三式": ("sanshi",), "玄史": ("xuanshi",), "演禽": ("yanqin",), "一掌经": ("yizhangjing",), "占星": ("astro_manual", "astro"),
}
_NAMED_DOMAIN_ONLY = 0.05
_NAMED_DOMAIN_BOOST = 2.0
# 裸词查询时往后放的条目（2026-11-11 深审 K-2）：手册里讲界面的页（右栏标签、排盘设置、快捷键…）与一行口诀。
# 它们常把词提一遍却不讲它，「用神」「长生」「互容」排第一的都是这种页。仍在结果里，只是排在专讲这个词的条目后面。
_ASIDE_FACTOR = 0.5
_UI_KEY_WORDS = ("右栏", "页签", "标签", "设置", "显示", "快捷键", "配色", "档案管理", "检索与筛选", "分页", "导入", "导出", "保存",
                 "使用提示", "挂载", "接口", "模版", "操作", "资料范围", "视角", "图层", "时间播放", "点选", "排障", "AI")
_UI_DOMAINS = frozenset({"aianalysis", "astrodata_manual", "planetarium", "astro3d"})
_ONE_LINER_CHARS = 40
_HEADWORD_BONUS = 5.0  # 小于档内相关度的跨度（30），只在同档、相关度相近时起作用
_SECTION_BONUS = 5.0
_NAMED_TERM_BONUS = 1.0  # 多词查询里，条目自己的名字含其中一个词
_THIN_RESULT = 3  # 比这还少又没有点名命中：多半是整串碰巧在哪儿连着出现过一次，补上切开后的结果
_TIER_SCORE = {3: 100.0, 2: 60.0, 1: 30.0, 0: 0.0}  # 全等 > 名字里含 > 标题里含 > 只在正文
_RELEVANCE_SPAN = 30.0  # 相关度压进 [0, 30)：档内按相关度排，永远越不过上一档


# 英文术语 → 语料里的中文词（2026-11-11 深审 K-3）。只收语料自己中英对照过的：英文在语料里出现过，并且与这个中文词写在一起
# （「主限法（Primary Direction）」这类），测试逐条核对，还要求中文词有命中。语料里没有英文写法的词（combust、retrograde…）
# 不收：零命中时给近似标题建议，并说明语料是中文写的，而不是替语料编一个译名。中文一侧必须是语料里的标题 / 小节名 / 加粗词
# （search_vocabulary）：grand trine→大三角 这类只在正文里对照过的没有收。
# 上游 v3.14.0（一技法一章）之后「写在一起」有两种：正文里中英并写（「主限法（Primary Direction）」），或者英文就是上游给这一章
# 起的章节键（prenatalsyzygy ↔ 章名「产前朔望」：新手册正文不再逐法列英文名，键还在）。那一版正文里删掉了英文的两个词
# （half-sum、chorography）随之拿掉；次限推运的章名改成了「推运」。
TERM_ALIASES: dict[str, str] = {
    "firdaria": "法达星限", "profection": "小限法", "solar return": "太阳返照",
    "lunar return": "月亮返照", "solar arc": "太阳弧", "primary direction": "主限法", "secondary progression": "推运",
    "zodiacal releasing": "黄道星释", "lot of fortune": "福点", "lot of spirit": "精神点", "lot of marriage": "婚姻点",
    "composite": "组合盘", "relocation": "重置盘", "draconic": "龙盘",
    "orb": "容许度", "whole sign": "整宫", "house system": "分宫制", "transits": "流年法", "mundane": "世俗盘",
    "ephemeris": "星历", "decennials": "十年大运", "distributions": "界推运",
    "planetary ages": "行星年龄", "ages of man": "行星年龄", "planetary arc": "行星弧", "persian directed": "波斯向运",
    "prenatal syzygy": "产前朔望", "lunation phase": "月相推运", "extra returns": "多重回归", "triplicity rulers": "三分主星",
    "time lords": "时主轮转", "transform chart": "变换盘", "zodiac systems": "黄道制", "nine star": "九星气学",
    "thema mundi": "世界范式盘", "muhurta": "择时", "varga": "分盘", "eminence": "显赫程度", "melothesia": "身体部位",
    "klimata": "七气候带", "age point": "年龄推进点", "hyleg": "生命主", "alcocoden": "寿主星", "promittor": "迫星",
    "significator": "应星",
}

# 语料没有中英并写、但叫法公认的英文术语（审计 O-08 / 待决项 5 对照层）：值必须是语料里的词（标题 / 小节名 / 加粗词），测试守。
# void of course 在古典占星中文文献里就是「月亮空亡」（卜卦 / 择日手册「月亮空亡」口径）；不收任何语料里没有的中文词。
CURATED_TERM_ALIASES: dict[str, str] = {
    "void of course": "月亮空亡", "void-of-course": "月亮空亡", "voc moon": "月亮空亡",
    "primary directions": "主限法", "zodiacal release": "黄道星释",
    # 上游 v3.18.0 重写手册后正文不再并写这几个英文名
    "davison": "时空中点盘", "decans": "三十六旬", "tropical": "回归黄道", "sidereal": "恒星黄道",
}

# 同一个东西上游两处叫法不同：工具正文 / 工具说明叫「黄道释放」（astroAiSnapshot.js），手册叫「黄道星释」。
# 检索时把左边换成右边（右边是手册章名）；两边都是上游原文，不是 skill 编的。
# 后两条：导出登记表的技法名 → 本技法手册名（对照层守卫 tests/test_fix314_knowledge_terms.py：每个技法名都得搜得到）。
# 上游 v3.16.0 把希腊点叫法统一（「幸运点」→「福点」、Radix「本源点」→「光耀点」），新语料里旧名一处都没有了；用户 / AI 照旧名问时
# 换成新名（右边是新语料里的条目名）。
CJK_TERM_ALIASES: dict[str, str] = {"黄道释放": "黄道星释", "七政四余·张果": "七政四余", "印度律盘": "印度占星",
                                    "幸运点": "福点", "本源点": "光耀点"}


def _apply_term_aliases(query: str) -> tuple[str, list[tuple[str, str]]]:
    aliased, used = retrieval.apply_aliases(query, {**TERM_ALIASES, **CURATED_TERM_ALIASES})
    for source, target in CJK_TERM_ALIASES.items():
        if source in aliased:
            aliased = aliased.replace(source, target)
            used = [*used, (source, target)]
    return aliased, used


# 术语索引（待决项 5 机械层）：语料里「**术语**：定义句」的句子。零新增文字，出处可读回。
_DEFINITION = re.compile(r"\*\*([^*\n]{2,12})\*\*\s*[:：]\s*([^\n]{4,400})")


@lru_cache(maxsize=1)
def term_index() -> dict[str, tuple[tuple[SearchDoc, str], ...]]:
    found: dict[str, list[tuple[SearchDoc, str]]] = {}
    for doc in search_docs():
        for match in _DEFINITION.finditer(doc.body):
            sentence = re.split(r"(?<=[。；;])|\*\*", match.group(2))[0].strip().rstrip("，,、")
            if len(sentence) < 4:
                continue
            term = retrieval.normalize(match.group(1)).strip()
            rows = found.setdefault(term, [])
            if all(row[0] is not doc for row in rows):
                rows.append((doc, f"{match.group(1).strip()}：{sentence}"))
    return {term: tuple(rows[:3]) for term, rows in found.items()}


@lru_cache(maxsize=1)
def search_vocabulary() -> frozenset[str]:
    """语料自己标出来的词：条目名、手册名、领域词、写法异体、分类名，以及正文里的小节名 / 加粗 / 「引号」词（按分隔符切开）。

    零命中改写切词时优先用它（2026-11-11 深审 K-1）：「八字里的用神」该切成「八字 / 用神」，不是「八 / 字里 / 用神」。"""
    raw: set[str] = set(_DOMAIN_WORDS) | {spelling for pair in retrieval.SPELLING_VARIANTS for spelling in pair}
    for doc in search_docs():
        raw |= set(doc.names) | {doc.category}
        for pattern in _MARKED:
            raw.update(match.group(1) for match in pattern.finditer(doc.body))
    for bundle in load_knowledge_bundles().values():
        raw.add(f"{bundle.get('label') or ''}".split(" · ")[0])
    words: set[str] = set()
    for item in raw:
        for part in _VOCAB_SPLIT.split(retrieval.normalize(item)):
            part = part.strip()
            if 2 <= len(part) <= 8 and (retrieval.CJK_RUN.fullmatch(part) or re.fullmatch(r"[a-z][a-z\-]+", part)):
                words.add(part)
    return frozenset(words)


_MARKED = (re.compile(r"\*\*([^*\n]{2,24})\*\*"), re.compile(r"「([^」\n]{2,16})」"), re.compile(r"^#{1,6}\s*(.+)$", re.M),
           re.compile(r"【([^】\n]{2,16})】"))
_VOCAB_SPLIT = re.compile(r"[\s/／·・、，,：:；;（）()「」【】<>《》|≠=+*#\-—…。！？!?●○◆◇▸▶•\[\]\d]+")


# 自备知识库的域 id 与叫法。字面量与 knowledge/user.py 的 USER_DOMAIN 相同（那边 import 本模块，反过来会成环；测试钉两处相等）。
USER_DOMAIN = "user"
_USER_DOMAIN_NAMES = ("自备知识库", "自备", "笔记", "我的笔记", "用户笔记", "notes", "my notes", "user notes")
# 不在随包知识里、只有 service 入口能取的域：自备知识库（用户的文件）与典籍（引擎里的古籍库）
_SERVICE_DOMAINS = {USER_DOMAIN: _USER_DOMAIN_NAMES[0], classics.DOMAIN: classics.LABEL}
_DOMAIN_KEY_NOISE = re.compile(r"[\s_\-·・/／()（）]+")


def _domain_key(name: Any) -> str:
    """域名比较用的键：全半角 / 繁简 / 大小写归一，再去掉空白与连接符（`Bazi-Pithy`、`bazi pithy`、`八字四柱·操作手册` 都认）。"""
    return _DOMAIN_KEY_NOISE.sub("", retrieval.normalize(f"{name or ''}"))


@lru_cache(maxsize=1)
def domain_names() -> dict[str, str]:
    """归一后的叫法 → 域 id。来源只有三处：域 id、手册自己的显示名（整名 / 「·」前半 / 去括号）、查询点名领域用的 `_DOMAIN_WORDS`。

    先登记的不被覆盖：「八字」是 `_DOMAIN_WORDS` 里排第一的 bazi，不是名字里也带「八字」的断语库。
    """
    bundles = load_knowledge_bundles()
    names: dict[str, str] = {}

    def add(name: str, domain: str) -> None:
        key = _domain_key(name)
        if key:
            names.setdefault(key, domain)

    for domain in sorted(bundles):
        add(domain, domain)
    for name in (USER_DOMAIN, *_USER_DOMAIN_NAMES):
        add(name, USER_DOMAIN)
    for name in (classics.DOMAIN, *classics.NAMES):
        add(name, classics.DOMAIN)
    for word, targets in _DOMAIN_WORDS.items():
        add(word, targets[0])
    for domain in sorted(bundles):
        label = f"{bundles[domain].get('label') or ''}"
        head = label.rsplit("·", 1)[0].strip()
        for name in (label, head, re.sub(r"[（(].*?[）)]", "", head)):
            add(name, domain)
    return names


def domain_listing(*, with_user: bool = True) -> list[dict[str, str]]:
    """可用的域：[{domain, label}]。报错与 registry 用同一份。"""
    bundles = load_knowledge_bundles()
    listing = [{"domain": domain, "label": f"{bundles[domain].get('label') or ''}"} for domain in sorted(bundles)]
    if with_user:
        listing.extend({"domain": domain, "label": label} for domain, label in _SERVICE_DOMAINS.items())
    return listing


def unknown_domain_error(name: Any, *, with_user: bool = True) -> ToolValidationError:
    text = f"{name or ''}".strip()
    listing = domain_listing(with_user=with_user)
    names = domain_names()
    near = difflib.get_close_matches(_domain_key(text), list(names), n=3, cutoff=0.6)
    suggestions = list(dict.fromkeys(names[key] for key in near if with_user or names[key] not in _SERVICE_DOMAINS))
    hint_zh = f"是不是：{'、'.join(suggestions)}？" if suggestions else ""
    hint_en = f" Did you mean: {', '.join(suggestions)}?" if suggestions else ""
    # 消息里只放显示名的前半：整名里有「 / 」，会和双语分隔符撞上（完整显示名在 details.valid_domains）。
    shown_zh = "、".join(f"{row['domain']}（{row['label'].rsplit('·', 1)[0].strip()}）" if row["label"] else row["domain"] for row in listing)
    return ToolValidationError(
        bilingual(
            f"没有这个知识域：{text}。{hint_zh}可用的域（id 或中文名都行，繁简、大小写不限）：{shown_zh}。",
            f"Unknown knowledge domain: {text}.{hint_en} Valid domains (an id or its Chinese display name, either script, any case): "
            f"{', '.join(row['domain'] for row in listing)}.",
        ),
        code="knowledge.unknown_domain",
        # `accepted`：与其余「值不在可选表里」的错误同一个键（report.format_unsupported 等，MCP 错误契约测试按它读）；
        # `valid_domains` 带显示名，给要念给用户听的客户端。
        details={"domain": text, "accepted": [row["domain"] for row in listing], "valid_domains": listing, "suggestions": suggestions},
    )


def canonical_domain(name: Any, *, with_user: bool = False) -> str:
    """`domain` 参数 → 域 id。认 id、显示名、繁体、任意大小写；认不出抛一条带可用清单的双语错误（三处入口同一条）。

    `with_user`：自备知识库（user）与典籍（classics）在这个入口能不能用。内置语料自己的函数不认它们。
    """
    domain = domain_names().get(_domain_key(name))
    if domain is None or (domain in _SERVICE_DOMAINS and not with_user):
        raise unknown_domain_error(name, with_user=with_user)
    return domain


def domain_also_named(name: Any) -> tuple[str, ...]:
    """这个叫法在 `_DOMAIN_WORDS` 里还指着哪些别的域（「八字」→ 过滤用 bazi，另有 bazi_pithy）：过滤只取一个域，其余要说出来。"""
    key = _domain_key(name)
    return next((targets[1:] for word, targets in _DOMAIN_WORDS.items() if _domain_key(word) == key), ())



@dataclass(frozen=True)
class SearchDoc:
    domain: str
    category: str
    key: str
    title: str
    body: str
    citation: str
    names: frozenset[str]  # 归一后的「这一条叫什么」：键、中文标签、别名
    fields: tuple[tuple[str, float], ...]  # (归一文本, 权重)
    label: str = ""  # 手册条目的章名（键是上游的运行时键，如 primarydirect）；别的域是空串
    former: tuple[str, ...] = ()  # 改版前的章名
    sections: frozenset[str] = frozenset()  # 手册正文里小节标题写的名目（「### 四化(化禄·权·科·忌)」→ 四化）

    @property
    def haystack(self) -> str:
        return "\n".join(text for text, _ in self.fields)

    def read(self) -> dict[str, str]:
        return {"domain": self.domain, "category": self.category, "key": self.key}


def _coordinates() -> Iterator[tuple[str, str, str]]:
    """全部 (domain, category, key)：四种 bundle 形状都在这一处。"""
    bundles = load_knowledge_bundles()
    for domain in sorted(bundles):
        bundle = bundles[domain]
        if bundle.get("schema") == "horosa.knowledge.helpdoc.v1":
            for cat in bundle.get("categories") or []:
                yield from ((domain, f"{cat.get('name')}", f"{entry.get('key')}") for entry in cat.get("entries") or [])
        elif domain == "liureng":
            yield from ((domain, "shen", key) for key in bundle.get("shen_entries") or {})
            yield from ((domain, "house", key) for key in bundle.get("jiang_info") or {})
        else:
            for category, entries in (bundle.get("categories") or {}).items():
                if isinstance(entries, dict):
                    yield from ((domain, category, f"{key}") for key in entries)


def _helpdoc_entry(bundle: dict[str, Any], category: str, key: str) -> dict[str, Any]:
    for cat in bundle.get("categories") or []:
        if cat.get("name") == category:
            return next((entry for entry in cat.get("entries") or [] if entry.get("key") == key), {})
    return {}


def _is_manual_home(bundle: dict[str, Any], category: str, key: str) -> bool:
    """一本手册的首章：上游打开帮助时默认停在这一章（HelpBook.resolveChapterKey「都不中回首章」）。"""
    cats = bundle.get("categories") or []
    first = (cats[0].get("entries") or [{}])[0] if cats and cats[0].get("name") == category else {}
    return bool(bundle.get("groups")) and first.get("key") == key


def _entry_names(domain: str, category: str, key: str, title: str) -> set[str]:
    """这一条的所有叫法，用的是 knowledge_read 认的同一批表。检索此前完全不看这些表：read 查得到的 40 个星体标签，搜索有 18 个搜不到。"""
    bundles = load_knowledge_bundles()
    bundle = bundles[domain]
    names = {key, title}
    if bundle.get("schema") == "horosa.knowledge.helpdoc.v1":
        entry = _helpdoc_entry(bundle, category, key)
        names |= {f"{entry.get('label') or ''}", *(f"{alias}" for alias in entry.get("aliases") or ()), *_MANUAL_ALIASES.get(key, ()),
                  *(entry.get("former_names") or ())}
        if _is_manual_home(bundle, category, key):  # 「奇门遁甲」这种查询，到这本手册的首章（总览）
            names.add(f"{bundle.get('label') or ''}".split(" · ")[0])
    elif domain == "astro":
        labels = {*(value for value in (ASTRO_LABELS.get(key), (bundle.get("labels") or {}).get(key)) if value)}
        names |= labels | {_PARENTHETICAL.sub("", label) for label in labels} | set(_NODE_NAMES.get(key, ()))
        if category == "sign":
            spoken = labels | set(_SIGN_VARIANTS.get(key, ()))
            names |= spoken | {f"{name}座" for name in spoken}
        elif category == "aspect":
            names |= set(_ASPECT_NAMES.get(key, ())) | {f"{key}度", f"{key}°"}
        elif category == "house" and key.removeprefix("House").isdigit():
            number = int(key.removeprefix("House"))
            names |= {f"第{_CN_NUMERALS[number - 1]}宫", f"第{number}宫", f"{_CN_NUMERALS[number - 1]}宫", f"house {number}"}
    elif domain == "qimen":
        names |= {alias for table in (QIMEN_GOD_ALIASES, QIMEN_STAR_ALIASES) for alias, target in table.items()
                  if target == key and len(alias) > 1}
    elif domain == "liureng":
        names.add(_SHEN_SUFFIX.sub("", title))
        names |= {alias for alias, target in (bundle.get("jiang_aliases") or {}).items() if target == key}
    return {retrieval.normalize(name) for name in names if name}


def _search_doc(domain: str, category: str, key: str) -> SearchDoc:
    """一条检索文档。正文取 knowledge_read 的 rendered_text：搜到的就是读到的，每个坐标都能读回由这里保证。

    此前递归收集条目里所有字符串，奇门条目的 `text` / `blank` 块类型标记占了 31% 的「正文」，摘要里全是这些词。
    """
    read = read_knowledge_entry({"domain": domain, "category": category, "key": key})
    title, body = f"{read.get('title') or key}", f"{read.get('rendered_text') or ''}"
    named_category = category if _CJK_TEXT.search(category) and category != "手册" else ""
    names = _entry_names(domain, category, key, title)
    # 手册正文里的小节标题（`## …`）按标题计分：上游 v3.18.0 把章名改成口语短句（「照哪一派来排」「把时间填准」），讲什么只写在小节标题里。
    lines = body.split("\n") if category == "手册" else []
    headings = "\n".join([named_category, *dict.fromkeys(line.lstrip("#").strip() for line in lines if line.startswith("#"))])
    fields = ((retrieval.normalize(title) + "\n" + "\n".join(sorted(names)), retrieval.FIELD_WEIGHTS["title"]),
              (retrieval.normalize(headings), retrieval.FIELD_WEIGHTS["heading"]),
              (retrieval.normalize("\n".join(line for line in lines if not line.startswith("#")) if lines else body), retrieval.FIELD_WEIGHTS["body"]))
    bundle = load_knowledge_bundles()[domain]
    entry = _helpdoc_entry(bundle, category, key) if bundle.get("schema") == "horosa.knowledge.helpdoc.v1" else {}
    label = f"{entry.get('label') or ''}"
    sections = frozenset(part.strip() for part in _VOCAB_SPLIT.split(retrieval.normalize(headings)) if len(part.strip()) > 1)
    return SearchDoc(domain, category, key, title, body, f"{read.get('citation') or ''}", frozenset(names), fields, label,
                     tuple(entry.get("former_names") or ()), sections)


@lru_cache(maxsize=1)
def search_docs() -> tuple[SearchDoc, ...]:
    """检索语料。bundle 是只读打包数据，进程内建一次。"""
    return tuple(_search_doc(*coordinate) for coordinate in _coordinates())


def _is_aside(doc: SearchDoc) -> bool:
    if doc.domain == "bazi_pithy":
        return len(doc.body) - len(doc.title) < _ONE_LINER_CHARS
    return doc.category == "手册" and (doc.domain in _UI_DOMAINS or any(word in name for word in _UI_KEY_WORDS for name in (doc.label or doc.key, *doc.former)))


def _term_group(term: tuple[str, ...]) -> str:
    """同一个词的不同写法（七杀 / 七煞）算一个词：AND 只要求其中一种写法出现。"""
    joined = "".join(term)
    return min(joined, retrieval._VARIANT_OF.get(joined, joined))


def _tier(doc: SearchDoc, exact: str, tokens: tuple[str, ...]) -> int:
    if exact in doc.names:
        return 3
    if tokens and len(exact) > 1 and any(retrieval.term_count(name, tokens) for name in doc.names):
        return 2
    return 1 if tokens and retrieval.term_count(doc.fields[0][0], tokens) else 0


def _rank(corpus: list[SearchDoc], query: str, df: dict[tuple[str, ...], int],
          stats: dict[str, Any] | None = None) -> list[tuple[float, bool, SearchDoc]]:
    """(分数, 是否全等, 文档)，分数降序。分数 = 档位底分 + 相关度：同一档内按相关度排，不会再一片同分。

    2026-11-11 深审 K-2：
    - 查询里点名的领域词（「八字 用神」的「八字」）只用来加权，不再自己贡献相关度：此前「八字断语库」的标题里就有「八字」，
      一行口诀凭标题把专讲用神的条目挤到第三。
    - 去掉领域词后只剩一个词（裸词）：讲界面的手册页与一行口诀乘 _ASIDE_FACTOR，仍在结果里。
    - 两个以上的词：同时含全部词的排在只含部分词的前面；`stats["match_mode"]` = all / any（没有一条全含时退回 any）。"""
    parsed = retrieval.parse_query(query)
    exact = retrieval.normalize(query).strip()
    tokens = retrieval.TOKEN.findall(exact)
    whole = tuple(tokens) if " " not in exact else ()
    n_docs = max(len(corpus), 1)
    avg_len = sum(len(doc.haystack) for doc in corpus) / n_docs if corpus else 1.0
    for term in parsed.scored:
        if term not in df:
            df[term] = sum(1 for doc in corpus if retrieval.term_count(doc.haystack, term))
    ranked: list[tuple[float, bool, SearchDoc]] = []
    named = {term: _DOMAIN_WORDS["".join(term)] for term in parsed.scored if "".join(term) in _DOMAIN_WORDS}
    topic_terms = [term for term in parsed.scored if term not in named]
    groups = {_term_group(term) for term in topic_terms}
    bare = len(groups) == 1
    covers_all: dict[int, bool] = {}
    # 条目自己的名字：手册条目是章名，别的域是键与别名，再加分类名（断语库的「流年」类）。不含「书名 · 章名」的整条标题：书名里的词每一章都有
    own_name = ({id(doc): "\n".join([*sorted(name for name in doc.names if " · " not in name), doc.fields[1][0]]) for doc in corpus}
                if len(groups) > 1 else {})
    for doc in corpus:
        by_term = {
            term: retrieval.bm25(sum(weight * retrieval.term_count(text, term) for text, weight in doc.fields),
                                 df[term], n_docs, len(doc.haystack), avg_len)
            for term in parsed.scored}
        topic = sum(score for term, score in by_term.items() if term not in named)
        relevance = topic if topic_terms else sum(by_term.values())
        in_named_domain = any(doc.domain in domains for domains in named.values())
        if topic and in_named_domain:
            relevance *= _NAMED_DOMAIN_BOOST
        elif in_named_domain and topic_terms:
            relevance = _NAMED_DOMAIN_ONLY  # 只沾了点名的领域、没讲到要问的词：垫在后面，但先于别的手册里顺带提到这个领域名的
        # 多词查询只降「保存 / 交给 AI」这类章：它讲的是哪些内容会交给 AI，几个词恰好都列到，却一个也不讲（v3.18.0 每本手册都有一章）
        if (_is_aside(doc) if bare else doc.category == "手册" and "AI" in doc.label) and not any(
                by_term[term] and retrieval.term_count(text, term) for term in topic_terms for text, _ in doc.fields[:2 if bare else 1]):
            # 只在正文里顺带提到才往后放：词出现在条目名 / 分类名里（「三字诀」「八字排盘设置」）就是在问这一条
            relevance *= _ASIDE_FACTOR
        tier = _tier(doc, exact, whole)
        if tier == 0 and relevance <= 0 and not any(by_term.values()):
            continue
        # 「全含」：每个词都出现；条目名正好是其中一个词的（「太阳天蝎」里的「太阳」「天蝎」两条）也算——它就是在讲那个词。
        covers_all[id(doc)] = len(groups) > 1 and (
            groups <= {_term_group(term) for term in topic_terms if by_term[term] > 0}
            or any("".join(term) in doc.names for term in topic_terms))
        base = _TIER_SCORE[tier]
        if tier == 2 and any(name.startswith(exact) for name in doc.names):
            base += _HEADWORD_BONUS  # 名字以这个词开头（「四化与运限」之于「四化」）：比词只在名字中间出现的更像是在讲它
        if len(groups) > 1 and own_name.get(id(doc)):
            # 多词查询没有「名字里含」这一档（档位按整句判）。条目自己的名字里有其中一个词（「判断 用神」之于「用神动变」）：
            # 比几个词只在正文里凑齐的条目更像是在讲它。每个词加一点，只够在相关度相近时分先后。
            base += _NAMED_TERM_BONUS * len({_term_group(term) for term in topic_terms
                                             if len("".join(term)) > 1 and retrieval.term_count(own_name[id(doc)], term)})
        if tier < 2 and (in_named_domain or not named):
            base += _SECTION_BONUS * len({_term_group(term) for term in topic_terms if "".join(term) in doc.sections}) / max(len(groups), 1)
        ranked.append((round(base + _RELEVANCE_SPAN * relevance / (1 + relevance), 4), tier == 3, doc))
    ranked.sort(key=lambda row: (not covers_all.get(id(row[2])), -row[0], row[2].domain, row[2].category, row[2].key))
    if stats is not None and len(groups) > 1:
        stats["match_mode"] = "all" if any(covers_all.values()) else "any"
        stats["terms"] = sorted(groups)
    return ranked


def rewrite_query(query: str) -> str | None:
    """检索会怎么改写这句话（英文换中文 + 去问句外壳 + 按语料词表切词），不管原句有没有命中；没得改返回 None。

    search_knowledge 只在原句命中太少时才改写；这里给评测与测试一个不依赖命中数的入口（contracts/knowledge_question_rewrite.json）。"""
    aliased, used = _apply_term_aliases(query)
    # 英文已经换成语料里的中文词：不再切（「主限法」切开只会变成「主限」）。中文旧名换新名（「幸运点在哪里看」→「福点在哪里看」）照常切。
    if any(re.search(r"[a-z]", source) for source, _ in used):
        return aliased
    corpus = search_docs()
    whole_query = retrieval.normalize(aliased)
    rewritten = retrieval.expand_query(
        aliased, retrieval.cached(lambda term: 0 if term == whole_query else sum(1 for doc in corpus if term in doc.haystack)),
        len(corpus), search_vocabulary())
    return rewritten or (aliased if used else None)


def corpus_suggestions(query: str, domain: str | None = None, *, limit: int = 5) -> list[str]:
    """零命中时的「是不是想搜」：与查询最接近的条目名 / 语料词（difflib），英文查询还对英文别名比。"""
    text = retrieval.normalize(query).strip()
    names = {name for doc in search_docs() if not domain or doc.domain == domain for name in doc.names
             if 2 <= len(name) <= 12 and " · " not in name}
    pool = sorted(names | search_vocabulary())
    found = difflib.get_close_matches(text, pool, n=limit, cutoff=0.5)
    if re.search(r"[a-z]", text):
        found += [TERM_ALIASES[english] for english in difflib.get_close_matches(text, list(TERM_ALIASES), n=limit, cutoff=0.6)]
    if not found and retrieval.CJK_RUN.search(text):
        # 整句没有相近的名字（「财多身弱」）：给出它里面语料确实在讲的短词（「身弱」），长的在前、少见的在前
        docs = [doc for doc in search_docs() if not domain or doc.domain == domain]
        pieces = [text[i:i + size] for size in (3, 2) if len(text) > size for i in range(len(text) - size + 1)]
        seen = {piece: sum(piece in doc.haystack for doc in docs) for piece in dict.fromkeys(pieces) if retrieval.CJK_RUN.fullmatch(piece)}
        for piece in sorted((p for p, count in seen.items() if count > 1), key=lambda p: (-len(p), seen[p])):
            if not any(piece in longer for longer in found):
                found.append(piece)
    return list(dict.fromkeys(found))[:limit]


def no_match(query: str, suggestions: list[str]) -> dict[str, Any]:
    """零命中的说明（双语）：语料是中文写的；给出建议词。"""
    english = bool(re.search(r"[A-Za-z]", query)) and not retrieval.CJK_RUN.search(retrieval.normalize(query))
    tried = "、".join(suggestions)
    zh = ("内置知识是中文写的，英文词多半搜不到：换成中文术语再搜。" if english else "没有找到：换个说法，或拆成更短的词（两个字也能查）。")
    en = ("The bundled knowledge is written in Chinese, so most English words find nothing: search with the Chinese term."
          if english else "Nothing found: rephrase, or use shorter terms (two Chinese characters are enough).")
    if suggestions:
        zh += f"相近的词：{tried}。"
        en += f" Closest terms: {', '.join(suggestions)}."
    return {"suggestions": suggestions, "no_match": bilingual(zh, en)}


def search_knowledge(payload: dict[str, Any], *, depth: int | None = None) -> dict[str, Any]:
    """`knowledge_read` 的 query 模式：跨全部知识域全文检索。

    排序：全等（键 / 中文名 / 别名）> 名字里含 > 标题里含 > 只在正文；档内按 BM25，同分按 (domain, category, key)，
    同一 query 永远同一结果。整句零命中时改写一次（去问句外壳、切开连写的词），结果带 `expanded_query`。
    `depth`：内部翻页用，一次取够这么多条。
    """
    query = f"{payload.get('query') or ''}".strip()
    if not query:
        raise ToolValidationError(
            bilingual("检索词是空的：给 query 一个词。", "knowledge search requires a non-empty `query`"),
            code="knowledge.search.empty_query",
            details={},
        )
    domain_filter = canonical_domain(payload.get("domain")) if f"{payload.get('domain') or ''}".strip() else None
    try:
        limit = int(payload.get("limit") or 8)
    except (TypeError, ValueError):
        limit = 8
    limit = max(1, min(limit, 20))
    corpus = [doc for doc in search_docs() if not domain_filter or doc.domain == domain_filter]
    df: dict[tuple[str, ...], int] = {}
    # 英文术语先换成语料里的中文词（语料是中文写的）：「primary direction」→「主限法」。换了什么写进 aliases_used。
    aliased, used = _apply_term_aliases(query)
    stats: dict[str, Any] = {}
    ranked = _rank(corpus, aliased, df, stats)
    expanded = aliased if used else None
    if len(ranked) < _THIN_RESULT and " " not in aliased and not any(row[1] for row in ranked):
        whole_query = retrieval.normalize(aliased)
        rewritten = retrieval.expand_query(
            aliased, retrieval.cached(lambda term: 0 if term == whole_query else sum(1 for doc in corpus if term in doc.haystack)),
            len(corpus), search_vocabulary())
        if rewritten:
            expanded = rewritten
            found = {id(row[2]) for row in ranked}  # 原查询的命中留在前面：改写只补不换
            stats = {}
            ranked = [*ranked, *(row for row in _rank(corpus, rewritten, df, stats) if id(row[2]) not in found)]
    terms = [term for term in retrieval.parse_query(expanded or query).terms if term]
    # 术语定义句（待决项 5 机械层）：查的就是一个术语时，条目里有「**术语**：定义」的那一句随命中带出（`definition`）。
    # 不改排序：把带定义句的条目提到最前试过两种（全部提 / 只提非界面页），dev 与 seen 两套评测 hit@1 都跌破下限
    # （界面页的「**标签**：」把讲这个词的条目挤下去），按 AGENTS §4.3.1 不收。
    folded = retrieval.normalize(aliased).strip()
    definitions = {id(doc): sentence for doc, sentence in term_index().get(folded, ())} if " " not in folded else {}
    matches = [
        {
            "domain": doc.domain,
            "category": doc.category,
            "key": doc.key,
            "title": doc.title,
            "score": score,
            "snippet": retrieval.snippet(doc.body, terms),
            "citation": doc.citation,
            "read": doc.read(),
            **({"exact": True} if exact else {}),
            **({"definition": definitions[id(doc)]} if id(doc) in definitions else {}),
        }
        for score, exact, doc in ranked[: depth or limit]
    ]
    result = {
        "mode": "search",
        "query": query,
        "domain": domain_filter,
        "limit": limit,
        "total_scanned": len(corpus),
        "total_matched": len(ranked),
        "matches": matches,
        "bundle_version": load_knowledge_index().get("bundle_version"),
    }
    if expanded:
        result["expanded_query"] = expanded
    if used:
        result["aliases_used"] = [[english, chinese] for english, chinese in used if chinese]
    if stats.get("match_mode"):
        result["match_mode"] = stats["match_mode"]
        if stats["match_mode"] == "any":
            result["warnings"] = [bilingual(
                f"没有一条同时含全部检索词（{'、'.join(stats['terms'])}），下面是只含其中一部分的结果。",
                f"No entry contains all of the search terms ({', '.join(stats['terms'])}); these match only some of them.")]
    if ranked and " " not in folded and not definitions and not any(row[0] >= _TIER_SCORE[2] for row in ranked):
        # 只在正文里顺带提到（审计 O-08 / 待决项 5）：如实说没有定义条目，免得把一段不相干的手册当成解释。
        result["warnings"] = [*result.get("warnings", []), bilingual(
            f"知识库里没有「{query}」的定义条目；下面是正文里提到它的地方，不要当定义引。",
            f"The knowledge base has no entry defining \"{query}\"; these are passages that mention it — do not cite them as a definition.")]
    if not ranked:
        result.update(no_match(query, corpus_suggestions(query, domain_filter)))
    if looks_traditional(query):
        result["query_folded"] = fold_to_simplified(query)
    return result
