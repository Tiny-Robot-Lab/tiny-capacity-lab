"""Custody takes the writer lock first and opens only what already exists."""

import fcntl
import os
import sqlite3
from pathlib import Path

import pytest

from tests.handoff_cli_support import Cli
from tests.handoff_support import EXPERIMENT, handoff_content
from tiny_capacity_lab.handoff import Ledger, LedgerInUse, custody


@pytest.fixture
def cli(tmp_path, capsys):
    return Cli(tmp_path, capsys)


def lock_of(cli) -> Path:
    return Path(f"{cli.ledger}.lock")


def holding_lock(cli) -> int:
    """Take the writer lock the way another process would. The caller closes it."""
    descriptor = os.open(lock_of(cli), os.O_RDWR | os.O_CREAT, 0o600)
    fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    return descriptor


def assert_lock_free(cli) -> None:
    os.close(holding_lock(cli))


def state(cli) -> dict[str, bytes | None]:
    """Every file under the ledger's and the checkpoints' folders."""
    return {
        str(path): path.read_bytes() if path.is_file() else None
        for folder in (cli.ledger.parent, cli.checkpoints.parent)
        for path in sorted(folder.rglob("*"))
    }


def schema_names(cli) -> set[str]:
    db = sqlite3.connect(f"{cli.ledger.as_uri()}?mode=ro", uri=True)
    try:
        return {row[0] for row in db.execute("SELECT name FROM sqlite_master")}
    finally:
        db.close()


def drop_trigger(cli) -> None:
    db = sqlite3.connect(cli.ledger)
    db.execute("DROP TRIGGER events_no_delete")
    db.commit()
    db.close()


def damage(cli, how: str) -> None:
    if how == "missing":
        cli.ledger.unlink()
    elif how == "empty":
        cli.ledger.write_bytes(b"")
    elif how == "corrupt":
        cli.ledger.write_bytes(b"\0" * 100 + cli.ledger.read_bytes()[100:])
    else:
        drop_trigger(cli)


def before_lock(monkeypatch, action) -> None:
    """Run `action` once, just before the next attempt to take a writer lock."""
    custody._new_ledger_schema()  # its reference ledger takes a lock of its own
    real = fcntl.flock

    def flock(descriptor, operation):
        monkeypatch.setattr(fcntl, "flock", real)
        action()
        return real(descriptor, operation)

    monkeypatch.setattr(fcntl, "flock", flock)


def around_inspection(monkeypatch, moment: str, action) -> None:
    real = custody.inspect_ledger

    def inspect(places):
        if moment == "before":
            action()
        real(places)
        if moment == "after":
            action()

    monkeypatch.setattr(custody, "inspect_ledger", inspect)


# Changes while a command is opening the ledger


def test_a_ledger_deleted_before_the_lock_is_taken_is_not_recreated(cli, monkeypatch):
    cli.ok("init")  # only the first head is saved, so a new ledger would satisfy it
    before_lock(monkeypatch, cli.ledger.unlink)
    assert cli.run("status")[0] == 5
    assert "the file is missing" in cli.stderr
    assert not cli.ledger.exists()
    assert_lock_free(cli)


@pytest.mark.parametrize("moment", ["before", "after"])
def test_a_ledger_deleted_around_inspection_is_not_recreated(cli, monkeypatch, moment):
    cli.ok("init")
    around_inspection(monkeypatch, moment, cli.ledger.unlink)
    assert cli.run("status")[0] == 5
    assert not cli.ledger.exists()
    assert_lock_free(cli)


def test_a_ledger_deleted_while_a_command_runs_is_not_recreated(cli):
    grant = cli.grant("reviewer", cli.frozen())

    def confirm(_word, _preview):
        cli.ledger.unlink()
        return True

    cli.confirm = confirm
    assert cli.run("revoke", grant)[0] == 7
    assert not cli.ledger.exists()
    assert_lock_free(cli)


def test_a_trigger_dropped_before_the_lock_is_taken_is_refused_not_repaired(cli, monkeypatch):
    cli.ok("init")
    before_lock(monkeypatch, lambda: drop_trigger(cli))
    assert cli.run("status")[0] == 5
    assert "differ from a new ledger" in cli.stderr
    assert "events_no_delete" not in schema_names(cli)
    assert_lock_free(cli)


def test_the_lock_is_held_while_the_ledger_and_checkpoints_are_read(cli, monkeypatch):
    cli.ok("init")
    held = []

    def watch(name):
        real = getattr(custody, name)

        def watched(*args, **kwargs):
            with pytest.raises(BlockingIOError):
                holding_lock(cli)
            held.append(name)
            return real(*args, **kwargs)

        monkeypatch.setattr(custody, name, watched)

    for name in ("inspect_ledger", "read_checkpoints", "verify"):
        watch(name)
    cli.ok("status")
    assert held == ["inspect_ledger", "read_checkpoints", "verify"]


# A held lock is reported first


@pytest.mark.parametrize("how", ["missing", "empty", "corrupt", "trigger"])
def test_a_locked_and_damaged_ledger_is_reported_in_use(cli, how):
    cli.ok("init")
    damage(cli, how)
    before = state(cli)
    descriptor = holding_lock(cli)
    try:
        assert cli.run("status")[0] == 4
        assert cli.error()["code"] == "ledger_in_use"
    finally:
        os.close(descriptor)
    assert state(cli) == before
    assert cli.run("status")[0] == 5
    assert state(cli) == before
    assert_lock_free(cli)


