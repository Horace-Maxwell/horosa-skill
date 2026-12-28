"""正文里不漏原始键（审计 O-14）：nongli_time「birth： / yearJieqi：」、qizhengkin「当前大限：palace_index：2；branch：2…」、
xianqin「贵格：name：蛟吞日月；ganzhi：壬午、name：…」、xuanshi「action：search / q：」；nongli_time 的技法名是「其他页面」。

坚七政 / 演禽那两处上游 v3.18.0 已自己改好（排盘引擎直接给读者行），这里只留 live 核对。
负向对照（实跑过）：nongli 标签表换回键名、xuanshi 标签表清空 → 对应那条红。
"""
from __future__ import annotations

import re
from pathlib import Path

from horosa_skill.config import Settings
from horosa_skill.memory.store import MemoryStore
from horosa_skill.service import HorosaSkillService
from horosa_skill.service.text.chinese import _build_nongli_snapshot_text
from horosa_skill.service.text.divination import _build_xuanshi_snapshot_text
from test_local_js_tools import requires_runtime

RAW_KEY = re.compile(r"(?<![A-Za-z])[a-z][A-Za-z_]{2,}：")

def test_nongli_time_labels() -> None:
    text = _build_nongli_snapshot_text({"date": "2028-04-06", "time": "09:33:00", "zone": "+08:00"},
                                       {"birth": "2028-04-06 09:36:30", "yearJieqi": "戊申", "jiedelta": "清明后第2天", "chef": "乙木用事"})
    assert "真太阳时：2028-04-06 09:36:30" in text and "年柱（立春界）：戊申" in text and not RAW_KEY.search(text), text


def test_xuanshi_conditions_are_labelled() -> None:
    text = _build_xuanshi_snapshot_text("search", {"q": "武则天", "limit": 5, "has_crosswalk": True}, [])
    assert "检索类型：全文检索（search）" in text and "检索词：武则天" in text and "有交叉对照：是" in text
    assert not RAW_KEY.search(text.replace("（search）", "")), text


@requires_runtime
def test_live_four_texts_carry_no_raw_keys(tmp_path: Path) -> None:
    settings = Settings.from_env().model_copy(update={"db_path": tmp_path / "m.db", "output_dir": tmp_path / "runs", "data_dir": tmp_path / "d"})
    service = HorosaSkillService(settings, store=MemoryStore(settings))
    birth = {"date": "1998-04-06", "time": "09:33", "zone": "+08:00", "lat": "31n13", "lon": "121e28", "gender": 1, "defaults_accepted": True}
    for tool, payload in (("nongli_time", birth), ("qizhengkin", birth), ("xianqin", birth), ("xuanshi", {"q": "武则天", "limit": 3})):
        result = service.run_tool(tool, payload, save_result=False)
        assert result.ok, (tool, result.error)
        snapshot = result.data["export_snapshot"]
        text = snapshot["export_text"].replace("（search）", "")
        assert not RAW_KEY.search(text), (tool, RAW_KEY.findall(text)[:5])
        if tool == "nongli_time":
            assert snapshot["technique"]["label"] == "农历时间换算"
