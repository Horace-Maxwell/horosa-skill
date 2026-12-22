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
import os
from functools import lru_cache
from typing import Any

from horosa_skill.reports.card_page import CARD_TITLES_EN, CARD_TOOLS, card_html
from horosa_skill.textscript import SIMPLIFIED, convert

# v0.57.0 发布过的固定地址：旧对话里的卡片还会来取，照样给当前页面。工具绑的是带内容哈希的 card_uri()。
LEGACY_CARD_URI = "ui://horosa/card"
CARD_META_KEY = "horosa/card"
CARD_SCHEMA = 1
# 单张盘 SVG 的上限：四种盘实测 12–70 KB，留足余量；超了不出卡片。
CARD_MAX_SVG_BYTES = 256 * 1024

# 合盘的组合盘 / 时空中点盘是一张单盘（没有内外两圈），画成单盘轮。
_ALSO_DRAWN_AS = {"bi_wheel": ("natal_wheel",)}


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
