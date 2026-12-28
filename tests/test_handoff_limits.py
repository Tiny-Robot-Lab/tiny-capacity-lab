"""One below, at and one above each total size limit: submission, record and export."""

import pytest

from tests.handoff_support import (
    EXPERIMENT,
    Clock,
    Pipeline,
    code_of,
    events,
    finding,
    handoff_content,
    records,
    review,
    run,
    view_hash,
)
from tiny_capacity_lab.handoff import Ledger, build_export, canonical_bytes, write_export

RECORD_LIMIT = 262_144
EXPORT_LIMIT = 1_048_576
OFFSETS = [(-1, "accepted"), (0, "accepted"), (1, "too_large")]


def test_the_limits_are_the_approved_values():
    from tiny_capacity_lab.handoff import schemas

    assert schemas.MAX_FINDINGS == 64
    assert schemas.MAX_TEXT_BYTES == 4_096
    assert schemas.MAX_RECORD_BYTES == schemas.MAX_SUBMISSION_BYTES == RECORD_LIMIT
    assert schemas.MAX_EXPORT_BYTES == EXPORT_LIMIT
    assert schemas.MAX_PATH_BYTES == 512
    assert schemas.STAGE_TIME_LIMIT_MS == 20 * 60_000
    assert schemas.MAX_GRANT_LIFETIME_MS == 30 * 60_000


@pytest.mark.parametrize(("offset", "outcome"), OFFSETS)
def test_raw_submission_limit(ledger, offset, outcome):
    pipeline = Pipeline(ledger)
    grant = pipeline.reviewer_grant()
    payload = review(pipeline.handoff_id, finding())
    padded = payload + b" " * (RECORD_LIMIT + offset - len(payload))
    before = records(ledger)
    assert code_of(ledger.submit_review, grant, padded) == outcome
    if outcome != "accepted":
        assert records(ledger) == before
        assert events(ledger)[-1]["result"] == "too_large"


def record_size(record_type: str, content: dict, **identity) -> int:
    envelope = {
        "id": f"{record_type}_{'0' * 64}",
        "schema": f"tcl.{record_type}/1",
        "experiment_id": EXPERIMENT,
        "parent_ids": [],
        "content": content,
        **identity,
    }
    return len(canonical_bytes(envelope))


def sized_review(handoff_id: str, run_id: str, target: int) -> dict:
    """A review whose stored record is exactly `target` bytes, spread over 64 findings."""
    findings = [finding(claim="c" * 3800, evidence="e") for _ in range(64)]
    content = {"handoff_id": handoff_id, "findings": findings}
    missing = target - record_size(
        "review_submission", content, run_id=run_id, parent_ids=[handoff_id]
    )
    for item in findings:
        added = min(missing, 4000)
        item["evidence"] += "e" * added
        missing -= added
    assert missing == 0
    return content


@pytest.mark.parametrize(("offset", "outcome"), OFFSETS)
def test_submission_record_limit(ledger, offset, outcome):
    pipeline = Pipeline(ledger)
    grant = pipeline.reviewer_grant()
    content = sized_review(pipeline.handoff_id, pipeline.review_run, RECORD_LIMIT + offset)
    payload = canonical_bytes(content)
    assert len(payload) < RECORD_LIMIT  # so it is the record limit that decides
    assert code_of(ledger.submit_review, grant, payload) == outcome
    stored = records(ledger, "review_submission")
    if outcome == "accepted":
        assert len(canonical_bytes(stored[0])) == RECORD_LIMIT + offset
        assert len(records(ledger, "finding")) == 64
    else:
        assert stored == [] and records(ledger, "finding") == []


@pytest.mark.parametrize(("offset", "outcome"), OFFSETS)
def test_human_record_limit(ledger, offset, outcome):
    base = record_size("handoff", handoff_content(patch="p"))
    patch = "p" * (1 + RECORD_LIMIT + offset - base)
    assert code_of(ledger.add_handoff, handoff_content(patch=patch)) == outcome
    assert len(records(ledger, "handoff")) == int(outcome == "accepted")


def filled(path, last_patch: int) -> Ledger:
    ledger = Ledger(path, EXPERIMENT, clock=Clock())
    for number in range(4):
        ledger.add_handoff(handoff_content(task=f"task {number}", patch="p" * 200_000))
    ledger.add_handoff(handoff_content(task="last", patch="p" * last_patch))
    return ledger


