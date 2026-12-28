"""Custody: the ledger check, the writer lock and the saved heads."""

import shutil
import sqlite3
import stat
import subprocess
import sys
from pathlib import Path

import pytest

import tiny_capacity_lab
from tests.handoff_cli_support import REVIEW_RUN, Cli
from tests.handoff_support import EXPERIMENT, finding, handoff_content
from tiny_capacity_lab.handoff import Ledger, LedgerInUse


@pytest.fixture
def cli(tmp_path, capsys):
    return Cli(tmp_path, capsys)


def refused_by_custody(cli, *command) -> str:
    """The command fails the custody check and leaves both files as they were."""

    def contents():
        return tuple(
            path.read_bytes() if path.is_file() else None for path in (cli.ledger, cli.checkpoints)
        )

    before = contents()
    code, result = cli.run(*(command or ("status",)))
    assert (code, result) == (5, None), cli.stderr
    assert contents() == before
    return cli.stderr


def with_db(cli, *statements: str) -> None:
    db = sqlite3.connect(cli.ledger)
    for statement in statements:
        db.execute(statement)
    db.commit()
    db.close()


def test_init_makes_private_files_and_the_first_head(cli):
    cli.ok("init")
    for path in (cli.ledger, cli.checkpoints):
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert [(entry["seq"], entry["head"]) for entry in cli.saved_heads()] == [(0, "0" * 64)]
    cli.ok("verify")


def test_init_never_reuses_either_file(cli):
    cli.ok("init")
    refused_by_custody(cli, "init")
    cli.ledger.unlink()  # a lost ledger must not restart under the old heads
    refused_by_custody(cli, "init")
    assert not cli.ledger.exists()


@pytest.mark.parametrize(
    "command",
    [
        ("status",),
        ("verify",),
        ("freeze",),
        ("revoke", "run_grant_" + "0" * 64),
        ("close-experiment",),
    ],
)
def test_no_command_but_init_creates_a_ledger(cli, command):
    refused_by_custody(cli, *command)
    assert not cli.ledger.exists()
    assert not Path(f"{cli.ledger}.lock").exists()