@pytest.mark.parametrize("made", ["nothing", "empty-file"])
def test_a_command_during_init_is_told_the_ledger_is_in_use(cli, made):
    cli.ledger.parent.mkdir(parents=True)
    if made == "empty-file":
        cli.ledger.touch()
    descriptor = holding_lock(cli)  # init holds it before the ledger file exists
    try:
        assert cli.run("status")[0] == 4
    finally:
        os.close(descriptor)
    assert cli.ledger.exists() == (made == "empty-file")
    assert not cli.checkpoints.exists()


@pytest.mark.parametrize("kind", ["folder", "pipe"])
def test_a_path_that_is_not_a_regular_file_is_refused_without_the_lock(cli, kind):
    cli.ok("init")
    cli.ledger.unlink()
    cli.ledger.mkdir() if kind == "folder" else os.mkfifo(cli.ledger)
    descriptor = holding_lock(cli)
    try:
        assert cli.run("status")[0] == 5
        assert "not a regular file" in cli.stderr
    finally:
        os.close(descriptor)


# Refusals leave the files alone and release the lock


def test_a_missing_ledger_with_a_leftover_lock_file_stays_missing(cli):
    cli.ok("init")
    cli.ledger.unlink()
    before = state(cli)
    assert cli.run("status")[0] == 5
    assert "the file is missing" in cli.stderr
    assert state(cli) == before
    assert_lock_free(cli)


def test_a_missing_ledger_directory_is_not_made(cli):
    assert cli.run("status")[0] == 5
    assert not cli.ledger.parent.exists()


def test_a_ledger_without_its_lock_file_is_refused_and_none_is_made(cli):
    cli.ok("init")
    lock_of(cli).unlink()
    before = state(cli)
    assert cli.run("status")[0] == 5
    assert "the lock file is missing" in cli.stderr
    assert state(cli) == before


def test_a_busy_database_is_refused_and_the_lock_released(cli, monkeypatch):
    cli.ok("init")
    other = sqlite3.connect(cli.ledger, isolation_level=None)
    other.execute("BEGIN EXCLUSIVE")
    real = sqlite3.connect
    monkeypatch.setattr(sqlite3, "connect", lambda *a, **k: real(*a, **{**k, "timeout": 0.05}))
    try:
        assert cli.run("status")[0] == 5
        assert "cannot be read" in cli.stderr
        assert_lock_free(cli)
    finally:
        other.close()
    cli.ok("status")


@pytest.mark.parametrize("how", ["empty", "corrupt", "experiment"])
def test_an_unusable_database_is_refused_unchanged(cli, how):
    cli.ok("init")
    extra = ()
    if how == "experiment":
        extra = ("--experiment", "exp-other")  # the later option wins
    else:
        damage(cli, how)
    before = state(cli)
    assert cli.run(*extra, "status")[0] == 5
    assert state(cli) == before
    assert_lock_free(cli)


@pytest.mark.parametrize(
    "point", ["inspect_ledger", "read_checkpoints", "verify", "body", "_write_checkpoint"]
)
@pytest.mark.parametrize("error", [OSError, KeyboardInterrupt])
def test_the_lock_is_released_after_any_failure(cli, monkeypatch, point, error):
    cli.ok("init")
    places = custody.Places.resolve(cli.ledger, cli.checkpoints, EXPERIMENT)

    def fail(*_args, **_kwargs):
        raise error("synthetic failure")

    if point != "body":
        monkeypatch.setattr(custody, point, fail)
    # verify turns an Exception into a refusal; anything else passes through.
    expected = custody.CustodyError if (point, error) == ("verify", OSError) else error
    with pytest.raises(expected):
        with custody.opened(places, "handoff", clock=cli.clock) as (ledger, _report):
            ledger.add_handoff(handoff_content())  # gives the exit a head to save
            if point == "body":
                fail()
    assert_lock_free(cli)


# Ledger(create=False)


def test_opening_an_existing_ledger_adds_and_checks_nothing(cli):
    cli.ok("init")
    drop_trigger(cli)
    before = state(cli)
    with Ledger(cli.ledger, "exp-other", clock=cli.clock, create=False):
        with pytest.raises(LedgerInUse):
            Ledger(cli.ledger, EXPERIMENT, clock=cli.clock, create=False)
    assert state(cli) == before
    assert_lock_free(cli)


def test_opening_only_what_exists_creates_no_file(tmp_path, clock):
    path = tmp_path / "ledger.sqlite"
    with pytest.raises(FileNotFoundError):
        Ledger(path, EXPERIMENT, clock=clock, create=False)
    assert list(tmp_path.iterdir()) == []

    Path(f"{path}.lock").touch()
    with Ledger(path, EXPERIMENT, clock=clock, create=False) as ledger:
        with pytest.raises(sqlite3.OperationalError):
            ledger.head()
        with pytest.raises(sqlite3.OperationalError):
            ledger.add_handoff(handoff_content())
    assert not path.exists()


def test_an_existing_ledger_with_an_unusual_name_opens(tmp_path, clock):
    folder = tmp_path / "a b?c#d%20"
    folder.mkdir()
    Ledger(folder / "ledger.sqlite", EXPERIMENT, clock=clock).close()
    before = sorted(path.name for path in folder.iterdir())
    with Ledger(folder / "ledger.sqlite", EXPERIMENT, clock=clock, create=False) as ledger:
        ledger.add_handoff(handoff_content())
        assert ledger.head()[0] == 1
    assert sorted(path.name for path in folder.iterdir()) == before
