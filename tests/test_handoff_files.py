"""Staging, safe fixed-file ingestion, the records gate, reruns and role isolation."""

import json
import os
import re
import stat

import pytest

from tests.handoff_cli_support import (
    IMPLEMENTER_RUN,
    REVIEW_RUN,
    Cli,
    agent_acknowledge,
    agent_dispose,
    agent_review,
)
from tests.handoff_support import EXPERIMENT, MINUTE_MS, finding, raw
from tiny_capacity_lab.handoff import Ledger, canonical_bytes, files
from tiny_capacity_lab.handoff.canonical import sha256_hex


@pytest.fixture
def cli(tmp_path, capsys):
    return Cli(tmp_path, capsys)


def staged_reviewer(cli):
    handoff_id = cli.frozen()
    grant = cli.grant("reviewer", handoff_id)
    return handoff_id, grant, cli.stage(grant)


def record(cli, identifier):
    return next(json.loads(row[3]) for row in cli.rows("records") if row[0] == identifier)


# Staged bytes and isolation


def test_views_are_the_exact_bytes_the_ledger_serves(cli, clock):
    handoff_id, reviewer, review_folder = staged_reviewer(cli)
    served = (review_folder / "in" / "handoff.json").read_bytes()
    with Ledger(cli.ledger, EXPERIMENT, clock=clock) as ledger:
        assert ledger.get_handoff(reviewer) == served
    assert sha256_hex(served) == record(cli, reviewer)["content"]["view_hash"]
    assert sorted(path.name for path in (review_folder / "in").iterdir()) == ["handoff.json"]
    assert list((review_folder / "out").iterdir()) == []


def test_the_implementer_gets_the_view_hash_and_the_findings(cli, clock):
    grant, folder = cli.implementing()
    view = (folder / "in" / "handoff.json").read_bytes()
    assert (folder / "in" / "view.sha256").read_bytes() == sha256_hex(view).encode()
    assert sha256_hex(view) == record(cli, grant)["content"]["view_hash"]
    with Ledger(cli.ledger, EXPERIMENT, clock=clock) as ledger:
        assert ledger.get_handoff(grant) == view
        assert ledger.get_findings(grant) == (folder / "in" / "findings.json").read_bytes()
    for path in (folder / "in").iterdir():
        assert stat.S_IMODE(path.stat().st_mode) == 0o400


def test_no_stage_folder_holds_another_roles_material_or_a_grant_id(cli):
    handoff_id = cli.reviewed()
    implementer = cli.grant("implementer", handoff_id)
    folder = cli.stage(implementer)
    other_folder = next(path for path in cli.stages.iterdir() if path != folder)
    reviewer = next(row[2] for row in cli.rows("grants") if row[1] == "reviewer")
    submission = next(row[3] for row in cli.rows("accepted"))

    def everything(root):
        return b"".join(path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file())

    mine, theirs = everything(folder), everything(other_folder)
    for hidden in (b"synthetic criteria", b"review_criteria", b'"origin"', REVIEW_RUN.encode()):
        assert hidden not in mine
    for hidden in (b"synthetic notes", b"context_questions"):
        assert hidden not in theirs
    for identifier in (implementer, reviewer, submission):
        assert identifier.encode() not in mine + theirs
        assert identifier.split("_")[-1] not in str(folder) + str(other_folder)
    assert folder.name != other_folder.name and IMPLEMENTER_RUN not in str(folder)


def test_a_repeated_stage_changes_nothing_and_checks_the_files(cli):
    _, grant, folder = staged_reviewer(cli)
    events = cli.event_count()
    again = cli.ok("stage", grant, *cli.folders())
    assert again == {"stage_dir": str(folder), "already": True}
    assert cli.event_count() == events
    view = folder / "in" / "handoff.json"
    view.chmod(0o600)
    view.write_bytes(view.read_bytes() + b"\n")
    assert cli.run("stage", grant, *cli.folders())[0] == 5
    assert cli.ingest(grant)[0] == 5 and cli.event_count() == events


