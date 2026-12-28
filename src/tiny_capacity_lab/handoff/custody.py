"""Custody of one ledger between human commands (Experiment 0005 Step 2).

By default `Ledger` creates a missing file, and restores missing tables and triggers when it
opens one. `verify` cannot see a removal that no saved head covers. So every command but
`init` takes the writer lock of the existing ledger without creating or repairing anything,
then checks the file, verifies the ledger against the heads saved outside it, runs, and saves
the new head before releasing the lock.

A ledger that fails any check is refused for every operation, revocation included. SQLite's
own recovery of an interrupted transaction can still happen when the file is read.

Limits: the checkpoint file is protected only by file permissions, so someone who can rewrite
both files defeats it. The writer lock is advisory.
"""

from __future__ import annotations

import functools
import os
import sqlite3
import stat
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from tiny_capacity_lab.handoff import schemas
from tiny_capacity_lab.handoff.canonical import canonical_bytes, parse_strict
from tiny_capacity_lab.handoff.errors import ContractError
from tiny_capacity_lab.handoff.export import VerificationReport, verify
from tiny_capacity_lab.handoff.ledger import Ledger, outside_work_tree

GENESIS = (0, bytes(32).hex())  # the head of a ledger with no events
MAX_CHECKPOINT_FILE_BYTES = 8 * 1_048_576

_CHECKPOINT = schemas.obj(
    {
        "experiment_id": schemas.EXPERIMENT_ID,
        "seq": schemas.integer(0),
        "head": schemas.SHA256,
        "command": schemas.IDENTIFIER,
    }
)


class CustodyError(Exception):
    """A ledger, checkpoint file or stage folder cannot be trusted, so the step was refused."""

    def __init__(self, *problems: str) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Places:
    """Where one experiment's ledger and checkpoints live. Build it with `resolve`."""

    ledger: Path
    checkpoints: Path
    experiment_id: str

    @classmethod
    def resolve(
        cls,
        ledger: str | os.PathLike[str],
        checkpoints: str | os.PathLike[str],
        experiment_id: str,
    ) -> Places:
        schemas.EXPERIMENT_ID(experiment_id, "experiment_id")
        ledger_path, saved = outside_work_tree(ledger), outside_work_tree(checkpoints)
        _require_apart(ledger_path, saved)
        return cls(ledger_path, saved, experiment_id)


def _require_apart(ledger: Path, checkpoints: Path) -> None:
    """The checkpoint file lies nowhere under the ledger's directory, at any depth.

    Folders that exist are also compared as files, since a case-insensitive disk gives one
    folder several spellings.
    """
    home = ledger.parent
    inside = checkpoints.is_relative_to(home) or (
        home.is_dir()
        and any(folder.is_dir() and folder.samefile(home) for folder in checkpoints.parents)
    )
    if inside:
        raise ValueError("the checkpoint file must be outside the ledger's directory tree")


def read_plain_file(
    path: str | os.PathLike[str], limit: int, *, dir_fd: int | None = None
) -> bytes:
    """At most `limit + 1` bytes of a regular file with one link.

    A symbolic link, hard link, pipe, directory or device is refused. A missing file raises
    FileNotFoundError.
    """
    refusal = f"{Path(path).name}: not a plain file with a single link"
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dir_fd)
    except FileNotFoundError:
        raise
    except OSError as error:
        raise CustodyError(refusal) from error
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise CustodyError(refusal)
        chunks, remaining = [], limit + 1
        while remaining:
            chunk = os.read(descriptor, min(remaining, 65_536))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def _schema_of(db: sqlite3.Connection) -> frozenset[tuple]:
    return frozenset(db.execute("SELECT type, name, tbl_name, sql FROM sqlite_master"))


@functools.cache
def _new_ledger_schema() -> frozenset[tuple]:
    """The tables, indexes and triggers of a ledger that `Ledger` has just created."""
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "reference.sqlite"
        Ledger(path, "reference").close()
        db = sqlite3.connect(path)
        try:
            return _schema_of(db)
        finally:
            db.close()


def _ledger_status(places: Places) -> os.stat_result | None:
    """None if nothing is at the ledger's path. Anything but a regular file is refused."""
    try:
        info = os.lstat(places.ledger)
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise CustodyError("ledger: not a regular file")
    return info


