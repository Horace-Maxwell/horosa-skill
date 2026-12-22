"""交互盘面卡片（MCP Apps 扩展 `io.modelcontextprotocol/ui`，v0.57.0-dev）。

支持 MCP Apps 的客户端调这几个技法工具时，结果旁边多一张可点的盘：盘面 SVG 由服务端用星阙 app 原版画法画好
（与报告盘图同一套：reports/figures.extract_figures → reports/app_charts.attach_app_svgs），放进结果的
`_meta["horosa/card"]`；客户端在沙箱 iframe 里打开 `card_uri()` 指的页面（data/mcp_apps/chart-card.html）显示它。

零回归的三道闸：
- 只有客户端在 initialize 里声明了这个扩展（且列出 `text/html;profile=mcp-app`）才画卡片——不支持的客户端
  一个字节都不多，正文、阅读视图、预算全照旧；
- 画不出（没有 node / 旧 runtime 没带 app-charts / 这次结果没有那张盘 / SVG 过大）就不出卡片，正文不受影响；
- `HOROSA_MCP_APPS=0` 整个关掉：工具不带 `_meta.ui`，服务器不声明扩展。

`_meta` 只放盘面（SVG、盘名、种类），不放用户写的自由文本（地名、问题原文）；紫微中宫照 app 印「匿名」。
点盘上的字查正文：查看器读的是结果文字块里本就有的 export_text，不另带一份。
"""
from __future__ import annotations

import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from horosa_skill.textscript import SIMPLIFIED, convert

# v0.57.0 发布过的固定地址：旧对话里的卡片还会来取，照样给当前页面。工具绑的是带内容哈希的 card_uri()。
LEGACY_CARD_URI = "ui://horosa/card"
CARD_META_KEY = "horosa/card"
CARD_SCHEMA = 1
# 单张盘 SVG 的上限：四种盘实测 12–70 KB，留足余量；超了不出卡片。
CARD_MAX_SVG_BYTES = 256 * 1024

# 广告名 → (技法键, 盘面种类, 卡片标题)。
# 每多绑一个工具，tools/list 多约 50 B（`_meta.ui.resourceUri`），全量面预算见 scripts/verify_mcp_list_budget.py。
CARD_TOOLS: dict[str, tuple[str, str, str]] = {
    "horosa_astro_chart": ("chart", "natal_wheel", "本命星盘"),
    "horosa_cn_ziwei_birth": ("ziwei_birth", "ziwei", "紫微命盘"),
    "horosa_cn_qimen": ("qimen", "qimen", "奇门盘"),
    "horosa_cn_liureng_gods": ("liureng_gods", "liureng", "六壬天地盘"),
    "horosa_cn_bazi_birth": ("bazi_birth", "bazi", "八字命盘"),
    "horosa_cn_sixyao": ("sixyao", "liuyao", "六爻卦象"),
    "horosa_astro_relative": ("relative", "bi_wheel", "合盘"),
}
# 合盘的组合盘 / 时空中点盘是一张单盘（没有内外两圈），画成单盘轮。
_ALSO_DRAWN_AS = {"bi_wheel": ("natal_wheel",)}
CARD_TITLES_EN: dict[str, str] = {
    "horosa_astro_chart": "Natal chart", "horosa_cn_ziwei_birth": "Zi Wei chart", "horosa_cn_qimen": "Qi Men chart",
    "horosa_cn_liureng_gods": "Da Liu Ren chart", "horosa_cn_bazi_birth": "BaZi chart", "horosa_cn_sixyao": "Liu Yao hexagram",
    "horosa_astro_relative": "Synastry chart",
}

