"""随 runtime 发出去的 chart 服务有哪些地址、skill 用没用，一条条都要有交代（LESSONS v0.57.1-dev，2026-12-21）。

典籍库（186 本古籍、全文检索）从 v0.54.0 起就在用户装的 runtime 里，工具说明也写着能查「古籍原文」，但没有一处调用它——
没有任何门禁把「引擎答得出、skill 从来不问」列出来过。上游多一个地址，这里就红：要么接上，要么在 UNUSED 写明为什么不接。"""
from __future__ import annotations

import ast
import os
import re
from pathlib import Path

import pytest

from horosa_skill.service.endpoints import _PYTHON_CHART_ENDPOINTS

_WEBSRV = Path(os.environ.get("HOROSA_SOURCE_ROOT") or "/nonexistent") / "Horosa-Web" / "astropy" / "websrv"
pytestmark = pytest.mark.skipif(not (_WEBSRV / "webchartsrv.py").is_file(), reason="[upstream-checkout] HOROSA_SOURCE_ROOT 没有 chart 服务源码")

UNUSED = {
    "/predict/td": "界推运的原始列表；horosa_predict_distributions 出的就是它的成品",
    "/predict/pdpoles": "主限法表格的「极点」附加列，只供 app 表格显示",
    "/predict/pd3d": "主限法 3D 天球的几何数据，没有画布用不上",
    "/jieqi/nongli": "农历换算走 Java 的 /nongli/time（与 app 同一条路）",
    "/jdn/num": "儒略日换算，引擎内部用",
    "/jdn/date": "儒略日换算，引擎内部用",
    "/calc/azimuth": "单点地平坐标；horosa_sky_at 给的是同一件事的成品",
    "/calc/cotrans": "黄赤道坐标互换，引擎内部用",
    "/wangji/classic": "皇极页的原文小窗；同一部书在典籍库里（domain=\"classics\"）",
    "/dianji/about": "典籍库的许可说明，已写进每次结果的 source_note",
    "/dianji/scan": "影印本页图，要联网取图；只有影印本的书给来源地址",
    "/dianji/figure": "图版（可选数据包，runtime 不带）",
    "/dianji/figures_status": "图版（可选数据包，runtime 不带）",
    "/dianji/figure_put": "写本机文件的端点，不开放给 AI",
    "/dianji/figures_remove": "删本机文件的端点，不开放给 AI",
    "/planetarium/ephem": "天象馆网页端插值用的取样点；horosa_sky_at 按时刻直接取整份天空",
    "/planetarium/events": "天象馆网页端的「接下来的天象」；桌面版页面没接，等上游页面用了再说",
    "/boot_chart": "桌面版开机抢先取的首张盘，与 /chart 同一段代码",
    "/planetarium/index": "与已接的 /planetarium/state 是同一个函数",
    "/healthz": "就绪探针，走 chart_client.probe",
    "/horosaIdentity": "桌面壳认自己的服务用",
    "/index": "chart 服务的根，登记为 /chart",
}


def _exposed(path: Path, class_name: str) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            return [item.name for item in node.body
                    if isinstance(item, ast.FunctionDef) and any("expose" in ast.unparse(mark) for mark in item.decorator_list)]
    raise AssertionError(f"{path.name} 里没有 {class_name}：上游的登记形状变了，这条守卫要跟着改")


def _routes() -> set[str]:
    registry = (_WEBSRV / "webchartsrv.py").read_text(encoding="utf-8") + (_WEBSRV / "kentang" / "registry.py").read_text(encoding="utf-8")
    specs = re.findall(r'"mount":\s*"([^"]+)",\s*"module":\s*"([^"]+)",\s*"class_name":\s*"([^"]+)"', re.sub(r"\s+", " ", registry))
    assert len(specs) >= 30, f"只认出 {len(specs)} 个服务：上游的登记形状变了，这条守卫要跟着改"
    routes = {f"/{name}" for name in _exposed(_WEBSRV / "webchartsrv.py", "WebChartSrv")}
    for mount, module, class_name in specs:
        routes |= {f"{mount}/{name}" for name in _exposed(_WEBSRV.parent / (module.replace(".", "/") + ".py"), class_name)}
    return routes


def test_every_engine_address_is_used_or_explained() -> None:
    routes = _routes()
    unknown = sorted(routes - _PYTHON_CHART_ENDPOINTS - set(UNUSED))
    assert not unknown, f"引擎有这些地址，skill 既没用、也没写为什么不用：{unknown}"
    assert not sorted(set(UNUSED) & _PYTHON_CHART_ENDPOINTS), "已经接上的就从 UNUSED 里删掉"
    assert not sorted(set(UNUSED) - routes), "UNUSED 里有上游已经没有的地址"


def test_it_would_have_caught_the_library() -> None:
    before = {endpoint for endpoint in _PYTHON_CHART_ENDPOINTS if not endpoint.startswith("/dianji/")}
    assert {"/dianji/search", "/dianji/chapter"} <= _routes() - before - set(UNUSED)
