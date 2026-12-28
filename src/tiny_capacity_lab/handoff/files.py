"""File transport (arm F): stage a grant's views, then ingest the files an agent wrote.

For a grant whose opaque stage name is N:

    <stages>/N/in/   handoff.json, and for an implementer view.sha256 and findings.json
    <stages>/N/out/  the record files the agent writes, one fixed name per submission type
    <held>/N/        stage.json, then 1/ and 2/: the files taken from out/ and result.json,
                     and incidents.json if an entry of the stage folder was ever refused

Only <stages>/N is meant for the agent, and no grant ID is written there. handoff.json and
findings.json hold exactly the bytes the ledger serves. view.sha256, for an implementer only, is
the SHA-256 of handoff.json as exactly 64 lowercase hexadecimal ASCII bytes, with no newline or
other byte. Any other transport must give the implementer that same value.

Stage folders are siblings. Nothing here stops an agent that can list or read <stages> from
reading another role's view; the sandbox has to.

Staging reads through the ledger, so it adds audit events: get_handoff, and for an implementer
get_findings. They record that the views were staged, not that an agent opened them. A rerun
reads nothing. The files stay on disk after the grant ends.

Held files are private working copies with no integrity claim; they are not an evidence store.
A file over the submission limit is kept only up to one byte past it. The held folder is trusted
as the operator's own, but every read from it is still bounded and refuses links, pipes and
other non-regular files, so a mistake there stops the command instead of being followed. Held
copies are not hashed: whoever can write there can change what an interrupted ingest submits.

A link, pipe, folder or altered view in a stage folder refuses the whole step: nothing is
submitted or recorded and no attempt is used. It is noted first in incidents.json, as a fixed
entry name and a kind of problem, with nothing read from the entry. Later results carry the
note, so a record that is missing after a cleanup does not pass for an ordinary omission. The
note is outside the ledger, whose events and exports show nothing of it.

Each stage has one first ingest and at most one repair ingest. Which files are submitted is
decided from the ledger's own attempt counts, so a rerun after an interruption uses no extra
attempt.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tiny_capacity_lab.handoff import schemas
from tiny_capacity_lab.handoff.canonical import (
    canonical_bytes,
    parse_strict,
    parse_time,
    sha256_hex,
)
from tiny_capacity_lab.handoff.custody import CustodyError, Places, read_plain_file
from tiny_capacity_lab.handoff.errors import ERROR_CODES, ContractError
from tiny_capacity_lab.handoff.ledger import (
    MAX_ATTEMPTS,
    Ledger,
    grant_state,
    outside_work_tree,
)

Tables = dict[str, list[tuple[Any, ...]]]

_SUBMIT = {
    "review_submission": Ledger.submit_review,
    "acknowledgment": Ledger.submit_acknowledgment,
    "disposition_set": Ledger.submit_dispositions,
}

# Bounds on what is read back from the held folder.
MAX_HELD_METADATA_BYTES = 65_536
MAX_HELD_RECORD_BYTES = schemas.MAX_SUBMISSION_BYTES + 1  # an oversize file is kept this far


def _string(value: Any, where: str) -> None:
    if not isinstance(value, str):
        raise ContractError("invalid_schema", f"{where}: must be a string")


_STAGE_MARKER = schemas.obj(
    {
        "stage_dir": schemas.text(max_bytes=None),
        "files": schemas.obj(
            {"handoff.json": schemas.SHA256},
            {"view.sha256": schemas.SHA256, "findings.json": schemas.SHA256},
        ),
    }
)
_CAPTURED = schemas.obj(
    {
        "elapsed_ms": schemas.integer(),
        "ignored_entries": schemas.integer(),
        "files": schemas.list_of(schemas.one_of(*schemas.SUBMISSION_TYPES)),
    }
)
_ENTRY = schemas.obj(
    {"status": schemas.one_of("accepted", "refused", "missing")},
    {
        "record_id": schemas.text(),
        "error": schemas.obj({"code": schemas.one_of(*ERROR_CODES), "detail": _string}),
    },
)
_RESULT = schemas.obj(
    {
        "invocation": schemas.integer(1, 2),
        "records": schemas.obj({}, {kind: _ENTRY for kind in schemas.SUBMISSION_TYPES}),
        "elapsed_ms": schemas.integer(),
        "ignored_entries": schemas.integer(),
    }
)

# What an incident may say. Every value is fixed, so a note holds nothing an agent chose.
_PHASES = ("stage", "ingest", "repair")
_ENTRIES = (
    ".",
    "in",
    "out",
    "in/handoff.json",
    "in/view.sha256",
    "in/findings.json",
    "in/repair.json",
    *(f"out/{kind}.json" for kind in schemas.SUBMISSION_TYPES),
)
_PROBLEMS = (
    "symbolic_link",
    "hard_link",
    "pipe",
    "folder",
    "not_a_folder",
    "special_file",
    "unreadable",
    "missing",
    "changed",
)
MAX_INCIDENTS = len(_PHASES) * len(_ENTRIES) * len(_PROBLEMS)  # each one is kept once
_INCIDENTS = schemas.obj(
    {
        "incidents": schemas.list_of(
            schemas.obj(
                {
                    "during": schemas.one_of(*_PHASES),
                    "entry": schemas.one_of(*_ENTRIES),
                    "problem": schemas.one_of(*_PROBLEMS),
                }
            ),
            maximum=MAX_INCIDENTS,
        )
    }
)


class Obstructed(CustodyError):
    """Entries of a stage folder are not what belongs there, so the step was refused."""

    def __init__(self, *found: tuple[str, str]) -> None:
        super().__init__(*(f"stage: {entry}: {problem}" for entry, problem in found))
        self.found = found  # (entry, problem)


@dataclass(frozen=True)
class Roots:
    """The folder that holds stage folders and the private one that holds what was taken."""

    stages: Path
    held: Path

    @classmethod
    def resolve(
        cls, stages: str | os.PathLike[str], held: str | os.PathLike[str], places: Places
    ) -> Roots:
        stage_root, held_root = outside_work_tree(stages), outside_work_tree(held)
        if held_root.is_relative_to(stage_root) or stage_root.is_relative_to(held_root):
            raise ValueError("the stage and held folders must not contain each other")
        if any(path.is_relative_to(stage_root) for path in (places.ledger, places.checkpoints)):
            raise ValueError("the ledger and checkpoints must be outside the stage folders")
        return cls(stage_root, held_root)


def stage_name(grant_id: str) -> str:
    """An opaque folder name that is fixed for a grant and does not reveal its ID."""
    return sha256_hex(b"tcl.stage:" + grant_id.encode("utf-8"))[:32]


# Reading ledger state


def find_record(tables: Tables, identifier: str) -> tuple[str, dict[str, Any]]:
    for row_id, record_type, _run_id, body in tables["records"]:
        if row_id == identifier:
            return record_type, json.loads(body)
    raise ContractError("not_found", "record")


def find_grant(tables: Tables, grant_id: str) -> dict[str, Any]:
    record_type, record = find_record(tables, grant_id)
    if record_type != "run_grant":
        raise ContractError("not_found", "run_grant")
    return record


def state_of(tables: Tables, grant: dict[str, Any], now: int) -> str:
    """The grant's state as the ledger would judge it now."""
    last = tables["events"][-1][1] if tables["events"] else 0
    ended = dict(tables["grant_ends"]).get(grant["id"])
    return grant_state(
        grant["content"],
        max(now, last),
        voided=(grant["run_id"], grant["content"]["role"]) in tables["voided_runs"],
        ended=ended,
        experiment_closed=bool(tables["closed"]),
    )


