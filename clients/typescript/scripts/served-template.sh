#!/usr/bin/env bash
# SPDX-FileCopyrightText: BoxRouter, Inc.
# SPDX-License-Identifier: Apache-2.0
#
# Serve the template adapter over the SPS HTTP API, as docs/implement.md "Get Started" steps 1 and 3
# show, and run a round trip with SpsClient. Not part of `npm test`. It needs Docker, uv and Node,
# exits 0 on success, and stops every process that it started, by PID.
#
# With no argument the round trip runs the build of this checkout. With one, a tarball or a
# `name@version` of this package, it installs that into a clean directory and runs it there.
set -euo pipefail

release=${1:-}
client=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
package=$(cd "$client/../.." && pwd)
work=$(mktemp -d)
pids=()

free_port() {
  node -e 'const s = require("node:net").createServer().listen(0, "127.0.0.1", () => { console.log(s.address().port); s.close(); })'
}

# The PIDs of a process and of everything below it, so that `uv run` and its child both stop.
tree() {
  local pid=$1 child
  for child in $(pgrep -P "$pid" || true); do tree "$child"; done
  echo "$pid"
}

stop_all() {
  local pid victims=() i
  for pid in "${pids[@]:-}"; do
    [ -n "$pid" ] && victims+=($(tree "$pid"))
  done
  [ ${#victims[@]} -gt 0 ] || return 0
  kill -TERM "${victims[@]}" 2>/dev/null || true
  for i in $(seq 1 100); do
    local alive=0
    for pid in "${victims[@]}"; do kill -0 "$pid" 2>/dev/null && alive=1; done
    [ $alive -eq 0 ] && return 0
    sleep 0.1
  done
  kill -KILL "${victims[@]}" 2>/dev/null || true
}

cleanup() {
  stop_all
  rm -rf "$work"
}
trap cleanup EXIT

wait_until_ready() { # <what> <pid> <curl args...>
  local what=$1 pid=$2 i
  shift 2
  for i in $(seq 1 240); do
    if curl -fsS -o /dev/null --max-time 2 "$@" 2>/dev/null; then return 0; fi
    kill -0 "$pid" 2>/dev/null || { echo "$what exited early; see $work/*.log" >&2; cat "$work"/*.log >&2 || true; return 1; }
    sleep 0.5
  done
  echo "$what did not become ready" >&2
  return 1
}

cloud_port=$(free_port)
spec_port=$(free_port)

echo "Starting Example Cloud on 127.0.0.1:$cloud_port"
(cd "$package" && exec uv run --project . --extra docker --extra http python template/fake_cloud/server.py \
  --port "$cloud_port" --state-dir "$work/example-cloud") >"$work/example-cloud.log" 2>&1 &
pids+=($!)
wait_until_ready "Example Cloud" "${pids[0]}" "http://127.0.0.1:$cloud_port/healthz"

echo "Serving the template on 127.0.0.1:$spec_port"
(cd "$package" && exec uv run --no-project --with '.[http]' --with ./template \
  sandbox-provider-spec serve example --port "$spec_port") >"$work/serve.log" 2>&1 &
pids+=($!)

SPS_TOKEN=$(CLOUD_PORT=$cloud_port node -e '
  const fields = { api_key: "dev", endpoint: `http://127.0.0.1:${process.env.CLOUD_PORT}` };
  console.log("sps1." + Buffer.from(JSON.stringify(fields)).toString("base64url"));')
export SPS_TOKEN
export SPS_BASE_URL="http://127.0.0.1:$spec_port"
wait_until_ready "the served template" "${pids[1]}" -H "Authorization: Bearer $SPS_TOKEN" "$SPS_BASE_URL/v1/discovery"

if [ -n "$release" ]; then
  bash "$client/scripts/in-clean-directory.sh" "$release" "$client/scripts/round-trip.mjs"
else
  (cd "$client" && npm run --silent build)
  node "$client/scripts/round-trip.mjs"
fi
