# Experiment 0005 Step 1 verification

- **Date of observations:** 2026-12-27 (US Pacific)
- **Source:** local test, lint and probe runs on synthetic data, on the local Step 1
  working tree subsequently committed as `51b2748`, plus maintainer and reviewer
  statements where marked reported
- **Scope:** the handoff contract and ledger only. No model was called and no provider
  capacity data was read.

The plan is [Experiment 0005](../experiments/EXPERIMENT-0005.md).

## Observed

Environment: Python 3.14.8, pytest 9.2.0, ruff 0.17.5, SQLite 3.55.0, macOS 27.3.

| Check | Result |
|---|---|
| Handoff tests (`tests/test_handoff_*.py`) | 309 passed |
| Repository tests | 479 passed |
| `ruff check .` | Passed |

Ratified behavior and the tests that show it:

| Behavior | Test |
|---|---|
| A matching resubmission returns the original ID and uses no attempt | `test_same_canonical_payload_returns_the_original_receipt` |
| A conflicting one returns `conflict` and counts an attempt, to a maximum of two | `test_anything_else_after_acceptance_is_a_conflict` |
| `run_grant` and `release` can only be voided | `test_agent_and_control_records_can_only_be_voided` |
| Evidence is checked by hash through a reader hook | `test_clean_ledger_verifies_and_reports_evidence` |

Defects reproduced before correction and closed after it:

| Before | After |
|---|---|
| An acknowledgment with a wrong view hash was accepted | Refused |
| Altered or deleted state tables passed verification | Reported |
| A missing record used an attempt on a revoked grant | Refused |
| A missing release row raised an untyped error | `wrong_state` |

Further checks, made with scripts that are not committed:

- 1,500 random untampered histories all passed verification.
- 46 deliberately removed rules were each caught by the tests.
- 20,000 random values serialized identically to a separate Node.js implementation.
- One synthetic run exported identical bytes on Python 3.12.16 and 3.14.8.

## Reported

- The maintainer approved decisions 1 and 16 and accepted Step 1.
- An independent Muse review ran the 261 handoff tests that existed then on Python
  3.12.16 and found two acceptance blockers and six important findings. Both blockers
  were corrected. Important findings I1–I5 were addressed through code, tests or
  documentation; I6 was documented as a deferred evidence-storage limitation.

## Unknown and limits

- The current test suite has not been run on Python 3.12.
- The further checks cannot be reproduced from this repository.
- Verification cannot show that the newest events were removed together with their
  state unless a head saved after them is supplied.
- No private evidence store exists. Only hashes are stored.
