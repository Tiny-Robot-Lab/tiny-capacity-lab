"""The human commands, their added rules, reruns, confirmations and typed errors."""

import os
import pty
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

import tiny_capacity_lab
from tests.handoff_cli_support import IMPLEMENTER_RUN, REVIEW_RUN, Cli, agent_review
from tests.handoff_support import EXPERIMENT, MINUTE_MS, finding, handoff_content, run
from tiny_capacity_lab.handoff import Ledger, build_export, canonical_bytes
from tiny_capacity_lab.handoff.cli import GRANT_EXPORT_THRESHOLD_BYTES


@pytest.fixture
def cli(tmp_path, capsys):
    return Cli(tmp_path, capsys)


def unchanged(cli, *command) -> dict:
    """A rerun that succeeds, adds no event and asks for nothing."""
    events, asked = cli.event_count(), len(cli.asked)
    result = cli.ok(*command)
    assert (cli.event_count(), len(cli.asked), result["already"]) == (events, asked, True)
    return result


def test_freeze_needs_a_handoff_and_is_recorded_once(cli):
    cli.ok("init")
    assert cli.refused("freeze") == "wrong_state"
    cli.ok("handoff", "add", cli.write("handoff.json", handoff_content()))
    first = cli.ok("freeze")
    again = unchanged(cli, "freeze")
    assert (again["seq"], again["head"]) == (first["seq"], first["head"])
    assert cli.saved_heads()[-1]["head"] == first["head"]


def test_no_handoff_is_added_or_replaced_after_the_freeze(cli):
    handoff_id = cli.frozen()
    same = cli.write("handoff.json", handoff_content())
    other = cli.write("other.json", handoff_content(task="another synthetic task"))
    assert unchanged(cli, "handoff", "add", same)["handoff_id"] == handoff_id
    events = cli.event_count()
    assert cli.refused("handoff", "add", other) == "wrong_state"
    assert (
        cli.refused(
            "supersede", handoff_id, "--with", other, "--actor", "maintainer", "--reason", "x"
        )
        == "wrong_state"
    )
    assert cli.event_count() == events and cli.asked == []
    cli.ok("void", handoff_id, "--actor", "maintainer", "--reason", "synthetic")


def test_a_grant_needs_a_freeze_and_a_rerun_shows_the_same_one(cli):
    cli.ok("init")
    added = cli.ok("handoff", "add", cli.write("handoff.json", handoff_content()))
    command = ("grant", "reviewer", "--run", REVIEW_RUN, "--handoff", added["handoff_id"])
    assert cli.refused(*command, "--issuer", "maintainer") == "wrong_state"
    cli.ok("freeze")
    first = cli.ok(*command, "--issuer", "maintainer")
    assert unchanged(cli, *command, "--issuer", "maintainer")["grant_id"] == first["grant_id"]
    assert cli.refused(*command, "--issuer", "someone-else") == "conflict"
    assert cli.refused(*command, "--issuer", "maintainer", "--lifetime-minutes", "5") == "conflict"


def test_new_grants_stop_once_the_export_passes_the_threshold(cli, tmp_path):
    cli.ok("init")
    for number in range(3):
        big = handoff_content(patch=f"synthetic {number} " + "p" * 200_000)
        added = cli.ok("handoff", "add", cli.write(f"big-{number}.json", big))
    cli.ok("freeze")
    assert GRANT_EXPORT_THRESHOLD_BYTES < cli.ok("status")["export_bytes"] < 1_048_576
    events = cli.event_count()
    assert (
        cli.refused(
            "grant",
            "reviewer",
            "--run",
            REVIEW_RUN,
            "--handoff",
            added["handoff_id"],
            "--issuer",
            "maintainer",
        )
        == "too_large"
    )
    assert cli.event_count() == events
    assert "full export:" in cli.stderr
    cli.ok("export", tmp_path / "still-exportable")


