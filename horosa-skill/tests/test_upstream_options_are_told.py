"""上游每个设置项都得让 AI 知道：在指引（horosa_agent_guidance）或入参说明里按 skill 的名字提到过（v3.18.0 同步）。

修前：奇门 19 项（月家 / 年家 / 日家 / 刻家起局、飞盘与混合盘的层法、封局、四柱空亡 …）、金口诀四个按所问出的段，传了就生效、逐值对照也
对得上，却没有一处告诉调用方——等于没有。六爻的 castInput 入参说明写着「见 guidance」，而指引里没有。
负向对照（实跑过）：从 _SANSHI_OPTIONS_KEYS["qimen"] 删掉 yearJiaJu → 红。
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import app_mount as mount
import pytest
from node_esm import run_node_esm
from skips import needs_upstream_run, run_upstream

from horosa_skill.agent_guidance import build_agent_guidance
from horosa_skill.cn_vocab import MEIHUA_TOPICS, SIXYAO_CAST_INPUTS
from horosa_skill.engine.registry import TOOL_DEFINITIONS

requires_node = pytest.mark.skipif(shutil.which("node") is None, reason="[host] node not on PATH")

# (上游技法键, 设置名) → 为什么不用讲
NOT_TOLD = {
    ("astrochart", "useStoredOrbs"): "读桌面版存在本机的容许度；skill 的容许度在请求里给",
    ("qimen", "relatedRecordIds"): "桌面版命盘库的记录号；skill 用 faRelatedPeople 直接给人",
    ("election", "natalRecordId"): "同上；skill 用 natal 直接给用事人本命",
    ("germany", "synastryPartnerId"): "同上；skill 用 partner 直接给对象",
    ("ziwei", "daxianSel"): "上游自己标「旧版，请改用上一项」",
    ("tieban", "pillarOverride"): "skill 给了四柱就是覆写，没有单独的开关",
    **{(key, name): "一次扫一段日期、每点出一份正文：skill 要哪一刻就调哪一刻（references/predictive.md 写明）"
       for key in ("planetaryarc", "prog", "vedicprog", "jaynesprog", "profection", "solararc", "solarreturn", "lunarreturn", "givenyear")
       for name in ("datetimeEnd", "scanStep")},
}
# 名字不同的几处：skill 用另一个键讲同一件事
TOLD_AS = {
    **{(key, name): "period" for key in ("bazi", "ziwei") for name in ("liunianSel", "liuyueSel", "liuriSel", "liushiSel")},
    ("planetaryarc", "targetDatetime"): "datetime", ("taiyi", "sex"): "gender", ("indiachart", "indiaNodeType"): "westNodeType",
    **{("lingqian", f"show_{part}"): part for part in ("shengyi", "dongpo", "bixian", "jieyue", "shiyi", "zhanyan", "fenlei", "gushi")},
    **{("lingqi", f"zhu_{part}"): part for part in ("yan", "he", "chen", "liu", "ke", "shi")},
    ("astrochart", "fixedStarOrb"): "starOrb", ("astrochart", "fixedStarOrbMode"): "starOrbMode",
}


def _told(tool: str) -> str:
    return json.dumps(build_agent_guidance(tool_name=tool), ensure_ascii=False, default=str) + json.dumps(
        TOOL_DEFINITIONS[tool].input_model.model_json_schema(), ensure_ascii=False)


@needs_upstream_run
def test_every_upstream_setting_is_told_to_the_caller() -> None:
    schema = run_upstream("settings", {})
    missing = []
    for key, entry in schema.items():
        tool = (mount.CASES.get(key) or mount.CHARTS.get(key) or (None,))[0]
        if tool is None:
            continue
        text = _told(tool)
        for field in entry["fields"]:
            name = field["name"]
            path = TOLD_AS.get((key, name)) or mount.our_path(key, name, TOOL_DEFINITIONS[tool].input_model.model_fields).rsplit(".", 1)[-1]
            if (key, name) not in NOT_TOLD and not re.search(rf"(?<![A-Za-z]){re.escape(path)}(?![A-Za-z])", text):
                missing.append(f"{key}.{name}（{field.get('label')}）→ {tool}.{path}")
    assert missing == [], "\n".join(missing)


def test_sixyao_guidance_shows_how_to_fill_every_cast() -> None:
    text = _told("sixyao")
    for method, (label, example) in SIXYAO_CAST_INPUTS.items():
        assert f"{method} {label} {json.dumps(example, ensure_ascii=False)}" in json.loads(json.dumps(build_agent_guidance(tool_name="sixyao"), ensure_ascii=False, default=str))["tools"][
            "sixyao"]["options_keys"]["castMethod + castInput"], method
    assert all(f"{key} {name}" in text for key, name in MEIHUA_TOPICS.items())


@requires_node
def test_the_meihua_topics_are_the_engines() -> None:
    script = "const m = await import(process.argv[1]); console.log(JSON.stringify(Object.fromEntries(m.SHIBAZHAN_KEYS.map((key) => [key, m.SHIBAZHAN[key].name]))));"
    core = Path(__file__).resolve().parents[1] / "horosa-core-js"
    assert json.loads(run_node_esm(script, core / "src/vendor/gua/meihua/data/shibazhan.js", cwd=core)) == MEIHUA_TOPICS
