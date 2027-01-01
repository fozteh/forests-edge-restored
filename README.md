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

Connect any MUD client or telnet to the machine running Docker, on port
**2323**:

```
telnet 192.168.1.50 2323
```

- **On the same machine** use `localhost` as the address.
- **MUD clients** such as [Mudlet](https://www.mudlet.org) are nicer than
  telnet: set the host name and port, and connect.
- **No telnet?** Macs no longer have it. With Python 3 on a Mac or Linux:
  `python3 client/play.py 192.168.1.50`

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

Only someone with access to the Docker machine can do this. Some commands to
try (`help <command>` explains each one):

| Command | What it does |
| --- | --- |
| `goto 903` | Go to a room by number (903 is Chiiron's square), or to a character |
| `mwhere guard` | Find monsters by name |
| `mload 866` | Create a monster |
| `oload 3467` | Create an object (3467 is the travelling cart) |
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

## Before you open it to the internet

The game was written around 2000, and it shows:

- **The connection is not encrypted.** Telnet sends everything as plain text,
  passwords included, so someone on the same network could read one as it is
  typed. Tell your players to choose a password they use nowhere else.
- **The code is old C++.** Many crashes have been fixed, but assume more remain.
  The container runs without root, with a read-only system and no extra
  privileges, to limit what a bug can do.

For friends, a private network such as [Tailscale](https://tailscale.com) or
WireGuard avoids all of this. Otherwise, forward port 2323 on your router to
the Docker machine.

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

## Look after it

```
docker compose logs -f          # watch the server
docker compose stop             # stop it; every character is saved
docker compose up -d            # start it
```

The game's own `shutdown` command saves and then restarts the server, because
Docker brings it back.

**Back up** the characters and the world while the game is stopped:

```
docker compose stop
docker compose cp mud:/data ./backup
docker compose start
```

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

**Delete everything**, characters included: `docker compose down -v`

## Run it without Docker

On a Mac with the Xcode command line tools, or Linux with `clang` and `make`:

```
make -C src -j4
docker/start-game.sh "$PWD/data" "$PWD/src" "$PWD/world"
```

It accepts connections from the same machine only. Set `MUD_BIND=0.0.0.0` to
let others in. To make an immortal: `MUD_DATA="$PWD/data" docker/immortal.sh Yourname`

## What was restored

- The 2002 code builds on current 64-bit compilers, and the crashes found in
  testing were fixed.
- Chiiron's guards go back to their posts after answering a call for help. They
  used to pile up at the west gate for good.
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