def test_an_export_over_the_cap_writes_nothing(cli, tmp_path):
    cli.ok("init")
    for number in range(6):
        big = handoff_content(patch=f"synthetic {number} " + "p" * 200_000)
        cli.ok("handoff", "add", cli.write(f"big-{number}.json", big))
    assert cli.refused("export", tmp_path / "out") == "too_large"
    assert not (tmp_path / "out").exists() and not (tmp_path / "out.partial").exists()
    assert "no export can be written" in cli.stderr
    assert cli.ok("status")["export_bytes"] == "over the cap"


def test_close_wants_every_record_of_an_active_stage(cli):
    handoff_id = cli.frozen()
    grant = cli.grant("reviewer", handoff_id)
    events = cli.event_count()
    assert cli.refused("close", grant) == "wrong_state"
    assert cli.event_count() == events
    cli.stage(grant)
    assert cli.ingest(grant)[0] == 1  # records the review as missing
    assert cli.ok("close", grant)["state"] == "closed"
    unchanged(cli, "close", grant)


def test_an_expired_stage_can_still_be_closed(cli):
    handoff_id = cli.frozen()
    grant = cli.grant("reviewer", handoff_id)
    cli.clock.now += 31 * MINUTE_MS
    cli.ok("close", grant)


def test_revoke_needs_confirmation_and_saves_the_head(cli):
    handoff_id = cli.frozen()
    grant = cli.grant("reviewer", handoff_id)
    cli.answer = False
    events = cli.event_count()
    assert cli.run("revoke", grant)[0] == 6
    assert cli.event_count() == events
    cli.answer = True
    result = cli.ok("revoke", grant)
    assert result["head"] == cli.saved_heads()[-1]["head"]
    assert [word for word, _ in cli.asked] == ["revoke", "revoke"]
    unchanged(cli, "revoke", grant)


def test_release_checks_the_review_run_and_shows_what_will_be_released(cli):
    handoff_id = cli.frozen()
    grant = cli.grant("reviewer", handoff_id)
    agent_review(cli.stage(grant), finding(), finding(claim="second synthetic claim"))
    cli.ingest(grant)
    cli.ok("close", grant)

    def command(review_run):
        return (
            "release",
            "--review-run",
            review_run,
            "--implementer-run",
            IMPLEMENTER_RUN,
            "--handoff",
            handoff_id,
        )

    events = cli.event_count()
    assert cli.refused(*command(run(999))) == "wrong_state"  # a mistyped run
    assert cli.event_count() == events and cli.asked == []
    cli.answer = False
    assert cli.run(*command(REVIEW_RUN))[0] == 6
    assert cli.event_count() == events
    cli.answer = True
    released = cli.ok(*command(REVIEW_RUN))
    assert (released["review_status"], released["findings"]) == ("submitted", 2)
    assert cli.asked[-1][1]["findings"] == 2
    assert unchanged(cli, *command(REVIEW_RUN))["release_id"] == released["release_id"]


def two_finished_reviews(cli) -> tuple[str, str]:
    """Two reviewer runs of one handoff, one per arm, with one and two findings."""
    handoff_id = cli.frozen()
    other_run = run(4)
    for review_run, claims in ((REVIEW_RUN, ["one"]), (other_run, ["two", "three"])):
        grant = cli.grant("reviewer", handoff_id, review_run)
        agent_review(cli.stage(grant), *(finding(claim=claim) for claim in claims))
        assert cli.ingest(grant)[0] == 0
        cli.ok("close", grant)
    return handoff_id, other_run


def release_command(handoff_id: str, review_run: str) -> tuple[str, ...]:
    return (
        "release",
        "--review-run",
        review_run,
        "--implementer-run",
        IMPLEMENTER_RUN,
        "--handoff",
        handoff_id,
    )


