"""verify_published_release.py — the release-completeness checks, now testable (v0.41.1).

They used to be ~75 lines of heredoc Python inside release-completeness.yml that no test could reach; each case below
is a shape of incomplete release the workflow is there to catch.
"""
from __future__ import annotations

import importlib.util
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("verify_published_release", PKG_ROOT / "scripts" / "verify_published_release.py")
vpr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vpr)

CONTRACT = json.loads((PKG_ROOT / "contracts" / "release_platforms.json").read_text(encoding="utf-8"))
TAG = "v9.9.9"
VERSION = "9.9.9"


def _complete() -> tuple[dict, str, dict]:
    platforms, sums, digests = {}, [], {}
    for i, (key, entry) in enumerate(CONTRACT["platforms"].items()):
        asset = entry["asset"].format(version=VERSION)
        sha = f"{i:02d}" * 32
        platforms[key] = {
            "url": f"https://github.com/o/r/releases/download/{TAG}/{asset}",
            "sha256": sha, "archive_type": "zip", "size": 100 + i, "min_os": entry.get("min_os"),
        }
        sums.append(f"{sha}  {asset}")
        digests[asset] = sha
    manifest = {"version": VERSION, "platforms": platforms}
    # v0.50.0-dev E-02: from core_js.since on a complete release also carries the JS engine asset (its checks:
    # tests/test_core_js_release_wiring.py).
    spec = CONTRACT["core_js"]
    asset = spec["asset"].format(version=VERSION)
    sha = "ee" * 32
    manifest["core_js"] = {"url": f"https://github.com/o/r/releases/download/{TAG}/{asset}", "sha256": sha, "archive_type": "tar.gz",
                           "size": 77, "node_floor": spec["node_floor"], "version": VERSION, "root": spec["root"]}
    sums.append(f"{sha}  {asset}")
    digests[asset] = sha
    return manifest, "\n".join(sums) + "\n", digests


def _probe_ok(manifest: dict):
    sizes = {e["url"]: e["size"] for e in [*manifest["platforms"].values(), manifest.get("core_js") or {"url": None, "size": 0}]}
    return lambda url: (200, str(sizes[url]))


def test_a_complete_release_passes() -> None:
    manifest, sums, digests = _complete()
    assert vpr.manifest_problems(TAG, manifest, CONTRACT, sums, digests, _probe_ok(manifest)) == []


def test_each_incomplete_shape_is_reported() -> None:
    manifest, sums, digests = _complete()
    key, *_ = list(manifest["platforms"])
    first = manifest["platforms"][key]
    asset = CONTRACT["platforms"][key]["asset"].format(version=VERSION)

    missing = json.loads(json.dumps(manifest))
    del missing["platforms"][key]
    assert any("missing the `" in e for e in vpr.manifest_problems(TAG, missing, CONTRACT, sums, digests, _probe_ok(manifest)))

    pinned = json.loads(json.dumps(manifest))
    pinned["platforms"][key]["url"] = first["url"].replace(TAG, "v9.9.8")
    probe = lambda url: (200, None)  # noqa: E731
    assert any("pin-forward" in e for e in vpr.manifest_problems(TAG, pinned, CONTRACT, sums, digests, probe))

    tampered = dict(digests, **{asset: "ff" * 32})
    assert any("SHA256SUMS.txt says" in e for e in vpr.manifest_problems(TAG, manifest, CONTRACT, sums, tampered, _probe_ok(manifest)))

    old_os = json.loads(json.dumps(manifest))
    old_os["platforms"][key]["min_os"] = "0.0"
    assert any(".min_os is" in e for e in vpr.manifest_problems(TAG, old_os, CONTRACT, sums, digests, _probe_ok(manifest)))

    assert any("Content-Length" in e for e in vpr.manifest_problems(TAG, manifest, CONTRACT, sums, digests, lambda url: (200, "1")))
    assert any("HTTP 404" in e for e in vpr.manifest_problems(TAG, manifest, CONTRACT, sums, digests, lambda url: (404, None)))

    def unreachable(url):
        raise OSError("connection refused")

    assert any("not reachable" in e for e in vpr.manifest_problems(TAG, manifest, CONTRACT, sums, digests, unreachable))
    assert any("does not list" in e for e in vpr.manifest_problems(TAG, manifest, CONTRACT, "", digests, _probe_ok(manifest)))
    assert any("does not match latest tag" in e for e in vpr.manifest_problems("v9.9.10", manifest, CONTRACT, sums, digests, _probe_ok(manifest)))


def test_platforms_not_yet_contracted_for_an_old_version_are_not_required() -> None:
    manifest, sums, digests = _complete()
    expected_now = vpr.expected_platforms(CONTRACT, VERSION)
    expected_old = vpr.expected_platforms(CONTRACT, "0.1.0")
    assert set(expected_old) <= set(expected_now) and len(expected_old) < len(expected_now)


def _server(version: str, sha: str) -> dict:
    return {"version": version, "packages": [{"registryType": "pypi", "version": version}, {"registryType": "mcpb", "version": version, "fileSha256": sha}]}


def test_mcpb_sha_knows_the_release_window() -> None:
    """v0.57.1：回填推上 main 到翻公开之间，main 写的是下一版，定时巡检每次发版都红（v0.51 / v0.53 / v0.56）。
    窗口内只提示；同版本不符、main 落后、超过 72 小时没发出来都照红。"""
    now = datetime(2026, 12, 21, tzinfo=UTC)
    fresh, stale = now - timedelta(hours=71), now - timedelta(hours=73)

    def level(server: dict, pinned_at: datetime) -> str:
        return vpr.mcpb_verdict("v0.57.0", "a" * 64, server, pinned_at, now)[0]

    assert level(_server("0.57.0", "a" * 64), stale) == "ok"
    assert level(_server("0.57.0", "b" * 64), fresh) == "error", "v0.38.0 A6: same version, wrong bundle"
    assert level(_server("0.58.0", "b" * 64), fresh) == "notice"
    assert level(_server("0.58.0", "b" * 64), stale) == "error"
    assert level(_server("0.56.0", "b" * 64), fresh) == "error"
    assert level({"version": "0.57.0", "packages": []}, fresh) == "error"


def test_mcpb_mode_exit_codes(tmp_path: Path, capsys) -> None:
    path = tmp_path / "server.json"
    path.write_text(json.dumps(_server("0.58.0", "b" * 64)), encoding="utf-8")
    base = ["mcpb", "--tag", "v0.57.0", "--sha256", "a" * 64, "--server-json", str(path), "--pinned-at"]
    assert vpr.main([*base, datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")]) == 0 and "::notice::" in capsys.readouterr().out
    assert vpr.main([*base, "2026-01-01T00:00:00Z"]) == 1 and "::error::" in capsys.readouterr().out
