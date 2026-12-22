"""风水理气的输入模型：日常说法（坐向 / 度数 / 建成年 / 命主）进来，换成各派的键在 horosa-core-js `tools/fengshui.js`。"""
from __future__ import annotations

from typing import Any

from pydantic import Field, field_validator

from horosa_skill.schemas.tools.base import FlexibleModel
from horosa_skill.textscript import fold_to_simplified


def simplified(value: Any) -> Any:
    """繁体 → 简体（离 / 离、來水 / 来水）。通用折简表把单字「乾」折成「干」，而它在这里是卦名 / 山名，单独保住。"""
    if isinstance(value, str):
        return "乾".join(fold_to_simplified(part) for part in value.split("乾"))
    if isinstance(value, list):
        return [simplified(item) for item in value]
    if isinstance(value, dict):
        return {simplified(key): simplified(item) for key, item in value.items()}
    return value


class FengshuiInput(FlexibleModel):
    school: list[str] | str | None = Field(default=None, description="流派（可多选）：玄空飞星 / 八宅 / 三合 / 紫白 / 罗经…共 18；缺省八宅+玄空飞星")
    facing: str | int | float | None = Field(default=None, description="向：二十四山 / 八方 / 度数，可写「坐北朝南」「坐子向午」")
    sitting: str | int | float | None = Field(default=None, json_schema_extra={"x-horosa-hidden": True})
    degree: float | str | None = Field(default=None, description="向首罗盘度数 0–360（正南 180）")
    builtYear: int | str | None = Field(default=None, description="建成 / 入住年（定元运）；或直接给 yun 1–9")
    yun: int | str | None = Field(default=None, json_schema_extra={"x-horosa-hidden": True})
    ownerBirth: str | int | None = Field(default=None, description="命主公历生日或出生年")
    ownerGender: str | int | None = Field(default=None, description="命主 男 / 女")
    year: int | str | None = Field(default=None, description="流年（缺省今年）")
    month: int | str | None = Field(default=None, json_schema_extra={"x-horosa-hidden": True})
    targetDate: str | None = Field(default=None, description="拟动土 / 入宅日 YYYY-MM-DD")
    options: dict[str, Any] | None = Field(default=None, description="各派细项（水口、砂水、门灶…），键表见 guidance")

    @field_validator("school", "facing", "sitting", "ownerGender", "options", mode="before")
    @classmethod
    def _to_simplified(cls, value: Any) -> Any:
        return simplified(value)