def test_release_does_not_bind_the_other_finished_review(cli):
    handoff_id, other_run = two_finished_reviews(cli)
    events = cli.event_count()
    # The person means REVIEW_RUN and puts the other arm's run on the command line.
    for typed in (REVIEW_RUN, "release", ""):
        cli.typed = typed
        assert cli.run(*release_command(handoff_id, other_run))[0] == 6, typed
        assert cli.error()["detail"] == "release was not confirmed; nothing was changed"
    assert cli.event_count() == events and cli.rows("releases") == []

    word, preview = cli.asked[-1]
    assert word == other_run
    shown = preview["reviewer_runs_of_this_handoff"]
    assert [(item["review_run_id"], item["findings"]) for item in shown] == [
        (REVIEW_RUN, 1),
        (other_run, 2),
    ]
    assert "review_run_id" not in preview  # the named run is not singled out to be copied
    assert other_run not in preview["to_type"]

    cli.typed = REVIEW_RUN
    released = cli.ok(*release_command(handoff_id, REVIEW_RUN))
    assert released["findings"] == 1
    assert cli.rows("releases")[0][1] == REVIEW_RUN


@pytest.mark.parametrize(("named", "expected"), [("intended", 0), ("other", 6)])
def test_at_a_terminal_release_takes_the_intended_review_run_id(cli, named, expected):
    handoff_id, other_run = two_finished_reviews(cli)
    command = release_command(handoff_id, REVIEW_RUN if named == "intended" else other_run)
    controller, terminal = pty.openpty()
    try:
        os.write(controller, f"{REVIEW_RUN}\n".encode())
        done = process(cli, *command, stdin=terminal)
    finally:
        os.close(controller)
        os.close(terminal)
    assert done.returncode == expected, done.stderr
    assert "Type the ID of the review run" in done.stderr
    assert len(cli.rows("releases")) == (1 if expected == 0 else 0)


def test_release_without_a_review_stage_has_to_say_so(cli):
    handoff_id = cli.frozen()
    command = (
        "release",
        "--review-run",
        REVIEW_RUN,
        "--implementer-run",
        IMPLEMENTER_RUN,
        "--handoff",
        handoff_id,
    )
    assert cli.refused(*command) == "wrong_state"
    released = cli.ok(*command, "--no-review-stage")
    assert (released["review_status"], released["findings"]) == ("missing", 0)


def test_void_shows_what_it_takes_with_it(cli):
    handoff_id = cli.reviewed()
    release_id = cli.ok("status")["releases"][0]["release_id"]
    command = ("void", release_id, "--actor", "maintainer", "--reason", "synthetic")
    cli.answer = False
    events = cli.event_count()
    assert cli.run(*command)[0] == 6
    assert cli.event_count() == events
    preview = cli.asked[-1][1]
    assert preview["type"] == "release" and "never be released again" in preview["note"]
    assert preview["runs_that_may_be_voided"][0]["role"] == "implementer"
    cli.answer = True
    first = cli.ok(*command)
    assert unchanged(cli, *command)["supersession_id"] == first["supersession_id"]
    assert (
        cli.refused("void", release_id, "--actor", "maintainer", "--reason", "different")
        == "conflict"
    )
    assert handoff_id


def test_supersede_replaces_a_handoff_before_the_freeze(cli):
    cli.ok("init")
    added = cli.ok("handoff", "add", cli.write("handoff.json", handoff_content()))
    other = cli.write("other.json", handoff_content(task="corrected synthetic task"))
    command = ("supersede", added["handoff_id"], "--with", other)
    command += ("--actor", "maintainer", "--reason", "synthetic")
    first = cli.ok(*command)
    assert cli.asked[-1][0] == "supersede"
    assert unchanged(cli, *command)["supersession_id"] == first["supersession_id"]
    handoffs = cli.ok("status")["handoffs"]
    assert sorted(item["superseded"] for item in handoffs) == [False, True]


