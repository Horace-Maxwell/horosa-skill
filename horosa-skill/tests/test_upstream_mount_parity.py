"""逐段对照：同一张盘，星阙自己的「AI 挂载」正文 vs skill 的导出正文（v3.18.0 同步起的常设对照）。

以前同步靠人读 diff 再手抄文案，抄漏的、抄完上游又改了的，只有碰巧看见才知道。这里直接在 node 里跑上游的出稿代码
（`tests/upstream_run.mjs` + `upstream_entries/mount.js`），请求由测试转给 vendored 实例，两边吃同一个后端，逐段比。

要两样东西：`HOROSA_SOURCE_ROOT`（装了 node_modules 的上游检出）和点名的实例（8877 / 9977）。缺一就跳过；同步上游时必须跑
（docs/OPERATIONS.md 的 re-vendor 清单）。容许的差别全写在 `ONLY_IN_JAVA` / `EXTRA` / `NOT_COMPARED`，每条带理由；表里没有的
差别一律算漂移。
"""

from __future__ import annotations

import http.server
import json
import os
import re
import threading
from pathlib import Path
from typing import Any

import httpx
import pytest
from skips import needs_upstream_run, run_upstream
from test_local_js_tools import make_service, requires_runtime

from horosa_skill.engine.client import HorosaApiClient

# 两个样本：昼生男、东八区；夜生女、西五区（西经、负时区、阴遁、女命逆行都走到）。
SAMPLES: dict[str, dict[str, Any]] = {
    "day-male": {"date": "1990-05-04", "time": "12:30:00", "zone": "+08:00", "lat": "31n14", "lon": "121e30",
                 "gpsLat": 31.2333, "gpsLon": 121.5, "gender": 1, "name": "甲"},
    "night-female": {"date": "1985-11-23", "time": "22:10:00", "zone": "-05:00", "lat": "40n43", "lon": "74w00",
                     "gpsLat": 40.7167, "gpsLon": -74.0, "gender": 0, "name": "乙"},
}
_WHEN = {"datetime": "2026-01-01 12:00:00"}   # 推运目标时刻两边写死同一个，不比「此刻」

