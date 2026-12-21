#!/usr/bin/env python3
"""Is the PUBLISHED `latest` release complete for every contracted platform? (release-completeness.yml)

Guards against the recurring "latest release is missing its Windows half" failure (v0.10.0 shipped with no
runtime-manifest.json; v0.11.0 / v0.12.0 with a darwin-only manifest). Checks, against the downloaded manifest and
SHA256SUMS.txt of the release:

* every SHA256SUMS line equals GitHub's own sha256 `digest` of the uploaded asset (v0.38.1 R15 — no 700 MB downloads);
* the manifest version matches the tag;
* every platform in contracts/release_platforms.json (`since`-gated) is present with url / sha256 / archive_type,
  carries the contract's `min_os` (from 0.38.1 on, R16), is pinned to THIS tag (pin-forward = users get an older
  runtime), answers HEAD 200 with a Content-Length equal to the manifest `size`, and is listed in SHA256SUMS.txt.

Until v0.41.1 this lived as ~75 lines of heredoc Python inside the workflow, where nothing could test it; the checks
and messages are unchanged. Stdlib only (the workflow runs the runner's python3).

    python3 horosa-skill/scripts/verify_published_release.py --tag vX.Y.Z --repo OWNER/NAME \
        --manifest manifest.json --sums SHA256SUMS.txt

`mcpb` mode (v0.57.1) compares main's server.json with the published .mcpb, and knows the release window:

    python3 horosa-skill/scripts/verify_published_release.py mcpb --tag vX.Y.Z --sha256 HEX \
        --server-json server.json --pinned-at 2026-12-19T00:00:00Z
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    _reconfigure = getattr(_stream, "reconfigure", None)
    if _reconfigure is not None:
        _reconfigure(encoding="utf-8", errors="replace")

PKG_ROOT = Path(__file__).resolve().parents[1]
CONTRACT = PKG_ROOT / "contracts" / "release_platforms.json"
RELEASE_WINDOW = timedelta(hours=72)   # draft → matrix → publish took 4 tries over about a day at worst (v0.51.0)


def version_tuple(value: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", value)[:3])


def expected_platforms(contract: dict, version: str) -> list[str]:
    return [key for key, entry in contract["platforms"].items() if version_tuple(entry["since"]) <= version_tuple(version)]


def asset_digests(repo: str, tag: str) -> dict[str, str]:
    """GitHub's sha256 `digest` per uploaded asset name (assets without one are left out)."""
    api = subprocess.run(
        ["gh", "api", f"repos/{repo}/releases/tags/{tag}", "--jq", '.assets[] | "\\(.name) \\(.digest // \"\")"'],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    ).stdout
    return {
        line.split()[0]: line.split()[1].removeprefix("sha256:")
        for line in api.splitlines()
        if len(line.split()) == 2 and line.split()[1]
    }


def head(url: str) -> tuple[int, str | None]:
    """HTTP status and Content-Length of a HEAD request; raises when the URL is not reachable."""
    req = urllib.request.Request(url, method="HEAD")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.status, resp.headers.get("Content-Length")


def manifest_problems(
    tag: str,
    manifest: dict,
    contract: dict,
    sums: str,
    digests: dict[str, str],
    probe: Callable[[str], tuple[int, str | None]] = head,
) -> list[str]:
    version = tag.lstrip("v")
    expected = expected_platforms(contract, version)
    errors: list[str] = []
    for line in sums.splitlines():
        parts = line.split()
        if len(parts) != 2:
            continue
        listed_sha, name = parts
        if name in digests and digests[name] != listed_sha:
            errors.append(f"SHA256SUMS.txt says {name} = {listed_sha[:12]}… but the uploaded asset's digest is {digests[name][:12]}…")
    require_min_os = version_tuple(version) >= (0, 38, 1)
    got_version = manifest.get("version")
    if not got_version:
        errors.append("manifest has no `version`")
    elif tag not in (got_version, f"v{got_version}"):
        errors.append(f"manifest version {got_version!r} does not match latest tag {tag!r}")

    platforms = manifest.get("platforms") or {}
    for key in expected:
        entry = platforms.get(key)
        asset = contract["platforms"][key]["asset"].format(version=version)
        if not isinstance(entry, dict):
            errors.append(f"manifest is missing the `{key}` platform (the v0.11.0/v0.12.0 half-release failure)")
            continue
        for field in ("url", "sha256", "archive_type"):
            val = entry.get(field)
            if not isinstance(val, str) or not val.strip():
                errors.append(f"{key}.{field} is missing or empty")
        if require_min_os and entry.get("min_os") != contract["platforms"][key].get("min_os"):
            errors.append(f"{key}.min_os is {entry.get('min_os')!r}, contract says {contract['platforms'][key].get('min_os')!r}")
        url = entry.get("url")
        if isinstance(url, str) and url.strip():
            pinned = re.search(r"/releases/download/(v[^/]+)/", url)
            if pinned and pinned.group(1) != tag:
                errors.append(f"{key} manifest url is pinned to {pinned.group(1)}, not {tag} (pin-forward: users would install an older runtime): {url}")
            try:
                status, length = probe(url)
                if status != 200:
                    errors.append(f"{key} archive url returned HTTP {status}: {url}")
                size = entry.get("size")
                if isinstance(size, int) and length and int(length) != size:
                    errors.append(f"{key} manifest size {size} != Content-Length {length} for {url}")
            except Exception as exc:  # noqa: BLE001 - any failure means the asset is not downloadable
                errors.append(f"{key} archive url is not reachable ({exc}): {url}")
        if asset not in sums:
            errors.append(f"SHA256SUMS.txt does not list {asset}")
    errors.extend(core_js_problems(tag, manifest, contract, sums, digests, probe))
    return errors


