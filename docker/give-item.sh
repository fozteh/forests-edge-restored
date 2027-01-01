#!/bin/sh
# give-item <character> <object number>: leaves an item for the next login.
set -eu
DATA=${MUD_DATA:-/data}
NAME=${1:-} ITEM=${2:-}
case $NAME in
  ''|*[!A-Za-z\'-]*) echo "Usage: give-item <character name> <object number>"; exit 1 ;;
esac
case $ITEM in
  ''|*[!0-9]*) echo "Usage: give-item <character name> <object number>"; exit 1 ;;
esac

FOUND=$(find "$DATA/player" -maxdepth 1 -type f -iname "$NAME" -exec basename {} \; | head -n 1)
if [ -z "$FOUND" ]; then
  echo "There is no character called $NAME."
  exit 1
fi
if ! tr -d '\r' < "$DATA/area/obj.obj" | grep -qx "#$ITEM"; then
  echo "There is no object with number $ITEM."
  exit 1
fi

echo "$FOUND $ITEM" >> "$DATA/files/gifts"
echo "Item $ITEM will be in $FOUND's inventory at the next login."
