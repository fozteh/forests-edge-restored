#!/bin/sh
# Builds the image, installs it from nothing under a separate name and port,
# and plays it. Needs Docker and Python 3. Removes what it created.
set -eu
cd "$(dirname "$0")/.."
export MUD_PORT=${MUD_TEST_PORT:-23230} MUD_ADDRESS=127.0.0.1
export WEB_PORT=${WEB_TEST_PORT:-23231} WEB_ADDRESS=127.0.0.1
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
dc exec -T web python3 - < tests/web.py
# the game must see the visitor, not the web server
if dc exec -T mud grep -q forests-edge-web /data/files/iplog.txt; then echo "FAILED: wrong address"; exit 1; fi

# no password may be readable anywhere in the data
if dc exec -T mud grep -rq smoke-test-1 /data; then echo "FAILED: readable password"; exit 1; fi
dc stop
echo smoke-test-2 | dc run --rm -T mud set-password testerly
dc start
SMOKE_PASSWORD=smoke-test-2 python3 tests/smoke.py immortal 127.0.0.1 "$MUD_PORT"
echo "The Docker install works."
