"""交互盘面卡片（MCP Apps 扩展 `io.modelcontextprotocol/ui`，v0.57.0-dev）。

支持 MCP Apps 的客户端调这几个技法工具时，结果旁边多一张可点的盘：盘面 SVG 由服务端用星阙 app 原版画法画好
（与报告盘图同一套：reports/figures.extract_figures → reports/app_charts.attach_app_svgs），放进结果的
`_meta["horosa/card"]`；客户端在沙箱 iframe 里打开 `ui://horosa/card`（data/mcp_apps/chart-card.html）显示它。

零回归的三道闸：
- 只有客户端在 initialize 里声明了这个扩展（且列出 `text/html;profile=mcp-app`）才画卡片——不支持的客户端
  一个字节都不多，正文、阅读视图、预算全照旧；
- 画不出（没有 node / 旧 runtime 没带 app-charts / 这次结果没有那张盘 / SVG 过大）就不出卡片，正文不受影响；
- `HOROSA_MCP_APPS=0` 整个关掉：工具不带 `_meta.ui`，服务器不声明扩展。

`_meta` 只放盘面（SVG、盘名、种类），不放用户写的自由文本（地名、问题原文）；紫微中宫照 app 印「匿名」。
点盘上的字查正文：查看器读的是结果文字块里本就有的 export_text，不另带一份。
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from horosa_skill.textscript import SIMPLIFIED, convert

CARD_URI = "ui://horosa/card"
CARD_META_KEY = "horosa/card"
CARD_SCHEMA = 1
# 单张盘 SVG 的上限：四种盘实测 12–70 KB（v0.57.0-dev），留足余量；超了不出卡片。
CARD_MAX_SVG_BYTES = 256 * 1024

# 广告名 → (技法键, 盘面种类, 卡片标题)。先做四种：星盘轮、紫微十二宫、奇门九宫、六壬天地盘。
# 每多绑一个工具，tools/list 多约 50 B（`_meta.ui.resourceUri`），全量面预算见 scripts/verify_mcp_list_budget.py。
CARD_TOOLS: dict[str, tuple[str, str, str]] = {
    "horosa_astro_chart": ("chart", "natal_wheel", "本命星盘"),
    "horosa_cn_ziwei_birth": ("ziwei_birth", "ziwei", "紫微命盘"),
    "horosa_cn_qimen": ("qimen", "qimen", "奇门盘"),
    "horosa_cn_liureng_gods": ("liureng_gods", "liureng", "六壬天地盘"),
}

# 奇门盘上门、星、神都只印一个字；点盘查正文用全名（单字会命中满篇）。繁体输出时键与值一并转写（card_html）。
QIMEN_SHORT: dict[str, str] = {
    "休": "休门", "生": "生门", "伤": "伤门", "杜": "杜门", "景": "景门", "死": "死门", "惊": "惊门", "开": "开门",
    "蓬": "天蓬", "任": "天任", "冲": "天冲", "辅": "天辅", "英": "天英", "芮": "天芮", "柱": "天柱", "心": "天心", "禽": "天禽",
    "符": "值符", "蛇": "螣蛇", "阴": "太阴", "合": "六合", "虎": "白虎", "玄": "玄武", "地": "九地", "天": "九天", "雀": "朱雀", "陈": "勾陈",
}

_DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "mcp_apps"


def enabled() -> bool:
    return os.environ.get("HOROSA_MCP_APPS", "1").strip().lower() not in {"0", "false", "off", "no"}


def tool_ui_meta(mcp_name: str) -> dict[str, Any] | None:
    """绑了卡片的工具在 tools/list 里带的 `_meta.ui`；别的工具 None。"""
    if not enabled() or mcp_name not in CARD_TOOLS:
        return None
    return {"ui": {"resourceUri": CARD_URI}}


@lru_cache(maxsize=4)
def card_html(script: str = SIMPLIFIED) -> str:
    """查看器页面：模板 + 星体符号名表 + 奇门单字表 + 符号字形路径表（不内联字体：缺省 CSP 拦 data URI 字体）。零外连。

    `script`：服务器的输出文字。繁体输出时正文与盘面都是繁体，点盘查正文用的名表也要转成同一种字，否则查不到。"""
    # 界面文字（按钮、提示、发给 AI 的那句话）也跟输出文字走；模板里的代码与数据只有 ASCII，转写不动它们。
    template = convert((_DATA_DIR / "chart-card.html").read_text(encoding="utf-8"), script)
    glyphs = json.loads((_DATA_DIR / "ywastro_glyphs.json").read_text(encoding="utf-8"))["glyphs"]
    glyphs = {letter: [convert(name, script) for name in names] for letter, names in glyphs.items()}
    qimen = {convert(short, script): convert(full, script) for short, full in QIMEN_SHORT.items()}
    paths = json.loads((_DATA_DIR / "ywastro_paths.json").read_text(encoding="utf-8"))
    paths = {key: paths[key] for key in ("units_per_em", "ascent", "descent", "glyphs")}
    return (template.replace("/*@CARD_GLYPHS@*/{}", json.dumps(glyphs, ensure_ascii=False))
            .replace("/*@CARD_QIMEN_SHORT@*/{}", json.dumps(qimen, ensure_ascii=False))
            .replace("/*@CARD_GLYPH_PATHS@*/null", json.dumps(paths, ensure_ascii=False, separators=(",", ":"))))


def build_extension(script: str = SIMPLIFIED) -> Any | None:
    """MCP Apps 扩展实例（声明能力 + 提供 `ui://horosa/card` 资源）；关掉时 None。"""
    if not enabled():
        return None
    from mcp.server.apps import Apps

    apps = Apps()
    apps.add_html_resource(
        CARD_URI,
        card_html(script),
        name="horosa-chart-card",
        title="Horosa 交互盘面 / interactive chart",
        description="Interactive chart card for Horosa chart tools (natal wheel, Zi Wei, Qi Men, Da Liu Ren). No external requests.",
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


def build_card(mcp_name: str, raw: Any, js_client: Any, script: str = SIMPLIFIED) -> dict[str, Any] | None:
    """一次技法结果 → 卡片（`{"v", "kind", "tool", "title", "svg", "bytes"}`）；画不出就 None。从不抛异常。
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

        data = body["data"]
        figures = [spec for spec in extract_figures(tool_key, data, title) if spec.get("kind") != "app"]
        if not figures:
            return None
        drawn = attach_app_svgs(figures, tool_key, data, js_client)
        spec = next((item for item in drawn if item.get("app_kind") == kind and isinstance(item.get("app_svg"), str)), None)
        if spec is None:
            return None
        svg = convert(spec["app_svg"], script)
        title = convert(title, script)
        size = len(svg.encode("utf-8"))
        if size > CARD_MAX_SVG_BYTES:
            return None
        return {"v": CARD_SCHEMA, "kind": kind, "tool": mcp_name, "title": title, "svg": svg, "bytes": size}
    except Exception:  # noqa: BLE001 — 探针：卡片是旁路，None 即「这次不出卡片」，正文与 warnings 不受影响
        return None
