"""Deterministic exports, verification and tamper detection."""

import json
import random

import pytest

from tests.handoff_support import (
    EXPERIMENT,
    Clock,
    Pipeline,
    acknowledgment,
    code_of,
    dispositions,
    finding,
    handoff_content,
    records,
    review,
    run,
    tamper,
    view_hash,
)
from tiny_capacity_lab.handoff import Ledger, build_export, verify, write_export
from tiny_capacity_lab.handoff.canonical import sha256_hex


def story(ledger) -> None:
    """A full synthetic pipeline with a refusal, evidence and a supersession."""
    pipeline = Pipeline(ledger)
    pipeline.reviewed(finding(claim="caf\u00e9 \u20ac \U0001f600"))
    grant = pipeline.implementer_grant()
    code_of(ledger.submit_acknowledgment, grant, b"{}")
    ledger.submit_acknowledgment(grant, acknowledgment(view_hash(ledger, grant)))
    ledger.submit_dispositions(grant, dispositions(*pipeline.released_ids()))
    ledger.close_grant(grant)
    ledger.add_evidence_ref("synthetic-log", "synthetic", b"synthetic evidence")
    unknown = {"source_class": "unknown", "source": "cli_structured_output", "extracted": False}
    names = ("model", "cli_version", "effort", "usage", "tool_calls", "duration_ms")
    fields = {name: unknown for name in (*names, "binary_hash")}
    ledger.add_provenance(pipeline.review_run, "reviewer", fields)
    spare = ledger.add_handoff(handoff_content(task="spare"))
    ledger.supersede(spare, "maintainer", "synthetic reason")


def lines(files: dict, name: str) -> list[dict]:
    assert files[name].endswith(b"\n")
    return [json.loads(line) for line in files[name].splitlines()]


def test_same_state_gives_the_same_bytes(tmp_path):
    exports = []
    for name in ("first", "second"):
        with Ledger(tmp_path / f"{name}.sqlite", EXPERIMENT, clock=Clock()) as ledger:
            story(ledger)
            head = ledger.head()
            exports.append((build_export(ledger), build_export(ledger, "scoring")))
            assert ledger.head() == head  # exporting changes nothing
        with Ledger(tmp_path / f"{name}.sqlite", EXPERIMENT, clock=Clock()) as ledger:
            assert (build_export(ledger), build_export(ledger, "scoring")) == exports[-1]
    assert exports[0] == exports[1]


def test_full_export_layout(ledger):
    story(ledger)
    files = build_export(ledger)
    assert sorted(files) == ["events.jsonl", "manifest.json", "records.jsonl"]
    exported = lines(files, "records.jsonl")
    order = [(item["schema"], item["id"]) for item in exported]
    assert order == sorted(order)
    assert len(exported) == len(records(ledger))
    events = lines(files, "events.jsonl")
    assert [event["seq"] for event in events] == list(range(1, len(events) + 1))
    manifest = json.loads(files["manifest.json"])
    assert manifest["kind"] == "full"
    for entry in manifest["files"]:
        data = files[entry["name"]]
        assert entry == {
            "name": entry["name"],
            "records": data.count(b"\n"),
            "sha256": sha256_hex(data),
        }
    assert str(ledger.path.parent).encode() not in b"".join(files.values())


def test_scoring_export_leaves_out_delivery_detail(ledger):
    story(ledger)
    files = build_export(ledger, "scoring")
    assert sorted(files) == ["manifest.json", "records.jsonl"]
    exported = lines(files, "records.jsonl")
    assert {item["schema"] for item in exported} == {
        f"tcl.{name}/1"
        for name in (
            "handoff",
            "review_submission",
            "finding",
            "release",
            "acknowledgment",
            "disposition_set",
        )
    }
    body = files["records.jsonl"]
    for word in (b"provenance", b"usage", b"starts_at", b"expires_at", b'"time"'):
        assert word not in body


def test_superseded_and_dependent_records_are_marked(ledger):
    pipeline = Pipeline(ledger)
    submission = pipeline.reviewed(finding())
    original = ledger.add_handoff(handoff_content(task="spare"))
    ledger.supersede(original, "maintainer", "synthetic", replacement=handoff_content())
    ledger.supersede(submission, "maintainer", "synthetic")
    by_type = {}
    for item in lines(build_export(ledger), "records.jsonl"):
        by_type.setdefault(item["schema"], {})[item["id"]] = item
    assert by_type["tcl.review_submission/1"][submission]["voided"] is True
    assert "superseded_by" in by_type["tcl.handoff/1"][original]
    for schema in ("tcl.finding/1", "tcl.release/1"):
        (item,) = by_type[schema].values()
        assert item["depends_on_superseded"] is True
    assert "depends_on_superseded" not in by_type["tcl.handoff/1"][pipeline.handoff_id]


