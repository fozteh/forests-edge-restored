#!/usr/bin/env python3
"""Backs up the game's data every night, and puts a backup back.

    backup run               keep making nightly backups (what the container does)
    backup now               make one right away
    backup list              show the backups
    backup restore [name]    replace the data with a backup, the newest by default
    backup check             fail when the last backup is too old
"""
import os
import shutil
import socket
import sys
import tarfile
import time
from datetime import datetime, timedelta
from pathlib import Path

DATA = Path(os.environ.get("MUD_DATA", "/data"))
BACKUPS = Path(os.environ.get("BACKUP_DIR", "/backups"))
AT = os.environ.get("BACKUP_TIME", "04:00")
KEEP = os.environ.get("BACKUP_KEEP", "14")
GAME = (os.environ.get("GAME_HOST", "mud"), 2323)

NIGHTLY, MANUAL, SAFETY = "nightly", "manual", "before-restore"
KEEP_SAFETY = 3
UNPACKING = ".restoring"
LEAVE_OUT = {"run", UNPACKING}  # run only has links to the program


class Problem(Exception):
    """Something the person running this should be told, without a traceback."""


def say(text):
    print("%s  %s" % (datetime.now().strftime("%Y-%m-%d %H:%M"), text), flush=True)


def backups(kind=""):
    """Newest first."""
    found = [f for f in BACKUPS.glob("%s*.tar.gz" % kind) if not f.name.startswith(".")]
    return sorted(found, key=lambda f: f.stat().st_mtime, reverse=True)


def installed():
    return (DATA / ".area-installed").exists() and (DATA / "player").is_dir()


def unfinished_characters(archive):
    """Characters caught while the game was writing them. Whole files end in 'End.'."""
    found = []
    for item in archive:
        parts = Path(item.name).parts
        if len(parts) == 2 and parts[0] == "player" and item.isfile() and parts[1][0] != ".":
            if not archive.extractfile(item).read().endswith(b"End."):
                found.append(parts[1])
    return found


def write_archive(path):
    with tarfile.open(path, "w:gz", compresslevel=6) as archive:
        for entry in sorted(DATA.iterdir()):
            if entry.name not in LEAVE_OUT:
                archive.add(entry, arcname=entry.name)


def make(kind):
    if not installed():
        raise Problem("There is nothing to back up yet: the game has not been started.")
    name = "%s-%s.tar.gz" % (kind, datetime.now().strftime("%Y-%m-%d-%H%M%S"))
    partial = BACKUPS / ("." + name + ".partial")
    try:
        for attempt in range(5):
            try:
                write_archive(partial)
            except FileNotFoundError:  # a file was replaced while it was read
                time.sleep(2)
                continue
            with tarfile.open(partial) as archive:  # also proves it can be read back
                damaged = unfinished_characters(archive)
            # Before a restore the game is stopped, and damage may be the reason.
            if not damaged or kind == SAFETY:
                break
            say("Trying again: %s was being saved" % ", ".join(damaged))
            time.sleep(2)
        else:
            raise Problem("The data kept changing, or a character file is damaged. No backup was made.")
        os.chmod(partial, 0o600)
        owner = BACKUPS.stat()
        os.chown(partial, owner.st_uid, owner.st_gid)
        partial.rename(BACKUPS / name)
    finally:
        partial.unlink(missing_ok=True)
    say("Made %s (%.1f MB)" % (name, (BACKUPS / name).stat().st_size / 1e6))
    return BACKUPS / name


def clean_up(kind, keep):
    for old in backups(kind + "-")[keep:]:
        old.unlink()
        say("Removed %s" % old.name)


def last_due(now=None):
    """The most recent moment a nightly backup should have been made."""
    now = now or datetime.now()
    hour, minute = AT_TIME
    due = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return due if due <= now else due - timedelta(days=1)


def is_due():
    newest = backups(NIGHTLY + "-")[:1]
    return not newest or newest[0].stat().st_mtime < last_due().timestamp()