# 命盘类：上游技法键 → (skill 工具, skill 另加的入参, 上游记录另加的键)
CHARTS: dict[str, tuple[str, dict[str, Any], dict[str, Any]]] = {
    **{key: (key, {}, {}) for key in (
        "harmonic", "draconic", "transformchart", "zodiacsystems", "firdaria", "distributions", "agepoint", "planetaryages",
        "ephemeris", "returntimeline", "prenatalsyzygy", "prog", "vedicprog", "balbillus", "triplicityrulers", "keypoints",
        "lunationphase", "neroman", "bezzafigure", "jayprofection", "michon", "timelords", "extrareturns", "yearsystem129",
        "persiandirected", "planetaryarc", "jaynesprog", "decennials", "suzhan", "germany", "babylon", "canping", "zhengchuan", "heluo",
        "dongya", "zhufang", "yizhangjing", "xianqin", "cetian", "qizhengkin", "shaozi", "tieban", "fendjing", "beiji",
        "nanji", "chunzi")},
    "astrochart": ("chart", {}, {}), "hellenastro": ("chart13", {}, {}), "dwadasamsa": ("chart12", {}, {}),
    "bazi": ("bazi_birth", {}, {}), "ziwei": ("ziwei_birth", {}, {}), "indiachart": ("india_chart", {}, {}),
    "guolao": ("guolao_chart", {}, {}), "huangji": ("wangji", {}, {}), "zodialrelease": ("zr", {}, {}),
    "primarydirect": ("pd", {}, {}), "primarydirchart": ("pdchart", _WHEN, _WHEN),
    **{key: (key, _WHEN, _WHEN) for key in ("profection", "solararc", "solarreturn", "lunarreturn", "givenyear")},
}
# 事盘类（起课时刻 = 样本时刻）。
CASES: dict[str, tuple[str, dict[str, Any]]] = {
    **{key: (key, {}) for key in ("guice", "horary", "huangli", "qimen", "shenyishu", "taiyi", "tongshu", "wuzhao", "xiaoliuren")},
    "liureng": ("liureng_gods", {}), "sixyao": ("sixyao", {"castMethod": "time"}), "xiaochengtu": ("xiaochengtu", {"qiguaFa": "time"}),
    # 事盘记录没存宫制 / 古典开关时挂载补 Alcabitius / 0；页面缺省是整宫制 / 1，skill 跟页面 → 这里点名成同一组再比。
    "election": ("election", {"hsys": 1, "tradition": 0}), "jieqi": ("jieqi_year", {"hsys": 1}),
}
NOT_COMPARED = {
    "relocation": "挂载用出生地当迁移地，skill 要求给迁移地（缺了先问）",
    "jinkou": "挂载走本地算法，页面与 skill 走 ken 后端",
    "sanshiunited": "skill 用页面的【】正文（sanshi/main/snapshot.js 逐字 vendored），挂载是另一种拼法",
    "mundane": "缺省宫制页面与挂载不同，且 skill 多出页签里的盘（新月图、地区盘 …）",
    "feigong": "挂载不读记录里的性别，流年一律按男顺；skill 读",
    "taixuan": "没存起筮记录就现起一课，两边不是同一课", "jingjue": "同上", "lingqi": "同上", "lingqian": "同上",
    "geomancy": "同上", "tarot": "同上", "tongshefa": "同上", "xingming": "要姓名才有正文",
}
# 只有 Java `/chart` 聚合才给的内容；skill 的本命盘直接问 Python 星盘服务。
ONLY_IN_JAVA = {"sections": {"可能性"}, "line": re.compile(r"^真太阳时：|^\| 七政命度点"), "cell": re.compile(r"、七政命度点|(?<=\| )七政命度点(?= \|)")}
EXTRA = {   # skill 比挂载多给的段
    "primarydirect": {"本命盘星与虚点"},
    "primarydirchart": {"主限法盘相位"},
    "huangji": {"心易发微"},
    "liureng": {"年命上神"},   # 给了生年就排
}
MISSING = {"huangji": {"经典原文"}}   # 默认关段：点名 classicKey / classicSectionIndex 才给（整章太长）
_NOW = re.compile(r"^(导出时刻|推运时间)：")
_OUR_KEYS = re.compile(r"^指定日期：传 datetime=")   # 波斯向运末行：skill 自己加的入参说明
_HEAD = re.compile(r"\[([^\]]+)\]|【([^】]+)】")
_FLOAT = re.compile(r"-?\d+\.\d+")