# 盘上只印一个字的名字 → 全名（按盘种）；点盘查含义、查正文都用全名（单字会命中满篇）。繁体输出时键与值一并转写（card_html）。
# 奇门：门、星、神、马星。六壬：十二天将（上游 LRConst.TIANJIANG_SHORT）与三传的六亲（子孙印「子」，与地支子同形，不收）。
# 八字：十神（上游 REL_FULL_NAME）。紫微：星名下的四化标记。
SHORT_NAMES: dict[str, dict[str, str]] = {"qimen": {
    "休": "休门", "生": "生门", "伤": "伤门", "杜": "杜门", "景": "景门", "死": "死门", "惊": "惊门", "开": "开门",
    "蓬": "天蓬", "任": "天任", "冲": "天冲", "辅": "天辅", "英": "天英", "芮": "天芮", "柱": "天柱", "心": "天心", "禽": "天禽",
    "符": "值符", "蛇": "螣蛇", "阴": "太阴", "合": "六合", "虎": "白虎", "玄": "玄武", "地": "九地", "天": "九天", "雀": "朱雀", "陈": "勾陈",
    "马": "驿马", "马 驿马": "驿马",
}, "liureng": {
    "贵": "贵人", "蛇": "螣蛇", "雀": "朱雀", "合": "六合", "勾": "勾陈", "龙": "青龙", "空": "天空", "虎": "白虎", "常": "太常", "玄": "玄武",
    "阴": "太阴", "后": "天后", "父": "父母", "兄": "兄弟", "妻": "妻财", "官": "官鬼",
}, "bazi": {
    "比": "比肩", "劫": "劫财", "食": "食神", "伤": "伤官", "才": "偏财", "财": "正财", "杀": "七杀", "官": "正官", "枭": "偏印", "印": "正印",
}, "ziwei": {"禄": "化禄", "权": "化权", "科": "化科", "忌": "化忌"}}

_DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "mcp_apps"


def enabled() -> bool:
    return os.environ.get("HOROSA_MCP_APPS", "1").strip().lower() not in {"0", "false", "off", "no"}


def tool_ui_meta(mcp_name: str, script: str = SIMPLIFIED) -> dict[str, Any] | None:
    """绑了卡片的工具在 tools/list 里带的 `_meta.ui`；别的工具 None。"""
    if not enabled() or mcp_name not in CARD_TOOLS:
        return None
    return {"ui": {"resourceUri": card_uri(script)}}


@lru_cache(maxsize=4)
def card_uri(script: str = SIMPLIFIED) -> str:
    """查看器页面的地址，带页面内容的哈希。宿主拿地址当缓存键：页面变了地址不变，用户看到的还是旧页面。"""
    return f"{LEGACY_CARD_URI}-{hashlib.sha256(card_html(script).encode('utf-8')).hexdigest()[:8]}"


@lru_cache(maxsize=4)
def card_html(script: str = SIMPLIFIED) -> str:
    """查看器页面：模板 + 星体符号名表 + 单字名表 + 释义与英文名 + 符号字形路径表（不内联字体：缺省 CSP 拦 data URI 字体）。零外连。

    `script`：服务器的输出文字。繁体输出时正文与盘面都是繁体，点盘查正文用的名表也要转成同一种字，否则查不到。"""
    # 界面文字（按钮、提示、发给 AI 的那句话）也跟输出文字走；模板里的代码与数据只有 ASCII，转写不动它们。
    template = convert((_DATA_DIR / "chart-card.html").read_text(encoding="utf-8"), script)
    glyphs = json.loads((_DATA_DIR / "ywastro_glyphs.json").read_text(encoding="utf-8"))["glyphs"]
    glyphs = {letter: [convert(name, script) for name in names] for letter, names in glyphs.items()}
    short = {kind: {convert(key, script): convert(name, script) for key, name in names.items()} for kind, names in SHORT_NAMES.items()}
    notes = json.loads((_DATA_DIR / "notes.json").read_text(encoding="utf-8"))
    notes_js = json.dumps({key: notes[key] for key in ("aspects", "notes", "names")}, ensure_ascii=False, separators=(",", ":"))
    paths = json.loads((_DATA_DIR / "ywastro_paths.json").read_text(encoding="utf-8"))
    paths = {key: paths[key] for key in ("units_per_em", "ascent", "descent", "glyphs")}
    return (template.replace("/*@CARD_GLYPHS@*/{}", json.dumps(glyphs, ensure_ascii=False))
            .replace("/*@CARD_SHORT@*/{}", json.dumps(short, ensure_ascii=False))
            .replace("/*@CARD_NOTES@*/{ aspects: {}, notes: {}, names: {} }", convert(notes_js, script).replace("</", "<\\/"))
            .replace("/*@CARD_GLYPH_PATHS@*/null", json.dumps(paths, ensure_ascii=False, separators=(",", ":"))))


