"""Human commands for Experiment 0005 Step 2.

    python -m tiny_capacity_lab.handoff --ledger L --checkpoints C --experiment ID COMMAND

Each command checks the ledger, takes the writer lock, verifies, runs, saves the head and
releases the lock (custody.py). The lock stays held while a confirmation is waiting, so what
was shown is what gets changed.

These rules belong to the commands, not to the library, which still permits each case:

- A grant needs an earlier freeze, and no handoff is added or replaced after one. A freeze
  needs a handoff.
- A grant is refused once the full export is over 512 KiB.
- `close` needs every record of an active stage to be accepted or to have used an attempt.
- `release` needs a reviewer grant for the review run unless --no-review-stage is given.
  Nothing records which review run belongs to which implementer run, so it is confirmed by
  typing the review run's ID, which the prompt does not show back.
- `close-experiment` refuses while a grant is issued or active. An expired grant does not
  block it, even one never closed whose records were neither submitted nor recorded missing.
- Freeze, release, revoke, void, supersede and close-experiment need a word typed at a
  terminal.

An export's folder is created 0700 and its files 0600. It is built in `<destination>.partial`
and renamed when complete. A killed export can
leave that folder, with private records in it, and the next export to the same destination is
refused. Check that no export is running, delete the folder and export again.

Nothing here authenticates a person: anyone who can run this command and reach the files can
use it.

Exit codes: 0 done, 1 records gate not passed, 2 usage, 3 refused, 4 ledger in use,
5 custody check failed, 6 not confirmed, 7 environment.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from tiny_capacity_lab.handoff import schemas
from tiny_capacity_lab.handoff.canonical import (
    canonical_bytes,
    format_time,
    new_run_id,
    parse_strict,
    parse_time,
    record_id,
)
from tiny_capacity_lab.handoff.custody import (
    CustodyError,
    Places,
    initialize,
    opened,
    read_plain_file,
)
from tiny_capacity_lab.handoff.errors import ContractError
from tiny_capacity_lab.handoff.export import KINDS, VerificationReport, build_export, write_export
from tiny_capacity_lab.handoff.files import (
    Roots,
    find_grant,
    find_record,
    ingest,
    stage,
    state_of,
    submissions,
)
from tiny_capacity_lab.handoff.ledger import (
    UNFINISHED,
    Ledger,
    LedgerInUse,
    runs_to_void,
)

GRANT_EXPORT_THRESHOLD_BYTES = 524_288

OK, GATE_FAILED, USAGE, REFUSED, IN_USE, CUSTODY, NOT_CONFIRMED, ENVIRONMENT = range(8)

Confirm = Callable[[str, dict[str, Any]], bool]


class NotConfirmed(Exception):
    pass


@dataclass
class Context:
    ledger: Ledger
    report: VerificationReport
    places: Places
    clock: Callable[[], int]
    confirm: Confirm

    def require(self, word: str, preview: dict[str, Any], command: str | None = None) -> None:
        """`word` has to be typed. Give `command` when the word is not the command's name."""
        if not self.confirm(word, preview):
            raise NotConfirmed(command or word)


def _system_clock() -> int:
    return time.time_ns() // 1_000_000


def terminal_confirm(word: str, preview: dict[str, Any]) -> bool:
    """Show what will change and require `word`, typed at a terminal.

    A preview with a `to_type` entry says what to type without showing the word.
    """
    print(json.dumps(preview, indent=2, sort_keys=True), file=sys.stderr)
    if not sys.stdin.isatty():
        print("this command needs confirmation at a terminal", file=sys.stderr)
        return False
    ask = preview.get("to_type", word)
    print(f"Type {ask} to confirm: ", end="", file=sys.stderr, flush=True)
    return sys.stdin.readline().strip() == word


# Reading


def _events(tables: dict) -> list[tuple[int, str, dict[str, Any]]]:
    return [(row[0], row[3].hex(), json.loads(row[2])) for row in tables["events"]]


def _accepted_event(tables: dict, request: str) -> dict[str, Any] | None:
    for seq, head, event in _events(tables):
        if (event["request"], event["result"]) == (request, "accepted"):
            return {"seq": seq, "head": head, "time": event["time"]}
    return None


