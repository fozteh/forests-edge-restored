#!/bin/sh
# set-password <character>: gives a character a new password. Stop the game first.
set -eu
DATA=${MUD_DATA:-/data}
TFE=${MUD_BIN:-/opt/forests-edge/bin}/tfe
NAME=${1:-}
case $NAME in
  ''|*[!A-Za-z\'-]*) echo "Usage: set-password <character name>"; exit 1 ;;
esac

FILE=$(find "$DATA/player" -maxdepth 1 -type f -iname "$NAME" | head -n 1)
if [ -z "$FILE" ]; then
  echo "There is no character called $NAME."
  exit 1
fi

if [ -t 0 ]; then
  trap 'stty echo' EXIT
  trap 'exit 1' INT TERM
  stty -echo
  printf 'New password for %s: ' "$(basename "$FILE")"
  IFS= read -r PASSWORD; echo
  printf 'Again: '
  IFS= read -r AGAIN; echo
  if [ "$PASSWORD" != "$AGAIN" ]; then
    echo "They don't match. Nothing was changed."
    exit 1
  fi
else
  IFS= read -r PASSWORD
fi

printf '%s\n' "$PASSWORD" | "$TFE" --set-password "$FILE"
echo "The password of $(basename "$FILE") was changed."