def test_ingest_never_reads_an_unknown_or_absent_folder_as_missing_records(cli, tmp_path):
    _, grant, folder = staged_reviewer(cli)
    events = cli.event_count()
    code, _ = cli.run("ingest", grant, "--stages", tmp_path / "typo", "--held", cli.held)
    assert code == 5
    code, _ = cli.run("ingest", grant, "--stages", cli.stages, "--held", tmp_path / "typo")
    assert code == 5
    folder.rename(tmp_path / "moved")
    assert cli.ingest(grant)[0] == 5
    assert cli.event_count() == events and cli.attempts("review_submission") == 0


@pytest.mark.parametrize("nested", ["held-inside", "stages-inside", "ledger-inside"])
def test_folders_that_would_expose_private_files_are_refused(cli, nested):
    _, grant, _ = staged_reviewer(cli)
    stages, held = cli.stages, cli.held
    if nested == "held-inside":
        held = stages / "held"
    elif nested == "stages-inside":
        stages = held / "stages"
    else:
        stages = cli.root
        held = cli.root.parent / "held"
    assert cli.run("stage", grant, "--stages", stages, "--held", held)[0] == 7


# Accepting, refusing and repairing


def test_a_valid_file_is_accepted_moved_aside_and_not_submitted_twice(cli):
    _, grant, folder = staged_reviewer(cli)
    agent_review(folder, finding())
    written = (folder / "out" / "review_submission.json").read_bytes()
    code, result = cli.ingest(grant)
    assert (code, result["gate"], result["repair_open"]) == (0, "passed", False)
    assert result["records"]["review_submission"]["status"] == "accepted"
    held = cli.held / folder.name / "1" / "review_submission.json"
    assert held.read_bytes() == written and list((folder / "out").iterdir()) == []
    events = cli.event_count()
    agent_review(folder)  # written after ingestion: a rerun does not look
    code, again = cli.ingest(grant)
    assert (code, again["already"], cli.event_count()) == (0, True, events)
    assert cli.attempts("review_submission") == 1


def test_a_missing_file_uses_the_first_attempt_once(cli):
    _, grant, folder = staged_reviewer(cli)
    code, result = cli.ingest(grant)
    assert (code, result["records"]["review_submission"]) == (1, {"status": "missing"})
    assert cli.attempts("review_submission") == 1
    assert json.loads((folder / "in" / "repair.json").read_bytes()) == {
        "errors": [],
        "missing": ["review_submission"],
    }
    events = cli.event_count()
    assert cli.ingest(grant)[0] == 1
    assert cli.event_count() == events


def bad_files(handoff_id):
    good = raw({"handoff_id": handoff_id, "findings": []})
    return {
        "fence": (b"```json\n" + good + b"\n```", "invalid_schema"),
        "prefix": (b"Here is the review: " + good, "invalid_schema"),
        "bom": (b"\xef\xbb\xbf" + good, "invalid_schema"),
        "duplicate-key": (good[:-1] + b',"findings":[]}', "invalid_schema"),
        "float": (good[:-1] + b',"extra":1.5}', "invalid_schema"),
        "other-handoff": (raw({"handoff_id": "handoff_" + "0" * 64, "findings": []}), "not_found"),
        "oversize": (b" " * 300_000 + good, "too_large"),
        "empty": (b"", "invalid_schema"),
    }


@pytest.mark.parametrize("name", list(bad_files("x")))
def test_exact_bytes_reach_the_validator(cli, name):
    handoff_id, grant, folder = staged_reviewer(cli)
    data, expected = bad_files(handoff_id)[name]
    (folder / "out" / "review_submission.json").write_bytes(data)
    code, result = cli.ingest(grant)
    entry = result["records"]["review_submission"]
    assert (code, entry["status"], entry["error"]["code"]) == (1, "refused", expected)
    assert cli.attempts("review_submission") == 1
    kept = (cli.held / folder.name / "1" / "review_submission.json").read_bytes()
    assert kept == data[: 262_144 + 1]