def _export_bytes(ledger: Ledger) -> int | None:
    """The size of the full export, or None once it is over the cap."""
    try:
        return sum(len(data) for data in build_export(ledger).values())
    except ContractError as error:
        if error.code != "too_large":
            raise
        return None


def _report_usage(ledger: Ledger) -> None:
    size = _export_bytes(ledger)
    shown = "over the cap, so no export can be written" if size is None else f"{size} bytes"
    print(f"full export: {shown} (cap {schemas.MAX_EXPORT_BYTES})", file=sys.stderr)


def _records_of(tables: dict, run_id: str, role: str) -> dict[str, dict[str, Any]]:
    return {
        kind: {
            "attempts": item.attempts,
            **({"record_id": item.record_id} if item.record_id else {}),
            "accepted": item.live,
        }
        for kind, item in submissions(tables, run_id, role).items()
    }


def _grant_summary(tables: dict, grant_id: str, now: int) -> dict[str, Any]:
    grant = find_grant(tables, grant_id)
    return {
        "grant_id": grant_id,
        "run_id": grant["run_id"],
        "role": grant["content"]["role"],
        "state": state_of(tables, grant, now),
    }


def _human_file(path: str) -> dict[str, Any]:
    """A record's content from a file a person wrote."""
    data = read_plain_file(path, schemas.MAX_RECORD_BYTES)
    if len(data) > schemas.MAX_RECORD_BYTES:
        raise ContractError("too_large", "the file is over the record limit")
    return parse_strict(data)


def _predicted_id(context: Context, record_type: str, content: Any, **identity: Any) -> str:
    """The ID the ledger would give this content, to recognize a repeated command."""
    envelope = {
        "schema": f"tcl.{record_type}/1",
        "experiment_id": context.places.experiment_id,
        "parent_ids": identity.pop("parent_ids", []),
        "content": content,
        **identity,
    }
    return record_id(envelope)


# Commands


def handoff_add(context: Context, args: argparse.Namespace) -> tuple[dict, int]:
    content = _human_file(args.file)
    tables = context.ledger.snapshot()
    identifier = _predicted_id(context, "handoff", content)
    known = {row[0] for row in tables["records"]}
    if identifier in known and identifier not in {row[0] for row in tables["superseded"]}:
        return {"handoff_id": identifier, "already": True}, OK
    if _accepted_event(tables, "freeze"):
        raise ContractError("wrong_state", "no handoff is added after the freeze")
    return {"handoff_id": context.ledger.add_handoff(content), "already": False}, OK


def freeze(context: Context, args: argparse.Namespace) -> tuple[dict, int]:
    tables = context.ledger.snapshot()
    frozen = _accepted_event(tables, "freeze")
    if frozen:
        return {"seq": frozen["seq"], "head": frozen["head"], "already": True}, OK
    superseded = {row[0] for row in tables["superseded"]}
    live = [row[0] for row in tables["records"] if row[1] == "handoff" and row[0] not in superseded]
    if not live:
        raise ContractError("wrong_state", "there is no handoff to freeze")
    effect = "no handoff can be added or replaced afterwards"
    context.require("freeze", {"handoffs": live, "effect": effect})
    seq, head = context.ledger.freeze()
    print("Keep this head somewhere off this ledger's folders.", file=sys.stderr)
    return {"seq": seq, "head": head, "already": False}, OK