def inspect_ledger(places: Places) -> None:
    """Check that the ledger exists and is whole, without creating or repairing anything."""
    info = _ledger_status(places)
    if info is None:
        raise CustodyError("ledger: the file is missing")
    if info.st_size == 0:
        raise CustodyError("ledger: the file is empty")
    expected = _new_ledger_schema()
    try:
        # mode=rw never creates a file.
        db = sqlite3.connect(
            f"{places.ledger.as_uri()}?mode=rw", uri=True, timeout=30, isolation_level=None
        )
        try:
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise CustodyError("ledger: the integrity check failed")
            if _schema_of(db) != expected:
                raise CustodyError("ledger: tables or triggers differ from a new ledger")
            meta = dict(db.execute("SELECT key, value FROM meta"))
        finally:
            db.close()
    except sqlite3.Error as error:
        raise CustodyError("ledger: the file cannot be read") from error
    if meta != {"ledger_schema": "1", "experiment_id": places.experiment_id}:
        raise CustodyError("ledger: it belongs to another experiment or schema version")


def _write_checkpoint(places: Places, head: tuple[int, str], command: str, flags: int = 0) -> None:
    entry = {
        "experiment_id": places.experiment_id,
        "seq": head[0],
        "head": head[1],
        "command": command,
    }
    _CHECKPOINT(entry, "checkpoint")
    line = canonical_bytes(entry) + b"\n"
    descriptor = os.open(
        places.checkpoints, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW | flags, 0o600
    )
    try:
        if os.write(descriptor, line) != len(line):
            raise OSError("the checkpoint was only partly written")
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def read_checkpoints(places: Places) -> list[tuple[int, str]]:
    """Every saved (sequence, head), oldest first. Anything unexpected is refused."""
    try:
        data = read_plain_file(places.checkpoints, MAX_CHECKPOINT_FILE_BYTES)
    except FileNotFoundError:
        raise CustodyError("checkpoints: the file is missing") from None
    if not data.endswith(b"\n") or len(data) > MAX_CHECKPOINT_FILE_BYTES:
        raise CustodyError("checkpoints: the file is empty, cut off or too large")
    saved: list[tuple[int, str]] = []
    for number, line in enumerate(data[:-1].split(b"\n"), start=1):
        try:
            entry = parse_strict(line)
            _CHECKPOINT(entry, "checkpoint")
        except ContractError:
            raise CustodyError(f"checkpoints: line {number} is unreadable") from None
        if entry["experiment_id"] != places.experiment_id:
            raise CustodyError(f"checkpoints: line {number} is for another experiment")
        if saved and entry["seq"] <= saved[-1][0]:
            raise CustodyError(f"checkpoints: line {number} is out of order")
        saved.append((entry["seq"], entry["head"]))
    if saved[0] != GENESIS:
        raise CustodyError("checkpoints: the first line is not the one init wrote")
    return saved


def initialize(places: Places, *, clock: Callable[[], int]) -> None:
    """Create a ledger and its checkpoint file. Neither may exist yet."""
    if os.path.lexists(places.ledger) or os.path.lexists(places.checkpoints):
        raise CustodyError("init: a ledger or checkpoint file already exists")
    for path in (places.ledger, places.checkpoints):
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    _require_apart(places.ledger, places.checkpoints)  # again, now that both folders exist
    with Ledger(places.ledger, places.experiment_id, clock=clock):
        _write_checkpoint(places, GENESIS, "init", os.O_CREAT | os.O_EXCL)


def _lock_existing(places: Places, clock: Callable[[], int]) -> Ledger:
    """Take the writer lock of an existing ledger, creating no file.

    A held lock raises LedgerInUse, whatever state the ledger is in.
    """
    _ledger_status(places)  # a path that is not a regular file is refused without the lock
    try:
        return Ledger(places.ledger, places.experiment_id, clock=clock, create=False)
    except FileNotFoundError:
        absent = "file" if _ledger_status(places) is None else "lock file"
        raise CustodyError(f"ledger: the {absent} is missing") from None


@contextmanager
def opened(
    places: Places, command: str, *, clock: Callable[[], int]
) -> Iterator[tuple[Ledger, VerificationReport]]:
    """Hold the writer lock for one command on a ledger that has just been verified.

    The head is saved on the way out, also after a refusal, which adds an event too. A ledger
    ahead of its last checkpoint is accepted; one that does not reach it is not.
    """
    with _lock_existing(places, clock) as ledger:
        inspect_ledger(places)
        saved = read_checkpoints(places)
        try:
            # The first checkpoint names no event.
            report = verify(ledger, checkpoints=tuple(saved[1:]))
        except Exception as error:  # damage that verify cannot describe
            raise CustodyError("ledger: it could not be verified") from error
        if not report.ok:
            raise CustodyError(*report.problems)
        try:
            yield ledger, report
        finally:
            head = ledger.head()
            if head[0] > saved[-1][0]:
                _write_checkpoint(places, head, command)
