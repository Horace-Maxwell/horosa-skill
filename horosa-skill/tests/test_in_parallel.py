"""互不依赖的富化同时跑：结果、说明次序、报错都要与逐个跑相同。"""
from __future__ import annotations

import threading
import time

import pytest

from horosa_skill.service._context import _degrade, _degrade_collector, attach_together, in_parallel


def _slow_note(name: str, seconds: float) -> str:
    time.sleep(seconds)
    _degrade("%s", name, note=name)
    return name


def test_tasks_overlap_and_keep_their_order() -> None:
    gate = threading.Barrier(2, timeout=10)   # 逐个跑会在这里等到超时
    assert in_parallel([lambda: gate.wait() >= 0, lambda: gate.wait() >= 0]) == [True, True]
    with _degrade_collector() as notes:
        assert in_parallel([lambda: _slow_note("first", 0.05), lambda: _slow_note("second", 0)]) == ["first", "second"]
    assert notes == ["first", "second"]


def test_the_first_failure_in_order_wins() -> None:
    def fail(error: Exception, seconds: float) -> None:
        _slow_note(str(error), seconds)
        raise error

    with _degrade_collector() as notes, pytest.raises(ValueError, match="a"):
        in_parallel([lambda: fail(ValueError("a"), 0.05), lambda: fail(KeyError("b"), 0)])
    assert notes == ["a"], "逐个跑时，第一个失败之后的步骤不会留下说明"


def test_attached_keys_arrive_in_step_order_and_the_base_is_untouched() -> None:
    base = {"chart": 1, "settings": {"a": 1}}

    def slow(chart: dict) -> dict:
        time.sleep(0.05)
        return {**chart, "x": 1}

    merged = attach_together(base, [slow, lambda chart: chart, lambda chart: {**chart, "y": 2, "settings": {**chart["settings"], "b": 2}}])
    assert list(merged) == ["chart", "settings", "x", "y"] and merged["settings"] == {"a": 1, "b": 2}
    assert base == {"chart": 1, "settings": {"a": 1}}
    assert attach_together(base, [lambda chart: chart]) is base
