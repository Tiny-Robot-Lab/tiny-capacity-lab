"""Access by role and state, as the Visibility section of Experiment 0005 sets it out."""

import hashlib
import json

import pytest

from tests.handoff_support import (
    MINUTE_MS,
    Pipeline,
    acknowledgment,
    code_of,
    dispositions,
    events,
    finding,
    handoff_content,
    raw,
    records,
    review,
    view_hash,
)
from tiny_capacity_lab.handoff import Ledger

OPERATIONS = (
    "get_handoff",
    "get_findings",
    "get_status",
    "submit_review",
    "submit_acknowledgment",
    "submit_dispositions",
)


class Stage:
    """A grant of one role, with a valid payload ready for each submission."""

    def __init__(self, ledger, role: str) -> None:
        self.ledger = ledger
        self.role = role
        self.pipeline = Pipeline(ledger)
        self.payloads = {"submit_review": review(self.pipeline.handoff_id, finding())}
        finding_ids: list[str] = []
        if role == "implementer":
            self.pipeline.reviewed(finding())
            finding_ids = self.pipeline.released_ids()
        self.payloads["submit_dispositions"] = dispositions(*finding_ids)
        self.grant = (
            self.pipeline.reviewer_grant()
            if role == "reviewer"
            else self.pipeline.implementer_grant()
        )
        self.payloads["submit_acknowledgment"] = acknowledgment(view_hash(ledger, self.grant))

    def call(self, operation: str) -> str:
        arguments = [self.grant]
        if operation in self.payloads:
            arguments.append(self.payloads[operation])
        return code_of(getattr(self.ledger, operation), *arguments)

    def outcomes(self) -> dict[str, str]:
        return {operation: self.call(operation) for operation in OPERATIONS}


FORBIDDEN = {
    "reviewer": ("get_findings", "submit_acknowledgment", "submit_dispositions"),
    "implementer": ("submit_review",),
}


def expected(role: str, allowed: str) -> dict[str, str]:
    """Every operation the role has gives `allowed`; the rest are forbidden."""
    return {
        operation: "forbidden_role" if operation in FORBIDDEN[role] else allowed
        for operation in OPERATIONS
    }


@pytest.mark.parametrize("role", ["reviewer", "implementer"])
def test_active_grant_with_nothing_accepted(ledger, role):
    assert Stage(ledger, role).outcomes() == expected(role, "accepted")


def test_reviewer_after_acceptance_keeps_only_receipt_and_status(ledger):
    stage = Stage(ledger, "reviewer")
    assert stage.call("submit_review") == "accepted"
    assert stage.outcomes() == {**expected("reviewer", "accepted"), "get_handoff": "wrong_state"}


@pytest.mark.parametrize(
    "submitted",
    [
        ("submit_acknowledgment",),
        ("submit_dispositions",),
        ("submit_acknowledgment", "submit_dispositions"),
    ],
)
def test_implementer_after_acceptance_keeps_its_reads(ledger, submitted):
    stage = Stage(ledger, "implementer")
    for operation in submitted:
        assert stage.call(operation) == "accepted"
    assert stage.outcomes() == expected("implementer", "accepted")


def end_by(state: str, ledger, clock, stage: Stage) -> None:
    if state == "closed":
        ledger.close_grant(stage.grant)
    elif state == "revoked":
        ledger.revoke_grant(stage.grant)
    elif state == "expired":
        clock.now += 30 * MINUTE_MS
    elif state == "voided":
        ledger.supersede(stage.grant, "maintainer", "synthetic reason")
    elif state == "handoff_superseded":
        ledger.supersede(stage.pipeline.handoff_id, "maintainer", "synthetic reason")
    elif state == "experiment_closed":
        ledger.close_experiment()