def test_write_export(ledger, tmp_path):
    story(ledger)
    target = write_export(ledger, tmp_path / "out")
    assert {path.name: path.read_bytes() for path in target.iterdir()} == build_export(ledger)
    with pytest.raises(FileExistsError):
        write_export(ledger, target)
    (tmp_path / "repo" / ".git").mkdir(parents=True)
    with pytest.raises(ValueError):
        write_export(ledger, tmp_path / "repo" / "out")


def test_clean_ledger_verifies_and_reports_evidence(ledger):
    story(ledger)
    head = ledger.head()
    (reference,) = records(ledger, "evidence_ref")
    report = verify(ledger, checkpoints=(head,))
    assert report.ok and report.evidence == {reference["id"]: "unverified"}
    report = verify(ledger, evidence_reader=lambda _digest: b"synthetic evidence")
    assert report.ok and report.evidence == {reference["id"]: "verified"}
    report = verify(ledger, evidence_reader=lambda _digest: b"changed")
    assert not report.ok and report.evidence == {reference["id"]: "failed"}
    assert records(ledger, "evidence_ref") == [reference]


@pytest.mark.parametrize(
    ("table", "statement"),
    [
        (
            "records",
            "UPDATE records SET body = CAST(replace(CAST(body AS TEXT), 'synthetic task', "
            "'rewritten task') AS BLOB) WHERE type = 'handoff'",
        ),
        (
            "events",
            "UPDATE events SET body = CAST(replace(CAST(body AS TEXT), 'invalid_schema', "
            "'conflict') AS BLOB)",
        ),
        ("events", "DELETE FROM events WHERE seq = 2"),
        ("records", "DELETE FROM records WHERE type = 'finding'"),
        ("records", "DELETE FROM records WHERE type = 'acknowledgment'"),
        ("accepted", "DELETE FROM accepted WHERE submission_type = 'acknowledgment'"),
        ("grants", "DELETE FROM grants WHERE role = 'reviewer'"),
        ("superseded", "DELETE FROM superseded"),
        ("releases", "DELETE FROM releases"),
    ],
)
def test_tampering_is_reported(ledger, table, statement):
    story(ledger)
    tamper(ledger, table, statement)
    assert not verify(ledger).ok


def test_a_truncated_tail_needs_the_kept_head(ledger):
    story(ledger)
    ledger.add_handoff(handoff_content(task="last"))
    code_of(ledger.get_handoff, "missing")
    head = ledger.head()
    tamper(ledger, "events", "DELETE FROM events WHERE seq = ?", head[0])
    assert verify(ledger).ok  # a consistent shorter history passes on its own
    assert verify(ledger, checkpoints=(head,)).problems == (
        f"checkpoint {head[0]}: head does not match",
    )


@pytest.mark.parametrize(
    ("table", "statement"),
    [
        ("events", "UPDATE events SET body = CAST(body AS TEXT) WHERE seq = 1"),
        ("events", "UPDATE events SET body = x'35' WHERE seq = 1"),
        ("events", "UPDATE events SET time_ms = time_ms + 1 WHERE seq = 1"),
        ("events", "UPDATE events SET time_ms = 'later' WHERE seq = 1"),
        ("records", "UPDATE records SET body = x'35' WHERE type = 'handoff'"),
        ("records", "UPDATE records SET body = x'ff' WHERE type = 'finding'"),
        ("records", "UPDATE records SET type = 'unknown' WHERE type = 'finding'"),
        (
            "records",
            "UPDATE records SET body = CAST(replace(CAST(body AS TEXT), '\"position\":0', "
            "'\"position\":\"x\"') AS BLOB) WHERE type = 'finding'",
        ),
    ],
)
def test_damaged_rows_are_reported_not_raised(ledger, table, statement):
    story(ledger)
    tamper(ledger, table, statement)
    assert not verify(ledger).ok


def state_story(ledger) -> None:
    """`story`, plus a row or more in every state table."""
    story(ledger)
    missing = Pipeline(ledger, number=5)
    missing.release()
    grant = missing.implementer_grant()
    ledger.record_missing(grant, "acknowledgment")
    ledger.revoke_grant(grant)
    voided = Pipeline(ledger, number=8)
    ledger.supersede(voided.reviewer_grant(), "maintainer", "synthetic reason")
    ledger.close_experiment()


