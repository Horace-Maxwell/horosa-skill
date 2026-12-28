"""七政恒星制（doubingSu28=4）的二十八宿：宿界与各星归宿取 Java `/chart` 那一份（applyZhengSiderealSu28）。v0.58.1-dev

Python 排盘服务给的是另一套距星；只用它，表头写着恒星制、宿位却不是。联机对照在 test_upstream_mount_parity；这里不连后端，只给两份盘。
负向对照（实跑过）：不改 `fixedStarSu28` → 第一条红；不核对太阳 / 上升 → 第三条红；取不到不说 → 第二条两行都红。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from test_local_js_tools import make_service

from horosa_skill.service._context import _degrade_collector


def _chart(mode: int, sun_su28: str, first: float, sun: float = 40.0) -> dict[str, Any]:
    return {"chart": {"su28Mode": mode, "fixedStarSu28": [{"name": "角", "ra": first}],
                      "objects": [{"id": "Sun", "lon": sun, "su28": sun_su28}, {"id": "Asc", "lon": 100.0, "su28": "柳"}, {"id": "Chiron", "lon": 5.0}]}}


def _attach(tmp_path: Path, java: Any, **settings: Any) -> tuple[dict[str, Any], list[str], list[str]]:
    service, asked = make_service(tmp_path), []

    def call(endpoint: str, _payload: dict[str, Any], *, backend: str = "") -> dict[str, Any]:
        asked.append(f"{backend}:{endpoint}")
        if isinstance(java, Exception):
            raise java
        return java

    service._call_remote = call  # type: ignore[method-assign]
    with _degrade_collector() as notes:
        out = service._guolao_attach_java_layer(_chart(2, "昴", 1.0), {"doubingSu28": settings.pop("su28", 4)}, settings)
    return out, notes, asked


def test_the_lodges_come_from_java(tmp_path: Path) -> None:
    out, notes, asked = _attach(tmp_path, _chart(4, "胃", 201.3))
    chart = out["chart"]
    assert asked == ["java:/chart"] and notes == []
    assert chart["su28Mode"] == 4 and chart["fixedStarSu28"] == [{"name": "角", "ra": 201.3}]
    assert [obj.get("su28") for obj in chart["objects"]] == ["胃", "柳", None] and chart["objects"][0]["lon"] == 40.0


@pytest.mark.parametrize("java", [RuntimeError("down"), _chart(2, "胃", 201.3)], ids=["java-down", "java-other-mode"])
def test_no_lodges_from_java_is_said(tmp_path: Path, java: Any) -> None:
    out, notes, _ = _attach(tmp_path, java)
    assert out["chart"]["su28Mode"] == 2 and out["chart"]["objects"][0]["su28"] == "昴"
    assert any("恒星制二十八宿" in note for note in notes), notes


def test_a_different_chart_is_not_adopted(tmp_path: Path) -> None:
    out, notes, _ = _attach(tmp_path, _chart(4, "胃", 201.3, sun=41.0))
    assert out["chart"]["objects"][0]["su28"] == "昴" and any("不是同一张" in note for note in notes), notes


def test_other_lodge_systems_do_not_ask_java(tmp_path: Path) -> None:
    assert _attach(tmp_path, RuntimeError("must not be asked"), su28=2)[1:] == ([], [])


def test_the_life_point_comes_from_the_same_answer(tmp_path: Path) -> None:
    """命度法不是「占星上升」时，命度点也从这一份取（一次请求两样都补）。负向对照：不接 LifeMasterDeg74 → 红。"""
    java = _chart(4, "胃", 201.3)
    java["chart"]["objects"].append({"id": "LifeMasterDeg74", "lon": 77.5, "sign": "Gemini", "signlon": 17.5, "house": "House10"})
    out, notes, asked = _attach(tmp_path, java, guolaoLifeMode="mao")
    assert asked == ["java:/chart"] and notes == []
    assert out["lifeMasterPoint"]["lon"] == 77.5 and out["chart"]["objects"][-1]["id"] == "LifeMasterDeg74"
    assert out["chart"]["objects"][0]["su28"] == "胃"