def types_for(role: str) -> tuple[str, ...]:
    return tuple(name for name, (owner, _) in schemas.SUBMISSION_TYPES.items() if owner == role)


@dataclass(frozen=True)
class Submission:
    attempts: int
    record_id: str | None  # the accepted record
    live: bool  # accepted, and neither superseded nor in a voided run


def submissions(tables: Tables, run_id: str, role: str) -> dict[str, Submission]:
    accepted = {row[2]: row[3] for row in tables["accepted"] if row[:2] == (run_id, role)}
    superseded = {row[0] for row in tables["superseded"]}
    voided = (run_id, role) in tables["voided_runs"]
    result = {}
    for name in types_for(role):
        attempts = sum(1 for row in tables["attempts"] if row[:3] == (run_id, role, name))
        record_id = accepted.get(name)
        live = record_id is not None and record_id not in superseded and not voided
        result[name] = Submission(attempts, record_id, live)
    return result


# Writing files


def _write_new(path: Path, data: bytes, mode: int = 0o400) -> None:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def _replace(path: Path, data: bytes, mode: int = 0o600) -> None:
    partial = path.with_name(f"{path.name}.partial")
    partial.unlink(missing_ok=True)
    _write_new(partial, data, mode)
    os.replace(partial, path)


def _require_directories(folder: Path) -> None:
    for entry, path in ((".", folder), ("in", folder / "in"), ("out", folder / "out")):
        if path.is_symlink():
            raise Obstructed((entry, "symbolic_link"))
        if not path.is_dir():
            raise Obstructed((entry, "not_a_folder" if os.path.lexists(path) else "missing"))