def test_one_repair_after_a_refusal_keeps_the_first_attempt(cli):
    handoff_id, grant, folder = staged_reviewer(cli)
    (folder / "out" / "review_submission.json").write_bytes(b"not json")
    cli.ingest(grant)
    repair = (folder / "in" / "repair.json").read_bytes()
    assert repair == canonical_bytes(
        {
            "errors": [
                {
                    "code": "invalid_schema",
                    "detail": "input is not strict UTF-8 JSON",
                    "submission_type": "review_submission",
                }
            ],
            "missing": [],
        }
    )
    agent_review(folder, finding())
    code, result = cli.ingest(grant, "--repair")
    assert (code, result["gate"], result["invocation"]) == (0, "passed", 2)
    base = cli.held / folder.name
    assert (base / "1" / "review_submission.json").read_bytes() == b"not json"
    assert (base / "2" / "review_submission.json").exists()
    events = cli.event_count()
    assert cli.ingest(grant, "--repair")[1]["already"] is True
    assert cli.ingest(grant)[1]["gate"] == "passed"
    assert cli.event_count() == events


def test_there_is_no_second_repair(cli):
    _, grant, folder = staged_reviewer(cli)
    (folder / "out" / "review_submission.json").write_bytes(b"not json")
    cli.ingest(grant)
    (folder / "out" / "review_submission.json").write_bytes(b"still not json")
    code, result = cli.ingest(grant, "--repair")
    assert (code, result["repair_open"], cli.attempts("review_submission")) == (1, False, 2)
    agent_review(folder, finding())
    events = cli.event_count()
    code, again = cli.ingest(grant, "--repair")
    assert (code, again["already"], cli.event_count()) == (1, True, events)
    assert cli.ingest(grant)[1]["repair_open"] is False


def test_a_repair_ingest_before_any_repaired_file_uses_nothing(cli):
    _, grant, folder = staged_reviewer(cli)
    assert cli.ingest(grant, "--repair")[0] == 3  # before the first ingest
    cli.ingest(grant)
    events = cli.event_count()
    assert cli.ingest(grant, "--repair")[0] == 3
    assert cli.event_count() == events and not (cli.held / folder.name / "2").exists()
    agent_review(folder, finding())
    assert cli.ingest(grant, "--repair")[0] == 0


def test_there_is_nothing_to_repair_after_a_pass(cli):
    _, grant, folder = staged_reviewer(cli)
    agent_review(folder, finding())
    cli.ingest(grant)
    assert cli.ingest(grant, "--repair")[0] == 3
    assert not (folder / "in" / "repair.json").exists()


# The two-turn records gate


def test_the_gate_needs_both_records(cli):
    grant, folder = cli.implementing()
    agent_acknowledge(folder)
    code, result = cli.ingest(grant)
    assert (code, result["gate"], result["repair_open"]) == (1, "failed", True)
    assert result["records"]["acknowledgment"]["status"] == "accepted"
    assert result["records"]["disposition_set"] == {"status": "missing"}
    agent_dispose(folder)
    code, result = cli.ingest(grant, "--repair")
    assert (code, result["gate"]) == (0, "passed")
    assert cli.attempts("acknowledgment") == 1 and cli.attempts("disposition_set") == 2


def test_a_repair_that_fixes_only_one_record_is_still_the_only_repair(cli):
    grant, folder = cli.implementing()
    cli.ingest(grant)  # both missing
    instructions = (folder / "in" / "repair.json").read_bytes()
    agent_acknowledge(folder)
    code, result = cli.ingest(grant, "--repair")
    assert (code, result["gate"], result["repair_open"]) == (1, "failed", False)
    assert result["records"]["disposition_set"] == {"status": "missing"}
    assert (folder / "in" / "repair.json").read_bytes() == instructions
    agent_dispose(folder)  # too late: the repair was used
    events = cli.event_count()
    code, again = cli.ingest(grant, "--repair")
    assert (code, again["already"], again["repair_open"]) == (1, True, False)
    assert cli.ingest(grant)[1]["repair_open"] is False
    assert cli.event_count() == events and cli.attempts("disposition_set") == 1


def test_a_wrong_view_hash_fails_the_gate(cli):
    grant, folder = cli.implementing()
    agent_acknowledge(folder, "0" * 64)
    agent_dispose(folder)
    code, result = cli.ingest(grant)
    assert (code, result["records"]["acknowledgment"]["error"]["code"]) == (1, "invalid_schema")
    assert result["records"]["disposition_set"]["status"] == "accepted"


def test_a_rewritten_accepted_record_is_a_conflict_and_stays_as_it_was(cli):
    grant, folder = cli.implementing()
    agent_acknowledge(folder)
    first = cli.ingest(grant)[1]["records"]["acknowledgment"]["record_id"]
    (folder / "out" / "acknowledgment.json").write_bytes(
        raw({"view_sha256": "1" * 64, "context_answers": []})
    )
    agent_dispose(folder)
    code, result = cli.ingest(grant, "--repair")
    entry = result["records"]["acknowledgment"]
    assert (code, entry["record_id"], entry["error"]["code"]) == (0, first, "conflict")


def test_a_voided_record_no_longer_passes_the_gate(cli):
    _, grant, folder = staged_reviewer(cli)
    agent_review(folder, finding())
    identifier = cli.ingest(grant)[1]["records"]["review_submission"]["record_id"]
    cli.ok("void", identifier, "--actor", "maintainer", "--reason", "synthetic")
    assert cli.ingest(grant)[1]["gate"] == "failed"


# Time


def test_late_submissions_are_recorded_as_expired(cli):
    _, grant, folder = staged_reviewer(cli)
    agent_review(folder, finding())
    cli.clock.now += 31 * MINUTE_MS
    code, result = cli.ingest(grant)
    entry = result["records"]["review_submission"]
    assert (code, entry["error"]["code"], result["repair_open"]) == (1, "expired", False)


def test_past_twenty_minutes_is_reported_and_not_refused(cli):
    _, grant, folder = staged_reviewer(cli)
    agent_review(folder, finding())
    cli.clock.now += 21 * MINUTE_MS
    code, result = cli.ingest(grant)
    assert (code, result["over_stage_limit"], result["elapsed_ms"]) == (0, True, 21 * MINUTE_MS)
    assert "more than 20 minutes" in cli.stderr


# Hostile entries


@pytest.mark.parametrize("kind", ["symlink", "hardlink", "fifo", "directory"])
def test_only_a_plain_file_is_read(cli, tmp_path, kind):
    _, grant, folder = staged_reviewer(cli)
    canary = tmp_path / "canary"
    canary.write_bytes(b"synthetic canary")
    target = folder / "out" / "review_submission.json"
    if kind == "symlink":
        target.symlink_to(canary)
    elif kind == "hardlink":
        os.link(canary, target)
    elif kind == "fifo":
        os.mkfifo(target)
    else:
        target.mkdir()
    events = cli.event_count()
    assert cli.ingest(grant)[0] == 5
    assert cli.event_count() == events and canary.read_bytes() == b"synthetic canary"
    assert not (cli.held / folder.name / "1").exists()


def test_a_replaced_out_folder_is_refused(cli, tmp_path):
    _, grant, folder = staged_reviewer(cli)
    (tmp_path / "elsewhere").mkdir()
    (folder / "out").rmdir()
    (folder / "out").symlink_to(tmp_path / "elsewhere")
    events = cli.event_count()
    assert cli.ingest(grant)[0] == 5 and cli.event_count() == events


def test_other_entries_are_counted_and_neither_read_nor_named(cli):
    _, grant, folder = staged_reviewer(cli)
    agent_review(folder, finding())
    (folder / "out" / "synthetic-private-name.txt").write_bytes(b"x")
    (folder / "out" / "acknowledgment.json").write_bytes(b"not this role's record")
    code, result = cli.ingest(grant)
    assert (code, result["ignored_entries"]) == (0, 2)
    assert "synthetic-private-name" not in json.dumps(result) + cli.stderr
    assert (folder / "out" / "acknowledgment.json").exists()
    assert cli.attempts("acknowledgment") == 0


# Interrupted runs


class Interrupted(BaseException):
    pass


def interrupt(*_args, **_kwargs):
    raise Interrupted


def test_interrupted_before_submitting_the_rerun_uses_the_kept_copy(cli, monkeypatch):
    _, grant, folder = staged_reviewer(cli)
    agent_review(folder, finding())
    with monkeypatch.context() as patched:
        patched.setitem(files._SUBMIT, "review_submission", interrupt)
        with pytest.raises(Interrupted):
            cli.ingest(grant)
    assert cli.attempts("review_submission") == 0
    code, result = cli.ingest(grant)
    assert (code, cli.attempts("review_submission")) == (0, 1)
    assert result["records"]["review_submission"]["status"] == "accepted"


@pytest.mark.parametrize("data", [b"not json", None])
def test_interrupted_after_submitting_the_rerun_uses_no_attempt(cli, monkeypatch, data):
    _, grant, folder = staged_reviewer(cli)
    if data:
        (folder / "out" / "review_submission.json").write_bytes(data)
    real = files._replace

    def fail_on_result(path, content, *mode):
        if path.name == "result.json":
            raise Interrupted
        real(path, content, *mode)

    with monkeypatch.context() as patched:
        patched.setattr(files, "_replace", fail_on_result)
        with pytest.raises(Interrupted):
            cli.ingest(grant)
    code, result = cli.ingest(grant)
    entry = result["records"]["review_submission"]
    assert (code, cli.attempts("review_submission"), result["repair_open"]) == (1, 1, True)
    if data:
        assert entry == {"status": "refused", "error": {"code": "invalid_schema", "detail": ""}}
    else:
        assert entry == {"status": "missing"}


# Staging reads are audit events


def read_requests(cli, since):
    events = [json.loads(row[2]) for row in cli.rows("events")[since:]]
    return [(event["request"], event["result"], event["role"]) for event in events]


def test_staging_appends_its_reads_once(cli):
    handoff_id = cli.frozen()
    reviewer = cli.grant("reviewer", handoff_id)
    start = cli.event_count()
    folder = cli.stage(reviewer)
    assert read_requests(cli, start) == [("get_handoff", "accepted", "reviewer")]
    cli.stage(reviewer)
    assert cli.event_count() == start + 1
    agent_review(folder, finding())
    cli.ingest(reviewer)
    cli.ok("close", reviewer)
    cli.release()
    implementer = cli.grant("implementer", handoff_id)
    start = cli.event_count()
    cli.stage(implementer)
    assert read_requests(cli, start) == [
        ("get_handoff", "accepted", "implementer"),
        ("get_findings", "accepted", "implementer"),
    ]
    cli.stage(implementer)
    assert cli.event_count() == start + 2


def test_staged_views_stay_on_disk_after_the_grant_ends(cli):
    _, grant, folder = staged_reviewer(cli)
    cli.ok("revoke", grant)
    assert (folder / "in" / "handoff.json").read_bytes()


def test_view_sha256_is_64_lowercase_hex_bytes_and_nothing_else(cli):
    _, folder = cli.implementing()
    data = (folder / "in" / "view.sha256").read_bytes()
    assert len(data) == 64 and re.fullmatch(rb"[0-9a-f]{64}", data)
    assert data == sha256_hex((folder / "in" / "handoff.json").read_bytes()).encode("ascii")


@pytest.mark.parametrize("suffix", [b"\n", b" "])
def test_a_view_hash_with_extra_bytes_is_refused(cli, suffix):
    grant, folder = cli.implementing()
    agent_acknowledge(folder, (folder / "in" / "view.sha256").read_text() + suffix.decode())
    code, result = cli.ingest(grant)
    assert result["records"]["acknowledgment"]["error"]["code"] == "invalid_schema"


# The held folder is read with the same care as the agent's


def ingested_stage(cli):
    _, grant, folder = staged_reviewer(cli)
    agent_review(folder, finding())
    assert cli.ingest(grant)[0] == 0
    return grant, cli.held / folder.name


