"""Append-only SQLite ledger for Experiment 0005 Step 1.

One ledger file holds one experiment. There are no tokens, transports or models here: an
agent operation names a grant ID. A grant ID is a content hash and not a credential, so
nothing that serves untrusted callers may rely on it (tokens arrive in Step 3).

Every request runs in one `BEGIN IMMEDIATE` transaction. An accepted request commits its
records and one event. A refused request commits its event, and its attempt count where
one applies, and no records. All tables refuse UPDATE and DELETE.

Check order for an agent submission. The first failing check gives the error:

1. The grant exists (`not_found`).
2. The grant allows the operation (`forbidden_role`). Every later refusal uses one of the
   key's two attempts.
3. The grant is active (`wrong_state` before it starts; `expired` once it is past its time,
   closed, revoked or voided, or the experiment is closed).
4. No submission is accepted yet for the key. If one is, the same canonical payload
   returns its ID and writes nothing, and anything else is `conflict`.
5. An attempt is left (`attempts_exhausted`).
6. Raw size (`too_large`), then strict parsing (`invalid_schema`).
7. Schema, field by field (`invalid_schema` or `too_large`, whichever is met first).
8. Agreement with the ledger: a review's handoff ID (`not_found`), an acknowledgment's
   view hash and a disposition set's findings (`invalid_schema`), and the release a
   disposition set answers (`wrong_state`).
9. Stored record size (`too_large`).

Reads follow checks 1 to 3, and a reviewer whose review is accepted can no longer read the
handoff (`wrong_state`). `record_missing` checks that the experiment is open
(`wrong_state`), then 1, the role's right to submit the type, and 3.

Deliberate differences from the Step 0 plan's wording:

- Raw size and parsing are evaluated before check 4, to compare canonical hashes, though
  their errors wait for check 6. After acceptance, an unreadable or oversized resend is
  therefore a `conflict`, and oversized input is never parsed.
- Check 8 is not in the plan's list. It runs after the schema and before record size.
- `record_missing` needs an active grant, so it must run before the stage is closed. Its
  event is named `record_missing_<type>`, so the history says which attempt was used.
- The 20-minute stage limit is not enforced: Step 1 runs no invocations.
- Views also name the stage and baseline commit, and `get_status` gives states, not counts.
- No evidence bytes are retained. Only their SHA-256 is stored, and `verify` takes a
  reader hook. The private supervisor store is deferred to a later, separately approved
  step; preflight part 1 needs it.
"""

from __future__ import annotations

import fcntl
import json
import os
import sqlite3
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeVar

from tiny_capacity_lab.handoff import schemas
from tiny_capacity_lab.handoff.canonical import (
    canonical_bytes,
    chain_hash,
    format_time,
    parse_strict,
    parse_time,
    record_id,
    sha256_hex,
)
from tiny_capacity_lab.handoff.errors import ContractError

MAX_ATTEMPTS = 2  # a first attempt and one repair
REPLACEABLE_TYPES = ("handoff", "evidence_ref", "provenance")

_TABLES = {
    "meta": "key TEXT PRIMARY KEY, value TEXT NOT NULL",
    "records": "id TEXT PRIMARY KEY, type TEXT NOT NULL, run_id TEXT, body BLOB NOT NULL",
    "events": (
        "seq INTEGER PRIMARY KEY, time_ms INTEGER NOT NULL, body BLOB NOT NULL, "
        "hash BLOB NOT NULL"
    ),
    "accepted": (
        "run_id TEXT NOT NULL, role TEXT NOT NULL, submission_type TEXT NOT NULL, "
        "record_id TEXT NOT NULL UNIQUE, payload_sha256 TEXT NOT NULL, "
        "PRIMARY KEY (run_id, role, submission_type)"
    ),
    "attempts": (
        "run_id TEXT NOT NULL, role TEXT NOT NULL, submission_type TEXT NOT NULL, "
        f"n INTEGER NOT NULL CHECK (n BETWEEN 1 AND {MAX_ATTEMPTS}), "
        "PRIMARY KEY (run_id, role, submission_type, n)"
    ),
    "grants": (
        "run_id TEXT NOT NULL, role TEXT NOT NULL, grant_id TEXT NOT NULL UNIQUE, "
        "handoff_id TEXT NOT NULL, PRIMARY KEY (run_id, role)"
    ),
    "grant_ends": (
        "grant_id TEXT PRIMARY KEY, state TEXT NOT NULL CHECK (state IN ('closed', 'revoked'))"
    ),
    "releases": (
        "implementer_run_id TEXT PRIMARY KEY, review_run_id TEXT NOT NULL UNIQUE, "
        "handoff_id TEXT NOT NULL, record_id TEXT NOT NULL UNIQUE"
    ),
    "superseded": (
        "old_id TEXT PRIMARY KEY, supersession_id TEXT NOT NULL UNIQUE, replacement_id TEXT"
    ),
    "voided_runs": "run_id TEXT NOT NULL, role TEXT NOT NULL, PRIMARY KEY (run_id, role)",
    "closed": "one INTEGER PRIMARY KEY CHECK (one = 1)",
}