def _sections(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    body = out.setdefault("", [])
    for line in text.split("\n"):
        if head := _HEAD.fullmatch(line):
            body = out.setdefault(head[1] or head[2], [])
        elif line.strip() and not any(rule.search(line) for rule in (ONLY_IN_JAVA["line"], _NOW, _OUR_KEYS)):
            body.append(ONLY_IN_JAVA["cell"].sub(lambda hit: "" if hit[0][0] == "、" else "-", line.rstrip()))
    return out


def _same(ours: str, theirs: str) -> bool:
    """逐字相同；小数末位容 0.002（两次起算同一个「此刻」差几秒）。"""
    if ours == theirs:
        return True
    a, b = _FLOAT.findall(ours), _FLOAT.findall(theirs)
    return _FLOAT.sub("#", ours) == _FLOAT.sub("#", theirs) and all(abs(float(x) - float(y)) <= 0.002 for x, y in zip(a, b, strict=True))


def differences(key: str, ours: str, theirs: str) -> list[str]:
    mine, app = _sections(ours), _sections(theirs)
    found = [f"缺段 [{name}]" for name in app if name and name not in mine
             and name not in ONLY_IN_JAVA["sections"] | MISSING.get(key, set())]
    found += [f"多段 [{name}]" for name in mine if name and name not in app and name not in EXTRA.get(key, set())]
    for name in app:
        a, b = mine.get(name), app[name]
        if a is None or name == "":
            continue
        if len(a) != len(b):
            lost, added = [x for x in b if x not in a][:3], [x for x in a if x not in b][:3]
            found.append(f"[{name}] {len(a)} 行 / 星阙 {len(b)} 行；缺 {lost}；多 {added}")
        else:
            found += [f"[{name}] {x!r} / 星阙 {y!r}" for x, y in zip(a, b, strict=True) if not _same(x, y)][:3]
    return found


def test_the_comparison_sees_drift() -> None:
    """判据自己的对照：少一段、多一段、少一行、改一个字、数差大了都报；Java 专有的行与末位抖动不报。"""
    app = "[甲]\n一：1.234\n二\n真太阳时：12:00\n[乙]\n丙\n[可能性]\n略"
    assert differences("x", "[甲]\n一：1.235\n二\n[乙]\n丙", app) == []
    assert differences("x", "[甲]\n一：1.234\n二", app) == ["缺段 [乙]"]
    assert differences("x", "[甲]\n一：1.234\n二\n[乙]\n丙\n[丁]\n戊", app) == ["多段 [丁]"]
    for broken in ("[甲]\n一：1.234\n[乙]\n丙", "[甲]\n一：1.234\n两\n[乙]\n丙", "[甲]\n一：1.294\n二\n[乙]\n丙"):
        assert len(differences("x", broken, app)) == 1


class _Relay(http.server.BaseHTTPRequestHandler):
    """上游页面代码的请求出口：转给点名的实例。`/raw/…` = 直接问星盘服务的那几家（太乙、神数）。"""

    def log_message(self, *args: object) -> None:
        pass

    def do_POST(self) -> None:
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path.startswith("/raw/"):
            got = httpx.post(os.environ["HOROSA_CHART_SERVER_ROOT"].rstrip("/") + self.path[4:], content=raw,
                             headers={"Content-Type": "application/json"}, timeout=120)
            status, body = got.status_code, got.content
        else:
            asked, status = json.loads(raw), 200
            try:
                answer: dict[str, Any] = {"data": HorosaApiClient(os.environ["HOROSA_SERVER_ROOT"], timeout=120).call(asked["endpoint"], asked["body"] or {})}
            except Exception as exc:   # noqa: BLE001 —— 交给上游自己的失败分支
                answer = {"error": f"{exc}"[:600]}
            body = json.dumps(answer, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def _record(sample: str, extra: dict[str, Any]) -> dict[str, Any]:
    birth = SAMPLES[sample]
    return {**{k: v for k, v in birth.items() if k not in ("date", "time")}, "birth": f"{birth['date']} {birth['time']}", **extra}


@pytest.fixture(scope="module", params=list(SAMPLES))
def app_texts(request: pytest.FixtureRequest) -> tuple[str, dict[str, Any]]:
    """一个样本下全部技法的星阙正文（一次出齐：打包上游源码比出稿慢得多）。"""
    sample = request.param
    jobs: dict[str, Any] = {key: {"key": key, "record": _record(sample, theirs)} for key, (_, _, theirs) in CHARTS.items()}
    moment = _record(sample, {"sourceModule": ""})
    jobs |= {f"case:{key}": {"key": key, "record": {**moment, "divTime": moment["birth"]}, "payload": {}} for key in CASES}
    relay = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Relay)
    threading.Thread(target=relay.serve_forever, daemon=True).start()
    texts: dict[str, Any] = {}
    names = list(jobs)
    try:
        for start in range(0, len(names), 20):
            texts |= run_upstream("mount", {"jobs": {n: jobs[n] for n in names[start:start + 20]}, "proxy": f"http://127.0.0.1:{relay.server_port}/"})
    finally:
        relay.shutdown()
        relay.server_close()
    return sample, texts


@requires_runtime
@needs_upstream_run
@pytest.mark.parametrize("name", [*CHARTS, *(f"case:{key}" for key in CASES)])
def test_text_matches_the_app(tmp_path: Path, app_texts: tuple[str, dict[str, Any]], name: str) -> None:
    sample, texts = app_texts
    key = name.removeprefix("case:")
    tool, extra = CASES[key] if name.startswith("case:") else CHARTS[key][:2]
    if key == "jieqi":
        extra = {**extra, "year": SAMPLES[sample]["date"][:4]}
    theirs = texts[name]
    assert isinstance(theirs, str) and theirs.strip(), theirs
    env = make_service(tmp_path).run_tool(tool, {**SAMPLES[sample], **extra, "agent_confirmed_settings": True}, save_result=False)
    assert env.ok, env.error
    found = differences(key, env.data["export_snapshot"]["export_text"], theirs)
    assert not found, "\n".join(found)
