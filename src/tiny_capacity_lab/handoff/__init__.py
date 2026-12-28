"""Experiment 0005: handoff contract, append-only ledger, human commands and file transport.

The contract and ledger are Step 1. Step 2 adds the commands, run as
`python -m tiny_capacity_lab.handoff`, and file transport. See
`docs/experiments/EXPERIMENT-0005.md`. There is no MCP server, run token or model call.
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
