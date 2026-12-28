"""跑上游自己的正文代码（`cli.mjs app-text`）：出不来时说清楚，不拿空文本冒充（v3.18.0 同步）。

负向对照（实跑过）：把 `run_hosted_app_text` 里 `if not run.get("ok")` 那一段拿掉 → 前两条红；把 `if failed: raise failed[0]` 拿掉 →
取数出错那条红（报成「正文代码没能运行」，用户会去修一个没坏的东西）。
"""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest

from horosa_skill.config import Settings
from horosa_skill.engine.js_client import HorosaJsEngineClient
from horosa_skill.errors import ToolTransportError

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="[host] node not installed")
BIRTH = {"date": "1990-05-04", "time": "12:30:00", "zone": "+08:00", "lat": "31n14", "lon": "121e28", "hsys": 0, "zodiacal": 0}


def _client(tmp_path: Path, **settings: Any) -> HorosaJsEngineClient:
    return HorosaJsEngineClient(Settings(db_path=tmp_path / "m.db", output_dir=tmp_path / "runs", **settings))


def _backend(answers: dict[str, Any], seen: list[str]) -> Any:
    def fetch(path: str, body: dict[str, Any]) -> Any:
        seen.append(path)
        answer = answers.get(path)
        if isinstance(answer, Exception):
            raise answer
        return answer or {}
    return fetch


@pytest.mark.parametrize(("name", "args", "said"), [
    ("no_such_text", {}, "no_such_text"),
    ("sky_state", {"state": 3}, "sky_state"),
])
def test_a_text_that_cannot_be_built_raises_instead_of_returning_nothing(tmp_path: Path, name: str, args: dict[str, Any], said: str) -> None:
    with pytest.raises(ToolTransportError) as caught:
        _client(tmp_path).run_app_text(name, args)
    assert caught.value.code == "js_engine.app_text_failed" and caught.value.details["text"] == said and caught.value.details["error"]


def test_a_failed_request_is_reported_as_that_request(tmp_path: Path) -> None:
    down = ToolTransportError("engine down", code="tool.timeout")
    seen: list[str] = []
    with pytest.raises(ToolTransportError) as caught:
        _client(tmp_path).run_hosted_app_text("germany_snapshot", {"params": BIRTH}, _backend({"/chart": down, "/germany/midpoint": down}, seen))
    assert seen and caught.value is down


def test_a_text_without_requests_may_not_make_one(tmp_path: Path) -> None:
    with pytest.raises(ToolTransportError) as caught:
        _client(tmp_path).run_app_text("germany_snapshot", {"params": BIRTH})
    assert caught.value.code == "js_engine.app_text_failed"


def test_a_hung_builder_is_stopped(tmp_path: Path) -> None:
    with pytest.raises(ToolTransportError) as caught:
        _client(tmp_path, js_engine_timeout_seconds=0.01).run_app_text("geomancy_snapshot", {"result": {}})
    assert caught.value.code == "js_engine.app_text_failed"


def test_line_separators_inside_the_data_do_not_break_the_protocol(tmp_path: Path) -> None:
    """Node 的 readline 把 U+2028 / U+2029 也当换行：问题里带一个，整份请求就断成两行。"""
    reading = {"question": "第一句\u2028第二句", "questionType": "career", "profileId": "european_classical"}
    text = _client(tmp_path).run_app_text("geomancy_snapshot", {"result": {"reading": reading, "figures": {}}})
    assert "第一句" in text and "第二句" in text and "事业" in text
