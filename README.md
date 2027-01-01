# The Forest's Edge Restored

A medieval fantasy MUD (a multiplayer text adventure) from the late 1990s,
brought back to life and packaged for Docker. The code and world descend from
The Forest's Edge, later The River's Edge and aff.MUD.

There are about 13,500 rooms, ten towns, hundreds of shops and trainers,
16 races and 9 classes.

## Install

You need [Docker](https://docs.docker.com/get-docker/) with Compose.

```
git clone https://github.com/fozteh/forests-edge-restored.git
cd forests-edge-restored
docker compose up -d --build
```

The first build usually takes a minute or two. It works on Intel/AMD and ARM
machines. The game then starts by itself whenever
Docker starts.

### Use the ready-made image

GitHub builds an image for Intel/AMD and ARM machines after each change. To
download it instead of building your own, run these in the same folder:

```
echo "MUD_IMAGE=ghcr.io/fozteh/forests-edge-restored:latest" >> .env
docker compose pull
docker compose up -d --no-build
```

While the project is private, sign in first with `docker login ghcr.io`, using
your GitHub name and a personal access token that has the `read:packages`
permission.

## Play

**In a browser**, on any computer or phone, open port **8080** of the machine
running Docker. For example: `http://192.168.1.50:8080`

- The buttons walk and run common commands. Everything else is typed.
- The up arrow brings back earlier commands.
- **Map** opens an overworld map in a new tab.
- **Aa** changes the text size. The smallest fits the game's full width on a
  phone.

**With a MUD client** such as [Mudlet](https://www.mudlet.org), or telnet, use
port **2323**: `telnet 192.168.1.50 2323`

Macs no longer have telnet. With Python 3 on a Mac or Linux, run
`python3 client/play.py 192.168.1.50` instead.

![Overworld map: Chiiron in the middle, Pennan to the west, Medienne to the east](web/static/map.svg)

On the machine running Docker itself, use `localhost` as the address.

Choose `1` to create a character. In the game, `help starting` explains the
basics, and `ride` beside the travelling cart in any town centre takes you to
the other towns for free.

## Make an immortal

Immortals are the game's administrators and builders. No character comes with
the game, so you promote one of your own.

1. Create a character in the game, then type `save` and `quit`.
2. On the machine running Docker, in this folder, run this with your
   character's name:

   ```
   docker compose exec mud immortal Yourname
   ```

3. Log in again. You are now an Entity, the highest rank, with every
   permission.

Only someone with access to the Docker machine can do this. The same
goes for leaving an item in a character's inventory, which arrives at the next
login:
`docker compose exec mud give-item Yourname 3472`.

Some commands to try (`help <command>` explains each one):

| Command | What it does |
| --- | --- |
| `goto 903` | Go to a room by number (903 is Chiiron's square), or to a character |
| `mwhere guard` | Find monsters by name |
| `mload 866` | Create a monster |
| `oload 3467` | Create an object (3467 is the travelling cart) |
| `oload 3462` | Create a King's Sword, far too strong for players. So are 3466 (dagger), 3468 (knuckles), 3470 (staff) and 3451 (Imm Pillow) |
| `oload 3472` | Create a King's Leash. `leash <beast>` then tames any beast that can be tamed |
| `restore Name` | Heal someone |
| `redit`, `medit`, `oedit` | Edit rooms, monsters and objects |
| `write` | Save the areas you have changed |
| `advance Name 50` | Set another character's level |

`help functions` describes the scripting language used by rooms, monsters and
objects.

## Settings

Copy `.env.example` to `.env`, edit it, then run `docker compose up -d`.

| Setting | Default | Meaning |
| --- | --- | --- |
| `MUD_PORT` | `2323` | The port players connect to |
| `MUD_IMAGE` | `forests-edge-restored` | The image to run; the default is the one you build |
| `MUD_ADDRESS` | `0.0.0.0` | `0.0.0.0` lets other machines connect, `127.0.0.1` allows only this one |
| `WEB_PORT` | `8080` | The port of the page for playing in a browser |
| `WEB_ADDRESS` | `0.0.0.0` | The same choice as `MUD_ADDRESS`, for the page |
| `WEB_BEHIND_PROXY` | `0` | `1` if the page is behind a reverse proxy |
| `BACKUP_TIME` | `04:00` | When the nightly backup is made |
| `TZ` | `UTC` | The time zone of that time, such as `Europe/London` |
| `BACKUP_KEEP` | `14` | How many nightly backups to keep |
| `BACKUP_FOLDER` | `./backups` | Where they go |

## Before you open it to the internet

The game was written around 2000, and it shows:

- **The connection is not encrypted.** Telnet and the play page send everything
  as plain text, passwords included, so someone on the same network could read
  one as it is typed. The page can be encrypted, see below. Tell your players to choose a password they use nowhere else.
- **The code is old C++.** Many crashes have been fixed, but assume more remain.
  The container runs without root, with a read-only system and no extra
  privileges, to limit what a bug can do.

For friends, a private network such as [Tailscale](https://tailscale.com) or
WireGuard avoids all of this. Otherwise, forward port 2323 on your router to
the Docker machine.

### Encrypt the play page

Put a reverse proxy with a certificate in front of it. With
[Caddy](https://caddyserver.com) on the same machine and a domain name that
points to it, this is the whole `Caddyfile`:

```
play.example.com {
    reverse_proxy 127.0.0.1:8080
}
```

Then set `WEB_ADDRESS=127.0.0.1` and `WEB_BEHIND_PROXY=1` in `.env` and run
`docker compose up -d`. Players open `https://play.example.com`. Telnet stays
unencrypted, so consider `MUD_ADDRESS=127.0.0.1` as well.

## Passwords

Passwords are stored as salted one-way hashes (PBKDF2-HMAC-SHA256). Nobody can
look one up, including you. Any plain text passwords from an older version or
an original 2002 character file are converted when the game starts. Backups
made before that still contain them, so delete those.

To give a player who forgot theirs a new one, stop the game first:

```
docker compose stop
docker compose run --rm mud set-password Name
docker compose start
```

## Backups

Everything is backed up every night at 04:00: characters, mail, notes and the
world. The files go in the `backups` folder, and the newest 14 are kept. The
first is made shortly after the game first starts. If the machine is off at
04:00, the backup is made when it is next on.

The game keeps running meanwhile. It saves players every ten minutes or so, so a
backup can be missing the last few minutes of someone's play.

```
docker compose exec backup backup now      # make one right away
docker compose exec backup backup list     # show them
```

Backups made with `now` are kept until you delete them.

**To go back to a backup**, stop the game, restore, and start it again:

```
docker compose stop mud web
docker compose run --rm restore
docker compose up -d
```

That uses the newest one. To choose another, put its name after `restore`.
Everything since that backup is undone, for every player. What was there before
is kept as a `before-restore` file, so you can undo a restore the same way.

The backups are on the same machine as the game. Copy the folder somewhere else
now and then, or point `BACKUP_FOLDER` at another disk. They contain players'
scrambled passwords and mail, so keep them private.

To move to another machine, install the game there, copy a backup into its
`backups` folder, and restore it by name: the new machine makes a backup of its
own at first start, which may count as the newest.

## Look after it

```
docker compose logs -f          # watch the server
docker compose stop             # stop it; every character is saved
docker compose up -d            # start it
```

The game's own `shutdown` command saves and then restarts the server, because
Docker brings it back.

**Update** to a new version with `git pull`, then
`docker compose up -d --build` (or, with the ready-made image,
`docker compose pull` and `docker compose up -d --no-build`). Characters are kept. So is your copy of the
world, because immortals may have changed it, which means new world files are
not installed over it. To replace the world and keep the characters:

```
docker compose stop
docker compose run --rm mud sh -c 'rm -rf /data/area /data/tables /data/.area-installed /data/.tables-installed'
docker compose up -d
```

**Delete everything** except the backups, characters included:
`docker compose down -v`

## Run it without Docker

On a Mac with the Xcode command line tools, or Linux with `clang` and `make`:

```
make -C src -j4
docker/start-game.sh "$PWD/data" "$PWD/src" "$PWD/world"
```

It accepts connections from the same machine only. Set `MUD_BIND=0.0.0.0` to
let others in. For the play page, install Python's `aiohttp` and run
`python3 web/server.py`, then open `http://localhost:8080`. To make an immortal: `MUD_DATA="$PWD/data" docker/immortal.sh Yourname`

## What was restored

- The 2002 code builds on current 64-bit compilers, and the crashes found in
  testing were fixed.
- Chiiron's guards go back to their posts after answering a call for help. They
  used to pile up at the west gate for good.
- A page for playing in a browser was added.
- A free travelling cart was added to the ten town centres.
- Stopping the server saves every character.
- Players' records, mail and notes from the original servers are not included.
- Passwords are stored as one-way hashes, and are no longer shown to immortals
  or written to the logs.
- The game no longer sends email, looks up callers' user names, or deletes
  inactive characters.

`tests/install.sh` builds the image, installs it from scratch and plays it. Run
it after changing anything. Notes from the original programmers are in `docs/`.

## Credits and licence

See [LICENSE.md](LICENSE.md). In short: this is a DikuMud descendant, so **it
may not be used to make money**, and the credits must stay in place.
