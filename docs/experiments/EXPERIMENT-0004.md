# Experiment 0004: Cross-Agent Handoff and Independent Verification

- **Status:** Result accepted by the maintainer as an experimental result, with the
  limitations listed below.
- **Observation date:** 2026-12-27 (US Pacific)
- **Source:** Private local run records, summarized here. Raw evidence, prompts,
  holdout tests and the answer key are not published.

Claims are classified as follows:

- **Observed:** checked against saved run records.
- **Reported:** stated by a tool, a provider or the maintainer, and not independently
  verified.
- **Inferred:** a conclusion drawn from the evidence.
- **Unknown:** not established.

## Objective

Find out whether one small task can be handed from Claude Code to a fresh Gemini
session through a self-contained handoff, with a read-only Muse review in between, and
whether the context survives the transfer.

## Task

Out-of-range numbers could escape the two quota adapters as raw `OverflowError` or
`ValueError` instead of the adapter's own exceptions. This covered integers too large
for a float or longer than Python's integer digit limit, and Antigravity reset times
that overflow on conversion to UTC. Undecodable bytes and deeply nested input were out
of scope.

- **Claude:** fix the Antigravity adapter and write the handoff.
- **Muse:** review Claude's patch, read-only.
- **Gemini:** answer eight context questions, decide on each review finding, then fix
  the Muse adapter.

## Frozen baseline (observed)

- **Commit:** `2c3da40`
- **Manifest SHA-256:**
  `f01ed9e17754b0693d63b029c51cdb61a52b483f47b981e31c4355c850600407`

The private manifest covers the task specification, holdout tests, context answer key,
scoring rules, stage prompts, run plan and sandbox profiles. It was fixed before the
first measured call. Each stage worked in a disposable snapshot of the baseline without
Git history or `docs/evidence/`.

## Models and tools

| Stage | CLI | Model | Effort |
|---|---|---|---|
| Implementation | Claude Code 2.1.358 | `claude-sonnet-5-6` (observed) | high (requested; not reported back) |
| Review | Muse Code 1.5.5-R11585.1 | `muse-spark-1.3` (observed) | xhigh (observed in startup output) |
| Handoff | Antigravity CLI 1.6.4 | `gemini-helium-medium` (reported by the CLI) | medium (part of the model name) |

A supervising Claude Code session, using the same model as the implementation stage,
prepared the materials, carried files between stages and scored the results. The CLIs
did not call each other.

## Preflight and containment

- Four trivial calls were made before the measured run: one Claude, one Gemini
  Hydrogen, one Muse and one Gemini Helium (observed).
- No documented Muse command reports which credential is in use. The maintainer signed
  out and signed in again through the browser without entering an API key (reported),
  and runs used a clean environment (observed).
- Each CLI ran under a macOS `sandbox-exec` profile. Probes confirmed that the working
  checkout, other stage folders, holdouts, localhost and Apple events were blocked
  (observed).
- Keychain access and the public internet stayed open, and each CLI could read its own
  sign-in data (observed). This limits accidents. It would not stop a hostile agent
  from sending data out (inferred).

## Results

### Stages (observed)

| | Claude | Muse | Gemini, attempt 1 | Gemini, attempt 2 |
|---|---|---|---|---|
| Outcome | Antigravity fix and handoff | No findings | Stopped with no work done | Completed |
| Wall time | 84 s | 65 s | 7 s | 64 s |
| Tool calls | 22 (2 refused) | 13 | 3 (1 refused) | 14 |

### Gemini attempts

**Attempt 1 failed (observed).** The prompts named a temporary folder variable without
giving its path. Gemini ran a shell command to find it, the command was not on the
allow list, and the headless run ended because it could not ask for permission. The
fault was in the experiment setup. The frozen rules did not allow a retry because the
model had already returned output.

**Attempt 2 was authorized by the maintainer as a deviation (reported).** The prompt
gained the literal folder path, and six read-only commands were added to the allow
list. The handoff, findings, holdouts and scoring were unchanged.

### Correctness (observed)

| Check | After attempt 1 | After attempt 2 |
|---|---|---|
| Antigravity holdouts | 26 of 26 | 26 of 26 |
| Muse holdouts | 23 of 45 | 45 of 45 |
| Total holdouts | 49 of 71 | **71 of 71** |
| Repository tests | 128 passed | **171 passed** |
| Ruff | Clean | Clean |
| Scope | Antigravity adapter and tests | Both adapters and both test files |

Tests in these runs used Python 3.14.8. Delivery preparation later repeated the repository
tests and holdouts on Python 3.12.16 with the same results.

### Context preservation

Gemini scored **8 of 8** and wrote its answers before its first source edit
(observed). The supervising session graded the answers.

### Review

Muse returned no findings (observed). The holdouts found no failure in the half it
reviewed. Passing a finding from one agent to another was therefore not tested.

### Usage (observed, as each CLI reported it)

| Tokens | Claude | Muse | Gemini, attempt 1 | Gemini, attempt 2 |
|---|---|---|---|---|
| Input, not from cache | 47,618 | 54,845 | 12,318 | 44,037 |
| Input from cache | 217,595 | 481,499 | 0 | 218,395 |
| Output | 12,997 | 15,849 | 194 | 7,787 |

Claude's uncached input includes cache writes. The CLIs count tokens differently, so
the columns are not directly comparable (inferred). Allowance readings are withheld.
The cost of each stage in subscription allowance is **unknown**: one account was also
used by the supervising session, and some readings were coarse or inconsistent.
Maintainer time was not measured (unknown).

## Delivered code (observed)

The experiment result above has **171** passing repository tests. Before delivery, the
maintainer had one test removed, `test_undecodable_bytes_not_converted`. It required
undecodable bytes to keep raising a raw `UnicodeDecodeError`, which would have locked
in behavior that this task left out of scope. The adapter code was not changed. The
delivered branch has **170** passing tests and the same 71 of 71 holdouts, with clean
Ruff, on Python 3.14.8 and 3.12.16.

## Limitations

1. **The first Gemini attempt failed.** The successful result came from a second
   attempt after a setup fix.
2. **Muse had no findings to transfer.** Acting on review findings remains untested, as
   in Experiment 0003.
3. **The handoff was heavily guided.** It listed each problem site and included code to
   copy, so it says little about harder or vaguer handoffs.
4. **Scoring was not independent.** The supervising session wrote the specification,
   holdouts and answer key and graded the answers, and it shares a model with the
   implementation stage.
5. **The command allow list was loose.** A combined command including `git log`, which
   had not been added to the list, was not refused. The operating-system sandbox still
   applied.
6. **Quota attribution is uncertain.** No reliable per-task allowance cost was
   established.

This was one task with one successful run per stage. It does not rank the providers.

## Privacy

- Muse ran with contributor mode turned off for each run. The saved setting was on, and
  whether a per-run override satisfies the account-level setting is unresolved
  (unknown). The maintainer accepted this risk for public and synthetic material.
- The Claude training setting and the Antigravity telemetry setting were not confirmed
  (unknown).
- Two early trivial calls included a local filesystem path. Later stage folders used a
  neutral path (observed).

## Conclusions

1. **A file-based handoff between CLIs completed once, after a setup fix (observed).**
2. **The detail in the handoff probably did much of the work (inferred).**
3. **The Muse review added no finding on this task (observed).**
4. **Headless runs need literal paths in prompts and permission rules tested in
   advance (inferred).**

## Publication caveats

- This record gives aggregate results only.
- Accepting the result did not by itself authorize merging the fix.
