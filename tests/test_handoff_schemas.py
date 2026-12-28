"""Strict parsing, record schemas, content IDs and the size limits of each field."""

import pytest

from tests.handoff_support import finding, handoff_content, run
from tiny_capacity_lab.handoff import ContractError, canonical_bytes, new_run_id, schemas
from tiny_capacity_lab.handoff.canonical import (
    format_time,
    parse_strict,
    parse_time,
    record_id,
)


def code(validator, value) -> str:
    try:
        validator(value, "value")
    except ContractError as error:
        return error.code
    return "accepted"


@pytest.mark.parametrize(
    "data",
    [
        b'{"a":1,"a":1}',
        b'{"o":{"a":1,"a":2}}',
        b'{"a":1.0}',
        b'{"a":1e3}',
        b'{"a":NaN}',
        b'{"a":Infinity}',
        b'{"a":-Infinity}',
        b'{"a":null}',
        b'{"a":9007199254740992}',
        b'{"a":-9007199254740992}',
        b'{"a":' + b"9" * 5000 + b"}",
        b'{"\xc3\xa9":1}',
        b'{"a":"\\ud800"}',
        b'\xef\xbb\xbf{"a":1}',
        b'{"a":"\xff"}',
        b"[" * 40 + b"]" * 40,
        b"[" * 100_000,
        b'{"a":1} {"b":2}',
        b"",
    ],
)
def test_strict_parse_refuses(data):
    with pytest.raises(ContractError) as refused:
        parse_strict(data)
    assert refused.value.code == "invalid_schema"


@pytest.mark.parametrize(
    "data",
    [b'{"a":9007199254740991}', b'{"a":-9007199254740991}', b'{"a":"\\ud83d\\ude00"}'],
)
def test_strict_parse_accepts_range_ends_and_surrogate_pairs(data):
    parse_strict(data)


def test_strict_parse_needs_bytes():
    with pytest.raises(ContractError):
        parse_strict('{"a":1}')


@pytest.mark.parametrize("value", [1.5, None, b"x", {1: 2}, {"é": 1}, "\ud800", 2**53, {1, 2}])
def test_canonical_refuses(value):
    with pytest.raises(ContractError):
        canonical_bytes(value)


def test_time_has_one_spelling():
    assert format_time(0) == "1970-01-01T00:00:00.000Z"
    assert format_time(1_767_225_600_007) == "2026-01-01T00:00:00.007Z"
    assert parse_time("2026-01-01T00:00:00.007Z") == 1_767_225_600_007
    for text in (
        "2026-01-01T00:00:00Z",
        "2026-01-01T00:00:00.0Z",
        "2026-01-01T00:00:00.000000Z",
        "2026-01-01T00:00:00.000+00:00",
        "2026-1-1T00:00:00.000Z",
        "2026-02-30T00:00:00.000Z",
        1,
    ):
        with pytest.raises(ContractError):
            parse_time(text)


def test_record_id_covers_every_identity_field():
    base = {
        "schema": "tcl.finding/1",
        "experiment_id": "exp-synthetic",
        "run_id": run(1),
        "parent_ids": [],
        "position": 0,
        "content": {"claim": "synthetic"},
    }
    changes = [
        {"schema": "tcl.release/1"},
        {"experiment_id": "exp-other"},
        {"run_id": run(2)},
        {"parent_ids": ["handoff_" + "0" * 64]},
        {"position": 1},
        {"supersedes_id": "finding_" + "0" * 64},
        {"content": {"claim": "other"}},
    ]
    assert len({record_id({**base, **change}) for change in [{}, *changes]}) == len(changes) + 1


def test_new_run_ids_are_random_and_well_formed():
    first, second = new_run_id(), new_run_id()
    assert first != second
    schemas.RUN_ID(first, "run_id")


HANDOFF_ID = "handoff_" + "0" * 64


def submission(**changes) -> dict:
    return {"handoff_id": HANDOFF_ID, "findings": [finding(**changes)]}


def review_code(value) -> str:
    return code(schemas.SUBMISSIONS["review_submission"], value)


def test_valid_records():
    assert code(schemas.handoff, handoff_content()) == "accepted"
    assert review_code(submission()) == "accepted"
    assert review_code(submission(suggestion="synthetic")) == "accepted"
    assert review_code({"handoff_id": HANDOFF_ID, "findings": []}) == "accepted"


@pytest.mark.parametrize(
    "value",
    [
        {"handoff_id": HANDOFF_ID},
        {"findings": []},
        {"handoff_id": HANDOFF_ID, "findings": [], "extra": 1},
        {"handoff_id": "handoff_short", "findings": []},
        {"handoff_id": HANDOFF_ID, "findings": {}},
        submission(origin="seeded"),
        submission(origin="reviewer"),
        submission(claim=""),
        submission(claim=1),
        submission(suggestion=""),
        submission(lines={"start": 0, "end": 1}),
        submission(lines={"start": 2, "end": 1}),
        submission(lines={"start": True, "end": 1}),
        submission(lines={"start": 1}),
        submission(path="/absolute"),
        submission(path="../up"),
        submission(path="a/../b"),
        submission(path="a\x00b"),
        submission(path=""),
    ],
)
def test_invalid_review_submissions(value):
    assert review_code(value) == "invalid_schema"


