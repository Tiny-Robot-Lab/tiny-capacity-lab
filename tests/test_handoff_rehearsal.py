"""The file arm from start to finish with a scripted stand-in: no model, network or process."""

import json
import socket
import subprocess

import pytest

from tests.handoff_cli_support import (
    IMPLEMENTER_RUN,
    REVIEW_RUN,
    Cli,
    agent_acknowledge,
    agent_dispose,
    agent_review,
)
from tests.handoff_support import finding, run


@pytest.fixture(autouse=True)
def no_network_or_processes(monkeypatch):
    def forbidden(*_args, **_kwargs):
        raise AssertionError("the rehearsal opened a socket or started a process")

    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)


def review_stage(cli, handoff_id, act, review_run=REVIEW_RUN):
    grant = cli.grant("reviewer", handoff_id, review_run)
    folder = cli.stage(grant)
    act(folder)
    code, result = cli.ingest(grant)
    return grant, folder, code, result


def code_turn(cli, grant, folder) -> bool:
    """Run the second turn only when the records gate passed."""
    code, result = cli.ingest(grant)
    ran = code == 0 and result["gate"] == "passed"
    if ran:
        (folder / "code-turn-ran").touch()
    cli.ok("close", grant)
    return ran


def both_records(folder):
    agent_acknowledge(folder)
    agent_dispose(folder)


def pipeline(cli, tmp_path):
    handoff_id = cli.frozen()
    grant, review_folder, code, _ = review_stage(
        cli, handoff_id, lambda folder: agent_review(folder, finding())
    )
    assert code == 0
    cli.ok("close", grant)
    cli.release()
    implementer = cli.grant("implementer", handoff_id)
    folder = cli.stage(implementer)
    both_records(folder)
    assert code_turn(cli, implementer, folder)
    cli.ok("close-experiment")
    cli.ok("verify")
    cli.ok("export", tmp_path / "full")
    cli.ok("export", tmp_path / "scoring", "--kind", "scoring")
    staged = {
        f"{path.parent.parent.name}/{path.name}": path.read_bytes()
        for path in cli.stages.glob("*/in/*")
    }
    exported = {
        f"{path.parent.name}/{path.name}": path.read_bytes()
        for name in ("full", "scoring")
        for path in (tmp_path / name).iterdir()
    }
    return staged, exported


def test_clean_pipeline_is_byte_for_byte_repeatable(tmp_path, capsys):
    outputs = []
    for name in ("first", "second"):
        root = tmp_path / name
        root.mkdir()
        outputs.append(pipeline(Cli(root, capsys), root))
    assert outputs[0] == outputs[1]
    staged, _ = outputs[0]
    assert len(staged) == 4  # one reviewer view; view, hash and findings for the implementer


def test_refused_review_then_one_repair(tmp_path, capsys):
    cli = Cli(tmp_path, capsys)
    handoff_id = cli.frozen()
    grant, folder, code, result = review_stage(
        cli,
        handoff_id,
        lambda folder: (folder / "out" / "review_submission.json").write_bytes(b"```json\n{}"),
    )
    assert (code, result["repair_open"]) == (1, True)
    agent_review(folder, finding())  # the record-only repair invocation
    assert cli.ingest(grant, "--repair")[0] == 0
    cli.ok("close", grant)
    assert cli.release()["review_status"] == "submitted"


def test_missing_review_still_runs_the_implementer(tmp_path, capsys):
    cli = Cli(tmp_path, capsys)
    handoff_id = cli.frozen()
    grant, folder, code, _ = review_stage(cli, handoff_id, lambda folder: None)
    assert code == 1
    assert cli.ingest(grant, "--repair")[0] == 3  # the repair turn wrote nothing
    cli.ok("close", grant)
    assert cli.release()["review_status"] == "missing"
    implementer = cli.grant("implementer", handoff_id)
    folder = cli.stage(implementer)
    findings = json.loads((folder / "in" / "findings.json").read_bytes())
    assert findings == {"findings": [], "review_status": "missing"}
    both_records(folder)  # an empty disposition set is still required
    assert code_turn(cli, implementer, folder)


def test_no_code_turn_after_a_failed_gate(tmp_path, capsys):
    cli = Cli(tmp_path, capsys)
    grant, folder = cli.implementing()
    agent_acknowledge(folder)
    assert cli.ingest(grant)[0] == 1
    (folder / "out" / "disposition_set.json").write_bytes(b'{"dispositions":[]}')
    code, result = cli.ingest(grant, "--repair")
    assert (code, result["repair_open"]) == (1, False)
    assert not code_turn(cli, grant, folder)
    assert not (folder / "code-turn-ran").exists()


def test_two_pipelines_share_one_ledger_without_crossing(tmp_path, capsys):
    cli = Cli(tmp_path, capsys)
    handoff_id = cli.frozen()
    folders = []
    for number in (1, 2):
        review_run, implementer_run = run(number * 10), run(number * 10 + 1)
        claim = f"synthetic claim of pipeline {number}"
        grant, _, code, _ = review_stage(
            cli, handoff_id, lambda f, c=claim: agent_review(f, finding(claim=c)), review_run
        )
        assert code == 0
        cli.ok("close", grant)
        cli.release(review_run, implementer_run)
        implementer = cli.grant("implementer", handoff_id, implementer_run)
        folder = cli.stage(implementer)
        both_records(folder)
        assert code_turn(cli, implementer, folder)
        folders.append(folder)
    first, second = (folder / "in" / "findings.json" for folder in folders)
    assert b"pipeline 1" in first.read_bytes() and b"pipeline 2" not in first.read_bytes()
    assert b"pipeline 2" in second.read_bytes() and b"pipeline 1" not in second.read_bytes()
    assert REVIEW_RUN != IMPLEMENTER_RUN
    cli.ok("verify")
