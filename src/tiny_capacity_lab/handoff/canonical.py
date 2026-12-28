"""Canonical serialization and content IDs (RFC 8785, narrowed by Experiment 0005).

The narrowing removes the parts of RFC 8785 that are hard to reproduce: there are no
floating-point numbers and keys are ASCII, so code-point order equals the RFC's UTF-16
order. With those limits, `json.dumps` with the options below produces the RFC's bytes;
`tests/test_handoff_vectors.py` freezes that.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timezone
from typing import Any

from tiny_capacity_lab.handoff.errors import ContractError

MAX_SAFE_INTEGER = 2**53 - 1
MAX_DEPTH = 32


def _check(value: Any, depth: int) -> None:
    if depth > MAX_DEPTH:
        raise ContractError("invalid_schema", "nesting is too deep")
    if isinstance(value, bool):
        return
    if isinstance(value, int):
        if not -MAX_SAFE_INTEGER <= value <= MAX_SAFE_INTEGER:
            raise ContractError("invalid_schema", "integer is out of range")
    elif isinstance(value, str):
        if any("\ud800" <= char <= "\udfff" for char in value):
            raise ContractError("invalid_schema", "string holds a surrogate")
    elif isinstance(value, (list, tuple)):
        for item in value:
            _check(item, depth + 1)
    elif isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str) or not key.isascii():
                raise ContractError("invalid_schema", "object key is not an ASCII string")
            _check(item, depth + 1)
    else:
        # Floats (including NaN and infinities), null and every other type.
        raise ContractError("invalid_schema", "value type is not allowed")


def canonical_bytes(value: Any) -> bytes:
    """Return the canonical UTF-8 bytes of `value`, or refuse it."""
    _check(value, 0)
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def _refuse_number(_text: str) -> None:
    raise ContractError("invalid_schema", "floating-point numbers are not allowed")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ContractError("invalid_schema", "object has a duplicate key")
    return result


def parse_strict(raw: bytes) -> Any:
    """Parse untrusted JSON bytes. The result is guaranteed to have a canonical form.

    The caller bounds `len(raw)` first.
    """
    if not isinstance(raw, bytes):
        raise ContractError("invalid_schema", "input is not bytes")
    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique_object,
            parse_float=_refuse_number,
            parse_constant=_refuse_number,
        )
    except (ValueError, RecursionError) as error:
        raise ContractError("invalid_schema", "input is not strict UTF-8 JSON") from error
    _check(value, 0)
    return value


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def record_id(envelope: dict[str, Any]) -> str:
    """Return `<type>_<sha256>` for a `tcl.<type>/1` identity envelope."""
    record_type = envelope["schema"].removeprefix("tcl.").removesuffix("/1")
    return f"{record_type}_{sha256_hex(canonical_bytes(envelope))}"


def chain_hash(previous: bytes, event_bytes: bytes) -> bytes:
    """H_n = SHA-256(H_(n-1) || E_n)."""
    return hashlib.sha256(previous + event_bytes).digest()


def new_run_id() -> str:
    """A random run ID that encodes neither the arm nor the task."""
    return f"run_{secrets.token_hex(16)}"


def format_time(epoch_ms: int) -> str:
    """UTC RFC 3339 with millisecond precision."""
    seconds, millis = divmod(epoch_ms, 1000)
    moment = datetime.fromtimestamp(seconds, tz=timezone.utc)
    return f"{moment:%Y-%m-%dT%H:%M:%S}.{millis:03d}Z"


def parse_time(text: str) -> int:
    """Inverse of `format_time`. Refuses every other spelling of a time."""
    try:
        moment = datetime.strptime(text, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError) as error:
        raise ContractError("invalid_schema", "time is not canonical") from error
    delta = moment - datetime(1970, 1, 1, tzinfo=timezone.utc)
    millis = delta.days * 86_400_000 + delta.seconds * 1000 + delta.microseconds // 1000
    if format_time(millis) != text:
        raise ContractError("invalid_schema", "time is not canonical")
    return millis
