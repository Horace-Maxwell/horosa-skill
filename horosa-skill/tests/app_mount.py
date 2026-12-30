"""同一张盘两边的正文：星阙自己的「AI 挂载」（node 里跑上游的出稿代码，tests/upstream_entries/mount.js）与 skill 的导出正文。

`test_upstream_mount_parity.py` 用它做常设对照；本文件自己能当命令跑——**设置项逐个拨**：上游「每技法设置」的每一项各拨一两个
非缺省值（--every = 枚举的每个值；藏着的项连同能让它出来的那一项一起拨），两边逐段比：

    HOROSA_SOURCE_ROOT=<装了 node_modules 的上游检出> HOROSA_CHART_SERVER_ROOT=http://127.0.0.1:8877 \\
    HOROSA_SERVER_ROOT=http://127.0.0.1:9977 .venv/bin/python tests/app_mount.py [技法键 …] [--every] [--hidden] [--out 结果.json]

缺省口径对得上，不等于开关是活的：流派只改了显示名、参数名对不上被静默吞掉、辅助请求没带上容许度——都只在拨开关时才看得见。
全套约一千项、二十来分钟，不进日常门禁；同步上游后跑一遍（docs/OPERATIONS.md 的 re-vendor 清单）。
"""

from __future__ import annotations

import http.server
import json
import os
import re
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))

from skips import run_upstream
from test_local_js_tools import make_service

from horosa_skill.engine.client import HorosaApiClient
from horosa_skill.engine.registry import TOOL_DEFINITIONS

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
    "relocation": ("relocation", {}, {}),   # 挂载缺省拿出生地当迁移地；skill 没有缺省（缺了先问），our_text 把出生地写进去
    "astrochart": ("chart", {}, {}), "hellenastro": ("chart13", {}, {}), "dwadasamsa": ("chart12", {}, {}),
    "bazi": ("bazi_birth", {}, {}), "ziwei": ("ziwei_birth", {}, {}), "indiachart": ("india_chart", {}, {}),
    "guolao": ("guolao_chart", {}, {}), "huangji": ("wangji", {}, {}), "zodialrelease": ("zr", {}, {}),
    "primarydirect": ("pd", {}, {}), "primarydirchart": ("pdchart", _WHEN, _WHEN),
    **{key: (key, _WHEN, _WHEN) for key in ("profection", "solararc", "solarreturn", "lunarreturn", "givenyear")},
}
# 事盘类（起课时刻 = 样本时刻）。
CASES: dict[str, tuple[str, dict[str, Any], dict[str, Any]]] = {
    **{key: (key, {}, {}) for key in ("guice", "horary", "huangli", "qimen", "shenyishu", "taiyi", "tongshu", "wuzhao", "xiaoliuren")},
    "liureng": ("liureng_gods", {}, {}), "sixyao": ("sixyao", {"castMethod": "time"}, {}), "xiaochengtu": ("xiaochengtu", {"qiguaFa": "time"}, {}),
    # 事盘记录没存宫制 / 古典开关时挂载补 Alcabitius / 0；页面缺省是整宫制 / 1，skill 跟页面 → 记录里写成页面那一组再比。
    "election": ("election", {}, {"hsys": 0, "tradition": 1}), "jieqi": ("jieqi_year", {}, {"hsys": 0}),
    "feigong": ("feigong", {}, {}),
}
_ASKED = "这件事能不能成"
_FOUR = {"taiyin": "巽", "taiyang": "坤", "shaoyang": "震", "shaoyin": "兑"}
# 随机起课的几门：两边写死同一课（种子 / 棋数 / 签号 / 选卦 / 姓名）。技法键 → (skill 入参, 上游事盘里存的那一份)
CASTS: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {
    "taixuan": ({"options": {"seed": 7}}, {"seed": 7}), "jingjue": ({"options": {"seed": 7}}, {"seed": 7}),
    "lingqi": ({"counts": [2, 3, 1], "question": _ASKED}, {"counts": [2, 3, 1], "options": {"question": _ASKED}}),
    "lingqian": ({"set": "guandi", "no": 12, "question": _ASKED}, {"set": "guandi", "no": 12, "options": {"question": _ASKED, "manualPick": True}}),
    "geomancy": ({"seed": "12345", "question": _ASKED}, {"options": {"seed": 12345, "seedMode": "manual", "question": _ASKED, "questionType": "custom"}}),
    "tarot": ({"seed": "12345", "question": _ASKED, "spread": "three"},
              {"options": {"seed": "12345", "question": _ASKED, "deckId": "rws", "spreadType": "three"}}),
    "tongshefa": (_FOUR, {"selection": _FOUR}), "xingming": ({"name": "王小明"}, {"name": "王小明"}),
}
CASES |= {key: (key, ours, {}) for key, (ours, _) in CASTS.items()}
NOT_COMPARED = {
    "jinkou": "挂载走本地算法，页面与 skill 走 ken 后端",
    "sanshiunited": "skill 用页面的【】正文（sanshi/main/snapshot.js 逐字 vendored），挂载是另一种拼法",
    "mundane": "缺省宫制页面与挂载不同：跟页面，逐盘种对照在 test_upstream_page_parity.py",
}
# 只有 Java `/chart` 聚合才给的内容；skill 的本命盘直接问 Python 星盘服务。
ONLY_IN_JAVA = {"sections": {"可能性"}, "line": re.compile(r"^\| 七政命度点"), "cell": re.compile(r"、七政命度点|(?<=\| )七政命度点、|(?<=\| )七政命度点(?= \|)")}
# 本命盘的这一行也只有 Java 给；但只容「skill 没写」，写了就照样比（原来两边都丢掉，奇门把钟表时标成「真太阳时」时对照一直是绿的）。
_SOLAR = "真太阳时："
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
            body.append(ONLY_IN_JAVA["cell"].sub(lambda hit: "" if "、" in hit[0] else "-", line.rstrip()))
    return out