def build_extension(script: str = SIMPLIFIED) -> Any | None:
    """MCP Apps 扩展实例（声明能力 + 提供查看器页面：当前地址与 v0.57.0 的旧地址）；关掉时 None。"""
    if not enabled():
        return None
    from mcp.server.apps import Apps

    apps = Apps()
    for uri, name in ((card_uri(script), "horosa-chart-card"), (LEGACY_CARD_URI, "horosa-chart-card-v0.57.0")):
        apps.add_html_resource(
            uri,
            card_html(script),
            name=name,
            title="Horosa 交互盘面 / interactive chart",
            description="Interactive chart card for Horosa chart tools (natal and synastry wheels, Zi Wei, BaZi, Qi Men, Da Liu Ren, Liu Yao). No external requests.",
            prefers_border=False,
        )
    return apps


def client_wants_cards(context: Any) -> bool:
    """这次连接的客户端声明了 MCP Apps（且认 `text/html;profile=mcp-app`）。拿不到能力（内存测试、旧 SDK）就当不支持。"""
    if not enabled() or context is None:
        return False
    try:
        from mcp.server.apps import client_supports_apps

        return bool(client_supports_apps(context))
    except Exception:  # noqa: BLE001 — 探针：判不出来就当客户端不支持（False 即答案），零回归优先
        return False


def _without_user_text(data: dict[str, Any]) -> dict[str, Any]:
    """去掉入参回显里的姓名与地名：合盘的 app 画法会把它们印在盘角。卡片只放盘面，不带用户写的字（紫微中宫同理印「匿名」）。"""
    out = dict(data)
    if isinstance(out.get("params"), dict):
        out["params"] = {key: value for key, value in out["params"].items() if key not in {"name", "pos"}}
    for layer in ("inner", "outer"):
        if isinstance(out.get(layer), dict):
            out[layer] = _without_user_text(out[layer])
    return out


def build_card(mcp_name: str, raw: Any, js_client: Any, script: str = SIMPLIFIED) -> dict[str, Any] | None:
    """一次技法结果 → 卡片（`{"v", "kind", "tool", "title", "title_en", "svg", "bytes"}`）；画不出就 None。从不抛异常。
    `script`：服务器的输出文字；繁体时盘面与标题一并转写（与正文同一种字，点盘查正文才对得上）。"""
    entry = CARD_TOOLS.get(mcp_name)
    if entry is None or js_client is None:
        return None
    tool_key, kind, title = entry
    try:
        body = raw.model_dump(mode="json") if hasattr(raw, "model_dump") else raw
        if not isinstance(body, dict) or body.get("ok") is False or not isinstance(body.get("data"), dict):
            return None
        from horosa_skill.reports.app_charts import attach_app_svgs
        from horosa_skill.reports.figures import extract_figures

        data = _without_user_text(body["data"])
        # 只有 app 画得出来的规格（kind="app"，八字就是）按画法名挑；别的这类规格（天文地图…）不是这张卡要的盘，不画。
        figures = [spec for spec in extract_figures(tool_key, data, title) if spec.get("kind") != "app" or spec.get("app_kind") == kind]
        if not figures:
            return None
        drawn = attach_app_svgs(figures, tool_key, data, js_client)
        kinds = (kind, *_ALSO_DRAWN_AS.get(kind, ()))
        spec = next((item for item in drawn if item.get("app_kind") in kinds and isinstance(item.get("app_svg"), str)), None)
        if spec is None:
            return None
        svg = convert(spec["app_svg"], script)
        title = convert(title, script)
        size = len(svg.encode("utf-8"))
        if size > CARD_MAX_SVG_BYTES:
            return None
        return {"v": CARD_SCHEMA, "kind": spec["app_kind"], "tool": mcp_name, "title": title, "title_en": CARD_TITLES_EN[mcp_name], "svg": svg, "bytes": size}
    except Exception:  # noqa: BLE001 — 探针：卡片是旁路，None 即「这次不出卡片」，正文与 warnings 不受影响
        return None