STATE_TAMPERING = [
    ("grant_ends", "DELETE FROM grant_ends WHERE state = 'revoked'"),
    ("grant_ends", "DELETE FROM grant_ends WHERE state = 'closed'"),
    ("grant_ends", "UPDATE grant_ends SET state = 'closed' WHERE state = 'revoked'"),
    ("grant_ends", "INSERT INTO grant_ends VALUES ('run_grant_x', 'revoked')"),
    ("voided_runs", "DELETE FROM voided_runs"),
    ("voided_runs", "UPDATE voided_runs SET run_id = run_id || 'x'"),
    ("voided_runs", "INSERT INTO voided_runs VALUES ('run_x', 'reviewer')"),
    ("closed", "DELETE FROM closed"),
    ("attempts", "DELETE FROM attempts"),
    ("attempts", "DELETE FROM attempts WHERE n = 2"),
    ("attempts", "UPDATE attempts SET run_id = run_id || 'x'"),
    ("attempts", "INSERT INTO attempts VALUES ('run_x', 'reviewer', 'review_submission', 1)"),
    ("accepted", "UPDATE accepted SET run_id = run_id || 'x'"),
    ("grants", "UPDATE grants SET run_id = run_id || 'x'"),
    ("grants", "UPDATE grants SET handoff_id = 'handoff_x'"),
    ("releases", "UPDATE releases SET implementer_run_id = implementer_run_id || 'x'"),
    ("releases", "UPDATE releases SET review_run_id = review_run_id || 'x'"),
    ("superseded", "UPDATE superseded SET replacement_id = 'handoff_x'"),
    ("superseded", "DELETE FROM superseded"),
]


def test_every_state_table_matches_a_clean_history(ledger):
    state_story(ledger)
    tables = ledger.snapshot()
    assert all(tables[table] for table, _statement in STATE_TAMPERING)
    assert verify(ledger).problems == ()


@pytest.mark.parametrize(("table", "statement"), STATE_TAMPERING)
def test_altered_state_is_reported(ledger, table, statement):
    state_story(ledger)
    tamper(ledger, table, statement)
    assert verify(ledger).problems == (f"state: {table} does not match the event history",)


def test_removing_a_revocation_with_its_event_needs_the_kept_head(ledger):
    pipeline = Pipeline(ledger)
    grant = pipeline.reviewer_grant()
    ledger.revoke_grant(grant)
    head = ledger.head()
    tamper(ledger, "grant_ends", "DELETE FROM grant_ends")
    assert not verify(ledger).ok  # the state alone
    tamper(ledger, "events", "DELETE FROM events WHERE seq = ?", head[0])
    assert verify(ledger).ok  # the limit of what the file can show about itself
    assert not verify(ledger, checkpoints=(head,)).ok


def random_history(ledger, clock, seed: int) -> set[str]:
    """Random operations, valid or not. Returns the tables that got rows."""
    rng = random.Random(seed)
    handoffs = [ledger.add_handoff(handoff_content())]
    runs = [run(number) for number in range(3)]
    grants: list[str] = []

    def submit():
        grant = rng.choice(grants)
        record = next(item for item in records(ledger, "run_grant") if item["id"] == grant)
        content = record["content"]
        if content["role"] == "reviewer":
            call, good = ledger.submit_review, review(content["handoff_id"], finding())
        elif rng.random() < 0.5:
            call, good = ledger.submit_acknowledgment, acknowledgment(content["view_hash"])
        else:
            released = next(
                item["content"]["finding_ids"]
                for item in records(ledger, "release")
                if item["run_id"] == record["run_id"]
            )
            call, good = ledger.submit_dispositions, dispositions(*released)
        call(grant, good if rng.random() < 0.6 else b"{}")

    def supersede():
        target = rng.choice(records(ledger))
        replacement = None
        if target["schema"] == "tcl.handoff/1" and rng.random() < 0.5:
            replacement = handoff_content(task=f"task {len(handoffs)}")
        ledger.supersede(target["id"], "maintainer", "synthetic", replacement=replacement)
        if replacement:
            handoffs.append(records(ledger, "handoff")[-1]["id"])

    actions = {
        "grant": lambda: grants.append(
            ledger.issue_grant(
                rng.choice(runs),
                rng.choice(("reviewer", "implementer")),
                rng.choice(handoffs),
                "maintainer",
            )
        ),
        "release": lambda: ledger.release(
            rng.choice(runs), rng.choice(runs), rng.choice(handoffs)
        ),
        "submit": submit,
        "missing": lambda: ledger.record_missing(
            rng.choice(grants),
            rng.choice(("review_submission", "acknowledgment", "disposition_set")),
        ),
        "end": lambda: rng.choice((ledger.close_grant, ledger.revoke_grant))(rng.choice(grants)),
        "supersede": supersede,
        "close": ledger.close_experiment,
    }
    names = list(actions)
    weights = (25, 15, 40, 10, 6, 4, 0.5)
    for _ in range(120):
        name = rng.choices(names, weights)[0]
        if not grants and name in ("submit", "missing", "end"):
            continue
        clock.now += rng.choice((0, 1, 1_000, 60_000))
        code_of(actions[name])
    return {table for table, rows in ledger.snapshot().items() if rows}


def test_replay_agrees_with_the_writer_over_random_histories(tmp_path):
    populated: set[str] = set()
    for seed in range(12):
        clock = Clock()
        with Ledger(tmp_path / f"{seed}.sqlite", EXPERIMENT, clock=clock) as ledger:
            populated |= random_history(ledger, clock, seed)
            assert verify(ledger).problems == (), f"seed {seed}"
    assert populated >= {table for table, _statement in STATE_TAMPERING}
