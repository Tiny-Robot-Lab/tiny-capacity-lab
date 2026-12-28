"""Errors of the Experiment 0005 handoff contract."""

from __future__ import annotations

ERROR_CODES = (
    "invalid_schema",
    "too_large",
    "forbidden_role",
    "not_found",
    "wrong_state",
    "conflict",
    "attempts_exhausted",
    "expired",  # also covers closed and revoked grants and voided runs
)


class ContractError(Exception):
    """A refused request.

    `code` is one of `ERROR_CODES`. `detail` names a schema location or rule and never
    repeats submitted content, so the same object can be returned in either arm.
    """

    def __init__(self, code: str, detail: str = "") -> None:
        if code not in ERROR_CODES:
            raise ValueError(f"unknown error code: {code}")
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail
