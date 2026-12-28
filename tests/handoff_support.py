"""Synthetic inputs for the Experiment 0005 ledger tests. Nothing here is live data."""

import json
import sqlite3

from tiny_capacity_lab.handoff import ContractError

EXPERIMENT = "exp-synthetic"
START_MS = 1_767_225_600_000  # 2026-01-01T00:00:00.000Z
MINUTE_MS = 60_000


class Clock:
    def __init__(self) -> None:
        self.now = START_MS

    def __call__(self) -> int:
        return self.now


def run(number: int) -> str:
    return f"run_{number:032x}"


def raw(value) -> bytes:
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


def handoff_content(**changes) -> dict:
    content = {
        "stage": "synthetic",
        "baseline_commit": "0" * 40,
        "task": "synthetic task",
        "patch": "synthetic patch",
        "reviewer_view": {"review_criteria": "synthetic criteria"},
        "implementer_view": {
            "handoff_notes": "synthetic notes",
            "context_questions": ["synthetic question"],
        },
    }
    return {**content, **changes}


def finding(**changes) -> dict:
    content = {
        "path": "pkg/example.py",
        "lines": {"start": 1, "end": 2},
        "severity": "synthetic",
        "claim": "synthetic claim",
        "evidence": "synthetic evidence",
    }
    return {**content, **changes}


def review(handoff_id: str, *findings: dict) -> bytes:
    return raw({"handoff_id": handoff_id, "findings": list(findings)})


def acknowledgment(view_sha256: str, answer: str = "synthetic answer") -> bytes:
    return raw({"view_sha256": view_sha256, "context_answers": [answer]})


def dispositions(*finding_ids: str, decision: str = "accept") -> bytes:
    return raw(
        {
            "dispositions": [
                {"finding_id": item, "decision": decision, "reason": "synthetic reason"}
                for item in finding_ids
            ]
        }
    )


def code_of(call, *args, **kwargs) -> str:
    """The error code of a refused call."""
    try:
        call(*args, **kwargs)
    except ContractError as error:
        return error.code
    return "accepted"


def records(ledger, record_type: str | None = None) -> list[dict]:
    return [
        json.loads(row[3])
        for row in ledger.snapshot()["records"]
        if record_type is None or row[1] == record_type
    ]


def events(ledger) -> list[dict]:
    return [json.loads(row[2]) for row in ledger.snapshot()["events"]]


def view_hash(ledger, grant_id: str) -> str:
    """The hash of the view a grant serves, read without adding an event."""
    for record in records(ledger, "run_grant"):
        if record["id"] == grant_id:
            return record["content"]["view_hash"]
    raise AssertionError("no such grant")


def tamper(ledger, table: str, statement: str, *parameters) -> None:
    """Rewrite history as someone with the file could: drop the triggers first."""
    db = sqlite3.connect(ledger.path)
    for verb in ("update", "delete"):
        db.execute(f"DROP TRIGGER {table}_no_{verb}")
    changed = db.execute(statement, parameters).rowcount
    db.commit()
    db.close()
    assert changed, "the tampering changed nothing"


class Pipeline:
    """One reviewer run and the implementer run that follows it."""

    def __init__(self, ledger, number: int = 1, handoff_id: str | None = None) -> None:
        self.ledger = ledger
        self.handoff_id = handoff_id or ledger.add_handoff(handoff_content())
        self.review_run = run(number * 2)
        self.implementer_run = run(number * 2 + 1)

    def reviewer_grant(self, **kwargs) -> str:
        return self.ledger.issue_grant(
            self.review_run, "reviewer", self.handoff_id, "maintainer", **kwargs
        )

    def release(self) -> str:
        return self.ledger.release(self.review_run, self.implementer_run, self.handoff_id)

    def implementer_grant(self, **kwargs) -> str:
        return self.ledger.issue_grant(
            self.implementer_run, "implementer", self.handoff_id, "maintainer", **kwargs
        )

    def reviewed(self, *findings: dict) -> str:
        """Run the review stage and release it. Returns the submission ID."""
        grant = self.reviewer_grant()
        submission = self.ledger.submit_review(grant, review(self.handoff_id, *findings))
        self.ledger.close_grant(grant)
        self.release()
        return submission

    def released_ids(self) -> list[str]:
        for record in records(self.ledger, "release"):
            if record["run_id"] == self.implementer_run:
                return record["content"]["finding_ids"]
        raise AssertionError("nothing was released")