UNFINISHED = ("issued", "active")

T = TypeVar("T")


class LedgerInUse(RuntimeError):
    """Another writer holds the ledger."""


def outside_work_tree(path: str | os.PathLike[str]) -> Path:
    """Resolve `path` and refuse one inside a git work tree, which could be committed."""
    resolved = Path(path).resolve()
    if any((parent / ".git").exists() for parent in resolved.parents):
        raise ValueError("private experiment files must live outside any git work tree")
    return resolved


def grant_state(
    content: dict[str, Any],
    now: int,
    *,
    voided: bool,
    ended: str | None,
    experiment_closed: bool,
) -> str:
    """issued, active, closed, expired, revoked or voided. Nothing returns to active."""
    if voided:
        return "voided"
    if ended:
        return ended
    if experiment_closed:
        return "closed"
    if now >= parse_time(content["expires_at"]):
        return "expired"
    if now < parse_time(content["starts_at"]):
        return "issued"
    return "active"


def runs_to_void(
    record_type: str,
    target: dict[str, Any],
    grants: list[tuple[str, str, str]],
    releases: list[tuple[str, str, str]],
) -> list[tuple[str, str, bool]]:
    """(run_id, role, only_if_unfinished) for what superseding `target` voids.

    `grants` holds (run_id, role, handoff_id) and `releases` holds
    (implementer_run_id, review_run_id, handoff_id). The writer and `verify` share this.
    """
    run_id = target.get("run_id")
    if record_type == "handoff":
        # Every run that used the handoff, finished or not.
        used = {(run, role) for run, role, handoff in grants if handoff == target["id"]}
        used |= {(run, "implementer") for run, _, handoff in releases if handoff == target["id"]}
        return [(run, role, False) for run, role in sorted(used)]
    if record_type == "run_grant":
        return [(run_id, target["content"]["role"], False)]
    if record_type == "review_submission":
        later = [(run, "implementer", True) for run, review, _ in releases if review == run_id]
        return [(run_id, "reviewer", True), *later]
    if record_type in ("release", "acknowledgment", "disposition_set"):
        return [(run_id, "implementer", True)]
    return []


def _system_clock() -> int:
    return time.time_ns() // 1_000_000


class _Request:
    """State of one request inside its transaction."""

    def __init__(self, db: sqlite3.Connection, now: int) -> None:
        self.db = db
        self.now = now
        self.run_id: str | None = None
        self.role: str | None = None
        self.attempt_key: tuple[str, str, str] | None = None
        self.record_ids: list[str] = []
        self.log = True
        self.head: tuple[int, str] | None = None

    def one(self, sql: str, *parameters: Any) -> tuple[Any, ...] | None:
        return self.db.execute(sql, parameters).fetchone()


