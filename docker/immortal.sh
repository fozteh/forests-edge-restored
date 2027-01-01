#!/bin/sh
# immortal <character>: makes an existing character an immortal at next login.
set -eu
DATA=${MUD_DATA:-/data}
NAME=${1:-}
case $NAME in
  ''|*[!A-Za-z\'-]*) echo "Usage: immortal <character name>"; exit 1 ;;
esac

FOUND=$(find "$DATA/player" -maxdepth 1 -type f -iname "$NAME" -exec basename {} \; | head -n 1)
if [ -z "$FOUND" ]; then
  echo "There is no character called $NAME. Create it in the game, type 'save' and 'quit', then run this again."
  exit 1
fi

echo "$FOUND" >> "$DATA/files/immortals"
echo "$FOUND becomes an immortal at the next login."
echo "If $FOUND is playing now, type 'quit' first, then log in again."
