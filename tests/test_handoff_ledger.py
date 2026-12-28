"""Submissions: idempotency, attempts, atomicity, concurrency and supersession."""

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import threading
from pathlib import Path

import pytest

import tiny_capacity_lab
from tests.handoff_support import (
    EXPERIMENT,
    MINUTE_MS,
    START_MS,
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
    run,
    tamper,
    view_hash,
)
from tiny_capacity_lab.handoff import Ledger, LedgerInUse, verify


def rows(ledger, table: str) -> list:
    return ledger.snapshot()[table]


def together(*calls) -> list[str]:
    """Run the calls at once and return each one's result or error code."""
    barrier = threading.Barrier(len(calls))
    results: list[str] = [""] * len(calls)

    def work(index, call):
        barrier.wait()
        try:
            results[index] = str(call())
        except Exception as error:  # a test failure must surface, whatever it is
            results[index] = getattr(error, "code", repr(error))

    threads = [threading.Thread(target=work, args=item) for item in enumerate(calls)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results


@pytest.fixture
def reviewing(ledger):
    pipeline = Pipeline(ledger)
    return pipeline, pipeline.reviewer_grant()


# Records and the difference between empty and missing


def test_accepted_review_stores_submission_and_findings(ledger, reviewing):
    pipeline, grant = reviewing
    payload = review(pipeline.handoff_id, finding(claim="first"), finding(claim="second"))
    identifier = ledger.submit_review(grant, payload)
    stored = sorted(records(ledger, "finding"), key=lambda item: item["position"])
    assert [item["content"]["claim"] for item in stored] == ["first", "second"]
    assert {item["content"]["origin"] for item in stored} == {"reviewer"}
    assert all(item["parent_ids"] == [identifier] for item in stored)
    assert events(ledger)[-1]["record_ids"][0] == identifier
    assert verify(ledger).ok


def test_identical_findings_get_distinct_ids(ledger, reviewing):
    pipeline, grant = reviewing
    ledger.submit_review(grant, review(pipeline.handoff_id, finding(), finding()))
    assert len({item["id"] for item in records(ledger, "finding")}) == 2


@pytest.mark.parametrize(("submit", "status"), [(True, "submitted"), (False, "missing")])
def test_empty_review_and_missing_review_are_different(ledger, submit, status):
    pipeline = Pipeline(ledger)
    grant = pipeline.reviewer_grant()
    if submit:
        ledger.submit_review(grant, review(pipeline.handoff_id))
    ledger.close_grant(grant)
    pipeline.release()
    implementer = pipeline.implementer_grant()
    assert json.loads(ledger.get_findings(implementer)) == {
        "review_status": status,
        "findings": [],
    }
    assert len(records(ledger, "review_submission")) == int(submit)
    # With no findings the disposition set is empty but still required.
    ledger.submit_dispositions(implementer, dispositions())
    assert len(records(ledger, "disposition_set")) == 1


@pytest.mark.parametrize(
    "named",
    [
        (),
        ("first",),
        ("first", "first"),
        ("first", "second", "second"),
        ("first", "stranger"),
        ("first", "second", "stranger"),
    ],
)
def test_dispositions_cover_every_released_finding_exactly_once(ledger, named):
    pipeline = Pipeline(ledger)
    pipeline.reviewed(finding(claim="first"), finding(claim="second"))
    grant = pipeline.implementer_grant()
    first, second = pipeline.released_ids()
    ids = {"first": first, "second": second, "stranger": "finding_" + "0" * 64}
    wrong = dispositions(*(ids[name] for name in named))
    assert code_of(ledger.submit_dispositions, grant, wrong) == "invalid_schema"
    assert records(ledger, "disposition_set") == []


def rows_used(ledger, submission_type: str) -> int:
    return sum(row[2] == submission_type for row in rows(ledger, "attempts"))


@pytest.mark.parametrize("decision", ["accept", "reject", "defer"])
def test_each_decision_is_accepted(ledger, decision):
    pipeline = Pipeline(ledger)
    pipeline.reviewed(finding())
    grant = pipeline.implementer_grant()
    ledger.submit_dispositions(grant, dispositions(*pipeline.released_ids(), decision=decision))
    assert records(ledger, "disposition_set")[0]["content"]["dispositions"][0]["decision"] == (
        decision
    )


def test_complete_dispositions_are_accepted_in_any_order(ledger):
    pipeline = Pipeline(ledger)
    pipeline.reviewed(finding(claim="first"), finding(claim="second"))
    grant = pipeline.implementer_grant()
    ledger.submit_acknowledgment(grant, acknowledgment(view_hash(ledger, grant)))
    ledger.submit_dispositions(grant, dispositions(*reversed(pipeline.released_ids())))
    assert verify(ledger).ok


# Idempotency and attempts


def test_same_canonical_payload_returns_the_original_receipt(ledger, reviewing):
    pipeline, grant = reviewing
    first = ledger.submit_review(grant, review(pipeline.handoff_id, finding()))
    before = ledger.snapshot()
    reformatted = json.dumps(
        {"findings": [finding()], "handoff_id": pipeline.handoff_id}, indent=4
    ).encode()
    assert ledger.submit_review(grant, reformatted) == first
    assert ledger.snapshot() == before  # no new record, event or attempt


@pytest.mark.parametrize("payload", [b"not json", b"{}", b" " * 262_145])
def test_anything_else_after_acceptance_is_a_conflict(ledger, reviewing, payload):
    pipeline, grant = reviewing
    ledger.submit_review(grant, review(pipeline.handoff_id))
    for _ in range(3):
        assert code_of(ledger.submit_review, grant, payload) == "conflict"
    assert len(records(ledger, "review_submission")) == 1
    assert rows_used(ledger, "review_submission") == 2


def test_first_attempt_and_one_repair(ledger, reviewing):
    pipeline, grant = reviewing
    valid = review(pipeline.handoff_id)
    before = records(ledger)
    assert code_of(ledger.submit_review, grant, b"{}") == "invalid_schema"
    assert records(ledger) == before
    assert events(ledger)[-1]["result"] == "invalid_schema"
    ledger.submit_review(grant, valid)
    assert rows_used(ledger, "review_submission") == 2


def test_no_third_attempt(ledger, reviewing):
    pipeline, grant = reviewing
    for _ in range(2):
        code_of(ledger.submit_review, grant, b"{}")
    before = records(ledger)
    valid = review(pipeline.handoff_id)
    assert code_of(ledger.submit_review, grant, valid) == "attempts_exhausted"
    assert records(ledger) == before
    assert events(ledger)[-1]["result"] == "attempts_exhausted"
    assert rows_used(ledger, "review_submission") == 2


def test_each_submission_type_has_its_own_attempts(ledger):
    pipeline = Pipeline(ledger)
    pipeline.reviewed()
    grant = pipeline.implementer_grant()
    for _ in range(2):
        code_of(ledger.submit_acknowledgment, grant, b"{}")
    ledger.submit_dispositions(grant, dispositions())


@pytest.mark.parametrize("first_attempt_made", [False, True])
def test_a_missing_record_uses_the_first_attempt_only(ledger, reviewing, first_attempt_made):
    pipeline, grant = reviewing
    if first_attempt_made:
        code_of(ledger.submit_review, grant, b"{}")
    used = ledger.record_missing(grant, "review_submission")
    assert used is not first_attempt_made
    assert ledger.record_missing(grant, "review_submission") is False
    assert rows_used(ledger, "review_submission") == 1
    ledger.submit_review(grant, review(pipeline.handoff_id))


def test_record_missing_checks_the_role(ledger, reviewing):
    _pipeline, grant = reviewing
    assert code_of(ledger.record_missing, grant, "acknowledgment") == "forbidden_role"
    assert rows(ledger, "attempts") == []


def test_late_repair_is_recorded_as_expired(ledger, clock, reviewing):
    pipeline, grant = reviewing
    code_of(ledger.submit_review, grant, b"{}")
    clock.now += 30 * MINUTE_MS
    assert code_of(ledger.submit_review, grant, review(pipeline.handoff_id)) == "expired"
    assert events(ledger)[-1]["result"] == "expired"
    assert records(ledger, "review_submission") == []


def test_receipt_recovery_does_not_revive_the_grant(ledger, reviewing):
    pipeline, grant = reviewing
    payload = review(pipeline.handoff_id)
    identifier = ledger.submit_review(grant, payload)
    ledger.close_grant(grant)
    assert code_of(ledger.submit_review, grant, payload) == "expired"
    assert ledger.recover_receipt(pipeline.review_run, "reviewer", "review_submission") == (
        identifier
    )
    assert code_of(ledger.recover_receipt, run(99), "reviewer", "review_submission") == (
        "not_found"
    )
    assert code_of(ledger.get_status, grant) == "expired"


def test_refusals_record_no_payload(ledger, reviewing):
    _pipeline, grant = reviewing
    code_of(ledger.submit_review, grant, b'{"SECRET":"SECRET"}')
    code_of(ledger.submit_review, "SECRET", b"{}")
    assert not any(b"SECRET" in row[2] for row in rows(ledger, "events"))


def test_human_writes_are_idempotent(ledger):
    pipeline = Pipeline(ledger)
    before = ledger.snapshot()
    assert ledger.add_handoff(handoff_content()) == pipeline.handoff_id
    assert ledger.snapshot() == before
    first = pipeline.release()
    before = ledger.snapshot()
    assert pipeline.release() == first
    assert ledger.snapshot() == before
    assert code_of(ledger.release, run(50), pipeline.implementer_run, pipeline.handoff_id) == (
        "conflict"
    )
    assert code_of(ledger.release, pipeline.review_run, run(50), pipeline.handoff_id) == (
        "conflict"
    )


# Concurrency and atomicity


def test_concurrent_duplicates_make_one_record(ledger, reviewing):
    pipeline, grant = reviewing
    payload = review(pipeline.handoff_id, finding())
    results = together(*[lambda: ledger.submit_review(grant, payload)] * 16)
    assert len(set(results)) == 1 and results[0].startswith("review_submission_")
    assert len(records(ledger, "review_submission")) == 1
    assert len(records(ledger, "finding")) == 1
    assert rows_used(ledger, "review_submission") == 1
    assert [e["request"] for e in events(ledger)].count("submit_review") == 1
    assert verify(ledger).ok


def test_concurrent_different_payloads_accept_exactly_one(ledger, reviewing):
    pipeline, grant = reviewing
    calls = [
        lambda n=n: ledger.submit_review(
            grant, review(pipeline.handoff_id, finding(claim=f"claim {n}"))
        )
        for n in range(16)
    ]
    results = together(*calls)
    assert sum(result.startswith("review_submission_") for result in results) == 1
    assert results.count("conflict") == 15
    assert len(records(ledger, "review_submission")) == 1
    assert len(records(ledger, "finding")) == 1
    assert verify(ledger).ok


def test_concurrent_refusals_use_exactly_two_attempts(ledger, reviewing):
    _pipeline, grant = reviewing
    results = together(*[lambda: ledger.submit_review(grant, b"{}")] * 16)
    assert sorted(results) == ["attempts_exhausted"] * 14 + ["invalid_schema"] * 2
    assert rows_used(ledger, "review_submission") == 2
    assert verify(ledger).ok


def test_concurrent_grants_and_releases_happen_once(ledger):
    pipeline = Pipeline(ledger)
    grants = together(*[pipeline.reviewer_grant] * 8)
    assert sum(result.startswith("run_grant_") for result in grants) == 1
    assert grants.count("conflict") == 7
    ledger.close_grant(next(item for item in grants if item.startswith("run_grant_")))
    assert len(set(together(*[pipeline.release] * 8))) == 1
    assert len(records(ledger, "release")) == 1
    assert verify(ledger).ok


@pytest.mark.parametrize("fail_at", ["second_finding", "event"])
def test_interrupted_submission_leaves_nothing(ledger, reviewing, monkeypatch, fail_at):
    pipeline, grant = reviewing
    payload = review(pipeline.handoff_id, finding(claim="first"), finding(claim="second"))
    before = ledger.snapshot()
    original = ledger._store

    def failing_store(request, record_type, content, **kwargs):
        if record_type == "finding" and content["claim"] == "second":
            raise RuntimeError("interrupted")
        return original(request, record_type, content, **kwargs)

    def failing_event(*_args):
        raise RuntimeError("interrupted")

    with monkeypatch.context() as patched:
        if fail_at == "second_finding":
            patched.setattr(ledger, "_store", failing_store)
        else:
            patched.setattr(ledger, "_append_event", failing_event)
        with pytest.raises(RuntimeError):
            ledger.submit_review(grant, payload)
    assert ledger.snapshot() == before
    ledger.submit_review(grant, payload)
    assert verify(ledger).ok


CHILD = """
import os, sys
from tiny_capacity_lab.handoff import Ledger

path, grant, handoff = sys.argv[1:]
ledger = Ledger(path, "exp-synthetic", clock=lambda: int(os.environ["CLOCK_MS"]))
ledger._append_event = lambda *args: os._exit(7)  # after the inserts, before commit
payload = '{"findings":[],"handoff_id":"' + handoff + '"}'
ledger.submit_review(grant, payload.encode())
"""


def test_a_killed_writer_leaves_nothing(tmp_path, clock):
    path = tmp_path / "ledger.sqlite"
    with Ledger(path, EXPERIMENT, clock=clock) as ledger:
        pipeline = Pipeline(ledger)
        grant = pipeline.reviewer_grant()
        before = ledger.snapshot()
    source = Path(tiny_capacity_lab.__file__).parents[1]
    child = subprocess.run(
        [sys.executable, "-c", CHILD, str(path), grant, pipeline.handoff_id],
        env={
            **os.environ,
            "PYTHONPATH": str(source),
            "PYTHONDONTWRITEBYTECODE": "1",
            "CLOCK_MS": str(START_MS),
        },
        capture_output=True,
        timeout=60,
    )
    assert child.returncode == 7, child.stderr
    with Ledger(path, EXPERIMENT, clock=clock) as ledger:  # the lock died with the child
        assert ledger.snapshot() == before
        assert verify(ledger).ok
        ledger.submit_review(grant, review(pipeline.handoff_id))


def test_state_survives_a_restart(tmp_path, clock):
    path = tmp_path / "ledger.sqlite"
    with Ledger(path, EXPERIMENT, clock=clock) as ledger:
        pipeline = Pipeline(ledger)
        grant = pipeline.reviewer_grant()
        ledger.close_grant(grant)
    with Ledger(path, EXPERIMENT, clock=lambda: 0) as ledger:
        assert code_of(ledger.get_status, grant) == "expired"
        assert verify(ledger).ok


def test_one_writer_and_private_files(tmp_path, clock):
    path = tmp_path / "ledger.sqlite"
    with Ledger(path, EXPERIMENT, clock=clock):
        with pytest.raises(LedgerInUse):
            Ledger(path, EXPERIMENT, clock=clock)
        assert path.stat().st_mode & 0o777 == 0o600
    with pytest.raises(ValueError):
        Ledger(path, "exp-other", clock=clock)
    Ledger(path, EXPERIMENT, clock=clock).close()


def test_a_ledger_inside_a_work_tree_is_refused(tmp_path):
    (tmp_path / "repo" / ".git").mkdir(parents=True)
    (tmp_path / "repo" / "data").mkdir()
    with pytest.raises(ValueError):
        Ledger(tmp_path / "repo" / "data" / "ledger.sqlite", EXPERIMENT)


@pytest.mark.parametrize(
    "table",
    [
        "meta",
        "records",
        "events",
        "accepted",
        "attempts",
        "grants",
        "releases",
        "grant_ends",
        "superseded",
        "voided_runs",
        "closed",
    ],
)
def test_the_database_refuses_rewrites(ledger, table):
    pipeline = Pipeline(ledger)
    pipeline.reviewed(finding())
    ledger.supersede(pipeline.implementer_grant(), "maintainer", "synthetic")
    ledger.close_experiment()
    assert rows(ledger, table)
    column = rows_columns(ledger.path, table)[0]
    db = sqlite3.connect(ledger.path)
    db.execute("PRAGMA recursive_triggers=ON")
    for statement in (
        f"UPDATE {table} SET {column} = {column}",
        f"DELETE FROM {table}",
        f"INSERT OR REPLACE INTO {table} SELECT * FROM {table} LIMIT 1",
    ):
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(statement)
    db.close()


def rows_columns(path, table: str) -> list[str]:
    db = sqlite3.connect(path)
    names = [row[1] for row in db.execute(f"PRAGMA table_info({table})")]
    db.close()
    return names


# Supersession


def void(ledger, identifier: str) -> str:
    return ledger.supersede(identifier, "maintainer", "synthetic reason")


def test_human_records_may_be_replaced(ledger):
    original = ledger.add_handoff(handoff_content())
    before = records(ledger)
    ledger.supersede(original, "maintainer", "synthetic", replacement=handoff_content())
    replacement, supersession = (
        records(ledger, "handoff")[-1],
        records(ledger, "supersession")[-1],
    )
    assert replacement["id"] != original  # identical content cannot collide
    assert replacement["supersedes_id"] == original
    assert supersession["content"]["replacement_id"] == replacement["id"]
    assert all(item in records(ledger) for item in before)  # nothing was rewritten
    assert code_of(void, ledger, original) == "conflict"
    assert code_of(ledger.add_handoff, handoff_content()) == "conflict"
    void(ledger, replacement["id"])  # a chain without forks
    assert verify(ledger).ok


@pytest.mark.parametrize(
    "record_type", ["review_submission", "acknowledgment", "release", "run_grant"]
)
def test_agent_and_control_records_can_only_be_voided(ledger, record_type):
    pipeline = Pipeline(ledger)
    pipeline.reviewed(finding())
    grant = pipeline.implementer_grant()
    ledger.submit_acknowledgment(grant, acknowledgment(view_hash(ledger, grant)))
    target = records(ledger, record_type)[0]
    assert code_of(
        ledger.supersede,
        target["id"],
        "maintainer",
        "synthetic",
        replacement=target["content"],
    ) == "wrong_state"
    void(ledger, target["id"])
    assert verify(ledger).ok


@pytest.mark.parametrize("record_type", ["finding", "supersession"])
def test_findings_and_supersessions_cannot_be_picked_off(ledger, record_type):
    pipeline = Pipeline(ledger)
    pipeline.reviewed(finding())
    void(ledger, ledger.add_handoff(handoff_content(task="spare")))
    assert code_of(void, ledger, records(ledger, record_type)[0]["id"]) == "wrong_state"


def test_an_invalid_replacement_writes_nothing(ledger):
    original = ledger.add_handoff(handoff_content())
    before = records(ledger)
    assert code_of(
        ledger.supersede, original, "maintainer", "synthetic", replacement={"stage": "x"}
    ) == "invalid_schema"
    assert records(ledger) == before
    assert rows(ledger, "superseded") == []


def test_voided_review_is_left_out_of_later_releases(ledger):
    pipeline = Pipeline(ledger)
    grant = pipeline.reviewer_grant()
    submission = ledger.submit_review(grant, review(pipeline.handoff_id, finding()))
    void(ledger, submission)
    assert code_of(ledger.get_status, grant) == "expired"  # the run was still open
    pipeline.release()
    assert records(ledger, "release")[0]["content"] == {
        "review_run_id": pipeline.review_run,
        "review_status": "missing",
        "finding_ids": [],
    }
    assert len(records(ledger, "finding")) == 1
    assert code_of(pipeline.reviewer_grant) == "conflict"  # no new slot
    assert rows_used(ledger, "review_submission") == 1  # attempts are not reset


def test_voiding_a_released_review_voids_the_unfinished_implementer(ledger):
    pipeline = Pipeline(ledger)
    submission = pipeline.reviewed(finding())
    release = records(ledger, "release")[0]
    grant = pipeline.implementer_grant()
    void(ledger, submission)
    assert code_of(ledger.get_findings, grant) == "expired"
    assert records(ledger, "release") == [release]
    assert verify(ledger).ok


def test_voiding_leaves_a_finished_run_as_it_was(ledger):
    pipeline = Pipeline(ledger)
    submission = pipeline.reviewed(finding())
    grant = pipeline.implementer_grant()
    ledger.submit_dispositions(grant, dispositions(*pipeline.released_ids()))
    ledger.close_grant(grant)
    void(ledger, submission)
    assert rows(ledger, "voided_runs") == []


def test_superseding_a_handoff_voids_every_run_that_used_it(ledger):
    pipeline = Pipeline(ledger)
    pipeline.reviewed(finding())
    unused_implementer = Pipeline(ledger, number=4, handoff_id=pipeline.handoff_id)
    unused_implementer.release()
    reviewer = Pipeline(ledger, number=8, handoff_id=pipeline.handoff_id).reviewer_grant()
    void(ledger, pipeline.handoff_id)
    assert code_of(ledger.get_status, reviewer) == "expired"
    assert code_of(pipeline.implementer_grant) == "wrong_state"
    assert code_of(unused_implementer.implementer_grant) == "wrong_state"
    assert verify(ledger).ok


def test_voided_release_cannot_be_repeated(ledger):
    pipeline = Pipeline(ledger)
    identifier = pipeline.release()
    void(ledger, identifier)
    assert code_of(pipeline.release) == "conflict"
    assert code_of(pipeline.implementer_grant) == "wrong_state"


def test_a_closed_experiment_accepts_nothing_more(ledger):
    pipeline = Pipeline(ledger)
    frozen = ledger.freeze()
    closed = ledger.close_experiment()
    assert closed == ledger.head()
    for call in (
        lambda: void(ledger, pipeline.handoff_id),
        lambda: ledger.add_handoff(handoff_content(task="late")),
        pipeline.reviewer_grant,
        pipeline.release,
        ledger.freeze,
    ):
        assert code_of(call) == "wrong_state"
    assert verify(ledger, checkpoints=(frozen, closed)).ok


def test_agents_cannot_set_origin(ledger, reviewing):
    pipeline, grant = reviewing
    payload = raw(
        {"handoff_id": pipeline.handoff_id, "findings": [finding(origin="seeded")]}
    )
    assert code_of(ledger.submit_review, grant, payload) == "invalid_schema"
    assert records(ledger, "finding") == []


def test_one_run_id_may_cover_both_stages_of_a_pipeline_run(ledger):
    pipeline = Pipeline(ledger)
    pipeline.implementer_run = pipeline.review_run
    pipeline.reviewed(finding())
    grant = pipeline.implementer_grant()
    ledger.submit_dispositions(grant, dispositions(*pipeline.released_ids()))
    assert verify(ledger).ok


@pytest.mark.parametrize(("actor", "reason"), [("Not Valid", "synthetic"), ("maintainer", "")])
def test_a_refusal_after_an_insert_rolls_the_insert_back(ledger, actor, reason):
    original = ledger.add_handoff(handoff_content())
    before = records(ledger)
    # The valid replacement is inserted before the supersession record is refused.
    assert code_of(
        ledger.supersede, original, actor, reason, replacement=handoff_content(task="new")
    ) == "invalid_schema"
    assert records(ledger) == before
    assert rows(ledger, "superseded") == []
    assert events(ledger)[-1]["record_ids"] == []
    assert verify(ledger).ok


# The acknowledged view must be the one the grant serves


@pytest.fixture
def implementing(ledger):
    pipeline = Pipeline(ledger)
    pipeline.reviewed(finding())
    return pipeline, pipeline.implementer_grant()


def test_acknowledging_the_served_bytes_is_accepted(ledger, implementing):
    _pipeline, grant = implementing
    served = hashlib.sha256(ledger.get_handoff(grant)).hexdigest()
    ledger.submit_acknowledgment(grant, acknowledgment(served))
    assert records(ledger, "acknowledgment")[0]["content"]["view_sha256"] == served


@pytest.mark.parametrize("wrong", ["arbitrary", "reviewer_view", "findings_response"])
def test_a_wrong_view_hash_is_refused_and_can_be_repaired(ledger, implementing, wrong):
    _pipeline, grant = implementing
    reviewer = next(
        item for item in records(ledger, "run_grant") if item["content"]["role"] == "reviewer"
    )
    hashes = {
        "arbitrary": "1" * 64,
        "reviewer_view": reviewer["content"]["view_hash"],
        "findings_response": hashlib.sha256(ledger.get_findings(grant)).hexdigest(),
    }
    before = records(ledger)
    refused = acknowledgment(hashes[wrong])
    assert code_of(ledger.submit_acknowledgment, grant, refused) == "invalid_schema"
    assert records(ledger) == before
    assert events(ledger)[-1]["result"] == "invalid_schema"
    assert rows_used(ledger, "acknowledgment") == 1
    ledger.submit_acknowledgment(grant, acknowledgment(view_hash(ledger, grant)))
    assert rows_used(ledger, "acknowledgment") == 2
    assert verify(ledger).ok


def test_a_stale_view_hash_is_refused(ledger):
    first = Pipeline(ledger)
    first.reviewed()
    stale = view_hash(ledger, first.implementer_grant())
    ledger.supersede(
        first.handoff_id,
        "maintainer",
        "synthetic",
        replacement=handoff_content(patch="revised patch"),
    )
    revised = records(ledger, "handoff")[-1]["id"]
    second = Pipeline(ledger, number=5, handoff_id=revised)
    second.reviewed()
    grant = second.implementer_grant()
    assert code_of(ledger.submit_acknowledgment, grant, acknowledgment(stale)) == (
        "invalid_schema"
    )
    ledger.submit_acknowledgment(grant, acknowledgment(view_hash(ledger, grant)))


def test_two_wrong_view_hashes_exhaust_the_attempts(ledger, implementing):
    _pipeline, grant = implementing
    for _ in range(2):
        refused = acknowledgment("1" * 64)
        assert code_of(ledger.submit_acknowledgment, grant, refused) == "invalid_schema"
    valid = acknowledgment(view_hash(ledger, grant))
    assert code_of(ledger.submit_acknowledgment, grant, valid) == "attempts_exhausted"
    assert records(ledger, "acknowledgment") == []


def test_retries_after_an_accepted_acknowledgment(ledger, implementing):
    _pipeline, grant = implementing
    valid = acknowledgment(view_hash(ledger, grant))
    first = ledger.submit_acknowledgment(grant, valid)
    before = ledger.snapshot()
    assert ledger.submit_acknowledgment(grant, valid) == first
    assert ledger.snapshot() == before
    other = acknowledgment("1" * 64)
    assert code_of(ledger.submit_acknowledgment, grant, other) == "conflict"
    assert len(records(ledger, "acknowledgment")) == 1


# record_missing follows the grant's lifecycle


@pytest.mark.parametrize(
    ("state", "outcome"),
    [
        ("issued", "wrong_state"),
        ("closed", "expired"),
        ("revoked", "expired"),
        ("expired", "expired"),
        ("voided", "expired"),
        ("experiment_closed", "wrong_state"),
    ],
)
def test_record_missing_needs_an_active_grant(ledger, clock, state, outcome):
    pipeline = Pipeline(ledger)
    later = {"starts_at_ms": clock.now + MINUTE_MS} if state == "issued" else {}
    grant = pipeline.reviewer_grant(**later)
    if state == "closed":
        ledger.close_grant(grant)
    elif state == "revoked":
        ledger.revoke_grant(grant)
    elif state == "expired":
        clock.now += 30 * MINUTE_MS
    elif state == "voided":
        ledger.supersede(grant, "maintainer", "synthetic")
    elif state == "experiment_closed":
        ledger.close_experiment()
    assert code_of(ledger.record_missing, grant, "review_submission") == outcome
    assert rows(ledger, "attempts") == []
    last = events(ledger)[-1]
    assert (last["request"], last["result"]) == ("record_missing_review_submission", outcome)
    assert verify(ledger).ok


def test_record_missing_events_name_the_type(ledger, implementing):
    _pipeline, grant = implementing
    ledger.record_missing(grant, "disposition_set")
    assert events(ledger)[-1]["request"] == "record_missing_disposition_set"
    assert code_of(ledger.record_missing, grant, "Not A Type") == "invalid_schema"
    assert events(ledger)[-1]["request"] == "record_missing"
    assert verify(ledger).ok


# A lost release row gives a contract error, not a crash


@pytest.mark.parametrize("operation", ["get_findings", "submit_dispositions"])
def test_a_lost_release_is_a_typed_refusal(ledger, implementing, operation):
    pipeline, grant = implementing
    tamper(ledger, "releases", "DELETE FROM releases")
    arguments = [grant]
    if operation == "submit_dispositions":
        arguments.append(dispositions())
    assert code_of(getattr(ledger, operation), *arguments) == "wrong_state"
    assert events(ledger)[-1]["result"] == "wrong_state"
    assert not verify(ledger).ok
