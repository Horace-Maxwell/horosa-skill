"""Every launcher that starts the Java backend turns BOTH of its Redis caches off.

The jar defaults to caching through Redis at 127.0.0.1:6379: `paramhash.cache.redis.enable` (parameter-hash cache) and
`cachehelper.needcache` (comm cache, `conf/properties/param/params.properties`: needcache=true, 86400 s, prefix
`astrostudy_`). Upstream's desktop launchers pass `-Dcachehelper.needcache=false` by default since v3.11.2. Ours passed only
the first switch, so on a machine that runs its own Redis every chart result was cached there: on 2026-12-11 the dataset
run (~3.5 M charts) pushed the maintainer's Redis to 50 GB and nearly filled the Mac's swap (LESSONS v0.56.0-dev).
Measured after the fix: 24 紫微 charts → 24 Redis keys with the old launcher, 0 with the new one.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
LAUNCHERS = (
    SCRIPTS / "start_vendored_instance.sh",
    SCRIPTS / "runtime_templates" / "linux" / "start_horosa_local.sh",
    SCRIPTS / "runtime_templates" / "windows" / "start_horosa_local.ps1",
)
FLAGS = ("-Dparamhash.cache.redis.enable=false", "-Dcachehelper.needcache=false")


def missing_cache_flags(text: str) -> list[str]:
    """Flags absent from the JVM options (the words before `-jar`) of the command that runs the jar.

    Comments are dropped first: a comment that merely names a flag must not satisfy the check."""
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    commands = re.sub(r"\\\n", " ", code).splitlines()  # one logical command per line (shell `\` continuations joined)
    launches = [command for command in commands if re.search(r"""(?:^|[\s"'])-jar\b""", command)]
    if not launches:
        return ["no `-jar` launch found"]
    missing: list[str] = []
    for command in launches:
        jvm_options = re.split(r"""(?:^|[\s"'])-jar\b""", command, maxsplit=1)[0]
        missing += [flag for flag in FLAGS if flag not in jvm_options and flag not in missing]
    return missing


@pytest.mark.parametrize("launcher", LAUNCHERS, ids=lambda p: p.name if p.parent == SCRIPTS else f"{p.parent.name}/{p.name}")
def test_every_backend_launcher_turns_both_redis_caches_off(launcher: Path) -> None:
    assert missing_cache_flags(launcher.read_text(encoding="utf-8")) == []


def test_the_check_catches_a_launcher_that_keeps_the_comm_cache() -> None:
    old = 'nohup "${JAVA_BIN}" -Dfile.encoding=UTF-8 \\\n  -Dparamhash.cache.redis.enable=false \\\n  -jar "${JAR}" --server.port=1\n'
    assert missing_cache_flags(old) == ["-Dcachehelper.needcache=false"]
