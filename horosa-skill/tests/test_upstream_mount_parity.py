"""逐段对照：同一张盘，星阙自己的「AI 挂载」正文 vs skill 的导出正文（v3.18.0 同步起的常设对照）。

以前同步靠人读 diff 再手抄文案，抄漏的、抄完上游又改了的，只有碰巧看见才知道。这里直接在 node 里跑上游的出稿代码，请求由测试
转给 vendored 实例，两边吃同一个后端，逐段比（做法在 `app_mount.py`）。

要两样东西：`HOROSA_SOURCE_ROOT`（装了 node_modules 的上游检出）和点名的实例（8877 / 9977）。缺一就跳过；同步上游时必须跑
（docs/OPERATIONS.md 的 re-vendor 清单）。容许的差别全写在 `app_mount.py` 的 `ONLY_IN_JAVA` / `EXTRA` / `NOT_COMPARED`，每条带理由；
表里没有的差别一律算漂移。
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from app_mount import CASES, CHARTS, SAMPLES, TYPED, app_texts, differences, our_text
from skips import needs_upstream_run
from test_local_js_tools import requires_runtime

from horosa_skill.engine.registry import TOOL_DEFINITIONS

def test_the_comparison_sees_drift() -> None:
    """判据自己的对照：少一段、多一段、少一行、改一个字、数差大了都报；Java 专有的行与末位抖动不报。"""
    app = "[甲]\n一：1.234\n二\n真太阳时：12:00\n[乙]\n丙\n[可能性]\n略"
    assert differences("x", "[甲]\n一：1.235\n二\n[乙]\n丙", app) == []
    assert differences("x", "[甲]\n一：1.234\n二", app) == ["缺段 [乙]"]
    assert differences("x", "[甲]\n一：1.234\n二\n[乙]\n丙\n[丁]\n戊", app) == ["多段 [丁]"]
    for broken in ("[甲]\n一：1.234\n[乙]\n丙", "[甲]\n一：1.234\n两\n[乙]\n丙", "[甲]\n一：1.294\n二\n[乙]\n丙"):
        assert len(differences("x", broken, app)) == 1
    # Java 专有的行只容「没写」：写了就要对
    written = "[甲]\n一：1.234\n二\n真太阳时：{}\n[乙]\n丙"
    assert differences("x", written.format("12:00"), app) == [] and len(differences("x", written.format("13:00"), app)) == 1


@pytest.fixture(scope="module", params=list(SAMPLES))
def defaults(request: pytest.FixtureRequest) -> tuple[str, dict[str, Any]]:
    return request.param, app_texts(request.param, {key: (key, None) for key in (*CHARTS, *CASES)})


@requires_runtime
@needs_upstream_run
@pytest.mark.parametrize("key", [*CHARTS, *CASES])
def test_text_matches_the_app(tmp_path: Path, defaults: tuple[str, dict[str, Any]], key: str) -> None:
    sample, texts = defaults
    theirs = texts[key]
    assert isinstance(theirs, str) and theirs.strip(), theirs
    found = differences(key, our_text(tmp_path, sample, key), theirs)
    assert not found, "\n".join(found)


# 时间算法是记录上的一项，不在「每技法设置」表里，逐项拨的时候拨不到它。乌鲁木齐：钟表与真太阳时差两小时多。
CLOCK = {**SAMPLES["day-male"], "time": "09:30:00", "lat": "43n48", "lon": "87e36", "gpsLat": 43.8, "gpsLon": 87.6, "timeAlg": 1}
# jieqi：上游挂载不带时间算法，恒按真太阳时排各节的四柱；skill 照用户给的。
TIMED = [key for key in (*CHARTS, *CASES) if key != "jieqi" and "timeAlg" in TOOL_DEFINITIONS[(CASES.get(key) or CHARTS[key])[0]].input_model.model_fields]


@pytest.fixture(scope="module")
def by_the_clock() -> Iterator[dict[str, Any]]:
    with pytest.MonkeyPatch.context() as patch:
        patch.setitem(SAMPLES, "by-the-clock", CLOCK)
        yield app_texts("by-the-clock", {key: (key, None) for key in TIMED})


@requires_runtime
@needs_upstream_run
@pytest.mark.parametrize("key", TIMED)
def test_a_clock_time_chart_matches_the_app(tmp_path: Path, by_the_clock: dict[str, Any], key: str) -> None:
    theirs = by_the_clock[key]
    assert isinstance(theirs, str) and theirs.strip(), theirs
    found = differences(key, our_text(tmp_path, "by-the-clock", key), theirs)
    assert not found, "\n".join(found)


# 拨了开关也要对得上（全套见 app_mount.py 的命令行）。这几项都是 v3.18.0 同步时「缺省对得上、一拨就不对」的：
OPTIONS: list[tuple[str, dict[str, Any]]] = [
    ("guice", {"school": "meihua"}), ("guice", {"qiguaShu": "houtian"}),         # 流派只改了显示名，十个开关仍是通用档
    ("indiachart", {"indiaSchool": "jaimini"}),                                 # 流派预设漏了大运系统
    ("ziwei", {"showDaySihua": 1}), ("ziwei", {"showYearAges": 1}), ("ziwei", {"showXiaoxianAges": 1}),
    ("horary", {"hsys": 24}), ("horary", {"zodiacal": 1}),                      # 点名宫制要写明「流派说明里的宫制不适用」
    ("astrochart", {"fixedStarOrb": 2}), ("astrochart", {"orbScale": 2}),       # 页面参数名被静默吞掉；古典格局另起的请求没带容许度倍率
    ("taiyi", {"timeBasis": "trueSolar"}), ("shenyishu", {"seasonSource": "manual"}),
    ("guolao", {"guolaoMinorLimitType": "dongwei"}),                            # 出命宫岁数漏加生月那一项
    ("guolao", {"su28Mode": 4}), ("suzhan", {"doubingSu28": 4, "houseStartMode": 1}),   # 恒星制宿界由 Java 层重算
    ("tieban", {"method": "suanpan"}), ("cetian", {"method": "kentang"}),       # 关掉的段不算「结果不完整」
    ("qimen", {"school": "飞盘"}), ("qimen", {"paiPanType": 6}), ("sixyao", {"multiDong": "top"}),
]


@pytest.fixture(scope="module")
def with_options() -> dict[str, Any]:
    return app_texts("day-male", {f"{i}": case for i, case in enumerate(OPTIONS)})


@requires_runtime
@needs_upstream_run
@pytest.mark.parametrize("index", range(len(OPTIONS)), ids=[f"{key}-{'-'.join(f'{k}={v}' for k, v in o.items())}" for key, o in OPTIONS])
def test_a_changed_setting_matches_the_app(tmp_path: Path, with_options: dict[str, Any], index: int) -> None:
    key, options = OPTIONS[index]
    theirs = with_options[f"{index}"]
    assert isinstance(theirs, str) and theirs.strip(), theirs
    found = differences(key, our_text(tmp_path, "day-male", key, options), theirs)
    assert not found, "\n".join(found)


@pytest.fixture(scope="module")
def typed() -> dict[str, Any]:
    keys = {key for key, _, _ in TYPED}
    return app_texts("day-male", {**{f"{i}": (key, options) for i, (key, options, _) in enumerate(TYPED)}, **{key: (key, None) for key in keys}})


@requires_runtime
@needs_upstream_run
@pytest.mark.parametrize("index", range(len(TYPED)), ids=[f"{key}-{'-'.join(options)}" for key, options, _ in TYPED])
def test_a_typed_setting_matches_the_app(tmp_path: Path, typed: dict[str, Any], index: int) -> None:
    """目标日、返照地、流年流月、手填四柱、行运时刻……：填字 / 填日期的设置。样值必须真的改了星阙正文，否则这条等于没比。"""
    key, options, ours = TYPED[index]
    theirs = typed[f"{index}"]
    assert isinstance(theirs, str) and theirs != typed[key], f"样值没起作用：{options}"
    found = differences(key, our_text(tmp_path, "day-male", key, options, ours), theirs)
    assert not found, "\n".join(found)