def grant(context: Context, args: argparse.Namespace) -> tuple[dict, int]:
    tables = context.ledger.snapshot()
    lifetime = (
        schemas.MAX_GRANT_LIFETIME_MS
        if args.lifetime_minutes is None
        else args.lifetime_minutes * 60_000
    )
    for run_id, role, grant_id, handoff_id in tables["grants"]:
        if (run_id, role) != (args.run, args.role):
            continue
        content = find_grant(tables, grant_id)["content"]
        length = parse_time(content["expires_at"]) - parse_time(content["starts_at"])
        same = (handoff_id, content["issuer"]) == (args.handoff, args.issuer)
        if not same or (args.lifetime_minutes is not None and length != lifetime):
            raise ContractError("conflict", "this role of this run already has another grant")
        return {**_grant_summary(tables, grant_id, context.clock()), "already": True}, OK
    if not _accepted_event(tables, "freeze"):
        raise ContractError("wrong_state", "freeze before issuing a grant")
    size = _export_bytes(context.ledger)
    if size is None or size > GRANT_EXPORT_THRESHOLD_BYTES:
        raise ContractError("too_large", "the full export is over the threshold for new grants")
    grant_id = context.ledger.issue_grant(
        args.run, args.role, args.handoff, args.issuer, lifetime_ms=lifetime
    )
    summary = _grant_summary(context.ledger.snapshot(), grant_id, context.clock())
    return {**summary, "already": False}, OK


def stage_command(context: Context, args: argparse.Namespace) -> tuple[dict, int]:
    roots = Roots.resolve(args.stages, args.held, context.places)
    return stage(context.ledger, roots, args.grant), OK


def ingest_command(context: Context, args: argparse.Namespace) -> tuple[dict, int]:
    roots = Roots.resolve(args.stages, args.held, context.places)
    result = ingest(context.ledger, roots, args.grant, repair=args.repair, now=context.clock())
    if result["over_stage_limit"]:
        print("warning: ingested more than 20 minutes after the grant started", file=sys.stderr)
    if result["incidents"]:
        print(
            "warning: an entry of this stage folder was refused (see incidents); "
            "a missing record may not be an ordinary omission",
            file=sys.stderr,
        )
    return result, OK if result["gate"] == "passed" else GATE_FAILED


def close(context: Context, args: argparse.Namespace) -> tuple[dict, int]:
    tables = context.ledger.snapshot()
    summary = _grant_summary(tables, args.grant, context.clock())
    if summary["state"] == "closed":
        return {**summary, "already": True}, OK
    if summary["state"] == "active":
        states = submissions(tables, summary["run_id"], summary["role"])
        if any(not item.live and not item.attempts for item in states.values()):
            raise ContractError(
                "wrong_state", "ingest first: a record is neither submitted nor recorded missing"
            )
    context.ledger.close_grant(args.grant)
    return {**summary, "state": "closed", "already": False}, OK


def revoke(context: Context, args: argparse.Namespace) -> tuple[dict, int]:
    summary = _grant_summary(context.ledger.snapshot(), args.grant, context.clock())
    if summary["state"] in ("revoked", "voided"):
        return {**summary, "already": True}, OK
    if summary["state"] != "closed":  # the ledger refuses a closed one itself
        context.require("revoke", summary)
    context.ledger.revoke_grant(args.grant)
    seq, head = context.ledger.head()
    return {**summary, "state": "revoked", "seq": seq, "head": head, "already": False}, OK


def _review_of(tables: dict, review_run: str) -> tuple[str, int]:
    """(review_status, number of findings) as a release would state them now."""
    accepted = submissions(tables, review_run, "reviewer")["review_submission"]
    superseded = {row[0] for row in tables["superseded"]}
    if not accepted.record_id or accepted.record_id in superseded:
        return "missing", 0
    _kind, record = find_record(tables, accepted.record_id)
    return "submitted", len(record["content"]["findings"])


def _review_runs(tables: dict, handoff_id: str, now: int) -> list[dict[str, Any]]:
    """Every reviewer run of one handoff, so a person can tell them apart."""
    released = {row[1]: row[0] for row in tables["releases"]}
    runs = []
    for run_id, role, grant_id, used in tables["grants"]:
        if (role, used) != ("reviewer", handoff_id):
            continue
        grant = find_grant(tables, grant_id)
        status, count = _review_of(tables, run_id)
        runs.append(
            {
                "review_run_id": run_id,
                "state": state_of(tables, grant, now),
                "starts_at": grant["content"]["starts_at"],
                "review_status": status,
                "findings": count,
                **({"released_to": released[run_id]} if run_id in released else {}),
            }
        )
    return runs


