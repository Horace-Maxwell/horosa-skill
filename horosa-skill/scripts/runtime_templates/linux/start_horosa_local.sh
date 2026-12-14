#!/usr/bin/env bash
# Linux (linux-x64) launcher for the derived Horosa runtime payload.
#
# Why its own template instead of the seed's start_horosa_local.sh: the seed launcher is the macOS desktop
# launcher. It reads listening ports from macOS `netstat -anv` columns and file sizes from BSD `stat -f%z`,
# so on Linux its readiness gate never sees a port and every start would run out the full budget. This
# template keeps the contract the runtime manager relies on (same as the Windows .ps1 template):
#   - ports from HOROSA_CHART_PORT / HOROSA_SERVER_PORT (defaults 8899 / 9999), loopback only;
#   - pid files .horosa_py.pid / .horosa_java.pid next to this script;
#   - stdout "services are ready." on success; "degraded: chart-only ..." + exit 0 when only the chart service
#     is up; non-zero exit when the chart service never comes up;
#   - only ever kills processes whose executable is OUR bundled runtime (never the desktop app on :8899/:9999).
set -u
set -o pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUNTIME_ROOT="$(cd "${ROOT}/../runtime/linux" && pwd)"
PYTHON_BIN="${RUNTIME_ROOT}/python/bin/python3"
JAVA_BIN="${RUNTIME_ROOT}/java/bin/java"
JAR_PATH="${RUNTIME_ROOT}/bundle/astrostudyboot.jar"
CHART_PORT="${HOROSA_CHART_PORT:-8899}"
BACKEND_PORT="${HOROSA_SERVER_PORT:-9999}"
LOG_ROOT="${HOROSA_LOG_ROOT:-${ROOT}/.horosa-local-logs}"
RUN_TAG="$(date +%Y%m%d_%H%M%S)"
LOG_DIR="${LOG_ROOT}/${RUN_TAG}"
PY_LOG="${LOG_DIR}/astropy.log"
JAVA_LOG="${LOG_DIR}/astrostudyboot.log"
PY_PID_FILE="${ROOT}/.horosa_py.pid"
JAVA_PID_FILE="${ROOT}/.horosa_java.pid"
READY_SECONDS=300   # same window as the Windows launcher; the runtime manager applies its own budget on top

mkdir -p "${LOG_DIR}"

for required in "${PYTHON_BIN}" "${JAVA_BIN}"; do
  if [ ! -x "${required}" ]; then
    echo "runtime binary not found or not executable: ${required}" >&2
    exit 1
  fi
done
if [ ! -f "${JAR_PATH}" ]; then
  echo "astrostudyboot.jar not found: ${JAR_PATH}" >&2
  exit 1
fi

# PID ownership: a recorded pid counts as ours only while /proc/<pid>/exe still resolves to our own binary.
# Linux recycles pids; a bare kill on a stale pid could hit an unrelated process.
owned_pid() {
  local pid_file="$1" expected="$2" pid exe
  [ -f "${pid_file}" ] || return 1
  pid="$(tr -dc '0-9' <"${pid_file}" 2>/dev/null)"
  [ -n "${pid}" ] || return 1
  exe="$(readlink -f "/proc/${pid}/exe" 2>/dev/null || true)"
  [ -n "${exe}" ] && [ "${exe}" = "$(readlink -f "${expected}")" ] || return 1
  printf '%s' "${pid}"
}

prior_py="$(owned_pid "${PY_PID_FILE}" "${PYTHON_BIN}" || true)"
prior_java="$(owned_pid "${JAVA_PID_FILE}" "${JAVA_BIN}" || true)"
if [ -n "${prior_py}${prior_java}" ]; then
  echo "pid files already exist; stopping prior runtime before relaunch"
  for pid in ${prior_py} ${prior_java}; do kill -9 "${pid}" >/dev/null 2>&1 || true; done
  sleep 2
fi
rm -f "${PY_PID_FILE}" "${JAVA_PID_FILE}"

# Listening-port check without netstat (absent on minimal distros) or lsof (slow): `ss` from iproute2 when present,
# else the kernel table /proc/net/tcp{,6} (local port is the hex field after ':' in column 2, state 0A = LISTEN).
port_listening() {
  local port="$1"
  if command -v ss >/dev/null 2>&1; then
    ss -Hltn "sport = :${port}" 2>/dev/null | grep -q . && return 0
    return 1
  fi
  local hex
  hex="$(printf '%04X' "${port}")"
  awk -v hex="${hex}" 'FNR > 1 { split($2, a, ":"); if (a[2] == hex && $4 == "0A") found = 1 } END { exit found ? 0 : 1 }' \
    /proc/net/tcp /proc/net/tcp6 2>/dev/null
}

for spec in "chart:${CHART_PORT}" "backend:${BACKEND_PORT}"; do
  name="${spec%%:*}"; port="${spec##*:}"
  if port_listening "${port}"; then
    echo "port ${port} (${name} service) already in use; stop that process or set HOROSA_CHART_PORT / HOROSA_SERVER_PORT to free ports before starting" >&2
    exit 3
  fi
done

ASTROPY_ROOT="${ROOT}/astropy"
FLATLIB_ROOT="${ROOT}/flatlib-ctrad2"
VENDOR_ROOT="${ROOT}/vendor"
export SE_EPHE_PATH="${FLATLIB_ROOT}/flatlib/resources/swefiles"
if [ ! -d "${SE_EPHE_PATH}" ]; then
  echo "Swiss Ephemeris files not found: ${SE_EPHE_PATH}" >&2
  exit 1