@pytest.mark.parametrize(
    "state",
    ["closed", "revoked", "expired", "voided", "handoff_superseded", "experiment_closed"],
)
@pytest.mark.parametrize("role", ["reviewer", "implementer"])
@pytest.mark.parametrize("accepted_first", [False, True])
def test_every_call_is_refused_once_the_grant_ends(ledger, clock, role, state, accepted_first):
    stage = Stage(ledger, role)
    if accepted_first:
        submit = "submit_review" if role == "reviewer" else "submit_acknowledgment"
        assert stage.call(submit) == "accepted"
    end_by(state, ledger, clock, stage)
    before = records(ledger)
    assert stage.outcomes() == expected(role, "expired")
    assert records(ledger) == before


@pytest.mark.parametrize("role", ["reviewer", "implementer"])
def test_grant_that_has_not_started(ledger, clock, role):
    pipeline = Pipeline(ledger)
    later = {"starts_at_ms": clock.now + MINUTE_MS}
    if role == "reviewer":
        grant = pipeline.reviewer_grant(**later)
    else:
        pipeline.reviewed()
        grant = pipeline.implementer_grant(**later)
    assert code_of(ledger.get_handoff, grant) == "wrong_state"
    clock.now += MINUTE_MS
    assert code_of(ledger.get_handoff, grant) == "accepted"


def test_expiry_is_exact_and_time_never_runs_backwards(ledger, clock):
    grant = Pipeline(ledger).reviewer_grant()
    clock.now += 30 * MINUTE_MS - 1
    assert code_of(ledger.get_status, grant) == "accepted"
    clock.now += 1
    assert code_of(ledger.get_status, grant) == "expired"
    clock.now -= 10 * MINUTE_MS
    assert code_of(ledger.get_status, grant) == "expired"
    assert events(ledger)[-1]["time"] == events(ledger)[-2]["time"]


@pytest.mark.parametrize(
    ("lifetime", "outcome"),
    [
        (30 * MINUTE_MS - 1, "accepted"),
        (30 * MINUTE_MS, "accepted"),
        (30 * MINUTE_MS + 1, "invalid_schema"),
        (0, "invalid_schema"),
    ],
)
def test_grant_lifetime_limit(ledger, lifetime, outcome):
    assert code_of(Pipeline(ledger).reviewer_grant, lifetime_ms=lifetime) == outcome


def test_views_hold_only_their_own_side(ledger):
    pipeline = Pipeline(ledger)
    reviewer = pipeline.reviewer_grant()
    reviewer_view = json.loads(ledger.get_handoff(reviewer))
    assert set(reviewer_view) == {
        "handoff_id",
        "stage",
        "baseline_commit",
        "task",
        "patch",
        "review_criteria",
    }
    ledger.submit_review(reviewer, review(pipeline.handoff_id, finding(suggestion="synthetic")))
    ledger.close_grant(reviewer)
    pipeline.release()
    implementer = pipeline.implementer_grant()
    view = ledger.get_handoff(implementer)
    assert set(json.loads(view)) == {
        "handoff_id",
        "stage",
        "baseline_commit",
        "task",
        "patch",
        "handoff_notes",
        "context_questions",
    }
    assert b"synthetic criteria" not in view

    released = ledger.get_findings(implementer)
    body = json.loads(released)
    assert body["review_status"] == "submitted"
    assert set(body["findings"][0]) == {
        "id",
        "path",
        "lines",
        "severity",
        "claim",
        "evidence",
        "suggestion",
    }
    assert b"origin" not in released and pipeline.review_run.encode() not in released


def test_view_bytes_are_stable_and_match_the_grant(ledger):
    pipeline = Pipeline(ledger)
    grant = pipeline.reviewer_grant()
    view = ledger.get_handoff(grant)
    assert ledger.get_handoff(grant) == view
    (record,) = records(ledger, "run_grant")
    assert record["content"]["view_hash"] == hashlib.sha256(view).hexdigest()


def test_status_reports_states_and_no_allowance(ledger):
    pipeline = Pipeline(ledger)
    grant = pipeline.reviewer_grant()

    def status() -> dict:
        return json.loads(ledger.get_status(grant))

    assert status() == {"review_submission": {"state": "open"}}
    code_of(ledger.submit_review, grant, b"{}")
    assert status() == {"review_submission": {"state": "open"}}
    code_of(ledger.submit_review, grant, b"{}")
    assert status() == {"review_submission": {"state": "attempts_exhausted"}}


