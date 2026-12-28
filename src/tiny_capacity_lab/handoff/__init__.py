"""Experiment 0005 Step 1: handoff contract and append-only ledger.

See `docs/experiments/EXPERIMENT-0005.md`. This package has no transport, tokens,
command-line interface or model calls.
"""

from tiny_capacity_lab.handoff.canonical import canonical_bytes, new_run_id
from tiny_capacity_lab.handoff.errors import ERROR_CODES, ContractError
from tiny_capacity_lab.handoff.export import (
    VerificationReport,
    build_export,
    verify,
    write_export,
)
from tiny_capacity_lab.handoff.ledger import Ledger, LedgerInUse

__all__ = [
    "ERROR_CODES",
    "ContractError",
    "Ledger",
    "LedgerInUse",
    "VerificationReport",
    "build_export",
    "canonical_bytes",
    "new_run_id",
    "verify",
    "write_export",
]
