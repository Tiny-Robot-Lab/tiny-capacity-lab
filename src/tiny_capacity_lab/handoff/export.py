"""Deterministic exports and ledger verification."""

from __future__ import annotations

import json
import os
import shutil
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tiny_capacity_lab.handoff import schemas
from tiny_capacity_lab.handoff.canonical import (
    canonical_bytes,
    chain_hash,
    format_time,
    record_id,
    sha256_hex,
)
from tiny_capacity_lab.handoff.errors import ContractError
from tiny_capacity_lab.handoff.ledger import Ledger, outside_work_tree
from tiny_capacity_lab.handoff.replay import Replay

KINDS = ("full", "scoring")
# What a damaged row can raise while it is being checked.
_DAMAGE = (ValueError, KeyError, TypeError, AttributeError, OverflowError, OSError, ContractError)
# Grants, provenance and events carry times, usage or delivery detail, so they stay out.
SCORING_TYPES = (
    "handoff",
    "review_submission",
    "finding",
    "release",
    "acknowledgment",
    "disposition_set",
)
_CREATING_REQUESTS = (
    "add_handoff",
    "issue_grant",
    "release",
    "add_evidence_ref",
    "add_provenance",
    "supersede",
    "submit_review",
    "submit_acknowledgment",
    "submit_dispositions",
)


def _marked_records(tables: dict[str, list[tuple[Any, ...]]]) -> list[tuple[str, str, dict]]:
    """(type, id, record) with superseded originals and their descendants marked."""
    records = {row[0]: (row[1], json.loads(row[3])) for row in tables["records"]}
    superseded = {row[0]: row[2] for row in tables["superseded"]}

    def depends(identifier: str) -> bool:
        return any(
            parent in superseded or depends(parent)
            for parent in records[identifier][1]["parent_ids"]
        )

    marked = []
    for identifier, (record_type, record) in records.items():
        if identifier in superseded:
            if superseded[identifier]:
                record["superseded_by"] = superseded[identifier]
            else:
                record["voided"] = True
        elif record_type != "supersession" and depends(identifier):
            record["depends_on_superseded"] = True
        marked.append((record_type, identifier, record))
    return sorted(marked, key=lambda entry: entry[:2])


def build_export(ledger: Ledger, kind: str = "full") -> dict[str, bytes]:
    """Return the export's files by name. The same ledger state gives the same bytes."""
    if kind not in KINDS:
        raise ValueError("kind must be full or scoring")
    tables = ledger.snapshot()
    records = [
        canonical_bytes(record) + b"\n"
        for record_type, _identifier, record in _marked_records(tables)
        if kind == "full" or record_type in SCORING_TYPES
    ]
    contents = {"records.jsonl": records}
    if kind == "full":
        contents["events.jsonl"] = [row[2] + b"\n" for row in tables["events"]]
    files = {name: b"".join(lines) for name, lines in contents.items()}
    files["manifest.json"] = canonical_bytes(
        {
            "schema": "tcl.export_manifest/1",
            "kind": kind,
            "files": [
                {"name": name, "records": len(lines), "sha256": sha256_hex(files[name])}
                for name, lines in sorted(contents.items())
            ],
        }
    )
    if sum(len(data) for data in files.values()) > schemas.MAX_EXPORT_BYTES:
        raise ContractError("too_large", "export is over the limit")
    return files


def write_export(ledger: Ledger, destination: str | os.PathLike[str], kind: str = "full") -> Path:
    """Write an export to a new directory, completely or not at all."""
    target = outside_work_tree(destination)
    if target.exists():
        raise FileExistsError("the export destination already exists")
    files = build_export(ledger, kind)
    partial = target.with_name(f"{target.name}.partial")
    partial.mkdir(mode=0o700)
    try:
        for name, data in files.items():
            (partial / name).write_bytes(data)
        partial.rename(target)
    except BaseException:
        shutil.rmtree(partial, ignore_errors=True)
        raise
    return target


@dataclass(frozen=True)
class VerificationReport:
    problems: tuple[str, ...]
    # evidence_ref ID -> "verified", "unverified" or "failed"
    evidence: dict[str, str]

    @property
    def ok(self) -> bool:
        """No failure. Unverified evidence is not a failure and not verified either."""
        return not self.problems