def release(context: Context, args: argparse.Namespace) -> tuple[dict, int]:
    ledger = context.ledger
    tables = ledger.snapshot()
    superseded = {row[0] for row in tables["superseded"]}
    for implementer_run, review_run, handoff_id, identifier in tables["releases"]:
        wanted = (args.implementer_run, args.review_run, args.handoff)
        if (implementer_run, review_run, handoff_id) == wanted and identifier not in superseded:
            return {"release_id": identifier, "already": True}, OK
    reviewed = any(row[:2] == (args.review_run, "reviewer") for row in tables["grants"])
    if not reviewed and not args.no_review_stage:
        raise ContractError(
            "wrong_state",
            "the review run has no reviewer grant; check it, or pass --no-review-stage",
        )
    status, count = _review_of(tables, args.review_run)
    preview = {
        "implementer_run_id": args.implementer_run,
        "handoff_id": args.handoff,
        "review_status": status,
        "findings": count,
        "reviewer_runs_of_this_handoff": _review_runs(tables, args.handoff, context.clock()),
        # Nothing in the ledger pairs the two runs, so the person has to name the review run
        # again, from their own record of the pairing.
        "to_type": "the ID of the review run that this implementer run is meant to get",
        **({} if reviewed else {"note": "the named review run has no reviewer grant"}),
    }
    context.require(args.review_run, preview, command="release")
    identifier = ledger.release(args.review_run, args.implementer_run, args.handoff)
    return {
        "release_id": identifier,
        "review_status": status,
        "findings": count,
        "already": False,
    }, OK


def supersede(context: Context, args: argparse.Namespace) -> tuple[dict, int]:
    """`void` and `supersede`: the second carries a replacement."""
    tables = context.ledger.snapshot()
    record_type, target = find_record(tables, args.id)
    replacement = _human_file(args.replacement) if args.replacement else None
    for old_id, supersession_id, replacement_id in tables["superseded"]:
        if old_id != args.id:
            continue
        _kind, previous = find_record(tables, supersession_id)
        same = (previous["content"]["actor"], previous["content"]["reason"]) == (
            args.actor,
            args.reason,
        )
        if replacement is None:
            same = same and replacement_id is None
        else:
            same = same and replacement_id is not None
            same = same and find_record(tables, replacement_id)[1]["content"] == replacement
        if not same:
            raise ContractError("conflict", "the record was already superseded")
        return {"supersession_id": supersession_id, "already": True}, OK

    if replacement is not None and record_type == "handoff":
        if _accepted_event(tables, "freeze"):
            raise ContractError("wrong_state", "no handoff is replaced after the freeze")
    affected = runs_to_void(
        record_type,
        target,
        [(row[0], row[1], row[3]) for row in tables["grants"]],
        [row[:3] for row in tables["releases"]],
    )
    preview: dict[str, Any] = {
        "superseded_id": args.id,
        "type": record_type,
        "replaced": replacement is not None,
        "runs_that_may_be_voided": [
            {"run_id": run_id, "role": role, "only_if_unfinished": unfinished}
            for run_id, role, unfinished in affected
        ],
    }
    if record_type == "release":
        preview["note"] = "its review run can never be released again"
    context.require("supersede" if replacement is not None else "void", preview)
    identifier = context.ledger.supersede(args.id, args.actor, args.reason, replacement=replacement)
    return {"supersession_id": identifier, "already": False}, OK


def receipt(context: Context, args: argparse.Namespace) -> tuple[dict, int]:
    identifier = context.ledger.recover_receipt(args.run, args.role, args.type)
    return {"record_id": identifier}, OK


