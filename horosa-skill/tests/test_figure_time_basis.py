"""盘图上写的时间口径 = 正文的时间口径（v0.58.1-dev）。

八字盘图的抬头把「计算基准」写死成真太阳时；六壬、六爻的 adapter 给 app 的画法恒传 timeAlg 0。于是选「直接时间」时，正文说按钟表时间，
图上写真太阳时——六爻还把钟表时刻标成了真太阳时。两边都回 ok、图也照画，离线金标只有缺省档，看不出来（公共插件会话在用户场景里先撞见）。
负向对照（实跑过）：任一 runner 不留 `board_context.timeAlg`、或 adapter 写死 0 → 对应用例红。
"""
from __future__ import annotations

import copy
import re
from pathlib import Path
from typing import Any

import pytest
from test_app_charts import FIXTURE, _Client, needs_node
from test_local_js_tools import make_service, requires_chart, requires_current_runtime_contract
from test_sync311_divination import _service as recording_service
from test_sync311_sanshi import _replay_service, _run

from horosa_skill.reports import app_charts
from horosa_skill.reports.figures import extract_figures

NAMES = {0: "真太阳时", 1: "直接时间", 3: "平太阳时"}


def _texts(tool: str, data: dict[str, Any], client: Any, name: str | None = None) -> list[str]:
    spec = app_charts.attach_app_svgs(extract_figures(tool, data, tool), tool, data, client, subject_name=name)[0]
    assert spec["renderer"] == "app", spec.get("renderer_note")
    return re.findall(r"<text[^>]*>([^<]*)</text>", spec["app_svg"])


def _basis(tool: str, texts: list[str]) -> str:
    """图上写的口径：八字看「计算基准：」一项，六壬 / 六爻看盘头那个时刻的称呼。"""
    joined = "\n".join(texts)
    pattern = r"计算基准：(\S+)" if tool == "bazi_birth" else r"(真太阳时|直接时间|平太阳时)[：:]\d{4}-"
    found = re.findall(pattern, joined)
    assert len(found) == 1, (tool, found, texts[:6])
    return found[0]


def _case(tool: str, alg: int | None) -> dict[str, Any]:
    data = copy.deepcopy(FIXTURE[tool])
    data["board_context"] = {k: v for k, v in (data.get("board_context") or {}).items() if k != "timeAlg"} | ({} if alg is None else {"timeAlg": alg})
    if tool == "sixyao":
        for line in data["lines"]:
            line["change"] = False   # 样例的变卦与动爻对不上，app 盘不画
    if tool == "liureng_gods":
        data["liureng"]["nongli"]["clockTime"] = "1998-02-20 20:48:00"
    return data


@needs_node
@pytest.mark.parametrize(("tool", "alg"), [("bazi_birth", 0), ("bazi_birth", 1), ("bazi_birth", 3), ("liureng_gods", 0), ("liureng_gods", 1),
                                           ("sixyao", 0), ("sixyao", 1), ("sixyao", 3)])
def test_the_figure_names_the_time_basis_of_the_run(tool: str, alg: int) -> None:
    assert _basis(tool, _texts(tool, _case(tool, alg), _Client())) == NAMES[alg]


@needs_node
def test_the_bazi_header_is_the_apps_own_line() -> None:
    """PaiBaZi.render 的几项：性别 · 姓名 · 农历 · 钟表时间 · 真太阳时 · 计算基准，整项换行；没留口径的旧存档不写计算基准，没给姓名不写姓名。"""
    data = _case("bazi_birth", 1)
    head = " ".join(_texts("bazi_birth", data, _Client(), "测试甲")[:3])
    assert re.search(r"[乾坤]造\s+测试甲\s+农历：\S+年\S+\s+钟表时间：\S+ \S+\s+真太阳时：\S+ \S+\s+计算基准：直接时间", head), head
    old = " ".join(_texts("bazi_birth", _case("bazi_birth", None), _Client())[:3])
    assert "计算基准" not in old and "测试甲" not in old and "真太阳时：" in old


def test_the_run_keeps_its_time_basis_for_the_figure(tmp_path: Path) -> None:
    """三个 runner 各把实际用的档位留给盘图（不连后端也抓得到）。"""
    moment = {"date": "2028-04-06", "time": "09:33:00", "zone": "+08:00", "lat": "31n13", "lon": "121e28", "agent_confirmed_settings": True}
    bazi = make_service(tmp_path).run_tool("bazi_birth", {**moment, "gender": 1, "timeAlg": 1}, save_result=False)
    sixyao = recording_service(tmp_path).run_tool("sixyao", {**moment, "gua_code": "111111", "timeAlg": 1}, save_result=False)
    liureng = _run(_replay_service(tmp_path)[0], "liureng_1059_clock")
    assert [env.data["board_context"]["timeAlg"] for env in (bazi, sixyao, liureng)] == [1, 1, 1]


@requires_chart
@requires_current_runtime_contract
@pytest.mark.parametrize("tool", ["bazi_birth", "liureng_gods", "sixyao"])
def test_live_figure_and_text_agree(tmp_path: Path, tool: str) -> None:
    """乌鲁木齐：钟表与真太阳时差两小时，时柱不同。图上的口径与时刻要和正文同一档。"""
    service = make_service(tmp_path)
    base = {"date": "1990-06-15", "time": "08:30:00", "zone": "+08:00", "lat": "43n48", "lon": "87e36", "gender": 1, "agent_confirmed_settings": True}
    seen = {}
    for alg in (0, 1):
        env = service.run_tool(tool, {**base, "timeAlg": alg, **({"castMethod": "time"} if tool == "sixyao" else {})}, save_result=False)
        assert env.ok, env.error
        texts = _texts(tool, env.data, service.js_client)
        assert _basis(tool, texts) == NAMES[alg]
        seen[alg] = "\n".join(texts)
    if tool != "bazi_birth":   # 盘头只写一个时刻：直接时间写钟表那一刻
        assert "1990-06-15 06:20" in seen[0] and "1990-06-15 08:30" in seen[1] and "06:20" not in seen[1]