def export_size(ledger) -> int:
    return sum(len(data) for data in build_export(ledger).values())


@pytest.mark.parametrize(("offset", "outcome"), OFFSETS)
def test_export_limit(tmp_path, offset, outcome):
    probe = 200_000
    with filled(tmp_path / "probe.sqlite", probe) as ledger:
        needed = probe + EXPORT_LIMIT + offset - export_size(ledger)
    with filled(tmp_path / "ledger.sqlite", needed) as ledger:
        destination = tmp_path / "export"
        assert code_of(write_export, ledger, destination) == outcome
        if outcome == "accepted":
            assert export_size(ledger) == EXPORT_LIMIT + offset
            assert sum(p.stat().st_size for p in destination.iterdir()) == EXPORT_LIMIT + offset
        else:
            assert sorted(p.name for p in tmp_path.iterdir() if "export" in p.name) == []


def test_an_over_limit_release_cannot_happen(ledger):
    """64 finding IDs, the most a release can list, stay far below the record limit."""
    content = {
        "review_run_id": run(1),
        "review_status": "submitted",
        "finding_ids": [f"finding_{'0' * 64}"] * 64,
    }
    assert record_size("release", content, run_id=run(2)) < 10_000


# Every field within its own limit, with the fields together over the record limit.


def spread(items: list, field, target: int, size) -> None:
    """Grow strings, none past the field limit, until `size()` is exactly `target`."""
    missing = target - size()
    for index, item in enumerate(items):
        added = min(missing, 4096 - len(item[field]))
        items[index][field] += "x" * added
        missing -= added
    assert missing == 0


def assert_record_limit(ledger, call, grant, payload, record_type, outcome) -> None:
    before = records(ledger)
    assert code_of(call, grant, payload) == outcome
    if outcome == "accepted":
        (stored,) = records(ledger, record_type)
        assert len(canonical_bytes(stored)) <= RECORD_LIMIT
    else:
        assert records(ledger) == before
        assert events(ledger)[-1]["result"] == "too_large"


@pytest.mark.parametrize(("offset", "outcome"), OFFSETS)
def test_acknowledgment_fields_together(ledger, offset, outcome):
    pipeline = Pipeline(ledger)
    pipeline.reviewed()
    grant = pipeline.implementer_grant()
    # A list of one-key holders, so that `spread` can grow each answer.
    answers = [{"text": "a" * 3900} for _ in range(64)]

    def content() -> dict:
        return {
            "view_sha256": view_hash(ledger, grant),
            "context_answers": [item["text"] for item in answers],
        }

    def size() -> int:
        identity = {"run_id": pipeline.implementer_run, "parent_ids": [pipeline.handoff_id]}
        return record_size("acknowledgment", content(), **identity)

    spread(answers, "text", RECORD_LIMIT + offset, size)
    payload = canonical_bytes(content())
    assert len(payload) < RECORD_LIMIT
    assert max(len(item["text"]) for item in answers) <= 4096
    assert_record_limit(
        ledger, ledger.submit_acknowledgment, grant, payload, "acknowledgment", outcome
    )


@pytest.mark.parametrize(("offset", "outcome"), OFFSETS)
def test_disposition_fields_together(ledger, offset, outcome):
    pipeline = Pipeline(ledger)
    pipeline.reviewed(*[finding(claim=f"claim {number}") for number in range(64)])
    grant = pipeline.implementer_grant()
    (release,) = records(ledger, "release")
    items = [
        {"finding_id": identifier, "decision": "accept", "reason": "r" * 3800}
        for identifier in pipeline.released_ids()
    ]

    def size() -> int:
        identity = {"run_id": pipeline.implementer_run, "parent_ids": [release["id"]]}
        return record_size("disposition_set", {"dispositions": items}, **identity)

    spread(items, "reason", RECORD_LIMIT + offset, size)
    payload = canonical_bytes({"dispositions": items})
    assert len(payload) < RECORD_LIMIT
    assert max(len(item["reason"]) for item in items) <= 4096
    assert_record_limit(
        ledger, ledger.submit_dispositions, grant, payload, "disposition_set", outcome
    )
