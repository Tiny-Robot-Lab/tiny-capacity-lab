"""Frozen byte-for-byte vectors for canonical serialization, record IDs and the event chain.

The expected bytes were written by hand from RFC 8785 as narrowed by Experiment 0005, and
the hashes were computed with `shasum -a 256`, before the serializer existed. Do not
regenerate them from the code under test: a change here is a change to the `/1` contract.
"""

import pytest

from tiny_capacity_lab.handoff.canonical import canonical_bytes, chain_hash, record_id

RUN = "run_" + "0" * 31 + "1"

CANONICAL_VECTORS = {
    "keys_sorted_by_code_point": (
        {"b": 1, "a": 2, "A": 3, "a1": 4, "_": 5},
        b'{"A":3,"_":5,"a":2,"a1":4,"b":1}',
    ),
    "rfc8785_string_example": (
        "\u20ac$\u000f\nA'B\"\\\\\"/",
        b'"\xe2\x82\xac$\\u000f\\nA\'B\\"\\\\\\\\\\"/"',
    ),
    "short_escapes": ("\b\t\n\f\r", b'"\\b\\t\\n\\f\\r"'),
    "other_controls_are_lowercase_hex": ("\x00\x1f", b'"\\u0000\\u001f"'),
    "no_escaping_beyond_json": (
        "\x7f\u2028\U0001f600<&>",
        b'"\x7f\xe2\x80\xa8\xf0\x9f\x98\x80<&>"',
    ),
    "integers_and_booleans": (
        [0, -1, 9007199254740991, -9007199254740991, True, False],
        b"[0,-1,9007199254740991,-9007199254740991,true,false]",
    ),
    "text_is_not_normalized_or_trimmed": (
        [" \u00e9 ", " e\u0301 "],
        b'[" \xc3\xa9 "," e\xcc\x81 "]',
    ),
    "array_order_is_kept": ({"x": [3, 1, 2], "e": [], "o": {}}, b'{"e":[],"o":{},"x":[3,1,2]}'),
}

FINDING_ENVELOPE = {
    "schema": "tcl.finding/1",
    "experiment_id": "exp-synthetic",
    "run_id": RUN,
    "parent_ids": ["review_submission_" + "0" * 64],
    "position": 0,
    "content": {
        "origin": "reviewer",
        "path": "pkg/example.py",
        "lines": {"start": 1, "end": 2},
        "severity": "synthetic",
        "claim": "synthetic claim",
        "evidence": "synthetic evidence",
        # The optional "suggestion" is absent, so it is omitted rather than null.
    },
}

REPLACEMENT_ENVELOPE = {
    "schema": "tcl.evidence_ref/1",
    "experiment_id": "exp-synthetic",
    "parent_ids": [],
    "supersedes_id": "evidence_ref_" + "2" * 64,
    "content": {"kind": "synthetic-log", "label": "synthetic", "sha256": "1" * 64},
}

EVENT_1 = {
    "schema": "tcl.event/1",
    "seq": 1,
    "time": "2026-01-01T00:00:00.000Z",
    "request": "add_handoff",
    "result": "accepted",
    "record_ids": ["handoff_" + "0" * 64],
}
EVENT_2 = {
    "schema": "tcl.event/1",
    "seq": 2,
    "time": "2026-01-01T00:30:00.000Z",
    "run_id": RUN,
    "role": "reviewer",
    "request": "get_handoff",
    "result": "expired",
    "record_ids": [],
}
HEAD_1 = "70532c1601d484394558b11f2df3c19402dcd074b9bfdc6cd117f35cee2dbffe"
HEAD_2 = "5d189c8edaa341d11d0d0e844d27f05bf1b4f7239b540dc648ef1f0a4cc9a93a"


@pytest.mark.parametrize("name", sorted(CANONICAL_VECTORS))
def test_canonical_vector(name):
    value, expected = CANONICAL_VECTORS[name]
    assert canonical_bytes(value) == expected


def test_finding_id_vector():
    assert record_id(FINDING_ENVELOPE) == (
        "finding_6991eeb415f2d5ce65f1cce6359a5c747bd22b594cff519839a7e007594f0bc8"
    )


def test_replacement_id_vector():
    assert record_id(REPLACEMENT_ENVELOPE) == (
        "evidence_ref_c31c43ac1d299bd2582bc8e32efb5a81f38065b83fc3dbe0fb28ae922a316b61"
    )


def test_event_chain_vector():
    first = chain_hash(bytes(32), canonical_bytes(EVENT_1))
    assert first.hex() == HEAD_1
    assert chain_hash(first, canonical_bytes(EVENT_2)).hex() == HEAD_2