def _problem(path: Path) -> str:
    """What is wrong with an entry that could not be read as a file, without opening it."""
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return "missing"
    except OSError:
        return "unreadable"
    if stat.S_ISLNK(info.st_mode):
        return "symbolic_link"
    if stat.S_ISFIFO(info.st_mode):
        return "pipe"
    if stat.S_ISDIR(info.st_mode):
        return "folder"
    if not stat.S_ISREG(info.st_mode):
        return "special_file"
    return "hard_link" if info.st_nlink != 1 else "unreadable"


# The incident note


def _incidents(record: Path) -> list[dict[str, str]]:
    path = record / "incidents.json"
    if not os.path.lexists(path):
        return []
    return _read_held_json(path, _INCIDENTS)["incidents"]


@contextmanager
def _noting_obstructions(record: Path, during: str) -> Iterator[None]:
    """Note a refused entry before refusing, so that clearing it away leaves a sign."""
    try:
        yield
    except Obstructed as error:
        known = _incidents(record)
        found = dict.fromkeys(error.found)  # each once
        seen = [{"during": during, "entry": e, "problem": p} for e, p in found]
        added = [item for item in seen if item not in known]
        if added:
            _replace(record / "incidents.json", canonical_bytes({"incidents": known + added}))
        raise


# Reading the held folder


def _require_held_folders(record: Path) -> None:
    """Each held folder that exists is a real directory, not a link or a file."""
    for path in (record, record / "1", record / "2"):
        if os.path.lexists(path) and (path.is_symlink() or not path.is_dir()):
            raise CustodyError("held: a private folder is not a plain directory")


def _read_held(path: Path, limit: int) -> bytes:
    try:
        data = read_plain_file(path, limit)
    except FileNotFoundError:
        raise CustodyError(f"held: {path.name} is missing") from None
    if len(data) > limit:
        raise CustodyError(f"held: {path.name} is over its size limit")
    return data


def _read_held_json(path: Path, shape: schemas.Validator) -> dict[str, Any]:
    data = _read_held(path, MAX_HELD_METADATA_BYTES)
    try:
        value = parse_strict(data)
        shape(value, path.stem)
    except ContractError:
        raise CustodyError(f"held: {path.name} is not what this command wrote") from None
    return value


def _read_result(path: Path, invocation: int, role: str) -> dict[str, Any]:
    result = _read_held_json(path, _RESULT)
    if result["invocation"] != invocation or set(result["records"]) != set(types_for(role)):
        raise CustodyError(f"held: {path.name} belongs to another ingest")
    return result


def _read_captured(taken: Path, role: str) -> tuple[dict[str, bytes], dict[str, int]]:
    """The kept files and their details. Every file that was captured must still be there."""
    meta = _read_held_json(taken / "captured.json", _CAPTURED)
    kinds = meta.pop("files")
    present = {kind for kind in schemas.SUBMISSION_TYPES if os.path.lexists(taken / f"{kind}.json")}
    if present != set(kinds) or not present <= set(types_for(role)):
        raise CustodyError("held: the kept files differ from those that were captured")
    found = {kind: _read_held(taken / f"{kind}.json", MAX_HELD_RECORD_BYTES) for kind in kinds}
    return found, meta


# Staging


def stage(ledger: Ledger, roots: Roots, grant_id: str) -> dict[str, Any]:
    """Write the grant's views into a new stage folder. A rerun only checks them."""
    grant = find_grant(ledger.snapshot(), grant_id)
    name = stage_name(grant_id)
    folder, record = roots.stages / name, roots.held / name
    marker = record / "stage.json"
    _require_held_folders(record)
    if os.path.lexists(marker):
        with _noting_obstructions(record, "stage"):
            _check_staged(folder, marker, grant["content"]["role"])
        return {"stage_dir": str(folder), "already": True}
    if os.path.lexists(folder):
        raise CustodyError("stage: the folder exists without a staging record")

    view = ledger.get_handoff(grant_id)
    if sha256_hex(view) != grant["content"]["view_hash"]:
        raise CustodyError("stage: the view does not match the grant's view hash")
    files = {"handoff.json": view}
    if grant["content"]["role"] == "implementer":
        files["view.sha256"] = sha256_hex(view).encode("ascii")
        files["findings.json"] = ledger.get_findings(grant_id)

    roots.stages.mkdir(mode=0o700, parents=True, exist_ok=True)
    record.mkdir(mode=0o700, parents=True, exist_ok=True)
    partial = roots.stages / f"{name}.partial"
    shutil.rmtree(partial, ignore_errors=True)  # left by an interrupted run of this command
    for path in (partial, partial / "in", partial / "out"):
        path.mkdir(mode=0o700)
    for file_name, data in files.items():
        _write_new(partial / "in" / file_name, data)
    partial.rename(folder)
    hashes = {file_name: sha256_hex(data) for file_name, data in files.items()}
    _replace(marker, canonical_bytes({"stage_dir": str(folder), "files": hashes}))
    return {"stage_dir": str(folder), "already": False}


