"""上游 v3.15.0 同步 · 量化盘尾段：[汉堡学派要素]（buildHamburgLines）、时间层 [行运接触] / [图形星历]（挂载 GERMANY_FIELDS 七键）；
v3.18.0 起整份正文都由上游的无头函数出（run_hosted_app_text：它要什么盘就向 skill 要，skill 代它取），再加 [叠盘接触]。

这里钉接线：
① 缺省（classic、没开开关）只要本命盘与本命中点盘两次请求，尾段都不出（skill 旧版无条件附 [虚星参考] 是漏看了 showHamburg 门）；
② 流派 / 差值表 / 戴维森任一介入 → [汉堡学派要素]（差值表行按目标年龄标 ★）；
③ transitAt → 行运盘按该时刻起（/chart + /germany/midpoint）→ [行运接触]；ephemStart/End → /astroextra/ephemeris 逐日 → [图形星历]；
④ 认不出的值报错。
⑤ 取数失败：时间层那张盘取不到只少那一段，本命盘取不到整个技法报错。行运盘与行运中点是**同时**要的（Promise.all）：盘一失败，上游就
   放弃那一段、写完结果退出，而中点的回答还在路上——回答小于管道缓冲时碰巧没事，真盘面几十万字节就写不进去（Windows 上几 KB 就堵死，
   v0.58.1-dev 首推的 windows-smoke 卡在这里 38 分钟）。所以这条用例拿大回答再跑一遍；⑥ 第二人的盘照自己的出生资料起。
负向对照：_GERMANY_DISP_KEYS 去掉 transitAt / ephemStart → ③ 红；fetch 里把异常吞成空盘 → ⑤ 红；cli.mjs 去掉「没答完的请求收完再退」→ ⑤ 的大回答红。
"""
from __future__ import annotations

import copy
import re

import pytest
from fakes import FakeClient, FakeJsClient
from test_sync311_w3b_gim import requires_node
from test_sync313_western import FIXTURE, _settings

from horosa_skill.errors import ToolTransportError, ToolValidationError
from horosa_skill.memory.store import MemoryStore
from horosa_skill.service import HorosaSkillService

BASE = {"date": "1990-05-04", "time": "12:30:00", "zone": "+08:00", "lat": "31n14", "lon": "121e30", "hsys": 1, "zodiacal": 0,
        "agent_confirmed_settings": True}


class _Client(FakeClient):
    def __init__(self, fail=lambda endpoint, payload: False, padding: int = 0) -> None:
        super().__init__()
        self.padding = {"padding": "x" * padding} if padding else {}
        self.calls: list[tuple[str, dict]] = []
        self.fail = fail

    def call(self, endpoint: str, payload: dict) -> dict:
        self.calls.append((endpoint, copy.deepcopy(payload)))
        if self.fail(endpoint, payload):
            raise ToolTransportError("engine down", code="engine.unreachable", details={"endpoint": endpoint})
        if endpoint == "/germany/midpoint":
            extra = {"davison": {"points": [{"id": "Sun", "lon": 10.5}], "date": "1991-04-03"}} if payload.get("davison") else {}
            return {**extra, **super().call(endpoint, payload), **copy.deepcopy(FIXTURE["germany_decl"]["germany_result"]), **self.padding}
        if endpoint == "/astroextra/ephemeris":
            rows = [{"date": f"2026/01/{d:02d}", "positions": {"Mars": {"lon": 100.0 + 0.5 * d}, "Sun": {"lon": 280.0 + d}}} for d in range(1, 31)]
            return {"dailyPositions": rows}
        return super().call(endpoint, payload)


def _service(tmp_path, **client_options):
    settings = _settings(tmp_path)
    client = _Client(**client_options)
    return HorosaSkillService(settings, client=client, store=MemoryStore(settings), js_client=FakeJsClient()), client


def _titles(text: str) -> list[str]:
    return re.findall(r"^\[([^\]\n]+)\]$", text, re.M)


def _section(text: str, title: str) -> list[str]:
    lines = text.split("\n")
    i = lines.index(f"[{title}]")
    out = []
    for line in lines[i + 1:]:
        if re.match(r"^\[[^\]\n]+\]$", line):
            break
        out.append(line)
    return out


@requires_node
def test_default_call_asks_for_the_natal_pair_only_and_has_no_tail(tmp_path) -> None:
    service, client = _service(tmp_path)
    result = service.run_tool("germany", dict(BASE), save_result=False)
    assert result.ok, result.error
    assert [e for e, _ in client.calls] == ["/", "/germany/midpoint"]
    assert not {"汉堡学派要素", "虚星参考", "组合盘", "戴维森盘", "行运接触", "叠盘接触", "次限推运接触", "图形星历"} & set(_titles(result.data["snapshot_text"]))


@requires_node
def test_school_and_diff_list_produce_the_hamburg_section(tmp_path) -> None:
    service, _ = _service(tmp_path)
    uranian = service.run_tool("germany", {**BASE, "school": "uranian"}, save_result=False)
    assert uranian.ok, uranian.error
    titles = _titles(uranian.data["snapshot_text"])
    assert "汉堡学派要素" in titles and "虚星参考" in titles and titles.index("汉堡学派要素") < titles.index("虚星参考")
    assert _section(uranian.data["snapshot_text"], "汉堡学派要素")[0].startswith("流派：")
    diff = service.run_tool("germany", {**BASE, "showDiffList": True, "diffTargetAge": 36, "saKey": "oneDeg"}, save_result=False)
    body = _section(diff.data["snapshot_text"], "汉堡学派要素")
    head = next(line for line in body if line.startswith("差值表"))
    assert "目标年龄36岁" in head and "1°/年" in head
    rows = body[body.index(head) + 1:]
    assert rows and all(line.startswith("  ") and "岁" in line for line in rows[:3])
    assert not any("北交∠南交" in line or "南交∠北交" in line for line in rows)   # 南北交恒对冲，不进差值表