def test_a_submission_is_voided_and_not_replaced(cli):
    cli.reviewed()
    submission = cli.ok(
        "receipt", "--run", REVIEW_RUN, "--role", "reviewer", "--type", "review_submission"
    )["record_id"]
    other = cli.write("other.json", {"handoff_id": "handoff_" + "0" * 64, "findings": []})
    assert (
        cli.refused(
            "supersede", submission, "--with", other, "--actor", "maintainer", "--reason", "x"
        )
        == "wrong_state"
    )


def test_close_experiment_waits_for_stages_and_happens_once(cli):
    handoff_id = cli.frozen()
    grant = cli.grant("reviewer", handoff_id)
    assert cli.refused("close-experiment") == "wrong_state"
    cli.ok("revoke", grant)
    cli.answer = False
    assert cli.run("close-experiment")[0] == 6
    cli.answer = True
    closed = cli.ok("close-experiment")
    assert unchanged(cli, "close-experiment")["head"] == closed["head"]
    assert cli.ok("status")["closed"] is True
    assert (
        cli.refused(
            "grant",
            "implementer",
            "--run",
            IMPLEMENTER_RUN,
            "--handoff",
            handoff_id,
            "--issuer",
            "maintainer",
        )
        == "wrong_state"
    )


def test_export_verifies_first_and_is_repeatable(cli, tmp_path):
    cli.reviewed()
    cli.ok("export", tmp_path / "first")
    cli.ok("export", tmp_path / "second")
    cli.ok("export", tmp_path / "scoring", "--kind", "scoring")
    for name in ("records.jsonl", "events.jsonl", "manifest.json"):
        assert (tmp_path / "first" / name).read_bytes() == (tmp_path / "second" / name).read_bytes()
    assert not (tmp_path / "scoring" / "events.jsonl").exists()
    assert cli.run("export", tmp_path / "first")[0] == 7
    (tmp_path / "third.partial").mkdir()  # left by an interrupted export
    assert cli.run("export", tmp_path / "third")[0] == 7


def test_verify_never_calls_evidence_verified(cli, clock):
    from tests.handoff_support import EXPERIMENT
    from tiny_capacity_lab.handoff import Ledger

    cli.ok("init")
    with Ledger(cli.ledger, EXPERIMENT, clock=clock) as ledger:
        ledger.add_evidence_ref("log", "synthetic", b"synthetic bytes")
    result = cli.ok("verify")
    assert result["evidence"] == {"verified": 0, "unverified": 1, "failed": 0}
    assert "no evidence bytes are retained" in result["evidence_note"]


def test_errors_are_typed_and_never_repeat_the_input(cli, tmp_path):
    cli.ok("init")
    secret = "synthetic-private-value"
    bad = cli.write("bad.json", {**handoff_content(), secret: secret})
    assert cli.refused("handoff", "add", bad) == "invalid_schema"
    assert secret not in cli.stderr
    broken = tmp_path / "broken.json"
    broken.write_bytes(f"{{{secret}".encode())
    assert cli.refused("handoff", "add", broken) == "invalid_schema"
    assert secret not in cli.stderr
    broken.write_bytes(b"x" * 300_000)
    assert cli.refused("handoff", "add", broken) == "too_large"
    assert cli.refused("close", "run_grant_" + "0" * 64) == "not_found"
    expected = canonical_bytes({"error": {"code": "not_found", "detail": "record"}}).decode()
    assert expected in cli.stderr.splitlines()
    assert cli.run("handoff", "add", tmp_path / "absent.json")[0] == 7


def test_run_id_needs_no_ledger(cli):
    assert cli.ok("run-id")["run_id"].startswith("run_")
    assert not cli.ledger.exists()


def test_a_command_without_its_places_is_a_usage_error(capsys):
    from tiny_capacity_lab.handoff.cli import main

    with pytest.raises(SystemExit) as stopped:
        main(["status"])
    assert stopped.value.code == 2