def _same(ours: str, theirs: str) -> bool:
    """逐字相同；小数末位容 0.002（两次起算同一个「此刻」差几秒）。"""
    if ours == theirs:
        return True
    a, b = _FLOAT.findall(ours), _FLOAT.findall(theirs)
    return _FLOAT.sub("#", ours) == _FLOAT.sub("#", theirs) and all(abs(float(x) - float(y)) <= 0.002 for x, y in zip(a, b, strict=True))


def comparable(ours: list[str], theirs: list[str]) -> list[str]:
    """星阙那一段里拿来比的行：「真太阳时」一行只在 skill 也写了的时候比。"""
    return theirs if any(line.startswith(_SOLAR) for line in ours) else [line for line in theirs if not line.startswith(_SOLAR)]


def differences(key: str, ours: str, theirs: str) -> list[str]:
    mine, app = _sections(ours), _sections(theirs)
    found = [f"缺段 [{name}]" for name in app if name and name not in mine
             and name not in ONLY_IN_JAVA["sections"] | MISSING.get(key, set())]
    found += [f"多段 [{name}]" for name in mine if name and name not in app and name not in EXTRA.get(key, set())]
    for name in app:
        a, b = mine.get(name), app[name]
        if a is None or name == "":
            continue
        b = comparable(a, b)
        if len(a) != len(b):
            lost, added = [x for x in b if x not in a][:3], [x for x in a if x not in b][:3]
            found.append(f"[{name}] {len(a)} 行 / 星阙 {len(b)} 行；缺 {lost}；多 {added}")
        else:
            found += [f"[{name}] {x!r} / 星阙 {y!r}" for x, y in zip(a, b, strict=True) if not _same(x, y)][:3]
    return found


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


def _gender_in_case(key: str, gender: int) -> dict[str, Any]:
    """这几门的性别存在事盘自己那一份里，不看记录。"""
    word = "male" if gender else "female"
    return {"feigong": {"options": {"mingGender": word}}, "xingming": {"gender": word}}.get(key, {})