@pytest.mark.parametrize("damage", ["empty", "half", "header", "middle"])
def test_damaged_files_are_refused(cli, damage):
    cli.reviewed(*[finding(claim=f"synthetic {number} " + "x" * 2000) for number in range(16)])
    data = cli.ledger.read_bytes()
    cli.ledger.write_bytes(
        {
            "empty": b"",
            "half": data[: len(data) // 2],
            "header": b"\0" * 100 + data[100:],
            "middle": data[:8192] + b"\xff" * 4096 + data[12288:],
        }[damage]
    )
    assert "ledger:" in refused_by_custody(cli)


@pytest.mark.parametrize(
    "statement",
    [
        "DROP TRIGGER events_no_delete",
        "CREATE TABLE extra (one INTEGER)",
        "DROP TABLE closed",
    ],
)
def test_a_changed_schema_is_refused_and_not_repaired(cli, statement):
    cli.reviewed()
    with_db(cli, statement)
    assert "differ from a new ledger" in refused_by_custody(cli)


def test_a_hollow_trigger_with_the_right_name_is_refused(cli):
    cli.ok("init")
    with_db(
        cli,
        "DROP TRIGGER events_no_delete",
        "CREATE TRIGGER events_no_delete BEFORE DELETE ON events BEGIN SELECT 1; END",
    )
    assert "differ from a new ledger" in refused_by_custody(cli)


def test_a_missing_meta_row_is_refused_and_not_rewritten(cli):
    cli.ok("init")
    with_db(
        cli,
        "DROP TRIGGER meta_no_delete",
        "DELETE FROM meta WHERE key = 'experiment_id'",
        "CREATE TRIGGER meta_no_delete BEFORE DELETE ON meta "
        "BEGIN SELECT RAISE(ABORT, 'the ledger is append-only'); END",
    )
    assert "another experiment or schema" in refused_by_custody(cli)


def test_another_experiment_is_refused(cli):
    cli.ok("init")
    before = cli.ledger.read_bytes()
    cli.run("--experiment", "exp-other", "status")  # the later option wins
    assert "another experiment" in cli.stderr
    assert cli.ledger.read_bytes() == before


def test_altered_state_is_refused_for_every_operation(cli):
    handoff_id = cli.frozen()
    grant = cli.grant("reviewer", handoff_id)
    trigger = (
        "CREATE TRIGGER grant_ends_no_delete BEFORE DELETE ON grant_ends "
        "BEGIN SELECT RAISE(ABORT, 'the ledger is append-only'); END"
    )
    with_db(
        cli,
        "DROP TRIGGER grant_ends_no_delete",
        f"INSERT INTO grant_ends VALUES ('{grant}', 'revoked')",
        trigger,
    )
    for command in (("revoke", grant), ("close", grant), ("status",), ("close-experiment",)):
        assert "grant_ends does not match" in refused_by_custody(cli, *command)
    assert cli.asked == []


def test_a_rolled_back_ledger_does_not_reach_the_saved_head(cli, tmp_path):
    handoff_id = cli.frozen()
    older = tmp_path / "older.sqlite"
    shutil.copy(cli.ledger, older)
    cli.grant("reviewer", handoff_id)
    shutil.copy(older, cli.ledger)
    assert "head does not match" in refused_by_custody(cli)


def test_a_ledger_emptied_of_history_is_refused(cli, tmp_path):
    cli.ok("init")
    blank = tmp_path / "blank.sqlite"
    shutil.copy(cli.ledger, blank)
    cli.ok("handoff", "add", cli.write("handoff.json", handoff_content()))
    shutil.copy(blank, cli.ledger)
    assert "head does not match" in refused_by_custody(cli)


def test_a_ledger_ahead_of_the_saved_head_is_accepted_and_caught_up(cli, clock):
    cli.ok("init")
    with Ledger(cli.ledger, EXPERIMENT, clock=clock) as ledger:  # as if a save was lost
        ledger.add_handoff(handoff_content())
    assert cli.saved_heads()[-1]["seq"] == 0
    cli.ok("status")
    assert cli.saved_heads()[-1]["seq"] == 1


def test_each_change_saves_its_head_and_a_read_saves_nothing(cli):
    handoff_id = cli.frozen()
    cli.grant("reviewer", handoff_id)
    saved = cli.saved_heads()
    assert [(entry["seq"], entry["command"]) for entry in saved] == [
        (0, "init"),
        (1, "handoff"),
        (2, "freeze"),
        (3, "grant"),
    ]
    cli.ok("status")
    cli.ok("verify")
    assert cli.saved_heads() == saved
    assert cli.event_count() == 3


def test_a_refusal_the_ledger_records_saves_its_head_too(cli):
    cli.frozen()
    assert cli.refused("receipt", "--run", REVIEW_RUN, "--role", "reviewer", "--type",
                       "review_submission") == "not_found"  # fmt: skip
    assert cli.saved_heads()[-1]["seq"] == cli.event_count() == 3


@pytest.mark.parametrize(
    "damage", ["removed", "empty", "cut", "garbage", "order", "other", "no-first-line"]
)
def test_bad_checkpoint_files_are_refused(cli, damage):
    cli.frozen()
    data = cli.checkpoints.read_bytes()
    lines = data.splitlines(keepends=True)
    if damage == "removed":
        cli.checkpoints.unlink()
    else:
        cli.checkpoints.write_bytes(
            {
                "empty": b"",
                "cut": data[:-10],
                "garbage": data + b"not json\n",
                "order": data + lines[1],
                "other": data.replace(EXPERIMENT.encode(), b"exp-other"),
                "no-first-line": b"".join(lines[1:]),
            }[damage]
        )
    assert "checkpoints:" in refused_by_custody(cli)


def test_a_command_holds_the_lock_only_while_it_runs(cli):
    handoff_id = cli.frozen()
    with Ledger(cli.ledger, EXPERIMENT, clock=cli.clock):
        before = cli.ledger.read_bytes()
        code, _ = cli.run("status")
        assert code == 4 and cli.error()["code"] == "ledger_in_use"
        assert cli.ledger.read_bytes() == before
    grant = cli.grant("reviewer", handoff_id)
    cli.answer = False
    for command, expected in ((("status",), 0), (("close", grant), 3), (("revoke", grant), 6)):
        assert cli.run(*command)[0] == expected
        Ledger(cli.ledger, EXPERIMENT, clock=cli.clock).close()


def test_the_lock_is_held_while_a_confirmation_waits(cli):
    handoff_id = cli.frozen()
    grant = cli.grant("reviewer", handoff_id)
    blocked = []

    def confirm(_word, _preview):
        with pytest.raises(LedgerInUse):
            Ledger(cli.ledger, EXPERIMENT, clock=cli.clock)
        blocked.append(True)
        return True

    cli.confirm = confirm
    cli.ok("revoke", grant)
    assert blocked == [True]


def test_another_process_is_refused_while_the_lock_is_held(cli):
    cli.ok("init")
    source = str(Path(tiny_capacity_lab.__file__).parents[1])
    with Ledger(cli.ledger, EXPERIMENT, clock=cli.clock):
        done = subprocess.run(
            [sys.executable, "-m", "tiny_capacity_lab.handoff", *cli.base(), "status"],
            env={"PYTHONPATH": source, "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True,
            text=True,
            timeout=60,
        )
    assert done.returncode == 4, done.stderr


@pytest.mark.parametrize("problem", ["same-folder", "work-tree"])
def test_places_that_are_refused(cli, tmp_path, problem):
    if problem == "same-folder":
        cli.checkpoints = cli.ledger.with_name("heads.jsonl")
    else:
        (tmp_path / "repository" / ".git").mkdir(parents=True)
        cli.ledger = tmp_path / "repository" / "private" / "ledger.sqlite"
    assert cli.run("init")[0] == 7
    assert not cli.ledger.exists()


@pytest.mark.parametrize("below", ["heads.jsonl", "sub/heads.jsonl", "a/b/c/heads.jsonl"])
def test_checkpoints_anywhere_under_the_ledger_directory_are_refused(cli, below):
    cli.checkpoints = cli.ledger.parent / below
    assert cli.run("init")[0] == 7
    assert "directory tree" in cli.stderr
    assert not cli.ledger.parent.exists()  # refused before anything was made


@pytest.mark.parametrize(
    "beside",
    [
        "custody/heads.jsonl",  # a sibling folder
        "ledger-heads/heads.jsonl",  # a name that only starts the same
        "heads.jsonl",  # above the ledger's folder, not under it
        "ledger/../custody/heads.jsonl",  # spelled through it, resolved outside
    ],
)
def test_checkpoints_outside_the_ledger_directory_tree_are_accepted(cli, tmp_path, beside):
    cli.checkpoints = tmp_path / beside
    cli.ok("init")
    cli.ok("status")


def test_a_link_into_the_ledger_directory_is_refused(cli, tmp_path):
    cli.ok("init")
    (cli.ledger.parent / "inside").mkdir()
    (tmp_path / "shortcut").symlink_to(cli.ledger.parent / "inside")
    cli.checkpoints = tmp_path / "shortcut" / "heads.jsonl"
    assert cli.run("status")[0] == 7


def test_another_spelling_of_the_ledger_directory_is_refused(cli, tmp_path):
    cli.ok("init")
    if not (tmp_path / "LEDGER").exists():
        pytest.skip("this disk is case-sensitive, so the other spelling is another folder")
    cli.checkpoints = tmp_path / "LEDGER" / "sub" / "heads.jsonl"
    assert cli.run("status")[0] == 7
    assert "directory tree" in cli.stderr


def test_init_checks_the_placement_again_once_the_folders_exist(cli, tmp_path):
    (tmp_path / "probe").mkdir()
    if not (tmp_path / "PROBE").exists():
        pytest.skip("this disk is case-sensitive, so the other spelling is another folder")
    cli.checkpoints = tmp_path / "LEDGER" / "sub" / "heads.jsonl"
    assert cli.run("init")[0] == 7
    assert not cli.ledger.exists() and not cli.checkpoints.exists()