class Ledger:
    """The writer of one experiment's ledger. Threads may share an instance."""

    def __init__(
        self,
        path: str | os.PathLike[str],
        experiment_id: str,
        *,
        clock: Callable[[], int] = _system_clock,
        create: bool = True,
    ) -> None:
        """`clock` returns epoch milliseconds. Ledger time never runs backwards.

        With `create=False` the ledger and its lock file must already exist. Opening takes
        the writer lock and does nothing else: no file is made, no table or trigger is added
        and the stored experiment is not checked, so the caller checks the ledger before
        using it. A missing lock file raises FileNotFoundError.
        """
        schemas.EXPERIMENT_ID(experiment_id, "experiment_id")
        self.path = outside_work_tree(path)
        self.experiment_id = experiment_id
        self._clock = clock
        self._create = create
        flags = os.O_RDWR | (os.O_CREAT if create else 0)
        self._lock = os.open(f"{self.path}.lock", flags, 0o600)
        try:
            try:
                fcntl.flock(self._lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise LedgerInUse("the ledger already has a writer") from error
            if create:
                self._initialize()
        except BaseException:
            os.close(self._lock)
            raise

    def close(self) -> None:
        """Release the writer lock. This does not close the experiment."""
        if self._lock >= 0:
            os.close(self._lock)
            self._lock = -1

    def __enter__(self) -> Ledger:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    # Storage

    def _connect(self) -> sqlite3.Connection:
        if self._lock < 0:
            raise RuntimeError("the ledger is closed")
        # mode=rw never creates a file.
        target = self.path if self._create else f"{self.path.as_uri()}?mode=rw"
        db = sqlite3.connect(target, uri=not self._create, timeout=30, isolation_level=None)
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA recursive_triggers=ON")
        return db

    def _initialize(self) -> None:
        os.close(os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600))
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            for table, columns in _TABLES.items():
                db.execute(f"CREATE TABLE IF NOT EXISTS {table} ({columns})")
                for verb in ("UPDATE", "DELETE"):
                    db.execute(
                        f"CREATE TRIGGER IF NOT EXISTS {table}_no_{verb.lower()} "
                        f"BEFORE {verb} ON {table} "
                        "BEGIN SELECT RAISE(ABORT, 'the ledger is append-only'); END"
                    )
            for key, value in (("ledger_schema", "1"), ("experiment_id", self.experiment_id)):
                stored = db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
                if stored is None:
                    db.execute("INSERT INTO meta VALUES (?, ?)", (key, value))
                elif stored[0] != value:
                    raise ValueError(f"ledger {key} does not match")
            db.execute("COMMIT")
        finally:
            db.close()

    def _transact(self, name: str, operation: Callable[[_Request], T]) -> tuple[T, _Request]:
        db = self._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            last = db.execute("SELECT time_ms FROM events ORDER BY seq DESC LIMIT 1").fetchone()
            request = _Request(db, max(self._clock(), last[0] if last else 0))
            db.execute("SAVEPOINT operation")
            try:
                result = operation(request)
            except ContractError as error:
                db.execute("ROLLBACK TO operation")
                request.record_ids = []
                if request.attempt_key:
                    self._use_attempt(request)
                self._append_event(request, name, error.code)
                db.execute("COMMIT")
                raise
            if request.log:
                self._append_event(request, name, "accepted")
            db.execute("COMMIT")
            return result, request
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()

    def _append_event(self, request: _Request, name: str, result: str) -> None:
        last = request.one("SELECT seq, hash FROM events ORDER BY seq DESC LIMIT 1")
        seq, previous = (last[0] + 1, last[1]) if last else (1, bytes(32))
        event: dict[str, Any] = {
            "schema": "tcl.event/1",
            "seq": seq,
            "time": format_time(request.now),
            "request": name,
            "result": result,
            "record_ids": request.record_ids,
        }
        if request.run_id:
            event["run_id"] = request.run_id
        if request.role:
            event["role"] = request.role
        schemas.event(event, "event")
        body = canonical_bytes(event)
        digest = chain_hash(previous, body)
        request.db.execute(
            "INSERT INTO events VALUES (?, ?, ?, ?)", (seq, request.now, body, digest)
        )
        request.head = (seq, digest.hex())

    def _store(
        self,
        request: _Request,
        record_type: str,
        content: dict[str, Any],
        *,
        run_id: str | None = None,
        parent_ids: list[str] | None = None,
        position: int | None = None,
        supersedes_id: str | None = None,
    ) -> str:
        """Validate and insert one record. Storing an identical record again is a no-op."""
        schemas.RECORDS[record_type](content, record_type)
        envelope: dict[str, Any] = {
            "schema": f"tcl.{record_type}/1",
            "experiment_id": self.experiment_id,
            "parent_ids": parent_ids or [],
            "content": content,
        }
        if run_id is not None:
            envelope["run_id"] = run_id
        if position is not None:
            envelope["position"] = position
        if supersedes_id is not None:
            envelope["supersedes_id"] = supersedes_id
        identifier = record_id(envelope)
        body = canonical_bytes({"id": identifier, **envelope})
        if len(body) > schemas.MAX_RECORD_BYTES:
            raise ContractError("too_large", f"{record_type}: record is over the limit")
        if request.one("SELECT 1 FROM records WHERE id = ?", identifier):
            if request.one("SELECT 1 FROM superseded WHERE old_id = ?", identifier):
                raise ContractError("conflict", f"{record_type}: identical record was superseded")
            request.log = False
        else:
            request.db.execute(
                "INSERT INTO records VALUES (?, ?, ?, ?)",
                (identifier, record_type, run_id, body),
            )
            request.record_ids.append(identifier)
        return identifier

    def _record(
        self, request: _Request, identifier: object, record_type: str | None = None
    ) -> dict[str, Any]:
        row = None
        if isinstance(identifier, str) and identifier.isascii():
            row = request.one("SELECT type, body FROM records WHERE id = ?", identifier)
        if row is None or (record_type is not None and row[0] != record_type):
            raise ContractError("not_found", record_type or "record")
        return json.loads(row[1])

    # State

    def _require_open(self, request: _Request) -> None:
        if request.one("SELECT 1 FROM closed"):
            raise ContractError("wrong_state", "the experiment is closed")

    def _superseded(self, request: _Request, identifier: str) -> bool:
        return bool(request.one("SELECT 1 FROM superseded WHERE old_id = ?", identifier))

    def _voided(self, request: _Request, run_id: str, role: str) -> bool:
        return bool(
            request.one("SELECT 1 FROM voided_runs WHERE run_id = ? AND role = ?", run_id, role)
        )

    def _grant_state(self, request: _Request, grant: dict[str, Any]) -> str:
        ended = request.one("SELECT state FROM grant_ends WHERE grant_id = ?", grant["id"])
        return grant_state(
            grant["content"],
            request.now,
            voided=self._voided(request, grant["run_id"], grant["content"]["role"]),
            ended=ended[0] if ended else None,
            experiment_closed=bool(request.one("SELECT 1 FROM closed")),
        )

    def _require_active(self, request: _Request, grant: dict[str, Any]) -> None:
        state = self._grant_state(request, grant)
        if state == "issued":
            raise ContractError("wrong_state", "the grant has not started")
        if state != "active":
            raise ContractError("expired", "the grant is not active")

    def _released(self, request: _Request, run_id: str) -> dict[str, Any]:
        row = request.one(
            "SELECT record_id FROM releases WHERE implementer_run_id = ?", run_id
        )
        if row is None:
            raise ContractError("wrong_state", "nothing was released to this run")
        return self._record(request, row[0], "release")

    def _attempts(self, request: _Request, key: tuple[str, str, str]) -> int:
        return request.one(
            "SELECT COUNT(*) FROM attempts "
            "WHERE run_id = ? AND role = ? AND submission_type = ?",
            *key,
        )[0]

    def _use_attempt(self, request: _Request) -> None:
        used = self._attempts(request, request.attempt_key)
        if used < MAX_ATTEMPTS:
            request.db.execute(
                "INSERT INTO attempts VALUES (?, ?, ?, ?)", (*request.attempt_key, used + 1)
            )

    def _accepted(self, request: _Request, key: tuple[str, str, str]) -> tuple[str, str] | None:
        return request.one(
            "SELECT record_id, payload_sha256 FROM accepted "
            "WHERE run_id = ? AND role = ? AND submission_type = ?",
            *key,
        )

    # Human and supervisor operations

    def add_handoff(self, content: dict[str, Any]) -> str:
        def operation(request: _Request) -> str:
            self._require_open(request)
            return self._store(request, "handoff", content)

        return self._transact("add_handoff", operation)[0]

    def issue_grant(
        self,
        run_id: str,
        role: str,
        handoff_id: str,
        issuer: str,
        *,
        lifetime_ms: int = schemas.MAX_GRANT_LIFETIME_MS,
        starts_at_ms: int | None = None,
        operations: list[str] | None = None,
    ) -> str:
        """Issue the only grant of one role in one run. It is never reissued."""

        def operation(request: _Request) -> str:
            self._require_open(request)
            schemas.RUN_ID(run_id, "run_id")
            schemas.one_of(*schemas.ROLES)(role, "role")
            schemas.integer(1, schemas.MAX_GRANT_LIFETIME_MS)(lifetime_ms, "lifetime_ms")
            request.run_id, request.role = run_id, role
            handoff = self._record(request, handoff_id, "handoff")
            if self._superseded(request, handoff_id):
                raise ContractError("wrong_state", "the handoff was superseded")
            if request.one("SELECT 1 FROM grants WHERE run_id = ? AND role = ?", run_id, role):
                raise ContractError("conflict", "this role of this run already has a grant")
            if self._voided(request, run_id, role):
                raise ContractError("wrong_state", "the run was voided")
            parents = [handoff_id]
            if role == "implementer":
                released = request.one(
                    "SELECT record_id, handoff_id FROM releases WHERE implementer_run_id = ?",
                    run_id,
                )
                if released is None or released[1] != handoff_id:
                    raise ContractError("wrong_state", "nothing was released to this run")
                parents.append(released[0])
            elif request.one("SELECT 1 FROM releases WHERE review_run_id = ?", run_id):
                raise ContractError("wrong_state", "this review run was already released")
            allowed = schemas.ROLE_OPERATIONS[role]
            chosen = list(allowed) if operations is None else operations
            if any(name not in allowed for name in chosen):
                raise ContractError("forbidden_role", "operation is not allowed for this role")
            starts = request.now if starts_at_ms is None else starts_at_ms
            content = {
                "role": role,
                "handoff_id": handoff_id,
                "view_hash": sha256_hex(_view(handoff, role)),
                "operations": chosen,
                "starts_at": format_time(starts),
                "expires_at": format_time(starts + lifetime_ms),
                "issuer": issuer,
            }
            identifier = self._store(
                request, "run_grant", content, run_id=run_id, parent_ids=parents
            )
            request.db.execute(
                "INSERT INTO grants VALUES (?, ?, ?, ?)", (run_id, role, identifier, handoff_id)
            )
            return identifier

        return self._transact("issue_grant", operation)[0]

    def _end_grant(self, name: str, state: str, grant_id: str) -> None:
        def operation(request: _Request) -> None:
            self._require_open(request)
            grant = self._record(request, grant_id, "run_grant")
            request.run_id, request.role = grant["run_id"], grant["content"]["role"]
            if self._grant_state(request, grant) in ("closed", "revoked", "voided"):
                raise ContractError("wrong_state", "the grant already ended")
            request.db.execute("INSERT INTO grant_ends VALUES (?, ?)", (grant_id, state))
            request.record_ids = [grant_id]

        self._transact(name, operation)

    def close_grant(self, grant_id: str) -> None:
        """End a grant because its stage ended."""
        self._end_grant("close_grant", "closed", grant_id)

    def revoke_grant(self, grant_id: str) -> None:
        """End a grant after an isolation breach or suspected exposure."""
        self._end_grant("revoke_grant", "revoked", grant_id)

    def release(self, review_run_id: str, implementer_run_id: str, handoff_id: str) -> str:
        """Release every finding of the accepted review, unedited, or record it as missing."""

        def operation(request: _Request) -> str:
            self._require_open(request)
            schemas.RUN_ID(review_run_id, "review_run_id")
            schemas.RUN_ID(implementer_run_id, "implementer_run_id")
            request.run_id, request.role = implementer_run_id, "implementer"
            self._record(request, handoff_id, "handoff")
            existing = request.one(
                "SELECT review_run_id, handoff_id, record_id FROM releases "
                "WHERE implementer_run_id = ?",
                implementer_run_id,
            )
            if existing:
                if existing[:2] != (review_run_id, handoff_id):
                    raise ContractError("conflict", "the run already has another release")
                if self._superseded(request, existing[2]):
                    raise ContractError("conflict", "identical release was superseded")
                request.log = False
                return existing[2]
            if request.one("SELECT 1 FROM releases WHERE review_run_id = ?", review_run_id):
                raise ContractError("conflict", "the review run was already released")
            if self._superseded(request, handoff_id):
                raise ContractError("wrong_state", "the handoff was superseded")
            if self._voided(request, implementer_run_id, "implementer"):
                raise ContractError("wrong_state", "the run was voided")

            # The review status must be final before it is stated.
            review_grant = request.one(
                "SELECT grant_id, handoff_id FROM grants WHERE run_id = ? AND role = 'reviewer'",
                review_run_id,
            )
            if review_grant:
                if review_grant[1] != handoff_id:
                    raise ContractError("wrong_state", "the review used another handoff")
                grant = self._record(request, review_grant[0], "run_grant")
                if self._grant_state(request, grant) in UNFINISHED:
                    raise ContractError("wrong_state", "the review stage has not ended")

            status, finding_ids, parents = "missing", [], [handoff_id]
            accepted = self._accepted(request, (review_run_id, "reviewer", "review_submission"))
            if accepted and not self._superseded(request, accepted[0]):
                status = "submitted"
                parents.append(accepted[0])
                finding_ids = [item["id"] for item in self._findings_of(request, accepted[0])]
            content = {
                "review_run_id": review_run_id,
                "review_status": status,
                "finding_ids": finding_ids,
            }
            identifier = self._store(
                request, "release", content, run_id=implementer_run_id, parent_ids=parents
            )
            request.db.execute(
                "INSERT INTO releases VALUES (?, ?, ?, ?)",
                (implementer_run_id, review_run_id, handoff_id, identifier),
            )
            return identifier

        return self._transact("release", operation)[0]

    def _findings_of(self, request: _Request, submission_id: str) -> list[dict[str, Any]]:
        submission = self._record(request, submission_id, "review_submission")
        rows = request.db.execute(
            "SELECT body FROM records WHERE type = 'finding' AND run_id = ?",
            (submission["run_id"],),
        )
        findings = [json.loads(row[0]) for row in rows]
        return sorted(
            (item for item in findings if item["parent_ids"] == [submission_id]),
            key=lambda item: item["position"],
        )

    def add_evidence_ref(
        self, kind: str, label: str, data: bytes, *, run_id: str | None = None
    ) -> str:
        """Store the SHA-256 of `data`. Step 1 retains no evidence bytes anywhere."""

        def operation(request: _Request) -> str:
            self._require_open(request)
            if run_id is not None:
                schemas.RUN_ID(run_id, "run_id")
                request.run_id = run_id
            content = {"kind": kind, "label": label, "sha256": sha256_hex(data)}
            return self._store(request, "evidence_ref", content, run_id=run_id)

        return self._transact("add_evidence_ref", operation)[0]

    def add_provenance(self, run_id: str, role: str, fields: dict[str, Any]) -> str:
        def operation(request: _Request) -> str:
            self._require_open(request)
            schemas.RUN_ID(run_id, "run_id")
            content = {"role": role, "fields": fields}
            identifier = self._store(request, "provenance", content, run_id=run_id)
            request.run_id, request.role = run_id, role
            return identifier

        return self._transact("add_provenance", operation)[0]

    def record_missing(self, grant_id: str, submission_type: str) -> bool:
        """Record that a type was still missing when the first invocation ended.

        It needs an active grant and uses the first attempt only if no call used one.
        Returns whether it did.
        """

        def operation(request: _Request) -> bool:
            self._require_open(request)
            grant = self._record(request, grant_id, "run_grant")
            role = grant["content"]["role"]
            request.run_id, request.role = grant["run_id"], role
            schemas.one_of(*schemas.SUBMISSION_TYPES)(submission_type, "submission_type")
            if schemas.SUBMISSION_TYPES[submission_type][0] != role:
                raise ContractError("forbidden_role", "this role does not submit that type")
            self._require_active(request, grant)
            request.record_ids = [grant_id]
            key = (grant["run_id"], role, submission_type)
            if self._accepted(request, key) or self._attempts(request, key):
                return False
            request.attempt_key = key
            self._use_attempt(request)
            request.attempt_key = None
            return True

        name = "record_missing"
        if isinstance(submission_type, str) and submission_type in schemas.SUBMISSION_TYPES:
            name = f"record_missing_{submission_type}"
        return self._transact(name, operation)[0]

    def recover_receipt(self, run_id: str, role: str, submission_type: str) -> str:
        """Return the ID of an accepted submission to a person, without reviving a grant."""

        def operation(request: _Request) -> str:
            schemas.RUN_ID(run_id, "run_id")
            schemas.one_of(*schemas.ROLES)(role, "role")
            request.run_id, request.role = run_id, role
            schemas.one_of(*schemas.SUBMISSION_TYPES)(submission_type, "submission_type")
            accepted = self._accepted(request, (run_id, role, submission_type))
            if accepted is None:
                raise ContractError("not_found", "no accepted submission")
            request.record_ids = [accepted[0]]
            return accepted[0]

        return self._transact("recover_receipt", operation)[0]

    def supersede(
        self,
        identifier: str,
        actor: str,
        reason: str,
        *,
        replacement: dict[str, Any] | None = None,
    ) -> str:
        """Replace or void a record. Returns the supersession ID. Nothing is rewritten."""

        def operation(request: _Request) -> str:
            self._require_open(request)
            target = self._record(request, identifier)
            record_type = target["schema"].removeprefix("tcl.").removesuffix("/1")
            run_id = target.get("run_id")
            request.run_id = run_id
            if record_type in ("supersession", "finding"):
                # A finding goes only with its whole submission, so none is picked off.
                raise ContractError("wrong_state", "this record cannot be superseded itself")
            if self._superseded(request, identifier):
                raise ContractError("conflict", "the record was already superseded")
            content: dict[str, Any] = {
                "superseded_id": identifier,
                "actor": actor,
                "reason": reason,
            }
            replacement_id = None
            if replacement is not None:
                if record_type not in REPLACEABLE_TYPES:
                    raise ContractError("wrong_state", "this record can only be voided")
                replacement_id = self._store(
                    request,
                    record_type,
                    replacement,
                    run_id=run_id,
                    parent_ids=target["parent_ids"],
                    supersedes_id=identifier,
                )
                content["replacement_id"] = replacement_id
            supersession_id = self._store(
                request, "supersession", content, run_id=run_id, parent_ids=[identifier]
            )
            request.db.execute(
                "INSERT INTO superseded VALUES (?, ?, ?)",
                (identifier, supersession_id, replacement_id),
            )
            self._void_dependents(request, record_type, target)
            return supersession_id

        return self._transact("supersede", operation)[0]

    def _void_dependents(
        self, request: _Request, record_type: str, target: dict[str, Any]
    ) -> None:
        grants = request.db.execute("SELECT run_id, role, handoff_id FROM grants").fetchall()
        releases = request.db.execute(
            "SELECT implementer_run_id, review_run_id, handoff_id FROM releases"
        ).fetchall()
        for run_id, role, only_if_unfinished in runs_to_void(
            record_type, target, grants, releases
        ):
            row = request.one(
                "SELECT grant_id FROM grants WHERE run_id = ? AND role = ?", run_id, role
            )
            if only_if_unfinished and row:
                grant = self._record(request, row[0], "run_grant")
                if self._grant_state(request, grant) not in UNFINISHED:
                    continue
            self._void_run(request, run_id, role)

    def _void_run(self, request: _Request, run_id: str, role: str) -> None:
        row = request.one(
            "SELECT grant_id FROM grants WHERE run_id = ? AND role = ?", run_id, role
        )
        if row and not request.one("SELECT 1 FROM grant_ends WHERE grant_id = ?", row[0]):
            request.db.execute("INSERT INTO grant_ends VALUES (?, 'revoked')", (row[0],))
        if not self._voided(request, run_id, role):
            request.db.execute("INSERT INTO voided_runs VALUES (?, ?)", (run_id, role))

    def freeze(self) -> tuple[int, str]:
        """Record the freeze. Keep the returned (sequence, head) outside the ledger."""

        def operation(request: _Request) -> None:
            self._require_open(request)

        return self._transact("freeze", operation)[1].head

    def close_experiment(self) -> tuple[int, str]:
        """Close the experiment for good. Keep the returned (sequence, head) outside."""

        def operation(request: _Request) -> None:
            self._require_open(request)
            request.db.execute("INSERT INTO closed VALUES (1)")

        return self._transact("close_experiment", operation)[1].head

    # Agent operations. Role and run come from the grant, never from an argument.

    def _authorize(
        self,
        request: _Request,
        grant_id: object,
        operation: str,
        submission_type: str | None = None,
    ) -> dict[str, Any]:
        grant = self._record(request, grant_id, "run_grant")
        role = grant["content"]["role"]
        request.run_id, request.role = grant["run_id"], role
        if operation not in grant["content"]["operations"]:
            raise ContractError("forbidden_role", "operation is not allowed by this grant")
        if submission_type:
            # From here on a refusal uses one of this key's attempts.
            request.attempt_key = (grant["run_id"], role, submission_type)
        self._require_active(request, grant)
        return grant

    def get_handoff(self, grant_id: str) -> bytes:
        def operation(request: _Request) -> bytes:
            grant = self._authorize(request, grant_id, "get_handoff")
            # A reviewer whose review is accepted keeps only its receipt and status.
            if request.role == "reviewer" and self._accepted(
                request, (grant["run_id"], "reviewer", "review_submission")
            ):
                raise ContractError("wrong_state", "the review was already accepted")
            handoff_id = grant["content"]["handoff_id"]
            request.record_ids = [handoff_id]
            return _view(self._record(request, handoff_id, "handoff"), grant["content"]["role"])

        return self._transact("get_handoff", operation)[0]

    def get_findings(self, grant_id: str) -> bytes:
        """The released findings and review status, with nothing that names the reviewer."""

        def operation(request: _Request) -> bytes:
            grant = self._authorize(request, grant_id, "get_findings")
            release = self._released(request, grant["run_id"])["content"]
            findings = []
            for identifier in release["finding_ids"]:
                content = self._record(request, identifier, "finding")["content"]
                shown = {key: value for key, value in content.items() if key != "origin"}
                findings.append({"id": identifier, **shown})
            request.record_ids = list(release["finding_ids"])
            return canonical_bytes(
                {"review_status": release["review_status"], "findings": findings}
            )

        return self._transact("get_findings", operation)[0]

    def get_status(self, grant_id: str) -> bytes:
        """Each submission type's state: open, accepted or attempts_exhausted."""

        def operation(request: _Request) -> bytes:
            grant = self._authorize(request, grant_id, "get_status")
            status = {}
            for submission_type, (role, _operation) in schemas.SUBMISSION_TYPES.items():
                if role != grant["content"]["role"]:
                    continue
                key = (grant["run_id"], role, submission_type)
                accepted = self._accepted(request, key)
                if accepted:
                    status[submission_type] = {"state": "accepted", "record_id": accepted[0]}
                elif self._attempts(request, key) >= MAX_ATTEMPTS:
                    status[submission_type] = {"state": "attempts_exhausted"}
                else:
                    status[submission_type] = {"state": "open"}
            return canonical_bytes(status)

        return self._transact("get_status", operation)[0]

    def submit_review(self, grant_id: str, raw: bytes) -> str:
        return self._submit("review_submission", grant_id, raw)

    def submit_acknowledgment(self, grant_id: str, raw: bytes) -> str:
        return self._submit("acknowledgment", grant_id, raw)

    def submit_dispositions(self, grant_id: str, raw: bytes) -> str:
        return self._submit("disposition_set", grant_id, raw)

    def _submit(self, submission_type: str, grant_id: str, raw: bytes) -> str:
        operation_name = schemas.SUBMISSION_TYPES[submission_type][1]

        def operation(request: _Request) -> str:
            grant = self._authorize(request, grant_id, operation_name, submission_type)
            key = request.attempt_key

            # Parse first only to compare with an accepted payload. Errors wait their turn.
            payload, digest, failure = None, None, None
            if isinstance(raw, bytes) and len(raw) > schemas.MAX_SUBMISSION_BYTES:
                failure = ContractError("too_large", "submission is over the limit")
            else:
                try:
                    payload = parse_strict(raw)
                    digest = sha256_hex(canonical_bytes(payload))
                except ContractError as error:
                    failure = error

            accepted = self._accepted(request, key)
            if accepted:
                if digest != accepted[1]:
                    raise ContractError("conflict", "another payload was already accepted")
                request.log = False  # no new record, event or attempt
                return accepted[0]
            if self._attempts(request, key) >= MAX_ATTEMPTS:
                raise ContractError("attempts_exhausted", "no attempt is left")
            if failure:
                raise failure
            schemas.SUBMISSIONS[submission_type](payload, submission_type)

            identifier = self._accept(request, submission_type, grant, payload)
            request.db.execute(
                "INSERT INTO accepted VALUES (?, ?, ?, ?, ?)", (*key, identifier, digest)
            )
            self._use_attempt(request)
            request.attempt_key = None
            return identifier

        return self._transact(operation_name, operation)[0]

    def _accept(
        self,
        request: _Request,
        submission_type: str,
        grant: dict[str, Any],
        payload: dict[str, Any],
    ) -> str:
        run_id = grant["run_id"]
        handoff_id = grant["content"]["handoff_id"]
        parents = [handoff_id]
        if submission_type == "review_submission" and payload["handoff_id"] != handoff_id:
            raise ContractError("not_found", "handoff")
        if (
            submission_type == "acknowledgment"
            and payload["view_sha256"] != grant["content"]["view_hash"]
        ):
            raise ContractError(
                "invalid_schema", "acknowledgment.view_sha256: not the view of this grant"
            )
        if submission_type == "disposition_set":
            release = self._released(request, run_id)
            released = release["content"]["finding_ids"]
            named = [item["finding_id"] for item in payload["dispositions"]]
            if sorted(named) != sorted(released):
                raise ContractError(
                    "invalid_schema", "dispositions must cover each released finding once"
                )
            parents = [release["id"]]
        identifier = self._store(
            request, submission_type, payload, run_id=run_id, parent_ids=parents
        )
        if submission_type == "review_submission":
            for position, item in enumerate(payload["findings"]):
                self._store(
                    request,
                    "finding",
                    {"origin": "reviewer", **item},
                    run_id=run_id,
                    parent_ids=[identifier],
                    position=position,
                )
        return identifier

    # Inspection by people. No event is written, so exports stay repeatable.

    def head(self) -> tuple[int, str]:
        db = self._connect()
        try:
            row = db.execute("SELECT seq, hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
        finally:
            db.close()
        return (row[0], row[1].hex()) if row else (0, bytes(32).hex())

    def snapshot(self) -> dict[str, list[tuple[Any, ...]]]:
        """Every table's rows, read in one transaction."""
        db = self._connect()
        try:
            db.execute("BEGIN")
            tables = {
                table: db.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall()
                for table in _TABLES
            }
            db.execute("COMMIT")
        finally:
            db.close()
        return tables


def _view(handoff: dict[str, Any], role: str) -> bytes:
    """The canonical bytes one role is shown. Both arms serve exactly these."""
    content = handoff["content"]
    shared = {name: content[name] for name in ("stage", "baseline_commit", "task", "patch")}
    return canonical_bytes({"handoff_id": handoff["id"], **shared, **content[f"{role}_view"]})
