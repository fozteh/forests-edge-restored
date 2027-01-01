#!/bin/sh
# Builds the image, installs it from nothing under a separate name and port,
# and plays it. Needs Docker and Python 3. Removes what it created.
set -eu
cd "$(dirname "$0")/.."
export MUD_PORT=${MUD_TEST_PORT:-23230} MUD_ADDRESS=127.0.0.1
dc() { docker compose -p forests-edge-test -f compose.yaml -f tests/compose.test.yaml "$@"; }
trap 'code=$?; [ $code = 0 ] || dc logs --tail 60; dc down -v; exit $code' EXIT

dc up -d --build
python3 tests/smoke.py create 127.0.0.1 "$MUD_PORT"
dc restart
python3 tests/smoke.py return 127.0.0.1 "$MUD_PORT"
dc exec -T mud immortal Testerly
python3 tests/smoke.py immortal 127.0.0.1 "$MUD_PORT"
dc restart
python3 tests/smoke.py immortal 127.0.0.1 "$MUD_PORT"
dc exec -T mud /opt/forests-edge/healthcheck.sh
echo "The Docker install works."
