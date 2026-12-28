"""Drive the Step 2 commands against synthetic files under a temporary directory."""

import json
import sqlite3
from pathlib import Path

from tests.handoff_support import EXPERIMENT, Clock, finding, handoff_content, raw, run
from tiny_capacity_lab.handoff.cli import main

REVIEW_RUN, IMPLEMENTER_RUN = run(2), run(3)


class Cli:
    """One experiment's folders, a fixed clock and a scripted answer to confirmations."""

    def __init__(self, root: Path, capsys) -> None:
        self.root = root
        self.capsys = capsys
        self.clock = Clock()
        self.answer = True
        self.typed: str | None = None  # when set, confirm only if it is the word asked for
        self.asked: list[tuple[str, dict]] = []
        self.ledger = root / "ledger" / "ledger.sqlite"
        self.checkpoints = root / "custody" / "heads.jsonl"
        self.stages = root / "stages"
        self.held = root / "held"
        self.stderr = ""

    def confirm(self, word: str, preview: dict) -> bool:
        self.asked.append((word, preview))
        return self.answer if self.typed is None else self.typed == word

    def base(self) -> list[str]:
        return [
            "--ledger",
            str(self.ledger),
            "--checkpoints",
            str(self.checkpoints),
            "--experiment",
            EXPERIMENT,
        ]

    def run(self, *args: object) -> tuple[int, dict | None]:
        argv = self.base() + [str(item) for item in args]
        code = main(argv, clock=self.clock, confirm=self.confirm)
        captured = self.capsys.readouterr()
        self.stderr = captured.err
        return code, json.loads(captured.out) if captured.out else None

    def ok(self, *args: object) -> dict:
        code, result = self.run(*args)
        assert code == 0, self.stderr
        return result

    def refused(self, *args: object) -> str:
        """The error code of a command the contract or a command rule refused."""
        code, _result = self.run(*args)
        assert code == 3, (code, self.stderr)
        return self.error()["code"]

    def error(self) -> dict:
        for line in self.stderr.splitlines():
            if line.startswith('{"error"'):
                return json.loads(line)["error"]
        raise AssertionError(f"no error object in: {self.stderr}")

    def write(self, name: str, content: object) -> Path:
        path = self.root / name
        path.write_bytes(raw(content))
        return path

    # Common steps

    def frozen(self) -> str:
        """init, add the synthetic handoff and freeze. Returns the handoff ID."""
        self.ok("init")
        handoff = self.ok("handoff", "add", self.write("handoff.json", handoff_content()))
        self.ok("freeze")
        self.asked.clear()
        return handoff["handoff_id"]

    def grant(self, role: str, handoff_id: str, run_id: str | None = None) -> str:
        run_id = run_id or (REVIEW_RUN if role == "reviewer" else IMPLEMENTER_RUN)
        result = self.ok(
            "grant", role, "--run", run_id, "--handoff", handoff_id, "--issuer", "maintainer"
        )
        return result["grant_id"]

    def folders(self) -> list[object]:
        return ["--stages", self.stages, "--held", self.held]

    def stage(self, grant_id: str) -> Path:
        return Path(self.ok("stage", grant_id, *self.folders())["stage_dir"])

    def ingest(self, grant_id: str, *extra: str) -> tuple[int, dict | None]:
        return self.run("ingest", grant_id, *self.folders(), *extra)

    def release(self, review_run: str = REVIEW_RUN, implementer_run: str = IMPLEMENTER_RUN):
        handoff_id = self.ok("status")["handoffs"][0]["handoff_id"]
        return self.ok(
            "release",
            "--review-run",
            review_run,
            "--implementer-run",
            implementer_run,
            "--handoff",
            handoff_id,
        )

    def reviewed(self, *findings: dict) -> str:
        """Freeze, run the review stage through files and release it. Returns the handoff ID."""
        handoff_id = self.frozen()
        grant = self.grant("reviewer", handoff_id)
        folder = self.stage(grant)
        agent_review(folder, *(findings or (finding(),)))
        code, result = self.ingest(grant)
        assert code == 0, (result, self.stderr)
        self.ok("close", grant)
        self.release()
        return handoff_id

    def implementing(self, *findings: dict) -> tuple[str, Path]:
        handoff_id = self.reviewed(*findings)
        grant = self.grant("implementer", handoff_id)
        return grant, self.stage(grant)

    # Inspection that writes nothing

    def rows(self, table: str) -> list[tuple]:
        db = sqlite3.connect(f"{self.ledger.as_uri()}?mode=ro", uri=True)
        try:
            return db.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall()
        finally:
            db.close()

    def event_count(self) -> int:
        return len(self.rows("events"))

    def attempts(self, submission_type: str) -> int:
        return sum(1 for row in self.rows("attempts") if row[2] == submission_type)

    def saved_heads(self) -> list[dict]:
        return [json.loads(line) for line in self.checkpoints.read_bytes().splitlines()]


# A scripted stand-in for an agent: it reads in/ and writes out/. No model is involved.


def agent_review(folder: Path, *findings: dict) -> None:
    view = json.loads((folder / "in" / "handoff.json").read_bytes())
    body = {"handoff_id": view["handoff_id"], "findings": list(findings)}
    (folder / "out" / "review_submission.json").write_bytes(raw(body))


def agent_acknowledge(folder: Path, view_sha256: str | None = None) -> None:
    view_sha256 = view_sha256 or (folder / "in" / "view.sha256").read_text()
    body = {"view_sha256": view_sha256, "context_answers": ["synthetic answer"]}
    (folder / "out" / "acknowledgment.json").write_bytes(raw(body))


def agent_dispose(folder: Path, decision: str = "accept") -> None:
    released = json.loads((folder / "in" / "findings.json").read_bytes())["findings"]
    body = {
        "dispositions": [
            {"finding_id": item["id"], "decision": decision, "reason": "synthetic reason"}
            for item in released
        ]
    }
    (folder / "out" / "disposition_set.json").write_bytes(raw(body))