def test_dots_inside_a_name_are_not_a_parent_component():
    assert review_code(submission(path="pkg/a..b.py")) == "accepted"


@pytest.mark.parametrize(
    "change",
    [
        {"baseline_commit": "0" * 39},
        {"stage": "Has Spaces"},
        {"task": ""},
        {"reviewer_view": {}},
        {"reviewer_view": {"review_criteria": "c", "holdout": "h"}},
        {"holdouts": "synthetic"},
    ],
)
def test_invalid_handoffs(change):
    assert code(schemas.handoff, handoff_content(**change)) == "invalid_schema"


@pytest.mark.parametrize(("size", "expected"), [(4095, "accepted"), (4096, "accepted")])
def test_text_field_at_and_below_the_limit(size, expected):
    assert review_code(submission(claim="x" * size)) == expected


@pytest.mark.parametrize("field", ["claim", "evidence", "severity", "suggestion"])
def test_text_field_above_the_limit_counts_bytes_not_characters(field):
    at = "é" * 2048  # 4096 bytes
    assert review_code(submission(**{field: at})) == "accepted"
    assert review_code(submission(**{field: at + "x"})) == "too_large"


def test_acknowledgment_and_disposition_text_limits():
    for size, expected in ((4096, "accepted"), (4097, "too_large")):
        ack = {"view_sha256": "1" * 64, "context_answers": ["x" * size]}
        assert code(schemas.SUBMISSIONS["acknowledgment"], ack) == expected
        item = {"finding_id": "finding_" + "0" * 64, "decision": "defer", "reason": "x" * size}
        assert code(schemas.SUBMISSIONS["disposition_set"], {"dispositions": [item]}) == expected


@pytest.mark.parametrize(
    ("size", "expected"), [(511, "accepted"), (512, "accepted"), (513, "too_large")]
)
def test_path_limit(size, expected):
    assert review_code(submission(path="p" * size)) == expected


@pytest.mark.parametrize(
    ("count", "expected"), [(63, "accepted"), (64, "accepted"), (65, "too_large")]
)
def test_findings_limit(count, expected):
    assert review_code({"handoff_id": HANDOFF_ID, "findings": [finding()] * count}) == expected


@pytest.mark.parametrize(
    ("count", "expected"), [(63, "accepted"), (64, "accepted"), (65, "too_large")]
)
def test_other_list_limit(count, expected):
    ack = {"view_sha256": "1" * 64, "context_answers": ["x"] * count}
    assert code(schemas.SUBMISSIONS["acknowledgment"], ack) == expected


def provenance(**field) -> dict:
    unknown = {"source_class": "unknown", "source": "cli_structured_output", "extracted": False}
    fields = {
        name: dict(unknown)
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
    if field:
        fields["model"] = field
    return {"role": "reviewer", "fields": fields}


@pytest.mark.parametrize(
    "field",
    [
        {"source_class": "observed", "source": "cli_structured_output"},
        {"source_class": "observed", "source": "supervisor_instrumentation"},
        {"source_class": "reported", "source": "agent_statement"},
    ],
)
def test_provenance_accepts_known_values(field):
    value = provenance(**field, extracted=True, value="synthetic-model")
    assert code(schemas.provenance, value) == "accepted"


@pytest.mark.parametrize(
    "field",
    [
        # An agent's statement is never observed.
        {"source_class": "observed", "source": "agent_statement", "extracted": True, "value": "m"},
        {
            "source_class": "observed",
            "source": "maintainer_statement",
            "extracted": True,
            "value": "m",
        },
        # A missing value is unknown, and unknown holds no value.
        {"source_class": "observed", "source": "cli_structured_output", "extracted": True},
        {
            "source_class": "unknown",
            "source": "cli_structured_output",
            "extracted": False,
            "value": "m",
        },
        {"source_class": "unknown", "source": "cli_structured_output", "extracted": True},
        {
            "source_class": "reported",
            "source": "agent_statement",
            "extracted": False,
            "value": "m",
        },
        {"source_class": "guessed", "source": "agent_statement", "extracted": True, "value": "m"},
    ],
)
def test_provenance_keeps_observed_reported_and_unknown_apart(field):
    assert code(schemas.provenance, provenance(**field)) == "invalid_schema"


def test_provenance_needs_every_field():
    value = provenance()
    del value["fields"]["effort"]
    assert code(schemas.provenance, value) == "invalid_schema"


def test_refusal_details_never_repeat_submitted_content():
    for value in (
        submission(**{"SECRET-KEY": 1}),
        submission(path="/SECRET-PATH"),
        submission(claim="SECRET" * 1000),
    ):
        with pytest.raises(ContractError) as refused:
            schemas.SUBMISSIONS["review_submission"](value, "review_submission")
        assert "SECRET" not in str(refused.value)
