"""玄史库里的二十四史书名（库里存繁体）← 简体写法。"""
from __future__ import annotations

from horosa_skill.textscript import fold_to_simplified

HISTORIES: dict[str, str] = {fold_to_simplified(name): name for name in (
    "史記", "漢書", "後漢書", "三國志", "晉書", "宋書", "南齊書", "梁書", "陳書", "魏書", "北齊書", "周書", "隋書", "南史", "北史", "舊唐書", "新唐書",
    "舊五代史", "新五代史", "宋史", "遼史", "金史", "元史", "明史")}