def captured_stage(cli, monkeypatch):
    """A stage interrupted after the files were kept and before any was submitted."""
    _, grant, folder = staged_reviewer(cli)
    agent_review(folder, finding())
    with monkeypatch.context() as patched:
        patched.setitem(files._SUBMIT, "review_submission", interrupt)
        with pytest.raises(Interrupted):
            cli.ingest(grant)
    return grant, cli.held / folder.name


def replace_with(path, kind, tmp_path):
    original = path.read_bytes()
    copy = tmp_path / "copy"
    copy.write_bytes(original)
    path.unlink()
    if kind == "symlink":
        path.symlink_to(copy)
    elif kind == "hardlink":
        os.link(copy, path)
    elif kind == "fifo":
        os.mkfifo(path)
    elif kind == "directory":
        path.mkdir()
    elif kind == "oversize":
        path.write_bytes(original + b" " * 400_000)
    elif kind == "garbage":
        path.write_bytes(b"not json")
    elif kind == "wrong-shape":
        path.write_bytes(b"{}")


BAD_KINDS = ["symlink", "hardlink", "fifo", "directory", "oversize", "garbage", "wrong-shape"]


def refused_without_a_trace(cli, grant, *extra):
    events, attempts = cli.event_count(), cli.rows("attempts")
    assert cli.ingest(grant, *extra)[0] == 5, cli.stderr
    assert "Traceback" not in cli.stderr
    assert (cli.event_count(), cli.rows("attempts")) == (events, attempts)


@pytest.mark.parametrize("kind", BAD_KINDS)
@pytest.mark.parametrize("name", ["stage.json", "1/result.json"])
def test_damaged_held_metadata_is_refused(cli, tmp_path, name, kind):
    grant, record = ingested_stage(cli)
    replace_with(record / name, kind, tmp_path)
    refused_without_a_trace(cli, grant)


@pytest.mark.parametrize("kind", BAD_KINDS)
def test_a_damaged_capture_record_is_refused(cli, tmp_path, monkeypatch, kind):
    grant, record = captured_stage(cli, monkeypatch)
    replace_with(record / "1" / "captured.json", kind, tmp_path)
    refused_without_a_trace(cli, grant)


@pytest.mark.parametrize("kind", ["symlink", "hardlink", "fifo", "directory", "oversize"])
def test_a_replaced_held_record_is_never_submitted(cli, tmp_path, monkeypatch, kind):
    grant, record = captured_stage(cli, monkeypatch)
    replace_with(record / "1" / "review_submission.json", kind, tmp_path)
    refused_without_a_trace(cli, grant)


@pytest.mark.parametrize("change", ["removed", "added"])
def test_the_kept_files_must_be_those_captured(cli, monkeypatch, change):
    grant, record = captured_stage(cli, monkeypatch)
    if change == "removed":  # must not be read as "nothing was submitted"
        (record / "1" / "review_submission.json").unlink()
    else:
        (record / "1" / "acknowledgment.json").write_bytes(b"{}")
    refused_without_a_trace(cli, grant)


def test_an_unrelated_file_in_the_held_folder_is_ignored(cli, monkeypatch):
    grant, record = captured_stage(cli, monkeypatch)
    (record / "1" / ".DS_Store").write_bytes(b"x")
    assert cli.ingest(grant)[0] == 0


@pytest.mark.parametrize("name", ["", "1"])
def test_a_linked_held_folder_is_refused(cli, tmp_path, name):
    grant, record = ingested_stage(cli)
    target = record / name if name else record
    target.rename(tmp_path / "moved")
    target.symlink_to(tmp_path / "moved")
    refused_without_a_trace(cli, grant)
    assert cli.run("stage", grant, *cli.folders())[0] == 5


@pytest.mark.parametrize("change", [{"invocation": 2}, {"records": {}}])
def test_a_result_from_another_ingest_is_refused(cli, change):
    grant, record = ingested_stage(cli)
    done = record / "1" / "result.json"
    done.write_bytes(canonical_bytes({**json.loads(done.read_bytes()), **change}))
    refused_without_a_trace(cli, grant)