def run():
    say("Backing up every day at %s (%s), keeping %d" % (AT, time.tzname[0], KEEP_COUNT))
    # Looking every half minute, not sleeping until tomorrow, also catches up
    # after the machine was off or asleep at the appointed time.
    while True:
        wait = 30
        if installed() and is_due():
            try:
                make(NIGHTLY)
                clean_up(NIGHTLY, KEEP_COUNT)
            except (OSError, tarfile.TarError, Problem) as error:
                say("BACKUP FAILED: %s" % error)
                wait = 600
        time.sleep(wait)


def check():
    newest = backups(NIGHTLY + "-")[:1]
    if installed() and (not newest or time.time() - newest[0].stat().st_mtime > 26 * 3600):
        raise Problem("The last nightly backup is missing or more than a day old.")


def show():
    for f in backups():
        made = datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
        print("%s  %6.1f MB  %s" % (made, f.stat().st_size / 1e6, f.name))
    if not backups():
        print("There are no backups yet.")


def game_is_running():
    try:
        socket.create_connection(GAME, timeout=3).close()
        return True
    except OSError:
        return False


def restore(name=None):
    if game_is_running():
        raise Problem("The game is running. Stop it first: docker compose stop mud web")
    if name:
        source = BACKUPS / Path(name).name
        if not source.is_file():
            raise Problem("There is no backup called %s. 'backup list' shows them." % name)
    else:
        newest = [f for f in backups() if not f.name.startswith(SAFETY)][:1]
        if not newest:
            raise Problem("There are no backups yet.")
        source = newest[0]

    # Unpack completely beside the data before touching any of it.
    fresh = DATA / UNPACKING
    shutil.rmtree(fresh, ignore_errors=True)
    try:
        with tarfile.open(source) as archive:
            for item in archive:
                path = Path(item.name)
                if path.is_absolute() or ".." in path.parts or not (item.isfile() or item.isdir()):
                    raise Problem("%s is not a backup made by this tool." % source.name)
            archive.extractall(fresh, numeric_owner=True)
        if not (fresh / "player").is_dir() or not (fresh / "area" / "area.lst").is_file():
            raise Problem("%s is not a complete backup. Nothing was changed." % source.name)

        if installed():
            make(SAFETY)
            clean_up(SAFETY, KEEP_SAFETY)
        for entry in list(DATA.iterdir()):
            if entry != fresh:
                shutil.rmtree(entry) if entry.is_dir() and not entry.is_symlink() else entry.unlink()
        for entry in list(fresh.iterdir()):
            entry.rename(DATA / entry.name)
    except (tarfile.TarError, EOFError, OSError) as error:
        raise Problem("%s could not be restored: %s" % (source.name, error))
    finally:
        shutil.rmtree(fresh, ignore_errors=True)
    say("Restored %s. Start the game again: docker compose up -d" % source.name)


def main(words):
    command = words[0] if words else ""
    if command == "run":
        run()
    elif command == "now":
        make(MANUAL)
    elif command == "list":
        show()
    elif command == "restore" and len(words) <= 2:
        restore(*words[1:])
    elif command == "check":
        check()
    else:
        raise Problem(__doc__.strip())


if __name__ == "__main__":
    try:
        try:
            AT_TIME = tuple(int(part) for part in AT.split(":"))
            datetime.now().replace(hour=AT_TIME[0], minute=AT_TIME[1])
            assert len(AT_TIME) == 2
        except (ValueError, IndexError, AssertionError):
            raise Problem("BACKUP_TIME must be a time such as 04:00, not %r." % AT)
        if not KEEP.isdigit() or int(KEEP) < 1:
            raise Problem("BACKUP_KEEP must be a number of at least 1, not %r." % KEEP)
        KEEP_COUNT = int(KEEP)
        main(sys.argv[1:])
    except Problem as problem:
        sys.exit(str(problem))
    except KeyboardInterrupt:
        sys.exit(1)