@requires_node
def test_transit_and_graphic_ephemeris_sections(tmp_path) -> None:
    service, client = _service(tmp_path)
    result = service.run_tool("germany", {**BASE, "transitAt": "2026-01-15 08:00", "ephemStart": "2026-01-01", "ephemEnd": "2026-01-30",
                                          "dialBase": 45}, save_result=False)
    assert result.ok, result.error
    text = result.data["snapshot_text"]
    titles = _titles(text)
    assert titles[-2:] == ["行运接触", "图形星历"]
    charts = [p for e, p in client.calls if e in ("/", "/chart")]   # /chart 在 chart 服务上的路由是 "/"
    assert (charts[-1]["date"], charts[-1]["time"]) == ("2026/01/15", "08:00:00")
    mids = [p for e, p in client.calls if e == "/germany/midpoint"]
    assert (mids[-1]["date"], mids[-1]["time"]) == ("2026/01/15", "08:00:00") and "transitAt" not in mids[-1]
    assert _section(text, "行运接触")[0] == "(2026-01-15 08:00 的行运因子落本命单点 / 中点轴；盘基 45°·容许 1°)"
    eph = next(p for e, p in client.calls if e == "/astroextra/ephemeris")
    assert (eph["startDate"], eph["endDate"], eph["includeTransits"]) == ("2026/01/01", "2026/01/30", False)
    assert "Mars" in eph["planets"] and "Moon" not in eph["planets"]   # 页面缺省不含月亮
    gephem = _section(text, "图形星历")
    assert gephem[0].startswith("(2026-01-01 至 2026-01-30；盘基 45°")
    assert any("行运 火星" in line for line in gephem[1:]), gephem   # 火星 0.5°/日 扫过本命点


@pytest.mark.parametrize(("key", "bad"), [("dialBase", 30), ("saKey", "fast"), ("transitAt", "2026/1/15"), ("ephemStart", "soon"),
                                          ("diffTargetAge", 200)])
def test_bad_time_layer_values_are_refused(tmp_path, key, bad) -> None:
    service, _ = _service(tmp_path)
    with pytest.raises(ToolValidationError):
        service.run_tool("germany", {**BASE, key: bad}, save_result=False)


@requires_node
def test_a_second_person_gets_their_own_chart_and_a_contact_section(tmp_path) -> None:
    """partner / davison：第二人直接给出生资料（上游从命盘库取）。那张盘按第二人的时刻与地点起，正文多 [叠盘接触]；davison 再多 [戴维森盘]。"""
    other = {"date": "1992-03-02", "time": "08:18:00", "zone": "+09:00", "lat": "35n41", "lon": "139e41", "name": "乙"}
    for key, titles in (("partner", {"叠盘接触"}), ("davison", {"叠盘接触", "戴维森盘"})):
        service, client = _service(tmp_path / key)
        result = service.run_tool("germany", {**BASE, key: other}, save_result=False)
        assert result.ok, result.error
        assert titles <= set(_titles(result.data["snapshot_text"])), (key, _titles(result.data["snapshot_text"]))
        theirs = [p for e, p in client.calls if e == "/" and f"{p['date']}".replace("/", "-") == "1992-03-02"]
        assert theirs and (theirs[0]["time"], theirs[0]["zone"], theirs[0]["lat"]) == ("08:18:00", "+09:00", "35n41")
        assert not any(k in p for _, p in client.calls for k in ("partner", "people"))
        # 戴维森盘由后端算：只有开了它，本命那次中点请求才带第二人的出生参数
        sent = [p["davison"] for e, p in client.calls if e == "/germany/midpoint" and p.get("davison")]
        assert [(f"{d['date']}".replace("/", "-"), d["time"]) for d in sent] == ([("1992-03-02", "08:18:00")] if key == "davison" else [])


@requires_node
@pytest.mark.parametrize("padding", [0, 1_000_000], ids=["small-answers", "answers-larger-than-a-pipe"])
def test_a_failed_time_layer_request_costs_only_that_section(tmp_path, padding) -> None:
    service, client = _service(tmp_path, fail=lambda e, p: e == "/" and f"{p['date']}".startswith("2026"), padding=padding)
    result = service.run_tool("germany", {**BASE, "transitAt": "2026-01-15 08:00", "showDiffList": True}, save_result=False)
    assert result.ok, result.error
    titles = _titles(result.data["snapshot_text"])
    assert "行运接触" not in titles and {"中点相位", "汉堡学派要素"} <= set(titles)
    assert [p["date"] for e, p in client.calls if e == "/germany/midpoint"][-1] == "2026/01/15"   # 上游已不等的那个请求确实发生过


@requires_node
def test_a_failed_natal_request_reports_that_request_not_the_text_builder(tmp_path) -> None:
    service, _ = _service(tmp_path, fail=lambda e, p: e == "/germany/midpoint")
    result = service.run_tool("germany", dict(BASE), save_result=False)
    assert not result.ok and result.error.code == "engine.unreachable" and "midpoint" in f"{result.error.details}"