def test_a_stage_record_cannot_point_at_other_files(cli):
    _, grant, folder = staged_reviewer(cli)
    marker = cli.held / folder.name / "stage.json"
    stored = json.loads(marker.read_bytes())
    for names in ({}, {"../../outside": "0" * 64}):
        marker.write_bytes(canonical_bytes({**stored, "files": names}))
        refused_without_a_trace(cli, grant)


def test_a_stage_record_must_list_every_view_of_its_role(cli):
    grant, folder = cli.implementing()
    marker = cli.held / folder.name / "stage.json"
    stored = json.loads(marker.read_bytes())
    only_view = {"handoff.json": stored["files"]["handoff.json"]}
    marker.write_bytes(canonical_bytes({**stored, "files": only_view}))
    refused_without_a_trace(cli, grant)


def test_an_unreadable_first_result_blocks_the_repair(cli, tmp_path):
    _, grant, folder = staged_reviewer(cli)
    cli.ingest(grant)
    replace_with(cli.held / folder.name / "1" / "result.json", "symlink", tmp_path)
    agent_review(folder, finding())
    refused_without_a_trace(cli, grant, "--repair")


# A refused entry is noted before the refusal, and outlives the cleanup

HOSTILE = {
    "symlink": "symbolic_link",
    "hardlink": "hard_link",
    "fifo": "pipe",
    "directory": "folder",
}


def obstruct(path, kind, tmp_path):
    other = tmp_path / "private-elsewhere"
    other.write_bytes(b"PRIVATE-CONTENT")
    if kind == "symlink":
        path.symlink_to(other)
    elif kind == "hardlink":
        os.link(other, path)
    elif kind == "fifo":
        os.mkfifo(path)
    else:
        path.mkdir()


def clear(path):
    path.rmdir() if path.is_dir() and not path.is_symlink() else path.unlink()


def note(cli, folder):
    path = cli.held / folder.name / "incidents.json"
    return json.loads(path.read_bytes())["incidents"] if path.exists() else []


def refused_and_noted(cli, grant, folder, *expected, extra=()):
    """Exit 5 with no event, attempt or record, and the note holds `expected` entries."""
    before = cli.event_count(), cli.rows("attempts"), cli.rows("records")
    assert cli.ingest(grant, *extra)[0] == 5, cli.stderr
    assert (cli.event_count(), cli.rows("attempts"), cli.rows("records")) == before
    assert [(item["during"], item["entry"], item["problem"]) for item in note(cli, folder)] == list(
        expected
    )


@pytest.mark.parametrize("kind", HOSTILE)
def test_a_refused_entry_is_still_reported_after_it_is_cleared(cli, tmp_path, kind):
    _, grant, folder = staged_reviewer(cli)
    path = folder / "out" / "review_submission.json"
    obstruct(path, kind, tmp_path)
    expected = ("ingest", "out/review_submission.json", HOSTILE[kind])
    refused_and_noted(cli, grant, folder, expected)
    refused_and_noted(cli, grant, folder, expected)  # noted once, however often it is tried
    kept = (cli.held / folder.name / "incidents.json").read_bytes()
    assert b"PRIVATE" not in kept and b"private-elsewhere" not in kept

    clear(path)
    code, result = cli.ingest(grant)
    assert (code, result["records"]["review_submission"]["status"]) == (1, "missing")
    assert result["incidents"] == note(cli, folder) and len(result["incidents"]) == 1
    assert "may not be an ordinary omission" in cli.stderr
    assert cli.attempts("review_submission") == 1  # the omission, not the refusals
    assert json.loads((folder / "in" / "repair.json").read_bytes()) == {
        "errors": [],
        "missing": ["review_submission"],
    }

    agent_review(folder, finding())
    code, result = cli.ingest(grant, "--repair")
    assert code == 0 and len(result["incidents"]) == 1
    assert len(cli.ingest(grant)[1]["incidents"]) == 1
    assert "may not be an ordinary omission" in cli.stderr