def _run_with_relay(entry: str, jobs: dict[str, Any]) -> dict[str, Any]:
    relay = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Relay)
    threading.Thread(target=relay.serve_forever, daemon=True).start()
    texts: dict[str, Any] = {}
    names = list(jobs)
    try:
        for start in range(0, len(names), 20):
            texts |= run_upstream(entry, {"jobs": {n: jobs[n] for n in names[start:start + 20]}, "proxy": f"http://127.0.0.1:{relay.server_port}/"})
    finally:
        relay.shutdown()
        relay.server_close()
    return texts


def page_texts(jobs: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """不走「AI 挂载」的几门（世俗盘 / 合盘 / 骰子 / 占星地图 / 风水 / 玄史 …）：上游页面自己的出稿函数（tests/upstream_entries/pages.js）。"""
    return _run_with_relay("pages", jobs)


def app_texts(sample: str, jobs: dict[str, tuple[str, dict[str, Any] | None]]) -> dict[str, Any]:
    """{ 名字: (技法键, 上游设置) } → { 名字: 星阙正文 }。一次出齐：打包上游源码比出稿慢得多。"""
    moment = _record(sample, {"sourceModule": ""})
    built: dict[str, Any] = {}
    for name, (key, options) in jobs.items():
        case = key in CASES
        record = {**moment, "divTime": moment["birth"], **CASES[key][2]} if case else _record(sample, CHARTS[key][2])
        built[name] = {"key": key, "record": record, **({"payload": {**(CASTS[key][1] if key in CASTS else {}), **_gender_in_case(key, moment["gender"])}} if case else {}), **({"options": options} if options else {})}
    texts = _run_with_relay("mount", built)
    # 天文地占开头几行上游写在段外，导出时才归到 [起卦信息]
    return {name: f"[起卦信息]\n{text}" if built[name]["key"] == "geomancy" and isinstance(text, str) and text[:1] != "[" else text for name, text in texts.items()}


# 上游设置名 → skill 入参名（同名的不列）。点号 = 嵌套对象里的键。
NAMES: dict[tuple[str, str], str] = {
    ("indiachart", "indiaChartnum"): "chartnum",
    ("germany", "orbPersonal"): "personalOrb", ("germany", "showDeclination"): "declination", ("germany", "showHouseFrames"): "frames",
    ("babylon", "babylonScheme"): "scheme", ("babylon", "babylonEra"): "era",
    ("ephemeris", "ephStartDate"): "startDate", ("ephemeris", "ephEndDate"): "endDate",
    ("returntimeline", "rtStartYear"): "startYear", ("returntimeline", "rtCount"): "count",
    ("horary", "topicId"): "category", ("horary", "horarySchool"): "school",
    ("election", "westSchool"): "school", ("election", "crisisDate"): "crisisBase",
    ("guolao", "lifeMode"): "guolaoLifeMode", ("guolao", "bodyMode"): "guolaoBodyMode", ("guolao", "nodeMode"): "guolaoNodeMode",
    ("guolao", "su28Mode"): "doubingSu28", ("guolao", "trueSolarTime"): "guolaoTrueSolarTime", ("guolao", "nodeType"): "guolaoNodeType",
    ("guolao", "lilithType"): "guolaoLilithType", ("guolao", "guolaoTransitDate"): "moiraTransitDate", ("guolao", "guolaoTransitTime"): "moiraTransitTime",
    ("geomancy", "tradition"): "profile",
    ("liureng", "guireng"): "options.guirengType", ("huangji", "direction"): "xinyiDirection",
    **{("xianqin", theirs): f"options.{ours}" for theirs, ours in {
        "yanqinSchool": "school", "yanqinWoBi": "woBi", "yanqinXunOffset": "xunOffset", "yanqinMonthVerse": "monthVerse",
        "yanqinHuoYao": "huoYaoVariant", "yanqinSansuo": "sansuo", "yanqinQinWuxing": "qinWuxing"}.items()},
}
# 填字 / 填日期的设置没有「拨一下」的通用写法，逐条给样值：(技法键, 上游设置, skill 入参；None = 同名同值按 our_path 换)。
# 只在 day-male 上比：skill 没给 dirZone 时按目标那天当地的夏令时取时区（AGENTS「有意偏离」），西五区样本会差一小时。
_AT = "2026-08-15"
_PILLARS = {"yearGz": "甲子", "monthGz": "丙寅", "dayGz": "戊辰", "hourGz": "壬子"}
_THERE = {"dirLat": "39n54", "dirLon": "116e24", "dirZone": "+08:00"}
TYPED: list[tuple[str, dict[str, Any], dict[str, Any] | None]] = [
    ("indiachart", {"indiaTransitDate": _AT}, {"transitDate": _AT}),
    ("indiachart", {"indiaVarshaLat": "39n54", "indiaVarshaLon": "116e24"}, {"varshaLat": "39n54", "varshaLon": "116e24"}),
    # 岁差两边都写明：上游页面总带着 indiaAyanamsa，把后端「KP 框架强制 KP 岁差」那一项盖掉了（上游问题，已记报告）；skill 不带 → 是真 KP。
    ("indiachart", {"indiaPrashnaTime": "2026/08/15 10:20:30"}, {"prashnaTime": "2026/08/15 10:20:30", "indiaAyanamsa": "lahiri"}),
    ("indiachart", {"indiaPrashnaTime": "2026/08/15 10:20:30", "indiaPrashnaSchools": ["parashari", "tajika"]},
     {"prashnaTime": "2026/08/15 10:20:30", "prashnaSchools": ["parashari", "tajika"]}),
    ("xianqin", {"yanqinChaiziNum": 7, "yanqinChaiziStrokes": "撇,竖,点"}, None),
    ("qizhengkin", {"qizhengKinTransitMode": "custom", "qizhengKinTransitDate": _AT, "qizhengKinTransitTime": "08:30"}, None),
    ("qizhengkin", {"qizhengKinElectionalStartDate": _AT}, None),
    ("tieban", {"siblingsInfo": "3", "maritalStatus": "已婚", "childrenInfo": "1子1女"}, None),
    ("tieban", {"pillarOverride": "1", **_PILLARS}, {f"options.{k}": v for k, v in _PILLARS.items()}),
    ("beiji", {"beijiLookupCode": "1201"}, None), ("beiji", {"beijiKeyword": "父母"}, None),
    ("chunzi", {"chunziLookupCode": "角11"}, None), ("chunzi", {"chunziKeyword": "父母"}, None), ("chunzi", {"chunziTags": "父母,兄弟"}, None),
    ("primarydirchart", {"datetime": f"{_AT} 09:10:00"}, None),
    ("planetaryarc", {"targetDatetime": f"{_AT} 09:10:00"}, {"datetime": f"{_AT} 09:10:00"}),
    *((key, {"targetDate": _AT, "targetTime": "09:10:00"}, None) for key in (
        "prog", "vedicprog", "jaynesprog", "neroman", "bezzafigure", "jayprofection", "timelords")),
    *((key, {"datetime": f"{_AT} 09:10:00"}, None) for key in ("profection", "solararc", "solarreturn", "lunarreturn", "givenyear")),
    *((key, _THERE, None) for key in ("solarreturn", "lunarreturn", "givenyear")),
    ("bazi", {"liunianSel": "2026,2027", "liuyueSel": [2, 12], "liuriSel": [5, 20], "liushiSel": [0, 6]},
     {"period": {"liunian": [2026, 2027], "liuyue": [2, 12], "liuri": [5, 20], "liushi": [0, 6]}}),
    ("ziwei", {"daxianOrd": [4], "liunianSel": "2026,2027", "liuyueSel": [2, 12], "liuriSel": [5, 20], "liushiSel": [0, 6]},
     {"period": {"daxianOrd": [4], "liunian": [2026, 2027], "liuyue": [2, 12], "liuri": [5, 20], "liushi": [0, 6]}}),
    ("ziwei", {"taiSuiRuGua": 1, "taiSuiRelatives": "午:母:female 子"}, None),
    ("zhengchuan", {"zcSchool": "tieban", "zcAskGz": "丙午"}, {"school": "tieban", "askGz": "丙午"}),
    ("zhengchuan", {"zcSchool": "dading", "zcDayun": "甲申", "zcXiaoyun": "乙酉", "zcSuijun": "丙午"},
     {"school": "dading", "dayun": "甲申", "xiaoyun": "乙酉", "suijun": "丙午"}),
    ("qimen", {"qijuMethod": "shuzi", "shuziReportNumber": "368"}, None),
    ("liureng", {"castMethod": "baoshu", "yanShuNum": "8"}, None),
    ("liureng", {"querentBirth": "1975-06-18", "querentGender": "female"}, None),
    ("election", {"topicId": "surgery", "crisisDate": "2026-08-01"}, None),
    ("guolao", {"guolaoTransitDate": _AT, "guolaoTransitTime": "09:10"}, None),
    ("germany", {"transitAt": f"{_AT} 09:10:00"}, None), ("germany", {"progressedAt": f"{_AT} 09:10:00"}, None),
    ("germany", {"ephemStart": _AT, "ephemEnd": "2026-10-15"}, None), ("germany", {"formula": "日+月−火"}, None),
    ("germany", {"rectifyEvents": "结婚@2015-06-20@婚姻；父丧@2019-03-02@丧亲"},
     {"rectifyEvents": [{"name": "结婚", "date": "2015-06-20"}, {"name": "父丧", "date": "2019-03-02"}]}),
    ("wuzhao", {"mode": "qian", "qianAuto": False, "qianThrows": "1,2,3,3,3,4"}, None),
    ("wuzhao", {"mode": "tang", "manual": 1, "manualSplits": "18,8,5,2,1,1"}, None),
    ("ephemeris", {"ephStartDate": _AT, "ephEndDate": "2026-09-30"}, None),
]
PREFIXES = ("india", "dongya", "zc", "xingming")   # 上游记录里带技法前缀的键：indiaSchool ↔ school
NESTED = {"sixyao": "liuyaoSettings"}
FLAT = {("taiyi", "school_"): "options.school.", ("horary", "hp_"): "options.", ("election", "ep_"): "options.",
        ("lingqi", "zhu_"): "zhuVisible.", ("lingqian", "show_"): "show."}


def our_path(technique: str, name: str, declared: Any) -> str:
    """上游设置名 → skill 的键路径。"""
    if (technique, name) in NAMES:
        return NAMES[(technique, name)]
    if technique in NESTED:
        return f"{NESTED[technique]}.{name}"
    for (key, prefix), target in FLAT.items():
        if key == technique and name.startswith(prefix):
            return target + name[len(prefix):]
    if name in declared:
        return name
    for prefix in PREFIXES:
        rest = name[len(prefix):]
        if name.startswith(prefix) and rest and rest[0].lower() + rest[1:] in declared:
            return rest[0].lower() + rest[1:]
    return f"options.{name}" if "options" in declared else name


def put(payload: dict[str, Any], path: str, value: Any) -> None:
    *parents, last = path.split(".")
    here = payload
    for key in parents:
        here[key] = dict(here.get(key) or {})
        here = here[key]
    here[last] = value


def values(field: dict[str, Any], every: bool = False) -> list[Any]:
    """这一项试哪几个非缺省值：开关反过来；枚举取头尾两个（every = 全部）；数字加一。文本 / 日期类没有通用的合法值，不试。"""
    options, default = field.get("options"), field.get("default")
    if field["type"] == "switch":
        return [not default if isinstance(default, bool) else (0 if default else 1)]
    if isinstance(options, list):
        others = [o.get("value") for o in options if o.get("value") not in (default, "", None)]
        if field["type"] == "multiselect":
            return [others[:2]] if others else []
        return others if every else others[:2] if len(others) < 8 else [others[0], others[-1]]
    if field["type"] == "number":
        try:
            base = float(default)
        except (TypeError, ValueError):
            base = float(field.get("min") or 1)
        moved = base + 1 if field.get("max") is None or base + 1 <= float(field["max"]) else base - 1
        return [int(moved) if moved == int(moved) else moved]
    return []


def cases(schema: dict[str, Any], hidden_only: bool = False, every: bool = False) -> dict[str, dict[str, Any]]:
    """{ 名字: 上游设置 }。藏着的项连同能让它出来的那一项一起给，两边才真的都读到它。"""
    out: dict[str, dict[str, Any]] = {}
    for field in schema.get("fields") or []:
        if ("needs" in field and field["needs"] is None) or (hidden_only and "needs" not in field):
            continue
        for value in values(field, every):
            out[f"{field['name']}={json.dumps(value, ensure_ascii=False)}"] = {**(field.get("needs") or {}), field["name"]: value}
    return out


def our_text(home: Path, sample: str, key: str, options: dict[str, Any] | None = None, ours: dict[str, Any] | None = None) -> str:
    """skill 对同一张盘、同一组设置（写成 skill 的参数名）的导出正文；没出盘就把错误抛出来。"""
    tool, extra = (CASES.get(key) or CHARTS[key])[:2]
    birth = SAMPLES[sample]
    own = {"jieqi": {"year": birth["date"][:4]}, "relocation": {"relocLat": birth["lat"], "relocLon": birth["lon"]}}.get(key, {})
    payload = {**birth, **extra, **own, "agent_confirmed_settings": True}
    declared = TOOL_DEFINITIONS[tool].input_model.model_fields
    for path, value in (ours if ours is not None else {our_path(key, name, declared): value for name, value in (options or {}).items()}).items():
        put(payload, path, value)
    env = make_service(home).run_tool(tool, payload, save_result=False)
    if not env.ok or env.error:
        raise AssertionError(f"{tool} {options}: {env.error}")
    return f"{env.data['export_snapshot']['export_text']}"


def main(argv: list[str]) -> int:
    schema = run_upstream("settings", {})
    assert isinstance(schema, dict)
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else None
    named = [a for a in argv if a in schema]
    found: dict[str, dict[str, Any]] = {}
    for key in named or [k for k in schema if (k in CHARTS or k in CASES) and k not in NOT_COMPARED]:
        started, todo = time.time(), cases(schema[key], hidden_only="--hidden" in argv, every="--every" in argv)
        if not todo:
            continue
        texts = app_texts("day-male", {"": (key, None), **{name: (key, options) for name, options in todo.items()}})
        rows: dict[str, dict[str, Any]] = {}
        for name, options in todo.items():
            theirs = texts[name]
            try:
                diff = differences(key, our_text(Path(tempfile.mkdtemp()), "day-male", key, options), theirs) if isinstance(theirs, str) else [f"上游没出稿：{theirs}"]
            except Exception as exc:  # noqa: BLE001 —— 一项出不来不拦别的项，写进结果里看
                diff = [f"skill 没出盘：{exc}"[:400]]
            rows[name] = {"moved": theirs != texts[""], "diff": diff}
        found[key] = rows
        bad = {name: row for name, row in rows.items() if row["diff"]}
        print(f"{key}：{len(rows)} 项，差 {len(bad)}，上游没动 {sum(not r['moved'] for r in rows.values())}（{time.time() - started:.0f} 秒）", flush=True)
        for name, row in bad.items():
            print(f"  {name}", *(f"      {line[:300]}" for line in row["diff"]), sep="\n", flush=True)
        if out:
            out.write_text(json.dumps(found, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