def status(context: Context, args: argparse.Namespace) -> tuple[dict, int]:
    tables = context.ledger.snapshot()
    now = context.clock()
    superseded = {row[0] for row in tables["superseded"]}
    seq, head = context.ledger.head()
    grants = []
    for run_id, role, grant_id, _handoff_id in tables["grants"]:
        summary = _grant_summary(tables, grant_id, now)
        started = parse_time(find_grant(tables, grant_id)["content"]["starts_at"])
        if summary["state"] in UNFINISHED:
            summary["elapsed_ms"] = max(0, now - started)
        grants.append({**summary, "records": _records_of(tables, run_id, role)})
    size = _export_bytes(context.ledger)
    return {
        "experiment_id": context.places.experiment_id,
        "time": format_time(now),
        "head": {"seq": seq, "head": head},
        "frozen": bool(_accepted_event(tables, "freeze")),
        "closed": bool(tables["closed"]),
        "handoffs": [
            {"handoff_id": row[0], "superseded": row[0] in superseded}
            for row in tables["records"]
            if row[1] == "handoff"
        ],
        "grants": grants,
        "releases": [
            {
                "release_id": identifier,
                "implementer_run_id": implementer_run,
                "review_run_id": review_run,
                "superseded": identifier in superseded,
            }
            for implementer_run, review_run, _handoff, identifier in tables["releases"]
        ],
        "export_bytes": "over the cap" if size is None else size,
    }, OK


def verify_command(context: Context, args: argparse.Namespace) -> tuple[dict, int]:
    # Reaching here means the checks in `opened` passed.
    seq, head = context.ledger.head()
    states = list(context.report.evidence.values())
    return {
        "ok": True,
        "head": {"seq": seq, "head": head},
        "evidence": {name: states.count(name) for name in ("verified", "unverified", "failed")},
        "evidence_note": "references hold a SHA-256 only; no evidence bytes are retained",
    }, OK


@contextmanager
def _private_files() -> Iterator[None]:
    """Create files as 0600 and folders as 0700, whatever the caller's umask allows.

    The umask belongs to the whole process, which is fine for one command at a time.
    """
    previous = os.umask(0o077)
    try:
        yield
    finally:
        os.umask(previous)


def export(context: Context, args: argparse.Namespace) -> tuple[dict, int]:
    with _private_files():
        path = write_export(context.ledger, args.destination, args.kind)
    seq, head = context.ledger.head()
    return {"exported": str(path), "kind": args.kind, "head": {"seq": seq, "head": head}}, OK


def close_experiment(context: Context, args: argparse.Namespace) -> tuple[dict, int]:
    tables = context.ledger.snapshot()
    closed = _accepted_event(tables, "close_experiment")
    if closed:
        return {"seq": closed["seq"], "head": closed["head"], "already": True}, OK
    now = context.clock()
    unfinished = [
        row[2]
        for row in tables["grants"]
        if state_of(tables, find_grant(tables, row[2]), now) in UNFINISHED
    ]
    if unfinished:
        raise ContractError("wrong_state", "close or revoke every unfinished grant first")
    effect = "no record is ever added again; refused calls and receipt lookups are still logged"
    context.require("close-experiment", {"effect": effect})
    seq, head = context.ledger.close_experiment()
    print("Keep this head somewhere off this ledger's folders.", file=sys.stderr)
    return {"seq": seq, "head": head, "already": False}, OK


