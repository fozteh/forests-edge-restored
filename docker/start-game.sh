#!/bin/sh
# Prepares the data folder (on first start) and runs the game in it.
#   start-game.sh <data folder> <folder with tfe and daemon> <folder with the original world>
set -eu
DATA=$1 BIN=$2 WORLD=$3
PORT=${MUD_PORT_INSIDE:-2323}

mkdir -p "$DATA/player" "$DATA/prev/player" "$DATA/prev/area" "$DATA/prev/rooms" \
  "$DATA/prev/extra" "$DATA/extra" "$DATA/mail" "$DATA/clans" "$DATA/reimb" \
  "$DATA/rooms" "$DATA/notes/clans" "$DATA/run" \
  "$DATA/logs/immortal" "$DATA/logs/mob" "$DATA/logs/object" \
  "$DATA/logs/player" "$DATA/logs/room"

# The world is copied once and then belongs to this server, because immortals
# can edit it in game. A copy that was interrupted is done again.
for part in area tables notes files rooms; do
  if [ ! -e "$DATA/.$part-installed" ]; then
    mkdir -p "$DATA/$part"
    cp -R "$WORLD/$part/." "$DATA/$part/"
    touch "$DATA/.$part-installed"
    echo "Installed $part"
  fi
done

# The game finds its data at ../area, ../player and so on.
cd "$DATA/run"
ln -sf "$BIN/daemon" daemon
exec "$BIN/tfe" "$PORT" "$((PORT + 1))"
