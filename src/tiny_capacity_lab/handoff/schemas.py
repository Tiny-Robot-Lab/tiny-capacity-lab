"""Strict `tcl.<name>/1` schemas and the size limits of Experiment 0005.

A validator takes a parsed value and a location, and raises `ContractError`. Unknown
keys are refused and absent optional keys stay absent. Locations name schema fields
only, never submitted keys or values.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from tiny_capacity_lab.handoff.canonical import MAX_SAFE_INTEGER, parse_time
from tiny_capacity_lab.handoff.errors import ContractError

MAX_FINDINGS = 64
MAX_TEXT_BYTES = 4_096  # each agent-written text field
MAX_RECORD_BYTES = 262_144  # canonical bytes of one stored record
MAX_SUBMISSION_BYTES = 262_144  # raw bytes of one agent submission
MAX_EXPORT_BYTES = 1_048_576  # all files of one export, manifest included
MAX_PATH_BYTES = 512
# Not set by the plan: bounds the other lists, matching the findings limit.
MAX_LIST_ITEMS = 64

STAGE_TIME_LIMIT_MS = 20 * 60 * 1000  # applies to invocations, which Step 1 does not run
MAX_GRANT_LIFETIME_MS = 30 * 60 * 1000

ROLES = ("reviewer", "implementer")
ROLE_OPERATIONS = {
    "reviewer": ("get_handoff", "submit_review", "get_status"),
    "implementer": (
        "get_handoff",
        "get_findings",
        "submit_acknowledgment",
        "submit_dispositions",
        "get_status",
    ),
}
SUBMISSION_TYPES = {
    "review_submission": ("reviewer", "submit_review"),
    "acknowledgment": ("implementer", "submit_acknowledgment"),
    "disposition_set": ("implementer", "submit_dispositions"),
}
SOURCE_CLASSES = ("observed", "reported", "unknown")
PROVENANCE_SOURCES = (
    "cli_structured_output",
    "supervisor_instrumentation",
    "agent_statement",
    "maintainer_statement",
)
OBSERVING_SOURCES = ("cli_structured_output", "supervisor_instrumentation")

Validator = Callable[[Any, str], None]


def _fail(where: str, rule: str) -> None:
    raise ContractError("invalid_schema", f"{where}: {rule}")


def text(*, max_bytes: int | None = MAX_TEXT_BYTES) -> Validator:
    """A non-empty string. `max_bytes=None` leaves it bounded by the record limit only."""

    def check(value: Any, where: str) -> None:
        if not isinstance(value, str) or not value:
            _fail(where, "must be a non-empty string")
        if max_bytes is not None and len(value.encode("utf-8", "surrogatepass")) > max_bytes:
            raise ContractError("too_large", f"{where}: over {max_bytes} bytes")

    return check


def matching(pattern: str, rule: str) -> Validator:
    compiled = re.compile(pattern)

    def check(value: Any, where: str) -> None:
        if not isinstance(value, str) or not compiled.fullmatch(value):
            _fail(where, rule)

    return check


def one_of(*allowed: str) -> Validator:
    def check(value: Any, where: str) -> None:
        if not isinstance(value, str) or value not in allowed:
            _fail(where, "is not an allowed value")

    return check


def integer(minimum: int = 0, maximum: int = MAX_SAFE_INTEGER) -> Validator:
    def check(value: Any, where: str) -> None:
        if not isinstance(value, int) or isinstance(value, bool):
            _fail(where, "must be an integer")
        if not minimum <= value <= maximum:
            _fail(where, "is out of range")

    return check


def boolean(value: Any, where: str) -> None:
    if not isinstance(value, bool):
        _fail(where, "must be a boolean")


def timestamp(value: Any, where: str) -> None:
    parse_time(value)


def list_of(item: Validator, *, maximum: int = MAX_LIST_ITEMS, minimum: int = 0) -> Validator:
    def check(value: Any, where: str) -> None:
        if not isinstance(value, list):
            _fail(where, "must be an array")
        if len(value) > maximum:
            raise ContractError("too_large", f"{where}: more than {maximum} items")
        if len(value) < minimum:
            _fail(where, "has too few items")
        for index, entry in enumerate(value):
            item(entry, f"{where}[{index}]")

    return check


def obj(required: dict[str, Validator], optional: dict[str, Validator] | None = None) -> Validator:
    optional = optional or {}

    def check(value: Any, where: str) -> None:
        if not isinstance(value, dict):
            _fail(where, "must be an object")
        if set(value) - set(required) - set(optional):
            _fail(where, "has an unknown key")
        for key, validator in required.items():
            if key not in value:
                _fail(f"{where}.{key}", "is missing")
            validator(value[key], f"{where}.{key}")
        for key, validator in optional.items():
            if key in value:
                validator(value[key], f"{where}.{key}")

    return check


def relative_path(value: Any, where: str) -> None:
    text(max_bytes=MAX_PATH_BYTES)(value, where)
    if value.startswith("/") or ".." in value.split("/"):
        _fail(where, "must be relative, with no '..' component")
    if any(ord(char) < 0x20 for char in value):
        _fail(where, "holds a control character")


EXPERIMENT_ID = matching(r"[a-z0-9][a-z0-9-]{0,63}", "is not an experiment ID")
RUN_ID = matching(r"run_[0-9a-f]{32}", "is not a run ID")
# Short identifiers for people, kinds and roles: no room for a path, address or host name.
IDENTIFIER = matching(r"[a-z0-9][a-z0-9_-]{0,63}", "is not a short identifier")
SHA256 = matching(r"[0-9a-f]{64}", "is not a SHA-256")
COMMIT = matching(r"[0-9a-f]{40}", "is not a commit ID")


def record_ref(record_type: str) -> Validator:
    return matching(rf"{record_type}_[0-9a-f]{{64}}", f"is not a {record_type} ID")


def _lines(value: Any, where: str) -> None:
    obj({"start": integer(1), "end": integer(1)})(value, where)
    if value["end"] < value["start"]:
        _fail(where, "ends before it starts")


_FINDING_FIELDS = {
    "path": relative_path,
    "lines": _lines,
    # The plan names no severity vocabulary, so none is invented here.
    "severity": text(),
    "claim": text(),
    "evidence": text(),
}

# What an agent may submit. `origin` is absent on purpose: the ledger sets it.
SUBMISSIONS: dict[str, Validator] = {
    "review_submission": obj(
        {
            "handoff_id": record_ref("handoff"),
            "findings": list_of(
                obj(_FINDING_FIELDS, {"suggestion": text()}), maximum=MAX_FINDINGS
            ),
        }
    ),
    "acknowledgment": obj({"view_sha256": SHA256, "context_answers": list_of(text())}),
    "disposition_set": obj(
        {
            "dispositions": list_of(
                obj(
                    {
                        "finding_id": record_ref("finding"),
                        "decision": one_of("accept", "reject", "defer"),
                        "reason": text(),
                    }
                ),
                maximum=MAX_FINDINGS,
            )
        }
    ),
}

_HUMAN_TEXT = text(max_bytes=None)

handoff = obj(
    {
        "stage": IDENTIFIER,
        "baseline_commit": COMMIT,
        "task": _HUMAN_TEXT,
        "patch": _HUMAN_TEXT,
        "reviewer_view": obj({"review_criteria": _HUMAN_TEXT}),
        "implementer_view": obj(
            {"handoff_notes": _HUMAN_TEXT, "context_questions": list_of(_HUMAN_TEXT)}
        ),
    }
)

run_grant = obj(
    {
        "role": one_of(*ROLES),
        "handoff_id": record_ref("handoff"),
        "view_hash": SHA256,
        "operations": list_of(
            one_of(*ROLE_OPERATIONS["reviewer"], *ROLE_OPERATIONS["implementer"]), minimum=1
        ),
        "starts_at": timestamp,
        "expires_at": timestamp,
        "issuer": IDENTIFIER,
    }
)

finding = obj({"origin": one_of("reviewer", "seeded"), **_FINDING_FIELDS}, {"suggestion": text()})

release = obj(
    {
        "review_run_id": RUN_ID,
        "review_status": one_of("submitted", "missing"),
        "finding_ids": list_of(record_ref("finding"), maximum=MAX_FINDINGS),
    }
)

evidence_ref = obj({"kind": IDENTIFIER, "sha256": SHA256, "label": _HUMAN_TEXT})

supersession = obj(
    {"superseded_id": _HUMAN_TEXT, "actor": IDENTIFIER, "reason": _HUMAN_TEXT},
    {"replacement_id": _HUMAN_TEXT},
)

_PROVENANCE_VALUES: dict[str, Validator] = {
    "model": text(),
    "cli_version": text(),
    "effort": text(),
    "usage": obj(
        {},
        {"input_tokens": integer(), "output_tokens": integer(), "total_tokens": integer()},
    ),
    "tool_calls": integer(),
    "duration_ms": integer(),
    "binary_hash": SHA256,
}


def _provenance_field(value_validator: Validator) -> Validator:
    shape = obj(
        {
            "source_class": one_of(*SOURCE_CLASSES),
            "source": one_of(*PROVENANCE_SOURCES),
            "extracted": boolean,
        },
        {"value": value_validator},
    )

    def check(value: Any, where: str) -> None:
        shape(value, where)
        unknown = value["source_class"] == "unknown"
        if unknown == ("value" in value):
            _fail(where, "has a value exactly when it is not unknown")
        if unknown == value["extracted"]:
            _fail(where, "is extracted exactly when it is not unknown")
        if value["source_class"] == "observed" and value["source"] not in OBSERVING_SOURCES:
            _fail(where, "cannot be observed from this source")

    return check


# All seven fields are required, so a gap is recorded as unknown rather than left out.
provenance = obj(
    {
        "role": one_of(*ROLES),
        "fields": obj(
            {name: _provenance_field(check) for name, check in _PROVENANCE_VALUES.items()}
        ),
    }
)


def _record_ids(value: Any, where: str) -> None:
    list_of(_HUMAN_TEXT, maximum=MAX_FINDINGS + 4)(value, where)


event = obj(
    {
        "schema": one_of("tcl.event/1"),
        "seq": integer(1),
        "time": timestamp,
        "request": IDENTIFIER,
        "result": IDENTIFIER,
        "record_ids": _record_ids,
    },
    {"run_id": RUN_ID, "role": one_of(*ROLES)},
)

# Content validator for every record type that the ledger stores.
RECORDS: dict[str, Validator] = {
    "handoff": handoff,
    "run_grant": run_grant,
    "review_submission": SUBMISSIONS["review_submission"],
    "finding": finding,
    "release": release,
    "acknowledgment": SUBMISSIONS["acknowledgment"],
    "disposition_set": SUBMISSIONS["disposition_set"],
    "evidence_ref": evidence_ref,
    "provenance": provenance,
    "supersession": supersession,
}
