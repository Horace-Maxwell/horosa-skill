"""跑上游自己的正文代码（`cli.mjs app-text`）：出不来时说清楚，不拿空文本冒充（v3.18.0 同步）。

负向对照（实跑过）：把 `run_hosted_app_text` 里 `if not run.get("ok")` 那一段拿掉 → 前两条红；把 `if failed: raise failed[0]` 拿掉 →
取数出错那条红（报成「正文代码没能运行」，用户会去修一个没坏的东西）。

最后几条是会话本身（v0.58.1-dev 首推：windows-smoke 卡死 38 分钟，直到 job 被取消）：对面不再读时，往管道里写会一直堵着，超时要连写
一起罩住。对面为什么会不读、真盘面上怎么表现，见 test_sync315_germany_time_layer.py ⑤。
负向对照（实跑过）：超时只罩 readline → 「timeout_not_a_hang」红；去掉收尾那句 suppress → 「says_why[small]」红。
"""
from __future__ import annotations

import shutil
import threading
import time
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


BIG = {"padding": "x" * 1_000_000}   # 远大于任何平台的管道缓冲


def _broken_engine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, script: str, **settings: Any) -> HorosaJsEngineClient:
    root = tmp_path / "engine"
    for folder in ("dist", "bin"):
        (root / folder).mkdir(parents=True)
    (root / "dist" / "app-charts.cjs").write_text("", encoding="utf-8")
    ask = "process.stdout.write(JSON.stringify({ request: { id: 1, path: '/chart', body: {} } }) + '\\n')"
    (root / "bin" / "cli.mjs").write_text(f"const ask = () => {ask};\n{script}\n", encoding="utf-8")
    client = _client(tmp_path, **settings)
    monkeypatch.setattr(client, "_candidate_engine_roots", lambda: [root])
    return client


def _error_of(client: HorosaJsEngineClient, answer: dict[str, Any], after: float = 0.0) -> BaseException:
    """在旁边的线程里跑：写卡住时这条用例是红，不是把整套测试一起卡住。"""
    seen: list[BaseException] = []

    def go() -> None:
        try:
            client.run_hosted_app_text("any", {}, lambda path, body: time.sleep(after) or answer)
        except BaseException as exc:  # noqa: BLE001 — 带回主线程断言
            seen.append(exc)

    worker = threading.Thread(target=go, daemon=True)
    worker.start()
    worker.join(30)
    assert not worker.is_alive(), "writing to a process that no longer reads never returned"
    return seen[0]


def test_a_process_that_stops_reading_is_a_timeout_not_a_hang(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    script = "process.stdin.once('data', () => { process.stdin.pause(); ask(); });\nsetInterval(() => {}, 1000);"
    error = _error_of(_broken_engine(tmp_path, monkeypatch, script, js_engine_timeout_seconds=1.5), dict(BIG))
    assert isinstance(error, ToolTransportError) and error.code == "js_engine.app_text_failed"
    assert error.details["error"] == "no answer within 1.5 s"


@pytest.mark.parametrize("answer", [{}, BIG], ids=["small", "big"])
def test_a_process_that_dies_while_we_answer_says_why(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, answer: dict[str, Any]) -> None:
    script = "process.stdin.once('data', () => { ask(); setTimeout(() => { throw new Error('ran out of memory'); }, 50); });"
    error = _error_of(_broken_engine(tmp_path, monkeypatch, script), dict(answer), after=0.8)   # 取数的工夫里它已经退出了
    assert isinstance(error, ToolTransportError) and error.code == "js_engine.app_text_failed", repr(error)
    assert "ran out of memory" in error.details["error"]