def process(cli, *args, **kwargs):
    source = str(Path(tiny_capacity_lab.__file__).parents[1])
    return subprocess.run(
        [sys.executable, "-m", "tiny_capacity_lab.handoff", *cli.base(), *args],
        env={"PYTHONPATH": source, "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        timeout=60,
        **kwargs,
    )


def test_without_a_terminal_nothing_irreversible_happens(cli):
    handoff_id = cli.frozen()
    grant = cli.grant("reviewer", handoff_id)
    events = cli.event_count()
    done = process(cli, "revoke", grant, input="revoke\n")  # piped, not a terminal
    assert done.returncode == 6, done.stderr
    assert "needs confirmation at a terminal" in done.stderr
    assert cli.event_count() == events


def test_freeze_is_refused_without_a_terminal(cli):
    cli.ok("init")
    cli.ok("handoff", "add", cli.write("handoff.json", handoff_content()))
    events = cli.event_count()
    done = process(cli, "freeze", input="freeze\n")  # piped, not a terminal
    assert done.returncode == 6, done.stderr
    assert "needs confirmation at a terminal" in done.stderr
    assert process(cli, "freeze", "--yes").returncode == 2  # there is no bypass flag
    assert cli.event_count() == events
    assert cli.ok("status")["frozen"] is False


@pytest.mark.parametrize(("typed", "expected"), [("yes", 6), ("revoke", 0)])
def test_at_a_terminal_the_exact_word_confirms(cli, typed, expected):
    handoff_id = cli.frozen()
    grant = cli.grant("reviewer", handoff_id)
    controller, terminal = pty.openpty()
    try:
        os.write(controller, f"{typed}\n".encode())
        done = process(cli, "revoke", grant, stdin=terminal)
    finally:
        os.close(controller)
        os.close(terminal)
    assert done.returncode == expected, done.stderr


def test_an_expired_stage_that_was_never_closed_does_not_block_the_close(cli):
    handoff_id = cli.frozen()
    grant = cli.grant("reviewer", handoff_id)
    folder = cli.stage(grant)
    cli.clock.now += 31 * MINUTE_MS
    closed = cli.ok("close-experiment")
    assert "refused calls and receipt lookups are still logged" in cli.asked[-1][1]["effect"]
    assert cli.rows("attempts") == [] and cli.rows("grant_ends") == []
    assert not any(b"record_missing" in row[2] for row in cli.rows("events"))

    records, events = cli.rows("records"), cli.event_count()
    agent_review(folder, finding())
    code, result = cli.ingest(grant)
    assert (code, result["records"]["review_submission"]["error"]["code"]) == (1, "expired")
    assert cli.rows("records") == records and cli.event_count() == events + 1
    assert cli.saved_heads()[-1]["seq"] == closed["seq"] + 1
    assert any(entry["head"] == closed["head"] for entry in cli.saved_heads())
    cli.ok("verify")


def frozen_with_export_of(root: Path, capsys, padding: int) -> tuple[Cli, str, int]:
    """A frozen ledger of three synthetic handoffs. Returns the size of its full export."""
    root.mkdir()
    cli = Cli(root, capsys)
    cli.ok("init")
    for index, length in enumerate((170_000, 170_000, padding)):
        content = handoff_content(task=f"synthetic task {index}", patch="x" * length)
        added = cli.ok("handoff", "add", cli.write("handoff.json", content))
    cli.ok("freeze")
    return cli, added["handoff_id"], cli.ok("status")["export_bytes"]


@pytest.mark.parametrize(("size", "expected"), [(524_288, 0), (524_289, 3)])
def test_the_grant_threshold_is_exactly_512_kib(tmp_path, capsys, size, expected):
    trial = 100_000
    _, _, measured = frozen_with_export_of(tmp_path / "trial", capsys, trial)
    # Each ASCII character of the last patch adds one byte to the export.
    cli, handoff_id, actual = frozen_with_export_of(
        tmp_path / "exact", capsys, trial + size - measured
    )
    assert actual == size
    events = cli.event_count()
    command = ("grant", "reviewer", "--run", REVIEW_RUN, "--handoff", handoff_id)
    code, _result = cli.run(*command, "--issuer", "maintainer")
    assert code == expected, cli.stderr
    if expected:
        assert cli.error()["code"] == "too_large"
        assert cli.event_count() == events and cli.rows("grants") == []
    else:
        assert len(cli.rows("grants")) == 1


EXPORT_FILES = ("events.jsonl", "manifest.json", "records.jsonl")


def modes(folder: Path) -> dict[str, int]:
    return {
        ".": stat.S_IMODE(folder.stat().st_mode),
        **{path.name: stat.S_IMODE(path.stat().st_mode) for path in folder.iterdir()},
    }


@pytest.fixture(params=[0o000, 0o022, 0o277], ids=["umask-000", "umask-022", "umask-277"])
def umask(request):
    previous = os.umask(request.param)
    yield request.param
    os.umask(previous)


def current_umask() -> int:
    value = os.umask(0)
    os.umask(value)
    return value


def test_an_export_is_private_whatever_the_umask_is(cli, tmp_path, umask):
    # The ledger is made under an ordinary umask; only the export meets the odd one.
    os.umask(0o022)
    cli.reviewed()
    os.umask(umask)
    for kind, names in (("full", EXPORT_FILES), ("scoring", EXPORT_FILES[1:])):
        cli.ok("export", tmp_path / kind, "--kind", kind)
        assert modes(tmp_path / kind) == {".": 0o700, **dict.fromkeys(names, 0o600)}
        assert current_umask() == umask  # put back
        with Ledger(cli.ledger, EXPERIMENT) as ledger:  # same names and bytes as the library
            expected = build_export(ledger, kind)
        assert {path.name: path.read_bytes() for path in (tmp_path / kind).iterdir()} == expected


def test_a_failed_export_removes_its_partial_folder(cli, tmp_path, monkeypatch):
    cli.reviewed()
    destination = tmp_path / "out"
    write, seen = Path.write_bytes, []

    def fail_on_the_second_file(path, data):
        if path.parent.name != "out.partial":
            return write(path, data)
        if seen:
            seen.append(modes(path.parent))
            raise OSError("synthetic disk fault")
        seen.append(path.name)
        return write(path, data)

    previous = os.umask(0)
    try:
        monkeypatch.setattr(Path, "write_bytes", fail_on_the_second_file)
        assert cli.run("export", destination)[0] == 7
        assert current_umask() == 0
    finally:
        os.umask(previous)
    assert "synthetic disk fault" in cli.stderr
    assert seen[1] == {".": 0o700, seen[0]: 0o600}  # private while it existed
    assert not destination.exists() and not (tmp_path / "out.partial").exists()


def test_a_killed_export_leaves_a_partial_folder_to_delete(cli, tmp_path):
    cli.reviewed()
    destination, partial = tmp_path / "out", tmp_path / "out.partial"
    source = str(Path(tiny_capacity_lab.__file__).parents[1])
    killed = subprocess.run(
        [
            sys.executable,
            "-c",
            "import os, pathlib, sys\n"
            "from tiny_capacity_lab.handoff.cli import main\n"
            "os.umask(0)\n"
            "pathlib.Path.rename = lambda *_: os._exit(9)\n"
            "main(sys.argv[1:])\n",
            *cli.base(),
            "export",
            str(destination),
        ],
        env={"PYTHONPATH": source, "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        timeout=60,
    )
    assert killed.returncode == 9 and partial.is_dir() and not destination.exists()
    assert modes(partial) == {".": 0o700, **dict.fromkeys(EXPORT_FILES, 0o600)}  # left private
    assert cli.run("export", destination)[0] == 7
    assert "out.partial" in cli.stderr
    shutil.rmtree(partial)
    cli.ok("export", destination)