def core_js_problems(
    tag: str,
    manifest: dict,
    contract: dict,
    sums: str,
    digests: dict[str, str],
    probe: Callable[[str], tuple[int, str | None]] = head,
) -> list[str]:
    """The JS engine asset (v0.50.0-dev, E-02): Linux / Intel Mac / Docker / pip users get the engine only from it."""
    spec = contract.get("core_js") or {}
    version = tag.lstrip("v")
    if not spec or version_tuple(spec["since"]) > version_tuple(version):
        return []
    key = spec.get("manifest_key") or "core_js"
    asset = spec["asset"].format(version=version)
    entry = manifest.get(key)
    if not isinstance(entry, dict):
        return [f"manifest has no `{key}` entry: Linux / Intel Mac installs cannot get the JS engine ({asset})"]
    errors: list[str] = []
    for field in ("url", "sha256", "archive_type", "node_floor"):
        val = entry.get(field)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"{key}.{field} is missing or empty")
    if entry.get("node_floor") and entry.get("node_floor") != spec.get("node_floor"):
        errors.append(f"{key}.node_floor is {entry.get('node_floor')!r}, contract says {spec.get('node_floor')!r}")
    url = str(entry.get("url") or "")
    sha = str(entry.get("sha256") or "").lower()
    if url:
        pinned = re.search(r"/releases/download/(v[^/]+)/", url)
        if not url.endswith("/" + asset) or (pinned and pinned.group(1) != tag):
            errors.append(f"{key} url must be this tag's {asset} (pin-forward otherwise): {url}")
        try:
            status, length = probe(url)
            if status != 200:
                errors.append(f"{key} url returned HTTP {status}: {url}")
            size = entry.get("size")
            if isinstance(size, int) and length and int(length) != size:
                errors.append(f"{key} manifest size {size} != Content-Length {length} for {url}")
        except Exception as exc:  # noqa: BLE001 - any failure means the asset is not downloadable
            errors.append(f"{key} url is not reachable ({exc}): {url}")
    listed = {parts[1].lstrip("*"): parts[0].lower() for parts in (line.split() for line in sums.splitlines()) if len(parts) == 2}
    if asset not in listed:
        errors.append(f"SHA256SUMS.txt does not list {asset}")
    elif sha and listed[asset] != sha:
        errors.append(f"{key}.sha256 {sha[:12]}… != SHA256SUMS.txt {listed[asset][:12]}… for {asset}")
    if sha and asset in digests and digests[asset].lower() != sha:
        errors.append(f"{key}.sha256 {sha[:12]}… != the uploaded asset's digest {digests[asset][:12]}…")
    return errors


def mcpb_verdict(tag: str, sha256: str, server: dict, pinned_at: datetime, now: datetime) -> tuple[str, str]:
    """(level, message), level = ok | notice | error, for main's server.json vs the published .mcpb.

    The pin commit lands on main before the release goes public, so main may describe a version NEWER than latest. That is
    the normal release window, not a broken latest; it becomes an error when the release does not follow."""
    entry = next((p for p in server.get("packages") or [] if p.get("registryType") == "mcpb"), {})
    declared, version = str(entry.get("fileSha256") or ""), str(entry.get("version") or server.get("version") or "")
    if declared == sha256:
        return "ok", "server.json mcpb fileSha256 matches the published bundle."
    if version_tuple(version) > version_tuple(tag):
        if now - pinned_at <= RELEASE_WINDOW:
            return "notice", f"main's server.json already describes {version} while {tag} is still the public latest (release in progress); sha comparison waits for the flip."
        return "error", (f"main's server.json has described {version} since {pinned_at:%Y-%m-%d %H:%M} UTC but the public latest is still {tag}: "
                         "finish that release, or put server.json back to the published version (registry clients read it).")
    return "error", (f"server.json mcpb fileSha256 ({declared or 'empty'}) != sha256 of the published {tag} .mcpb ({sha256}) — commit the backfill from the "
                     "SAME publish_release.sh --draft run that uploaded the bundle (mcpb packing is not byte-reproducible).")


def mcpb_main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="verify_published_release.py mcpb")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--sha256", required=True)
    ap.add_argument("--server-json", type=Path, required=True)
    ap.add_argument("--pinned-at", type=datetime.fromisoformat, required=True, help="when server.json last changed on main (ISO 8601 with zone)")
    args = ap.parse_args(argv)
    level, message = mcpb_verdict(args.tag, args.sha256, json.loads(args.server_json.read_text(encoding="utf-8")), args.pinned_at, datetime.now(UTC))
    print(f"OK: {message}" if level == "ok" else f"::{level}::{message}")
    return 1 if level == "error" else 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["mcpb"]:
        return mcpb_main(argv[1:])
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--tag", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--sums", type=Path, required=True)
    args = ap.parse_args(argv)
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    sums = args.sums.read_text(encoding="utf-8")
    errors = manifest_problems(args.tag, manifest, contract, sums, asset_digests(args.repo, args.tag))
    if errors:
        print("::error::latest release is INCOMPLETE:")
        for e in errors:
            print(f"::error::  - {e}")
        return 1
    expected = expected_platforms(contract, args.tag.lstrip("v"))
    spec = contract.get("core_js") or {}
    core = " + the JS engine asset" if spec and version_tuple(spec["since"]) <= version_tuple(args.tag.lstrip("v")) else ""
    print(f"OK: latest release {args.tag} carries every contracted platform {expected}{core}, archives reachable, sizes/tags/checksums consistent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