def test_an_ordinary_omission_carries_no_note(cli):
    _, grant, folder = staged_reviewer(cli)
    code, result = cli.ingest(grant)
    assert (code, result["incidents"]) == (1, [])
    assert "ordinary omission" not in cli.stderr and note(cli, folder) == []


def test_every_refused_entry_of_one_step_is_noted(cli, tmp_path):
    grant, folder = cli.implementing()
    obstruct(folder / "out" / "acknowledgment.json", "fifo", tmp_path)
    obstruct(folder / "out" / "disposition_set.json", "directory", tmp_path)
    refused_and_noted(
        cli,
        grant,
        folder,
        ("ingest", "out/acknowledgment.json", "pipe"),
        ("ingest", "out/disposition_set.json", "folder"),
    )


@pytest.mark.parametrize("kind", ["symlink", "file", "gone"])
def test_a_replaced_out_folder_is_noted(cli, tmp_path, kind):
    _, grant, folder = staged_reviewer(cli)
    (folder / "out").rmdir()
    if kind == "symlink":
        (folder / "out").symlink_to(tmp_path)
    elif kind == "file":
        (folder / "out").write_bytes(b"x")
    problem = {"symlink": "symbolic_link", "file": "not_a_folder", "gone": "missing"}[kind]
    refused_and_noted(cli, grant, folder, ("ingest", "out", problem))


def test_a_changed_view_is_noted_at_stage_and_at_repair(cli):
    _, grant, folder = staged_reviewer(cli)
    cli.ingest(grant)
    view = folder / "in" / "handoff.json"
    original = view.read_bytes()
    view.chmod(0o600)
    view.write_bytes(original + b" ")
    assert cli.run("stage", grant, *cli.folders())[0] == 5
    agent_review(folder, finding())
    changed = ("in/handoff.json", "changed")
    refused_and_noted(
        cli, grant, folder, ("stage", *changed), ("repair", *changed), extra=["--repair"]
    )
    view.write_bytes(original)
    code, result = cli.ingest(grant, "--repair")
    assert code == 0 and len(result["incidents"]) == 2


def test_an_entry_put_back_after_an_interruption_is_noted(cli, tmp_path, monkeypatch):
    grant, record = captured_stage(cli, monkeypatch)
    folder = cli.stages / record.name
    path = folder / "out" / "review_submission.json"
    obstruct(path, "symlink", tmp_path)
    refused_and_noted(cli, grant, folder, ("ingest", "out/review_submission.json", "symbolic_link"))
    clear(path)
    code, result = cli.ingest(grant)
    assert code == 0 and len(result["incidents"]) == 1


def test_an_operator_mistake_is_not_noted_as_an_incident(cli, tmp_path):
    _, grant, folder = staged_reviewer(cli)
    assert cli.run("ingest", grant, "--stages", tmp_path / "other", "--held", cli.held)[0] == 5
    assert note(cli, folder) == []


@pytest.mark.parametrize("kind", ["symlink", "garbage", "wrong-shape", "oversize"])
def test_a_damaged_note_stops_the_ingest(cli, tmp_path, kind):
    _, grant, folder = staged_reviewer(cli)
    obstruct(folder / "out" / "review_submission.json", "fifo", tmp_path)
    cli.ingest(grant)
    clear(folder / "out" / "review_submission.json")
    replace_with(cli.held / folder.name / "incidents.json", kind, tmp_path)
    refused_without_a_trace(cli, grant)


@pytest.mark.parametrize("name", ["repair.json", "repair.json.partial"])
@pytest.mark.parametrize("kind", HOSTILE)
def test_an_entry_where_the_repair_file_goes_is_refused_and_noted(cli, tmp_path, kind, name):
    _, grant, folder = staged_reviewer(cli)
    path = folder / "in" / name
    obstruct(path, kind, tmp_path)
    refused_and_noted(cli, grant, folder, ("ingest", "in/repair.json", HOSTILE[kind]))
    clear(path)
    code, result = cli.ingest(grant)
    assert (code, len(result["incidents"])) == (1, 1)
    assert cli.ingest(grant)[0] == 1  # the repair file it then wrote is not an obstruction