fi

# Detach each service into its own session so it outlives this launcher (the manager waits on our exit).
launch_detached() {
  local log_file="$1"; shift
  setsid "$@" </dev/null >>"${log_file}" 2>&1 &
  printf '%s' "$!"
}

py_pid="$(cd "${ROOT}" && launch_detached "${PY_LOG}" env \
  PYTHONPATH="${FLATLIB_ROOT}:${ASTROPY_ROOT}:${VENDOR_ROOT}" PYTHONNOUSERSITE=1 PYTHONUTF8=1 PYTHONIOENCODING=utf-8 \
  HOROSA_CHART_PORT="${CHART_PORT}" \
  "${PYTHON_BIN}" "${ASTROPY_ROOT}/websrv/webchartsrv.py")"
printf '%s\n' "${py_pid}" >"${PY_PID_FILE}"

# JVM flags mirror the seed's macOS launcher (UTF-8 pinned: Temurin 17 is pre-JEP-400; loopback bind; no Redis).
# Both Redis caches off (paramhash + cachehelper comm cache): with a Redis on 6379 the backend would otherwise cache every result.
java_pid="$(cd "${ROOT}" && launch_detached "${JAVA_LOG}" "${JAVA_BIN}" \
  -XX:-UsePerfData -Dlog4j2.disableJmx=true -Dorg.springframework.boot.logging.LoggingSystem=none \
  -Djava.net.useSystemProxies=true "-Dhttp.nonProxyHosts=localhost|127.*|[::1]" "-DsocksNonProxyHosts=localhost|127.*|[::1]" \
  "-Dhorosa.runtime.root=${ROOT}" -Duser.language=zh -Duser.country=CN -Dfile.encoding=UTF-8 -Dsun.jnu.encoding=UTF-8 \
  -Dparamhash.cache.redis.enable=false -Dcachehelper.needcache=false -Dhorosa.cache.lazyinit=true \
  -jar "${JAR_PATH}" \
  --server.port="${BACKEND_PORT}" --server.address=127.0.0.1 \
  --astrosrv="http://127.0.0.1:${CHART_PORT}" --mongodb.ip=127.0.0.1 --redis.ip=127.0.0.1 \
  --paramhash.cache.redis.enable=false)"
printf '%s\n' "${java_pid}" >"${JAVA_PID_FILE}"

http_ok() {
  local code
  code="$(curl -s --noproxy '*' -o /dev/null -m 3 --connect-timeout 1 -w '%{http_code}' "$1" 2>/dev/null || true)"
  [ -n "${code}" ] && [ "${code}" != "000" ] && [ "${code}" -lt 500 ]
}
if ! command -v curl >/dev/null 2>&1; then
  http_ok() {
    "${PYTHON_BIN}" - "$1" <<'PY' >/dev/null 2>&1
import sys, urllib.error, urllib.request
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
try:
    sys.exit(0 if opener.open(sys.argv[1], timeout=3).status < 500 else 1)
except urllib.error.HTTPError as exc:
    sys.exit(0 if exc.code < 500 else 1)
except Exception:
    sys.exit(1)
PY
  }
fi

tail_log() {
  echo "---- tail: $1 ----"
  tail -n 40 "$1" 2>/dev/null || true
}

deadline=$(( $(date +%s) + READY_SECONDS ))
chart_ready=0
java_gave_up=0
while [ "$(date +%s)" -lt "${deadline}" ]; do
  chart_ready=0; backend_ready=0
  http_ok "http://127.0.0.1:${CHART_PORT}/" && chart_ready=1
  if [ "${java_gave_up}" = "0" ]; then
    http_ok "http://127.0.0.1:${BACKEND_PORT}/common/time" && backend_ready=1
    if [ "${backend_ready}" = "0" ] && ! kill -0 "${java_pid}" 2>/dev/null; then
      java_gave_up=1
      echo "java backend process exited before becoming ready"
      tail_log "${JAVA_LOG}"
    fi
  fi
  if [ "${chart_ready}" = "0" ] && ! kill -0 "${py_pid}" 2>/dev/null; then
    echo "python chart service exited before becoming ready" >&2
    tail_log "${PY_LOG}" >&2
    break
  fi
  if [ "${chart_ready}" = "1" ] && [ "${backend_ready}" = "1" ]; then
    echo "services are ready."
    echo "backend:  http://127.0.0.1:${BACKEND_PORT}"
    echo "chartpy:  http://127.0.0.1:${CHART_PORT}"
    exit 0
  fi
  if [ "${chart_ready}" = "1" ] && [ "${java_gave_up}" = "1" ]; then
    echo "degraded: chart-only (java backend exited; chart-side techniques remain available)"
    echo "chartpy:  http://127.0.0.1:${CHART_PORT}"
    exit 0
  fi
  sleep 1
done

if [ "${chart_ready}" = "1" ]; then
  echo "degraded: chart-only (java backend not ready within the window; it may still become ready)"
  echo "chartpy:  http://127.0.0.1:${CHART_PORT}"
  exit 0
fi
echo "Linux Horosa runtime did not become ready in time (logs: ${LOG_DIR})." >&2
exit 1
