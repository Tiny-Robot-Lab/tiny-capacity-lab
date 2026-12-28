"""Rebuild the ledger's state tables from its chained events and records.

The state tables are lookup state that the event chain does not cover directly. Every
change to them follows from an event and the records it names, so `verify` can recompute
them and require an exact match.
"""

from __future__ import annotations

from typing import Any

from tiny_capacity_lab.handoff import schemas
from tiny_capacity_lab.handoff.canonical import canonical_bytes, parse_time, sha256_hex
from tiny_capacity_lab.handoff.ledger import MAX_ATTEMPTS, UNFINISHED, grant_state, runs_to_void

_SUBMIT_REQUESTS = {
    operation: submission_type
    for submission_type, (_role, operation) in schemas.SUBMISSION_TYPES.items()
}
_MISSING = "record_missing_"


class Replay:
    """Apply events in order, then read the rows each state table must hold."""

    def __init__(self, records: dict[str, tuple[str, dict[str, Any]]]) -> None:
        self.records = records  # id -> (type, record), verified records only
        self.accepted: dict[tuple, tuple[str, str]] = {}
        self.attempts: dict[tuple, int] = {}
        self.grants: dict[tuple[str, str], tuple[str, str]] = {}
        self.ends: dict[str, str] = {}
        self.releases: dict[str, tuple[str, str, str]] = {}
        self.superseded: dict[str, tuple[str, str | None]] = {}
        self.voided: set[tuple[str, str]] = set()
        self.closed = False

    def _named(self, event: dict[str, Any], record_type: str) -> tuple[str, dict[str, Any]]:
        for identifier in event["record_ids"]:
            kind, record = self.records.get(identifier, ("", {}))
            if kind == record_type:
                return identifier, record
        raise KeyError(record_type)

    def apply(self, event: dict[str, Any]) -> None:
        request, result = event["request"], event["result"]
        run_id, role = event.get("run_id"), event.get("role")
        submission_type = _SUBMIT_REQUESTS.get(request)
        if submission_type:
            key = (run_id, role, submission_type)
            # Every logged call for a type the role may submit uses an attempt, up to two.
            if run_id and result != "forbidden_role":
                self.attempts[key] = min(self.attempts.get(key, 0) + 1, MAX_ATTEMPTS)
            if result == "accepted":
                identifier, record = self._named(event, submission_type)
                digest = sha256_hex(canonical_bytes(record["content"]))
                self.accepted[key] = (identifier, digest)
        elif result != "accepted":
            return
        elif request.startswith(_MISSING):
            key = (run_id, role, request.removeprefix(_MISSING))
            if key not in self.accepted and key not in self.attempts:
                self.attempts[key] = 1
        elif request == "issue_grant":
            identifier, record = self._named(event, "run_grant")
            content = record["content"]
            self.grants[(record["run_id"], content["role"])] = (identifier, content["handoff_id"])
        elif request == "release":
            identifier, record = self._named(event, "release")
            review_run = record["content"]["review_run_id"]
            self.releases[record["run_id"]] = (review_run, record["parent_ids"][0], identifier)
        elif request in ("close_grant", "revoke_grant"):
            state = "closed" if request == "close_grant" else "revoked"
            self.ends[event["record_ids"][0]] = state
        elif request == "close_experiment":
            self.closed = True
        elif request == "supersede":
            identifier, record = self._named(event, "supersession")
            old = record["content"]["superseded_id"]
            self.superseded[old] = (identifier, record["content"].get("replacement_id"))
            self._void(*self.records[old], parse_time(event["time"]))

    def _void(self, record_type: str, target: dict[str, Any], now: int) -> None:
        grants = [(run, role, handoff) for (run, role), (_, handoff) in self.grants.items()]
        releases = [
            (run, review, handoff) for run, (review, handoff, _) in self.releases.items()
        ]
        for run_id, role, only_if_unfinished in runs_to_void(
            record_type, target, grants, releases
        ):
            grant_id = self.grants.get((run_id, role), (None, None))[0]
            if only_if_unfinished and grant_id:
                state = grant_state(
                    self.records[grant_id][1]["content"],
                    now,
                    voided=(run_id, role) in self.voided,
                    ended=self.ends.get(grant_id),
                    experiment_closed=self.closed,
                )
                if state not in UNFINISHED:
                    continue
            if grant_id:
                self.ends.setdefault(grant_id, "revoked")
            self.voided.add((run_id, role))

    def rows(self) -> dict[str, list[tuple[Any, ...]]]:
        """Expected rows by table, with columns in the order the table declares them."""
        return {
            "accepted": [(*key, *value) for key, value in self.accepted.items()],
            "attempts": [
                (*key, number)
                for key, used in self.attempts.items()
                for number in range(1, used + 1)
            ],
            "grants": [(*key, *value) for key, value in self.grants.items()],
            "grant_ends": list(self.ends.items()),
            "releases": [(run, *value) for run, value in self.releases.items()],
            "superseded": [(old, *value) for old, value in self.superseded.items()],
            "voided_runs": list(self.voided),
            "closed": [(1,)] if self.closed else [],
        }
