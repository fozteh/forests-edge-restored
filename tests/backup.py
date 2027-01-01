"""Checks the schedule, clean-up and refusals of docker/backup.py.

    python3 tests/backup.py
"""
import importlib.util
import os
import shutil
import tarfile
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

home = Path(tempfile.mkdtemp())
os.environ.update(MUD_DATA=str(home / "data"), BACKUP_DIR=str(home / "backups"), GAME_HOST="127.0.0.1")
spec = importlib.util.spec_from_file_location("backup", Path(__file__).parent.parent / "docker/backup.py")
backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup)
backup.AT_TIME, backup.KEEP_COUNT = (4, 0), 3
backup.GAME = ("127.0.0.1", 1)  # nothing listens there
backup.time.sleep = lambda seconds: None


def refused(action, *words):
    try:
        action(*words)
    except backup.Problem as problem:
        return str(problem)
    raise AssertionError("%s was not refused" % action.__name__)


def fill(character=b"...End."):
    shutil.rmtree(backup.DATA, ignore_errors=True)
    for folder in ("player", "area", "run"):
        (backup.DATA / folder).mkdir(parents=True)
    (backup.DATA / ".area-installed").touch()
    (backup.DATA / "area/area.lst").write_text("limbo\n$\n")
    (backup.DATA / "player/Bob").write_bytes(character)


try:
    backup.DATA.mkdir()
    backup.BACKUPS.mkdir()
    assert "nothing to back up" in refused(backup.make, "nightly")

    # when a backup is due
    day = datetime(2027, 3, 10)
    assert backup.last_due(day.replace(hour=3, minute=59)) == datetime(2027, 3, 9, 4)
    assert backup.last_due(day.replace(hour=4)) == datetime(2027, 3, 10, 4)
    fill()
    assert backup.is_due()
    made = backup.make("nightly")
    assert not backup.is_due()
    backup.check()
    before = (backup.last_due() - timedelta(minutes=1)).timestamp()
    os.utime(made, (before, before))
    assert backup.is_due(), "a missed night must be caught up"
    old = time.time() - 27 * 3600
    os.utime(made, (old, old))
    refused(backup.check)

    # contents and permissions
    with tarfile.open(made) as archive:
        names = archive.getnames()
    assert "player/Bob" in names and "run" not in names
    assert made.stat().st_mode & 0o777 == 0o600

    # only old nightly backups are removed
    manual = backup.make("manual")
    for age in range(6):
        extra = backup.BACKUPS / ("nightly-old%d.tar.gz" % age)
        shutil.copy(made, extra)
        os.utime(extra, (old - age * 86400,) * 2)
    backup.clean_up("nightly", 3)
    assert len(backup.backups("nightly-")) == 3 and manual.exists()

    # a character caught half written is never kept
    fill(b"half a charac")
    count = len(backup.backups())
    assert "damaged" in refused(backup.make, "nightly")
    assert len(backup.backups()) == count and not list(backup.BACKUPS.glob(".*"))

    # but damage must not stop a restore, and the newest backup is used
    backup.restore()
    assert (backup.DATA / "player/Bob").read_bytes() == b"...End."
    safety = backup.backups("before-restore-")[0]
    with tarfile.open(safety) as archive:
        assert archive.extractfile("player/Bob").read() == b"half a charac"
        assert not any(name.startswith(".restoring") for name in archive.getnames())

    # a bad backup changes nothing
    (backup.BACKUPS / "broken.tar.gz").write_bytes(manual.read_bytes()[:150])
    with tarfile.open(backup.BACKUPS / "other.tar.gz", "w:gz") as archive:
        archive.add(__file__, arcname="player/x")
    with tarfile.open(backup.BACKUPS / "escape.tar.gz", "w:gz") as archive:
        archive.add(__file__, arcname="../escaped")
    for name in ("broken.tar.gz", "other.tar.gz", "escape.tar.gz", "missing.tar.gz"):
        refused(backup.restore, name)
        assert (backup.DATA / "player/Bob").read_bytes() == b"...End.", name
    assert not (home / "escaped").exists() and not (backup.DATA / ".restoring").exists()
    print("ok: backups")
finally:
    shutil.rmtree(home)
