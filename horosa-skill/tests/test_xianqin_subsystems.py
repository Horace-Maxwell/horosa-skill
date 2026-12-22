"""演禽的两个独立子系统：宿曜（三九 / 相性）与拆字（遇星 / 主星 / 流星）。

上游挂载齿轮早有这四个键（yanqinXiuyaoMing / yanqinXiuyaoOther / yanqinChaiziNum / yanqinChaiziStrokes），引擎也随包，本仓一直没有
把输入递过去，两段永远不出。写错或只给一半会报错，不让那一段悄悄缺席。
负向对照（实跑过）：把 runYanqinYanfa 里的 subsystems.override 拿掉 → 两条出段用例红。
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from horosa_skill.config import Settings
from horosa_skill.engine.js_client import HorosaJsEngineClient
from horosa_skill.shenshu_options import SHENSHU_OPTION_KNOBS, XIUYAO_27

ROOT = Path(__file__).resolve().parents[1]
BASE = {"year": 1998, "month": 2, "day": 20, "hour": 20, "lunarMonth": 1}
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="[host] node not on PATH")


def _yanfa(tmp_path, **extra):
    settings = Settings(runtime_root=tmp_path / "runtime", db_path=tmp_path / "m.db", output_dir=tmp_path / "runs")
    return HorosaJsEngineClient(settings).run("yanqin_yanfa", {**BASE, **extra})


def test_sections_only_appear_when_their_input_is_given(tmp_path) -> None:
    assert "[演法·宿曜]" not in _yanfa(tmp_path)["text"] and "[演法·拆字]" not in _yanfa(tmp_path)["text"]


def test_xiuyao_san_jiu_and_relation(tmp_path) -> None:
    def relation(other: str) -> str:
        return _yanfa(tmp_path, yanqinXiuyaoMing="昴", yanqinXiuyaoOther=other)["text"].split("[演法·宿曜]\n", 1)[1]

    # 二十七宿自昴起，隔九宿为业、隔十八宿为胎
    assert relation("翼") == "本命宿 昴(用户指定)· 业 翼 · 胎 斗;对方本命宿 翼 → 相性 業(难遇强缘)"
    # 相性字的距离表没有核实过的底本：引擎只报距离，不编
    assert "相性 距 10 宿(" in relation("轸")


def test_chaizi_from_number_and_strokes(tmp_path) -> None:
    section = _yanfa(tmp_path, yanqinChaiziNum=29, yanqinChaiziStrokes="横,竖,撇,捺")["text"].split("[演法·拆字]\n", 1)[1]
    assert section.startswith("报数 29、笔顺 横竖撇捺 → 遇星(彼)角木蛟、主星(我)室火猪;流星 氐土貉→斗木獬→牛金牛→室火猪")


@pytest.mark.parametrize("extra, key", [
    ({"yanqinXiuyaoMing": "牛"}, "yanqinXiuyaoMing"),          # 宿曜去牛宿
    ({"yanqinXiuyaoOther": "昴"}, "yanqinXiuyaoOther"),        # 只给对方
    ({"yanqinChaiziNum": 3, "yanqinChaiziStrokes": "横,折"}, "yanqinChaiziStrokes"),
    ({"yanqinChaiziStrokes": "横"}, "yanqinChaiziStrokes"),    # 没报数
])
def test_half_or_unknown_input_is_refused(tmp_path, extra, key) -> None:
    data = _yanfa(tmp_path, **extra)["data"]
    assert data["ok"] is False and data["error"]["code"] == "invalid_setting" and data["error"]["details"]["key"] == key


def test_vocabularies_are_the_engines() -> None:
    script = ("Promise.all([import('./horosa-core-js/src/vendor/yanqin/xiuyaoEngine.js'), import('./horosa-core-js/src/vendor/yanqin/chaiziEngine.js')])"
              ".then(([x, c]) => process.stdout.write(JSON.stringify([x.XIUYAO_27, Object.keys(c.STROKE_TO_YAO)])))")
    out = subprocess.run(["node", "-e", script], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True, timeout=60)
    mansions, strokes = json.loads(out.stdout)
    assert tuple(mansions) == XIUYAO_27
    assert all(stroke in SHENSHU_OPTION_KNOBS["xianqin"]["yanqinChaiziStrokes"].doc for stroke in strokes)
