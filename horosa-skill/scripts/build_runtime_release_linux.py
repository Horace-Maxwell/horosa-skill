#!/usr/bin/env python3
"""Derive the linux-x64 runtime payload from the live-tested darwin-arm64 seed.

Same seed + derive model as `build_runtime_release_windows.py --seed`: the platform-independent tree
(Horosa-Web subset, astrostudyboot.jar, horosa-core-js with node_modules, the pure Python dists) is copied
byte for byte from the seed archive; only the native parts are swapped for linux-x64, every one pinned in
contracts/runtime_toolchain.json + contracts/runtime_python_lock.json:

  * CPython 3.12  — python-build-standalone `install_only` (relocatable, glibc >= 2.17)
  * Java 17       — Temurin JDK, jlinked natively to the same module set as the mac / Windows payloads
  * Node 22       — nodejs.org linux-x64 tarball (glibc >= 2.28: this is the payload's glibc floor)
  * native wheels — manylinux wheels from PyPI; pyswisseph / sxtwl ship none, so they are built from sdist on
                    this machine with `zig cc -target x86_64-linux-gnu.2.28` (links against glibc 2.28 symbol
                    versions whatever the build box's glibc is; libc++ static), then every ELF in the payload is held
                    to that floor by `audit_glibc`.

Launchers come from scripts/runtime_templates/linux/ — the seed's macOS launcher reads ports through
macOS `netstat -anv` columns and cannot pass its own readiness gate on Linux.

Must run ON linux-x64 (it executes the payload for the native smoke). Usage:

    uv run python scripts/build_runtime_release_linux.py --seed build/seed-archives/horosa-runtime-darwin-arm64-v<ver>.tar.gz
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
from pathlib import Path

# The summary JSON carries Chinese text (ensure_ascii=False): never let a non-UTF-8 locale turn it into UnicodeEncodeError.
for _stream in (sys.stdout, sys.stderr):
    _reconfigure = getattr(_stream, "reconfigure", None)
    if _reconfigure is not None:
        _reconfigure(encoding="utf-8", errors="replace")

SCRIPTS = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPTS.parent
BUILD_ROOT = SKILL_ROOT / "build" / "runtime" / "linux"
DOWNLOAD_ROOT = BUILD_ROOT / "downloads"
PAYLOAD_ROOT = BUILD_ROOT / "runtime-payload"
DIST_ROOT = SKILL_ROOT / "dist" / "runtime"
TEMPLATE_ROOT = SCRIPTS / "runtime_templates" / "linux"
PLATFORM_KEY = "linux-x64"
OS_DIR = "linux"
GLIBC_FLOOR = (2, 28)
# libstdc++ of the glibc-2.28 generation (gcc 8, manylinux_2_28 policy) defines up to GLIBCXX_3.4.25.
GLIBCXX_CEILING = 25
# Build-box-only cross compiler for the sdist dists (installed into the throwaway build interpreter, never shipped).
ZIGLANG_PIN = "ziglang==0.17.1"
NATIVE_SMOKE_IMPORTS = "numpy, pandas, pyarrow, astropy, swisseph, sxtwl, ephem, pendulum, kerykeion, cherrypy, streamlit, bidict, cnlunar, cn2an"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


seed_mod = _load("horosa_runtime_seed", SCRIPTS / "runtime_seed.py")
# download / download_pinned (URL-keyed cache + sha256 pin check) are shared with the Windows builder.
win_builder = _load("horosa_build_runtime_windows", SCRIPTS / "build_runtime_release_windows.py")


def extract_tar_strip_first(archive: Path, target: Path) -> None:
    """Extract a .tar.gz / .tar.xz dropping its single top-level directory; modes and symlinks preserved."""
    target.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive) as tar:
        members = []
        for member in tar.getmembers():
            parts = member.name.split("/", 1)
            if len(parts) < 2 or not parts[1]:
                continue
            member.name = parts[1]
            if member.islnk() and "/" in member.linkname:
                member.linkname = member.linkname.split("/", 1)[1]
            members.append(member)
        tar.extractall(target, members=members, filter="tar")


def _prune(root: Path, rel_paths: list[str]) -> None:
    for rel in rel_paths:
        for path in root.glob(rel):
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
            else:
                path.unlink(missing_ok=True)


def stage_python(archive: Path, dest: Path, python_minor: str) -> Path:
    """python-build-standalone install_only → dest (the tarball's top dir is `python/`). Returns site-packages."""
    if dest.exists():
        shutil.rmtree(dest)
    extract_tar_strip_first(archive, dest)
    lib = f"lib/python{python_minor}"
    # Same trims the mac packager applies to its embedded CPython (package_runtime_payload.sh).
    _prune(dest, [f"{lib}/test", f"{lib}/idlelib", f"{lib}/turtledemo", f"{lib}/ensurepip", f"{lib}/tkinter",
                  f"{lib}/config-{python_minor}-*", "include", "share", "lib/pkgconfig", "lib/itcl*", "lib/tcl*",
                  "lib/tk*", "lib/thread*", "lib/libtcl*", "lib/libtk*", f"{lib}/lib-dynload/_tkinter*"])
    site = dest / lib / "site-packages"
    _prune(site, ["pip", "pip-*.dist-info", "setuptools", "setuptools-*.dist-info", "_distutils_hack", "distutils-precedence.pth"])
    return site


def build_python(archive: Path, dest: Path, python_minor: str) -> Path:
    """A second, untrimmed copy of the pinned CPython: the cp312 interpreter (with pip + headers) that downloads
    the manylinux wheels and compiles the sdist-only dists. Never shipped."""
    if not (dest / "bin" / "python3").is_file():
        if dest.exists():
            shutil.rmtree(dest)
        extract_tar_strip_first(archive, dest)
    python = dest / "bin" / "python3"
    subprocess.run([str(python), "-m", "pip", "--version"], check=True)
    subprocess.run([str(python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check", ZIGLANG_PIN], check=True)
    return python


def sdist_build_env(builder_python: Path) -> dict[str, str]:
    """Compiler env for `pip wheel` of the sdist-only dists.

    🔴 gcc against the build box's own glibc does NOT work, whatever the flags: the linker binds every libc/libm
    symbol (exp, pow, fmod, pthread_create, stat64, ...) to the newest version the box has — built on glibc 2.43
    the .so needed GLIBC_2.38 (fmod, __isoc23_strtol). zig ships glibc stubs per version, so `-target
    x86_64-linux-gnu.2.28` links the 2.28 symbol versions on any box, and its C++ standard library is linked in
    statically (no GLIBCXX_ dependency either).
    """
    # The zig binary itself, not `python -m ziglang`: pip's isolated build env strips the build interpreter's
    # site-packages from sys.path, so the module form is not importable inside `pip wheel`.
    zig_bin = next(builder_python.parent.parent.glob("lib/python*/site-packages/ziglang/zig"), None)
    if zig_bin is None:
        raise SystemExit(f"{ZIGLANG_PIN} did not install a zig binary into the build interpreter")
    zig = str(zig_bin)
    target = "-target x86_64-linux-gnu.%d.%d" % GLIBC_FLOOR
    env = dict(os.environ)
    env["CC"] = f"{zig} cc {target}"
    env["CXX"] = f"{zig} c++ {target}"
    env["LDSHARED"] = f"{zig} c++ {target} -shared"
    env["LDCXXSHARED"] = env["LDSHARED"]
    env["CFLAGS"] = "-O2"
    env["CXXFLAGS"] = "-O2"
    env.pop("LDFLAGS", None)
    # pyswisseph's setup.py asks pkg-config for the box's sqlite3 / swe and prefers them over its bundled sources. GitHub's
    # Ubuntu image ships libsqlite3-dev, so it picked the system one, whose header zig (cross target) does not search for;
    # had it linked, the payload would need the user's libsqlite3. An empty search path makes every box use the bundled copy.
    env.pop("PKG_CONFIG_PATH", None)
    env["PKG_CONFIG_LIBDIR"] = str(builder_python.parent.parent / "no-system-pkgconfig")
    # pip's wheel cache is keyed by the sdist, not the compiler: a wheel built earlier with the host gcc would be reused.
    env["PIP_NO_CACHE_DIR"] = "1"
    env.setdefault("PIP_DISABLE_PIP_VERSION_CHECK", "1")
    return env


_GLIBC_RE = re.compile(rb"GLIBC_(\d+)\.(\d+)(?:\.(\d+))?")
_GLIBCXX_RE = re.compile(rb"GLIBCXX_3\.4\.(\d+)")


def _is_elf(path: Path) -> bool:
    try:
        with path.open("rb") as handle:
            return handle.read(4) == b"\x7fELF"
    except OSError:
        return False


def audit_glibc(root: Path, floor: tuple[int, int] = GLIBC_FLOOR, glibcxx_ceiling: int = GLIBCXX_CEILING) -> dict[str, object]:
    """Every ELF in the payload must load on a glibc-`floor` distro: no GLIBC_x.y version reference above it, and
    no GLIBCXX_3.4.N above what that distro's system libstdc++ provides (manylinux wheels and Node legitimately
    link the system libstdc++, within that ceiling)."""
    worst: tuple[int, int] = (0, 0)
    worst_cxx = 0
    offenders: list[str] = []
    scanned = 0
    for path in root.rglob("*"):
        if path.is_symlink() or not path.is_file() or not _is_elf(path):
            continue
        scanned += 1
        data = path.read_bytes()
        versions = {(int(m.group(1)), int(m.group(2))) for m in _GLIBC_RE.finditer(data)}
        if versions:
            top = max(versions)
            worst = max(worst, top)
            if top > floor:
                offenders.append(f"{path.relative_to(root)} needs GLIBC_{top[0]}.{top[1]}")
        if path.name.startswith("libstdc++"):
            continue  # a vendored libstdc++ defines these versions, it does not need them
        cxx = [int(m.group(1)) for m in _GLIBCXX_RE.finditer(data)]
        if cxx:
            worst_cxx = max(worst_cxx, max(cxx))
            if max(cxx) > glibcxx_ceiling:
                offenders.append(f"{path.relative_to(root)} needs GLIBCXX_3.4.{max(cxx)}")
    if offenders:
        raise SystemExit("glibc floor violated (payload must load on glibc %d.%d):\n  %s" % (*floor, "\n  ".join(offenders)))
    return {"elf_scanned": scanned, "max_glibc": f"{worst[0]}.{worst[1]}", "max_glibcxx": f"3.4.{worst_cxx}"}


def stage(seed_archive: Path) -> dict:
    lock = seed_mod.load_lock()
    toolchain = seed_mod.load_toolchain()
    python_minor = str(lock["python"])
    seed_manifest = seed_mod.verify_seed(seed_archive)
    tree = seed_mod.materialize_seed(seed_archive, BUILD_ROOT / "seed")

    py_pin = toolchain["python"]["standalone_linux_x64"]
    jdk_pin = toolchain["java"]["linux_x64_jdk"]
    node_pin = toolchain["node"]["linux_x64"]
    py_archive = win_builder.download_pinned(py_pin["url"], DOWNLOAD_ROOT / py_pin["name"], py_pin["sha256"])
    jdk_archive = win_builder.download_pinned(jdk_pin["url"], DOWNLOAD_ROOT / jdk_pin["name"], jdk_pin["sha256"])
    node_archive = win_builder.download_pinned(node_pin["url"], DOWNLOAD_ROOT / node_pin["name"], node_pin["sha256"])

    if PAYLOAD_ROOT.exists():
        shutil.rmtree(PAYLOAD_ROOT)
    PAYLOAD_ROOT.mkdir(parents=True)
    seed_mod.copy_platform_tree(tree, PAYLOAD_ROOT, launchers="sh", os_dir=OS_DIR)
    horosa_web = PAYLOAD_ROOT / "Horosa-Web"
    for name in ("start_horosa_local.sh", "stop_horosa_local.sh"):
        target = horosa_web / name
        shutil.copy2(TEMPLATE_ROOT / name, target)
        target.chmod(0o755)
    runtime_root = PAYLOAD_ROOT / "runtime" / OS_DIR

    # Python: trimmed standalone CPython + the seed's pure dists + manylinux / locally built native wheels.
    site = stage_python(py_archive, runtime_root / "python", python_minor)
    pure = seed_mod.copy_pure_site_packages(tree, lock, site)
    # streamlit ships AI-agent example apps under .agents/ (never imported; metrics_util only names the directory in an
    # environment-detection table). `runtime/linux` is 2 chars longer than `runtime/mac`, which pushed one of those files to
    # 181 chars, past verify_runtime_release's PAYLOAD_LONGEST_ENTRY_CHARS=180 gate.
    _prune(site, ["streamlit/.agents"])
    builder_python = build_python(py_archive, BUILD_ROOT / "build-python", python_minor)
    wheels_dir = BUILD_ROOT / "wheels"
    if wheels_dir.exists():
        shutil.rmtree(wheels_dir)
    saved_env = dict(os.environ)
    os.environ.update(sdist_build_env(builder_python))
    try:
        wheels = seed_mod.fetch_native_wheels(lock, PLATFORM_KEY, wheels_dir, python=str(builder_python))
    finally:
        os.environ.clear()
        os.environ.update(saved_env)
    win_builder.unpack_wheels(wheels_dir, site)
    for plotly_path in list(site.glob("plotly")) + list(site.glob("plotly-*.dist-info")):
        shutil.rmtree(plotly_path, ignore_errors=True)
    # wheel zips carry no exec bits; scripts under bin/ are not used by the services, but keep .so files readable
    for so in site.rglob("*.so*"):
        so.chmod(so.stat().st_mode | stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)

    # Java: Temurin 17 JDK → jlink natively to the pinned module set.
    jdk_extract = BUILD_ROOT / "jdk"
    if jdk_extract.exists():
        shutil.rmtree(jdk_extract)
    extract_tar_strip_first(jdk_archive, jdk_extract)
    seed_mod.jlink_image(seed_mod.find_jdk_home(jdk_extract), runtime_root / "java", list(toolchain["java"]["jlink_modules"]))

    # Node: the official linux-x64 tarball minus headers / docs / npm (the payload runs node, never npm).
    extract_tar_strip_first(node_archive, runtime_root / "node")
    _prune(runtime_root / "node", ["include", "share", "lib/node_modules", "bin/npm", "bin/npx", "bin/corepack",
                                    "CHANGELOG.md", "README.md"])

    for rel in ("python/bin/python3", "java/bin/java", "node/bin/node"):
        seed_mod.assert_binary_arch((runtime_root / rel).resolve(), "x86_64")
    numpy_ext = next(site.glob("numpy/_core/_multiarray_umath*.so"), None)
    if numpy_ext is None:
        raise SystemExit("numpy extension missing from the derived site-packages")
    seed_mod.assert_binary_arch(numpy_ext, "x86_64")
    glibc = audit_glibc(PAYLOAD_ROOT)

    manifest = seed_mod.derive_manifest(
        tree.manifest, platform=PLATFORM_KEY,
        runtimes={"python": f"runtime/{OS_DIR}/python/bin/python3", "java": f"runtime/{OS_DIR}/java/bin/java",
                  "node": f"runtime/{OS_DIR}/node/bin/node"},
        boot_jar=f"runtime/{OS_DIR}/bundle/astrostudyboot.jar",
        start_script="Horosa-Web/start_horosa_local.sh", stop_script="Horosa-Web/stop_horosa_local.sh",
        platform_requirements={"arch": "x86_64", "min_glibc": toolchain["platforms"][PLATFORM_KEY]["min_glibc"]},
    )
    (PAYLOAD_ROOT / "runtime-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                                        encoding="utf-8", newline="\n")
    return {"version": manifest["version"], "seed_version": seed_manifest.get("version"), "pure_dists": len(pure),
            "native_wheels": sorted(wheels), "glibc": glibc}


def native_smoke(payload_root: Path) -> None:
    runtime_root = payload_root / "runtime" / OS_DIR
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    env["PYTHONNOUSERSITE"] = "1"
    subprocess.run([str(runtime_root / "python" / "bin" / "python3"), "-c", f"import {NATIVE_SMOKE_IMPORTS}; print('imports ok')"],
                   check=True, env=env, cwd=str(payload_root.parent))
    subprocess.run([str(runtime_root / "java" / "bin" / "java"), "-version"], check=True)
    subprocess.run([str(runtime_root / "node" / "bin" / "node"), "-v"], check=True)
    subprocess.run([str(runtime_root / "node" / "bin" / "node"), str(payload_root / "horosa-core-js" / "bin" / "cli.mjs"), "list"],
                   check=True, stdout=subprocess.DEVNULL)


def write_archive(payload_root: Path, archive_path: Path) -> Path:
    """tar.gz with `runtime-payload/…` entry names, exec bits and symlinks kept, owner/mtime-independent order."""
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    archive_path.unlink(missing_ok=True)

    def _normalize(info: tarfile.TarInfo) -> tarfile.TarInfo:
        info.uid = info.gid = 0
        info.uname = info.gname = ""
        return info

    with tarfile.open(archive_path, "w:gz", compresslevel=6) as tar:
        tar.add(payload_root, arcname=payload_root.name, filter=_normalize, recursive=False)
        for path in sorted(payload_root.rglob("*")):
            if "__pycache__" in path.parts:
                continue
            tar.add(path, arcname=path.relative_to(payload_root.parent).as_posix(), filter=_normalize, recursive=False)
    return archive_path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    ap.add_argument("--seed", type=Path, required=True, help="darwin-arm64 runtime archive (.tar.gz) to derive from")
    ap.add_argument("--out-dir", type=Path, default=DIST_ROOT)
    ap.add_argument("--skip-native-smoke", action="store_true")
    args = ap.parse_args(argv)
    if sys.platform != "linux" or platform.machine().lower() not in {"x86_64", "amd64"}:
        raise SystemExit("build_runtime_release_linux.py must run on linux x86_64 (it builds sdists and smoke-runs the payload)")
    summary = stage(args.seed.resolve())
    if not args.skip_native_smoke:
        native_smoke(PAYLOAD_ROOT)
    archive = write_archive(PAYLOAD_ROOT, args.out_dir / f"horosa-runtime-{PLATFORM_KEY}-v{summary['version']}.tar.gz")
    print(json.dumps({"archive": str(archive), "size": archive.stat().st_size, **summary}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
