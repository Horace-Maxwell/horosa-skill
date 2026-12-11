#!/usr/bin/env bash
# Linux stop script for the derived Horosa runtime payload. Kills only pids that still map to OUR bundled
# python/java (via /proc/<pid>/exe), never by port or command-line substring (the desktop app runs the same images).
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUNTIME_ROOT="$(cd "${ROOT}/../runtime/linux" && pwd)"
survivors=""

stop_owned() {
  local pid_file="$1" expected exe pid
  expected="$(readlink -f "$2")"
  [ -f "${pid_file}" ] || return 0
  pid="$(tr -dc '0-9' <"${pid_file}" 2>/dev/null)"
  if [ -z "${pid}" ]; then rm -f "${pid_file}"; return 0; fi
  exe="$(readlink -f "/proc/${pid}/exe" 2>/dev/null || true)"
  if [ -z "${exe}" ] || [ "${exe}" != "${expected}" ]; then
    rm -f "${pid_file}"   # dead, or the pid now belongs to someone else: drop the file, kill nothing
    return 0
  fi
  kill -TERM "${pid}" >/dev/null 2>&1 || true
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    kill -0 "${pid}" 2>/dev/null || { rm -f "${pid_file}"; return 0; }
    sleep 0.3
  done
  kill -9 "${pid}" >/dev/null 2>&1 || true
  sleep 0.5
  if kill -0 "${pid}" 2>/dev/null; then
    survivors="${survivors} ${pid}"
  else
    rm -f "${pid_file}"
  fi
}

stop_owned "${ROOT}/.horosa_py.pid" "${RUNTIME_ROOT}/python/bin/python3"
stop_owned "${ROOT}/.horosa_java.pid" "${RUNTIME_ROOT}/java/bin/java"

if [ -n "${survivors}" ]; then
  echo "stop incomplete: runtime PID(s) still alive after kill:${survivors}" >&2
  exit 1
fi
echo "stop requested"
exit 0
