"""灵签与姓名学的输入模型（上游公开主线 82233ce2）。两样都不起时间盘：签要的是所问与签谱，姓名要的是名字与性别。"""
from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import Field, field_validator

from horosa_skill.cn_vocab import cn_field_validator
from horosa_skill.schemas.tools.base import FlexibleModel, SeedText, _unadvertised


class LingqianInput(FlexibleModel):
    question: str | None = Field(default=None, description="所问之事")
    set: str | None = Field(default="guandi", description="签谱：guandi 关帝（缺省）/ jiangdong 江东王 / hongen 洪恩 / zhusheng 注生堂（问生育）")
    no: int | str | None = Field(default=None, description="已求得的签号：给了只查签文，不再摇签")
    jiao: str | None = Field(default="one", description="掷筊确认：one 一次圣筊（缺省）/ three 连三 / none 不掷")
    category: str | None = Field(default="general", description="问类：通用 / 功名 / 求财 / 婚姻 / 六甲 / 疾病 / 官司 / 出行 / 失物…")
    seed: SeedText = Field(default=None, description="上次回传的 seed：原样重开同一签")
    # 声明而不广告（tools/list 预算），说明在 guidance
    seedMode: Literal["random", "time_seed"] | None = _unadvertised()   # time_seed 按占时派生（同一分钟同签），要给 date + time
    show: dict[str, bool] | None = _unadvertised()                      # 解签各段的显示开关：shengyi / dongpo / bixian / jieyue / shiyi / zhanyan / fenlei / gushi
    date: str | None = _unadvertised()
    time: str | None = _unadvertised()
    zone: str | None = _unadvertised()
    _vocab = cn_field_validator("lingqian", "set", "jiao", "category")

    @field_validator("no", mode="before")
    @classmethod
    def _sign_number(cls, value: Any) -> Any:
        """「第二十三签」「23」都收。读不懂的原样留给 runner 报错（范围随签谱）。"""
        from horosa_skill.engine.folk_query import sign_number

        return value if value in (None, "") else (sign_number(value) or value)


class XingmingInput(FlexibleModel):
    name: str | None = Field(default=None, description="要看的中文姓名（含姓）")
    gender: str | int | None = Field(default=None, description="男 / 女（头领数女命另论，不给按男命判并提醒）")
    candidates: list[str] | str | None = Field(default=None, description="几个候选名并排比较（同一个姓）")
    surname: str | None = Field(default=None, description="还没定名、要起名时只给姓")
    pickLen: Literal[1, 2] | None = Field(default=None, description="起名：名几个字（列四格全吉的笔画与字）")
    pickSancai: str | None = _unadvertised()        # any（缺省）/ noXiong 三才也不落凶
    pickFrom: str | None = _unadvertised()          # 只从这些字里挑
    surnameLength: Literal[1, 2] | None = _unadvertised()   # 手动指定姓几个字
    surnameMode: str | None = _unadvertised()       # auto 自动认复姓（缺省）/ single 一律单姓
    detail: str | None = _unadvertised()            # brief（缺省）/ full 逐格附吉凶依据
    trad: dict[str, str] | None = _unadvertised()   # 指定某字按哪个繁体数：{"g:叶": "葉"}（s: 姓里的字，g: 名里的字）
    strokes: dict[str, int] | None = _unadvertised()  # 手填某字笔画：{"g:叶": 15}
    _vocab = cn_field_validator("xingming", "surnameMode", "detail", "pickSancai")

    @field_validator("candidates", mode="before")
    @classmethod
    def _split_candidates(cls, value: Any) -> Any:
        return [part for part in re.split(r"[\s,，、;；/|]+", value) if part] if isinstance(value, str) else value