# Entry point


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m tiny_capacity_lab.handoff",
        description="Human commands for Experiment 0005. See the module text for the rules.",
        allow_abbrev=False,
    )
    parser.add_argument("--ledger", help="the SQLite ledger, outside any git work tree")
    parser.add_argument("--checkpoints", help="the saved heads, outside the ledger's directory")
    parser.add_argument("--experiment", help="the experiment ID of this ledger")
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name: str, handler: Callable | None, summary: str) -> argparse.ArgumentParser:
        command = commands.add_parser(name, help=summary, allow_abbrev=False)
        command.set_defaults(handler=handler)
        return command

    add("init", None, "create the ledger and its checkpoint file")
    add("run-id", None, "print a new random run ID")

    handoff = add("handoff", None, "add a handoff")
    actions = handoff.add_subparsers(dest="action", required=True)
    addition = actions.add_parser("add", help="add a handoff from a JSON file", allow_abbrev=False)
    addition.add_argument("file")
    addition.set_defaults(handler=handoff_add)

    add("freeze", freeze, "record the freeze; no handoff is added afterwards")

    command = add("grant", grant, "issue the only grant of one role in one run")
    command.add_argument("role", choices=schemas.ROLES)
    command.add_argument("--run", required=True)
    command.add_argument("--handoff", required=True)
    command.add_argument("--issuer", required=True)
    command.add_argument("--lifetime-minutes", type=int)

    for name, handler, summary in (
        ("stage", stage_command, "write a grant's views into a new stage folder"),
        ("ingest", ingest_command, "submit the record files of a stage"),
    ):
        command = add(name, handler, summary)
        command.add_argument("grant")
        command.add_argument("--stages", required=True, help="folder that holds stage folders")
        command.add_argument("--held", required=True, help="private folder for taken files")
        if name == "ingest":
            command.add_argument("--repair", action="store_true", help="the one repair ingest")

    add("close", close, "end a grant because its stage ended").add_argument("grant")
    add("revoke", revoke, "end a grant after a breach or exposure").add_argument("grant")

    command = add("release", release, "release a review's findings to an implementer run")
    command.add_argument("--review-run", required=True)
    command.add_argument("--implementer-run", required=True)
    command.add_argument("--handoff", required=True)
    command.add_argument("--no-review-stage", action="store_true")

    for name, summary in (
        ("void", "void a record"),
        ("supersede", "replace a handoff, evidence reference or provenance record"),
    ):
        command = add(name, supersede, summary)
        command.add_argument("id")
        command.add_argument("--actor", required=True)
        command.add_argument("--reason", required=True, help="exported with the ledger")
        if name == "supersede":
            command.add_argument("--with", dest="replacement", required=True, metavar="FILE")
        else:
            command.set_defaults(replacement=None)

    command = add("receipt", receipt, "show the ID of an accepted submission")
    command.add_argument("--run", required=True)
    command.add_argument("--role", required=True, choices=schemas.ROLES)
    command.add_argument("--type", required=True, choices=tuple(schemas.SUBMISSION_TYPES))

    add("status", status, "show the state without adding an event")
    add("verify", verify_command, "verify the ledger against its checkpoints")
    command = add("export", export, "verify, then write an export to a new folder")
    command.add_argument("destination")
    command.add_argument("--kind", choices=KINDS, default="full")
    add("close-experiment", close_experiment, "close the experiment for good")
    return parser


def _emit(result: dict[str, Any]) -> None:
    print(json.dumps(result, indent=2, sort_keys=True))


def _fail(code: str, detail: str) -> None:
    error = {"error": {"code": code, "detail": detail}}
    print(canonical_bytes(error).decode("utf-8"), file=sys.stderr)


def main(
    argv: list[str] | None = None,
    *,
    clock: Callable[[], int] = _system_clock,
    confirm: Confirm = terminal_confirm,
) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "run-id":
            _emit({"run_id": new_run_id()})
            return OK
        missing = [
            f"--{name}"
            for name in ("ledger", "checkpoints", "experiment")
            if getattr(args, name) is None
        ]
        if missing:
            parser.error(f"{args.command} needs {', '.join(missing)}")
        places = Places.resolve(args.ledger, args.checkpoints, args.experiment)
        if args.command == "init":
            initialize(places, clock=clock)
            _emit({"ledger": str(places.ledger), "checkpoints": str(places.checkpoints)})
            return OK
        with opened(places, args.command, clock=clock) as (ledger, report):
            try:
                result, code = args.handler(Context(ledger, report, places, clock, confirm), args)
            finally:
                _report_usage(ledger)
        _emit(result)
        return code
    except ContractError as error:
        _fail(error.code, error.detail)
        return REFUSED
    except LedgerInUse as error:
        _fail("ledger_in_use", str(error))
        return IN_USE
    except CustodyError as error:
        print(json.dumps({"ok": False, "problems": list(error.problems)}), file=sys.stderr)
        return CUSTODY
    except NotConfirmed as error:
        _fail("not_confirmed", f"{error} was not confirmed; nothing was changed")
        return NOT_CONFIRMED
    except (OSError, ValueError, sqlite3.Error) as error:
        _fail("environment", f"{type(error).__name__}: {error}")
        return ENVIRONMENT