def _check_staged(folder: Path, marker: Path, role: str) -> None:
    staged = _read_held_json(marker, _STAGE_MARKER)
    if staged["stage_dir"] != str(folder):
        raise CustodyError("stage: this grant was staged in another folder")
    expected_names = {"handoff.json"}
    if role == "implementer":
        expected_names |= {"view.sha256", "findings.json"}
    if set(staged["files"]) != expected_names:
        raise CustodyError("held: stage.json does not list this role's views")
    _require_directories(folder)
    found = []
    for name, expected in staged["files"].items():
        path = folder / "in" / name
        try:
            data = read_plain_file(path, schemas.MAX_EXPORT_BYTES)
        except (FileNotFoundError, CustodyError):
            found.append((f"in/{name}", _problem(path)))
            continue
        if sha256_hex(data) != expected:
            found.append((f"in/{name}", "changed"))
    # Where an ingest writes. Look before anything is submitted, not when the write fails.
    for name in ("repair.json", "repair.json.partial"):
        path = folder / "in" / name
        if os.path.lexists(path) and _problem(path) != "unreadable":  # else a plain file
            found.append(("in/repair.json", _problem(path)))
    if found:
        raise Obstructed(*found)


# Ingestion


def _read_out(folder: Path, role: str) -> tuple[dict[str, bytes], int]:
    """The agent's record files by type, and how many other entries out/ holds."""
    _require_directories(folder)
    descriptor = os.open(folder / "out", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        names = {kind: f"{kind}.json" for kind in types_for(role)}
        found, obstructed = {}, []
        for kind, name in names.items():
            try:
                found[kind] = read_plain_file(name, schemas.MAX_SUBMISSION_BYTES, dir_fd=descriptor)
            except FileNotFoundError:
                pass
            except CustodyError:
                obstructed.append((f"out/{name}", _problem(folder / "out" / name)))
        if obstructed:  # all of them, so none is cleared away unnoted
            raise Obstructed(*obstructed)
        return found, len(set(os.listdir(descriptor)) - set(names.values()))
    finally:
        os.close(descriptor)


def _remove_taken(folder: Path, taken: dict[str, bytes]) -> None:
    """Remove from out/ each file that equals its held copy."""
    descriptor = os.open(folder / "out", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        same, obstructed = [], []
        for kind, data in taken.items():
            name = f"{kind}.json"
            try:
                current = read_plain_file(name, schemas.MAX_SUBMISSION_BYTES, dir_fd=descriptor)
            except FileNotFoundError:
                continue
            except CustodyError:
                obstructed.append((f"out/{name}", _problem(folder / "out" / name)))
                continue
            if current == data:
                same.append(name)
        if obstructed:
            raise Obstructed(*obstructed)
        for name in same:
            os.unlink(name, dir_fd=descriptor)
    finally:
        os.close(descriptor)


def _capture(target: Path, found: dict[str, bytes], meta: dict[str, int]) -> None:
    """Keep private copies of the files, all or none, before anything is submitted."""
    partial = target.with_name(f"{target.name}.partial")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(mode=0o700)
    for kind, data in found.items():
        _write_new(partial / f"{kind}.json", data)
    _write_new(partial / "captured.json", canonical_bytes({**meta, "files": list(found)}))
    partial.rename(target)


def _last_error(tables: Tables, run_id: str, role: str, kind: str) -> str | None:
    """The result of the last refused submission, for a rerun after an interruption."""
    request = schemas.SUBMISSION_TYPES[kind][1]
    for row in reversed(tables["events"]):
        event = json.loads(row[2])
        if (event["request"], event.get("run_id"), event.get("role")) == (request, run_id, role):
            return None if event["result"] == "accepted" else event["result"]
    return None


def _status(tables: Tables, grant: dict[str, Any], now: int, repaired: bool) -> tuple[bool, bool]:
    """(the records gate passed, a repair can still be made)."""
    states = submissions(tables, grant["run_id"], grant["content"]["role"]).values()
    passed = all(item.live for item in states)
    repair_open = (
        not repaired
        and not passed
        and state_of(tables, grant, now) == "active"
        and any(not item.live and item.attempts < MAX_ATTEMPTS for item in states)
    )
    return passed, repair_open


def _outcome(
    result: dict[str, Any],
    record: Path,
    tables: Tables,
    grant: dict[str, Any],
    now: int,
    already: bool,
) -> dict[str, Any]:
    repaired = result["invocation"] == 2 or os.path.lexists(record / "2")
    passed, repair_open = _status(tables, grant, now, repaired)
    return {
        **result,
        "gate": "passed" if passed else "failed",
        "repair_open": repair_open,
        "over_stage_limit": result["elapsed_ms"] > schemas.STAGE_TIME_LIMIT_MS,
        "already": already,
        "incidents": _incidents(record),
    }


def ingest(
    ledger: Ledger, roots: Roots, grant_id: str, *, repair: bool, now: int
) -> dict[str, Any]:
    """Take the files in out/ and give their exact bytes to the ledger's submit operations.

    The first ingest also records each absent type as missing. The repair ingest does not: the
    ledger has no record of a repair that wrote nothing, so that case writes nothing here.
    """
    tables = ledger.snapshot()
    grant = find_grant(tables, grant_id)
    run_id, role = grant["run_id"], grant["content"]["role"]
    name = stage_name(grant_id)
    folder, record = roots.stages / name, roots.held / name
    marker = record / "stage.json"
    _require_held_folders(record)
    # Never read an absent or unknown folder as "nothing was submitted".
    if not os.path.lexists(marker):
        raise CustodyError("ingest: this grant was not staged with these folders")
    _incidents(record)  # a damaged note stops the ingest before anything is submitted

    invocation = 2 if repair else 1
    taken = record / str(invocation)
    done = taken / "result.json"
    with _noting_obstructions(record, "repair" if repair else "ingest"):
        _check_staged(folder, marker, role)
        if os.path.lexists(done):
            stored = _read_result(done, invocation, role)
            return _outcome(stored, record, tables, grant, now, already=True)

        if os.path.lexists(taken):  # interrupted after the copies were kept: finish from them
            found, meta = _read_captured(taken, role)
        else:
            before = submissions(tables, run_id, role)
            if repair:
                first = record / "1" / "result.json"
                if not os.path.lexists(first):
                    raise ContractError("wrong_state", "run ingest before a repair")
                _read_result(first, 1, role)
                if all(item.live for item in before.values()):
                    raise ContractError(
                        "wrong_state", "every record is accepted; nothing to repair"
                    )
            found, ignored = _read_out(folder, role)
            if repair and all(before[kind].live for kind in found):
                raise ContractError("wrong_state", "no repaired record file is waiting")
            elapsed = max(0, now - parse_time(grant["content"]["starts_at"]))
            meta = {"elapsed_ms": elapsed, "ignored_entries": ignored}
            _capture(taken, found, meta)
        _remove_taken(folder, found)

    failures: dict[str, ContractError] = {}
    for kind in types_for(role):
        item = submissions(ledger.snapshot(), run_id, role)[kind]
        try:
            if kind not in found:
                if invocation == 1 and item.record_id is None and not item.attempts:
                    ledger.record_missing(grant_id, kind)
            elif item.record_id is not None or item.attempts < invocation:
                _SUBMIT[kind](ledger, grant_id, found[kind])
        except ContractError as error:
            failures[kind] = error

    tables = ledger.snapshot()
    outcomes: dict[str, dict[str, Any]] = {}
    for kind, item in submissions(tables, run_id, role).items():
        if item.live:
            entry: dict[str, Any] = {"status": "accepted", "record_id": item.record_id}
        else:
            entry = {"status": "refused" if kind in found else "missing"}
        if kind in failures:
            entry["error"] = {"code": failures[kind].code, "detail": failures[kind].detail}
        elif entry["status"] == "refused" and (code := _last_error(tables, run_id, role, kind)):
            entry["error"] = {"code": code, "detail": ""}
        outcomes[kind] = entry
    result = {"invocation": invocation, "records": outcomes, **meta}

    if _status(tables, grant, now, repaired=invocation == 2)[1]:
        # The object a repair invocation is given. Arm M must return the same content.
        errors = [
            {"submission_type": kind, **entry["error"]}
            for kind, entry in outcomes.items()
            if entry["status"] == "refused" and "error" in entry
        ]
        missing = [kind for kind, entry in outcomes.items() if entry["status"] == "missing"]
        _replace(
            folder / "in" / "repair.json",
            canonical_bytes({"errors": errors, "missing": missing}),
            0o400,
        )
    _replace(done, canonical_bytes(result))
    return _outcome(result, record, tables, grant, now, already=False)