@pytest.mark.parametrize("role", ["reviewer", "implementer"])
@pytest.mark.parametrize(
    "record_type",
    [
        "handoff",
        "review_submission",
        "finding",
        "release",
        "evidence_ref",
        "provenance",
        "supersession",
    ],
)
def test_no_other_record_id_works_as_a_grant(ledger, role, record_type):
    stage = Stage(ledger, role)
    other = Pipeline(ledger, number=5, handoff_id=stage.pipeline.handoff_id)
    other.reviewed(finding(claim="other run"))
    ledger.add_evidence_ref("synthetic-log", "synthetic", b"synthetic")
    spare = ledger.add_handoff(handoff_content(task="spare"))
    ledger.supersede(spare, "maintainer", "synthetic reason")
    fields = {
        name: {"source_class": "unknown", "source": "cli_structured_output", "extracted": False}
        for name in (
            "model",
            "cli_version",
            "effort",
            "usage",
            "tool_calls",
            "duration_ms",
            "binary_hash",
        )
    }
    ledger.add_provenance(other.review_run, "reviewer", fields)
    stage.grant = records(ledger, record_type)[-1]["id"]
    assert set(stage.outcomes().values()) == {"not_found"}


def test_unreleased_findings_stay_out_of_reach(ledger):
    pipeline = Pipeline(ledger)
    reviewer = pipeline.reviewer_grant()
    ledger.submit_review(reviewer, review(pipeline.handoff_id, finding()))
    assert code_of(pipeline.release) == "wrong_state"  # the review stage is still open
    assert code_of(pipeline.implementer_grant) == "wrong_state"  # nothing was released
    assert code_of(ledger.get_findings, reviewer) == "forbidden_role"


def test_another_runs_findings_cannot_be_disposed(ledger):
    stage = Stage(ledger, "implementer")
    other = Pipeline(ledger, number=5, handoff_id=stage.pipeline.handoff_id)
    other.reviewed(finding(claim="other run"))
    stage.payloads["submit_dispositions"] = dispositions(*other.released_ids())
    assert stage.call("submit_dispositions") == "invalid_schema"


def test_review_for_another_handoff_is_not_found(ledger):
    stage = Stage(ledger, "reviewer")
    other = ledger.add_handoff(handoff_content(task="other"))
    stage.payloads["submit_review"] = raw({"handoff_id": other, "findings": []})
    assert stage.call("submit_review") == "not_found"


def test_another_experiments_ids_are_not_found(tmp_path, clock, ledger):
    with Ledger(tmp_path / "other.sqlite", "exp-other", clock=clock) as other:
        pipeline = Pipeline(other)
        grant = pipeline.reviewer_grant()
    assert code_of(ledger.get_handoff, grant) == "not_found"
    assert code_of(Pipeline(ledger, handoff_id=pipeline.handoff_id).reviewer_grant) == "not_found"


def test_grants_cannot_be_widened_or_reissued(ledger):
    pipeline = Pipeline(ledger)
    assert code_of(pipeline.reviewer_grant, operations=["get_findings"]) == "forbidden_role"
    assert code_of(pipeline.reviewer_grant, operations=[]) == "invalid_schema"
    grant = pipeline.reviewer_grant(operations=["get_status"])
    assert code_of(ledger.get_handoff, grant) == "forbidden_role"
    assert code_of(pipeline.reviewer_grant) == "conflict"
    ledger.revoke_grant(grant)
    assert code_of(pipeline.reviewer_grant) == "conflict"
    assert code_of(ledger.close_grant, grant) == "wrong_state"


def test_a_released_review_run_gets_no_new_reviewer_grant(ledger):
    pipeline = Pipeline(ledger)
    pipeline.release()  # no grant was ever issued, so the review is missing
    assert code_of(pipeline.reviewer_grant) == "wrong_state"