def verify(
    ledger: Ledger,
    *,
    checkpoints: tuple[tuple[int, str], ...] = (),
    evidence_reader: Callable[[str], bytes | None] | None = None,
) -> VerificationReport:
    """Recompute the chain and every record ID, and rebuild every state table.

    The accepted, attempts, grants, grant_ends, releases, superseded, voided_runs and
    closed tables must equal what the events and records imply.

    `checkpoints` are the (sequence, head) pairs kept outside the ledger. They bound what
    this can detect: someone able to drop the triggers could remove the newest events
    together with the state they created, or rewrite the whole history, and only a
    checkpoint taken after those events would show it.

    Step 1 retains no evidence bytes. `evidence_reader` is the hook for a later store: it
    returns the bytes for a SHA-256, or None, and without it evidence is `unverified`.
    """
    tables = ledger.snapshot()
    problems: list[str] = []

    previous = bytes(32)
    last_time = 0
    heads: dict[int, str] = {}
    created: dict[str, int] = {}
    referenced: set[str] = set()
    history: list[tuple[int, dict]] = []
    for expected, (seq, time_ms, body, stored) in enumerate(tables["events"], start=1):
        if not isinstance(body, bytes):
            problems.append(f"event {expected}: not stored as bytes")
            body = str(body).encode("utf-8", "replace")
        try:
            event = json.loads(body)
            schemas.event(event, "event")
            if canonical_bytes(event) != body or event["seq"] != seq or seq != expected:
                problems.append(f"event {expected}: not canonical or out of sequence")
        except _DAMAGE:
            problems.append(f"event {expected}: unreadable")
            event = {"record_ids": [], "request": "", "result": ""}
        previous = chain_hash(previous, body)
        if previous != stored:
            problems.append(f"event {expected}: chain does not match")
        try:
            # The clock is clamped to this column, so it must agree with the chained time.
            if format_time(time_ms) != event.get("time"):
                problems.append(f"event {expected}: stored time does not match")
            if time_ms < last_time:
                problems.append(f"event {expected}: time runs backwards")
            last_time = time_ms
        except _DAMAGE:
            problems.append(f"event {expected}: stored time is unreadable")
        heads[seq] = previous.hex()
        referenced.update(event["record_ids"])
        history.append((expected, event))
        if event["result"] == "accepted" and event["request"] in _CREATING_REQUESTS:
            for identifier in event["record_ids"]:
                created[identifier] = created.get(identifier, 0) + 1

    for seq, head in checkpoints:
        if heads.get(seq) != head:
            problems.append(f"checkpoint {seq}: head does not match")

    records: dict[str, tuple[str, dict]] = {}
    for identifier, record_type, run_id, body in tables["records"]:
        try:
            record = json.loads(body)
            envelope = {key: value for key, value in record.items() if key != "id"}
            schemas.RECORDS[record_type](record["content"], record_type)
            if (
                canonical_bytes(record) != body
                or record["id"] != identifier
                or record_id(envelope) != identifier
                or record["schema"] != f"tcl.{record_type}/1"
                or record["experiment_id"] != ledger.experiment_id
                or record.get("run_id") != run_id
            ):
                problems.append(f"record {identifier}: altered")
            else:
                records[identifier] = (record_type, record)
        except _DAMAGE:
            problems.append(f"record {identifier}: unreadable")
        if created.get(identifier) != 1:
            problems.append(f"record {identifier}: not created by exactly one event")
    for identifier in sorted(referenced - {row[0] for row in tables["records"]}):
        problems.append(f"record {identifier}: named by an event but missing")

    replay = Replay(records)
    for number, event in history:
        try:
            replay.apply(event)
        except _DAMAGE:
            problems.append(f"event {number}: cannot be replayed")
    for table, expected_rows in replay.rows().items():
        if Counter(tables[table]) != Counter(expected_rows):
            problems.append(f"state: {table} does not match the event history")
    problems.extend(_check_findings(records))

    evidence: dict[str, str] = {}
    superseded = {row[0] for row in tables["superseded"]}
    for identifier, (record_type, record) in sorted(records.items()):
        if record_type != "evidence_ref" or identifier in superseded:
            continue
        digest = record["content"]["sha256"]
        data = evidence_reader(digest) if evidence_reader else None
        if data is None:
            evidence[identifier] = "unverified"
        elif sha256_hex(data) == digest:
            evidence[identifier] = "verified"
        else:
            evidence[identifier] = "failed"
            problems.append(f"record {identifier}: evidence bytes do not match")
    return VerificationReport(tuple(problems), evidence)


def _check_findings(records: dict[str, tuple[str, dict]]) -> list[str]:
    """Each finding record must equal its place in its submission."""
    problems = []
    for identifier, (record_type, finding) in records.items():
        if record_type != "finding":
            continue
        _kind, parent = records.get(finding["parent_ids"][0], ("", {}))
        items = parent.get("content", {}).get("findings", [])
        position = finding["position"]
        expected = {"origin": finding["content"]["origin"]}
        if position >= len(items) or {**expected, **items[position]} != finding["content"]:
            problems.append(f"record {identifier}: differs from its submission")
    return problems
