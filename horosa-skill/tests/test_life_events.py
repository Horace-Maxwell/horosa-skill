"""校时用的人生事件：写法认得就换成引擎读的键，认不出就报错——不许悄悄不计分（v3.18.0 同步时的「填字类设置」对照挖出来的）。

修前：印占校时把 `{name: "结婚", date: …}` 原样送给后端，后端读 `kind`，读不到就当 custom 且没有宫位 → `empty_house_group`，这件事不计分、
正文不提；量化盘读 `label`，写成 name 的在 [校时预览] 里只剩「事件1」。
负向对照（实跑过）：两个模型去掉 `_life_events` 校验器 → 前两个用例红。
"""
from __future__ import annotations

import pytest

from pydantic import ValidationError

from horosa_skill.engine.registry import TOOL_DEFINITIONS

BIRTH = {"date": "1990-05-03", "time": "08:00:00", "zone": "+08:00", "lat": "31n13", "lon": "121e28"}


def _events(tool: str, value: object) -> object:
    return TOOL_DEFINITIONS[tool].input_model.model_validate({**BIRTH, "rectifyEvents": value}).model_dump()["rectifyEvents"]


@pytest.mark.parametrize(("tool", "key", "loss"), [("germany", "type", "loss"), ("india_rectify", "kind", None)])
def test_common_spellings_become_the_keys_the_engine_reads(tool: str, key: str, loss: str | None) -> None:
    wedding = {"date": "2015-06-20", key: "marriage", "label": "结婚"}
    for value in ([{"name": "结婚", "date": "2015-06-20"}], [{"event": "结婚", "日期": "2015年6月20日", "类型": "婚姻"}], ["结婚@2015-06-20"], "结婚@2015-06-20；", [wedding]):
        assert _events(tool, value) == [wedding], value
    if loss:
        assert _events(tool, [{"name": "父丧", "date": "2019-03-02"}, {"label": "拿驾照", "date": "2010-01-02"}]) == [
            {"date": "2019-03-02", key: loss, "label": "父丧"}, {"date": "2010-01-02", key: "other", "label": "拿驾照"}]


def test_an_event_the_engine_would_skip_is_refused() -> None:
    for value, told in (
        ([{"name": "父丧", "date": "2019-03-02"}], "说不出属哪一类"), ([{"kind": "丢东西", "date": "2019-03-02"}], "认不出"), ([{"kind": "marriage"}], "没有日期"),
        ([{"kind": "custom", "date": "2019-03-02"}], "宫位"), ([{"date": "2019-03-02", "kind": "marriage", "when_": 1}], "认不出的键"),
    ):
        with pytest.raises(ValidationError) as caught:
            _events("india_rectify", value)
        assert told in f"{caught.value}", value
    assert _events("india_rectify", [{"kind": "custom", "date": "2019-03-02", "houses": [4, 8]}]) == [{"date": "2019-03-02", "kind": "custom", "houses": [4, 8]}]
