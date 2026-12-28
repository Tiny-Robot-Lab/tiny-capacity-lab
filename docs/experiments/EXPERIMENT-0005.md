# Experiment 0005: Shared MCP Handoff Transport

- **Status:** Step 0 accepted as the governing planning document on 2026-12-27
  (reported). Decisions 1 and 16 approved and Step 1 accepted on 2026-12-27 (reported).
  Decision 18 approved, Step 2 implementation authorized and Step 2 accepted on
  2026-12-28 (reported). Step 3, later steps and model runs are not authorized.
- **Drafted:** 2026-12-27 (US Pacific)
- **Baseline:** `main` at `2ada69f`
- **Tracks:** a primary transport comparison, and a separate secondary track on
  governed agent improvement

Claims about earlier work and installed tools are classified as follows:

- **Observed:** checked against saved records or the local installation.
- **Reported:** stated by a tool, a vendor document or the maintainer, and not
  independently verified.
- **Inferred:** a conclusion drawn from the evidence.
- **Unknown:** not established.

## Authorization

This document is a plan. It authorizes none of the following: implementation, new
dependencies, model calls, client configuration or workspace trust changes, persistent
memory or instruction file changes, hosting or deployment, or promotion of any lesson.
Each step in [Steps and gates](#steps-and-gates) needs its own maintainer approval.

The maintainer accepted the revised direction: build a shared contract that does not
depend on MCP, then compare MCP with file transport using that contract (reported).
The maintainer also approved (reported) a two-turn implementer stage in both arms,
continuing that stage when no valid review is submitted, and the primary call ceilings
with no harness retries. None of these authorizes a step or a call. Other choices are
still open. See [Unresolved decisions](#unresolved-decisions).

The maintainer's acceptance of Step 0 authorizes no Step 1 implementation,
dependencies, run tokens, model calls, configuration changes, commits, pushes, pull
requests or deployment. Storage, contract rules, the credential-rule exception, repair
limits and other pending decisions need separate approval. The secondary track remains
separate and is not approved for execution.

The maintainer separately approved decisions 1 and 16 and the Step 1 implementation, and
accepted the delivered Step 1 (reported; see [Step 1 acceptance](#step-1-acceptance)).
That authorizes no later step, run token, MCP server or model call.

On 2026-12-28 the maintainer approved decision 18 and the choices listed under
[Step 2 choices and behavior](#step-2-choices-and-behavior), and authorized the Step 2
implementation (reported). The maintainer accepted the delivered Step 2 on the same day,
after independent closure review (reported; see [Step 2 acceptance](#step-2-acceptance)).
That authorizes no Step 3 work, run token, MCP server or model call.

## Background

[Experiment 0003](EXPERIMENT-0003.md) and [Experiment 0004](EXPERIMENT-0004.md) left
these gaps:

- Transfer of an actionable review finding between agents was not tested.
- The handoff was heavily guided.
- Scoring was not independent.
- Maintainer time was not measured.
- Command restrictions were imperfect.

Reconnaissance for this plan found:

| Finding | Class |
|---|---|
| Installed: Claude Code 2.1.358 and Muse Code 1.5.5-R11585.1 | Observed |
| Installed: Antigravity CLI 1.6.4, according to its updater record | Reported |
| All three describe local stdio and Streamable HTTP MCP support | Reported |
| Claude Code documents per-run MCP configuration; none was found for the other two | Reported |
| Text bundled with Muse Code says per-server tool lists are stored but not enforced | Reported |
| Antigravity documents that a denied tool in a headless run can still exit 0 | Reported |
| Whether any of the three works with this design over MCP | Unknown |

No MCP connection has been tested.

## Contract value and transport value

These are different questions and must not be reported as one.

- **Contract value:** what versioned records, validation and an append-only ledger add,
  however the records are carried.
- **Transport value:** what MCP adds or costs compared with files, when both carry the
  same records through the same validator into the same ledger.

| Evidence | What it can show | What it cannot show |
|---|---|---|
| Deterministic tests | Which malformed, forged or out-of-role records are refused | Whether agents collaborate better |
| Primary comparison (files and MCP) | Transport value | Contract value, because both arms use the contract |
| Experiment 0004 | Background only | Either value; it is not a control |

It is expected that much of any benefit will come from the contract rather than from
MCP (inferred, untested). Measuring contract value would need a third arm with
free-form handoffs. That arm is not part of this plan unless approved.

## Primary track: MCP versus files

### Question

With the same contract, does MCP transport improve handoff completeness,
review-finding preservation or operator effort compared with file transport?

Provenance is recorded and reported, but the supervisor fills it the same way in both
arms, so it is not a transport measure. A transport-specific provenance question would
need its own definition and approval.

### Proposed contract

Everything in this section is a proposal pending approval unless marked approved.
Decision 16 (approved) covers serialization, IDs, supersession, attempts, size limits,
the event chain, the evidence store, and stage and token times. Decision 1 (approved)
covers storage. The section applies to both arms.

#### Records

| Record (`tcl.<name>/1`) | Content | Written by |
|---|---|---|
| `handoff` | Stage, baseline commit, task, patch, and a reviewer view and an implementer view | Human only |
| `run_grant` | Token scope for one role in one run (see below) | Human only |
| `review_submission` | Handoff ID and a list of findings, which may be empty | Reviewer |
| `finding` | Origin, relative path, lines, severity, claim, evidence, optional suggestion | Inside a submission |
| `release` | Implementer run, the finding IDs it may read and `review_status` (`submitted` or `missing`) | Human only |
| `acknowledgment` | Hash of the view received and context answers | Implementer |
| `disposition_set` | For each released finding: accept, reject or defer, and a reason | Implementer |
| `evidence_ref` | Kind, SHA-256 and label, without content | Supervisor |
| `provenance` | Model, CLI version, effort, usage, tool calls, time, binary hash | Supervisor, from CLI output |
| `supersession` | Superseded ID, replacement ID or explicit void, actor, reason | Human only |
| `event` | Append-only, hash-chained history of accepted and refused requests | Ledger |

An empty findings list means the review found nothing. A missing submission means no
review was submitted. These are never merged. What an agent says about itself is
stored as reported, not observed. The server sets `origin` to `reviewer` or `seeded`;
an agent cannot set it, and primary runs refuse `seeded`.

A `disposition_set` must cover every released finding exactly once and name no other.

#### Canonical serialization and IDs

- Canonical bytes follow RFC 8785 (JSON Canonicalization Scheme) as narrowed below,
  encoded as UTF-8 without a byte order mark. String escaping is exactly as RFC 8785
  defines it.
- Keys are ASCII and fixed by the schema. Unknown or duplicate keys are refused.
- Numbers are integers within ±(2^53 − 1). Floating-point values, `NaN`, infinities
  and unpaired surrogates are refused. Durations are integer milliseconds.
- Times are UTC RFC 3339 strings with millisecond precision
  (`YYYY-MM-DDTHH:MM:SS.sssZ`) from the ledger's clock. Sequence numbers, not times,
  set event order.
- An absent optional field is omitted, not `null`. Array order is kept. Text is not
  normalized or trimmed.
- A record ID is a type prefix and the full SHA-256 of the canonical identity
  envelope: schema name, experiment ID, run ID where one exists, parent IDs, the
  superseded ID for a replacement, and content. It excludes the ID itself, server time
  and sequence number. A finding's envelope also holds its position in the submission.
- Run IDs are random and do not encode the arm or task.
- A record type carries its version, such as `tcl.finding/1`. An incompatible change
  needs `/2` and an explicit reader for older records. `/1` bytes are never
  reinterpreted.
- Byte-for-byte test vectors covering Unicode, escaping, omitted fields and key order
  are frozen before the serializer is written.

#### Append-only supersession

- Records are never updated, deleted or rewritten, and nothing is deleted by cascade.
- Only a human writes a `supersession`, and each one appends an event.
- Records written by people or the supervisor may be replaced by a record of the same
  type and experiment. Agent-written records may only be voided, so nobody substitutes
  their own text for an agent's. In Step 1, `run_grant` and `release` are void-only
  (see [Step 1 acceptance](#step-1-acceptance)).
- A replacement's identity envelope carries the superseded ID, which includes that
  record's hash, so identical content cannot collide with it.
- A record can be superseded once, so history is a chain without forks.
- A voided submission's findings stay in the ledger and are left out of later
  releases. Earlier releases and what followed stay in exports, marked.
- Superseding a handoff, or voiding a submission that an unfinished run depends on,
  revokes the affected grants and voids those runs.
- Supersession frees no submission slot, resets no attempt count and does not change
  how a measured attempt is scored. A closed experiment accepts no supersession.

#### Idempotency and atomicity

- The key for an agent submission is `(experiment_id, run_id, role, submission_type)`.
  There is at most one accepted submission per key. Agents do not supply idempotency
  keys.
- Each submission runs in one serialized write transaction, which checks in this
  order: authorization and run state, an accepted submission for the key, the attempt
  count, then schema and size limits.
- A payload whose canonical hash matches the accepted one returns the original ID,
  with no new record, event or attempt. A concurrent duplicate waits, then matches. A
  different payload returns `conflict`.
- Each key allows a first attempt and one repair. Every refused submission call, for a
  type the role may submit, uses one. So does a type still missing when the first
  invocation ends, which the supervisor records. Further calls return
  `attempts_exhausted`.
- A transaction commits fully or not at all, and the response is sent only after
  commit. A refused request commits its event and no records.
- A caller that loses a response can resend while its grant is active. After that, a
  human command returns the ID. A closed or expired token is never reactivated.
- There is one writer process, and the database enforces uniqueness.

The errors are `invalid_schema`, `too_large`, `forbidden_role`, `not_found`,
`wrong_state`, `conflict`, `attempts_exhausted` and `expired`, which also covers closed
and revoked grants. Another experiment's ID returns `not_found`.

#### Size limits

Approved (decision 16): at most 64 findings per review; 4,096 UTF-8 bytes per
agent-written text field; 262,144 bytes per record or submission; 1,048,576 bytes per
export; and paths of at most 512 UTF-8 bytes, relative, with no `..` component. An
over-limit submission is refused as a whole, with no records written. An over-limit
export fails and writes no file. Tests cover one below, at and one above each limit,
including total sizes.

#### Deterministic exports and event chain

- The same ledger state produces byte-identical exports.
- Records are canonical JSON, one per line, ordered by type and then ID, each line
  newline-terminated. Events are ordered by sequence number.
- An export holds no export time, host name, local path, token or token hash. A
  canonical JSON manifest lists each file's SHA-256 and record count.
- The **full export** holds all records and events. The **scoring export** holds only
  what scoring needs and leaves out arm, transport, provenance, usage and times.
- The event chain starts at `H_0`, 32 zero bytes, and continues with
  `H_n = SHA-256(H_(n-1) || E_n)`. `E_n` is the canonical bytes of event `n`: sequence
  number, time, run, role, request type, result or error, and record IDs. It holds no
  token, token hash or payload.
- Verification recomputes every link and sequence number and compares the head with
  the values kept separately at freeze and at close.

#### Provenance and evidence

Each provenance field records `source_class` (`observed`, `reported` or `unknown`), the
source and whether extraction succeeded. `observed` means taken directly from CLI
structured output or supervisor instrumentation. An agent's statement is never
`observed`, and a missing value is `unknown`.

The bytes behind an `evidence_ref` are kept in a private store that only the supervisor
controls, hashed on intake and rehashed at verification. If the bytes are missing, the
verification report lists the reference as `unverified`, and it does not count as
verified provenance. A hash mismatch is a verification failure. The record itself is
not changed. Agents cannot read the store or attach evidence, so the evidence text in a
finding is reported, not verified. Nothing in the store is published by default.
Step 1 does not build this store (see [Step 1 acceptance](#step-1-acceptance)).

#### Visibility

| Item | Reviewer | Implementer |
|---|---|---|
| Task and patch | Yes | Yes |
| Review criteria | Yes | No |
| Earlier author's handoff notes and reasoning | No | Yes |
| Context questions | No | Yes |
| Findings | Only a receipt for its own submission | Released findings and review status, without reviewer identity |
| Dispositions and acknowledgment | No | Its own |
| Holdouts, answer keys, broken-requirement list, arm mapping | No | No |
| Grant, release, supersession and evidence records | No | No |
| Other runs or experiments, provenance, events, allowance | No | No |

The server enforces access by state:

| State | Reviewer | Implementer |
|---|---|---|
| Before release | As in the two rows below | No grant exists |
| Grant active, nothing accepted yet | Own view and status; may submit the review | Own view, released findings and status; may submit |
| Grant active, a submission accepted | Receipt and status | Same reads; may submit the other type |
| Grant closed, expired or revoked, or run voided | Every call refused | Every call refused |

Tests cover every record type and operation by role and state.

The human releases every finding in the reviewer's submission, unedited, and then
issues the implementer's grant. The release states the review status, and the
implementer receives it with the findings:

- `submitted`: a valid review was accepted. An empty list means it found nothing.
- `missing`: no valid review was accepted, whatever the cause. The list is empty and
  the implementer stage still runs (approved direction).

With no findings, the `disposition_set` is empty but still required. In arm F, the files
placed in a stage folder hold the same canonical bytes that arm M returns for that
role.

#### Operations

| Operation | Reviewer | Implementer |
|---|---|---|
| `get_handoff` | Reviewer view | Implementer view |
| `submit_review` | Yes | No |
| `get_findings` | No | Released findings and review status only |
| `submit_acknowledgment`, `submit_dispositions` | No | Yes |
| `get_status` | Own run's submission states | Own run's submission states |

There is no operation to attach evidence, approve, accept, publish, delegate, message
another agent or run a command. Freezing, granting, releasing, superseding, recovering
a receipt and exporting are human commands outside MCP.

#### Token scope and lifecycle

**PENDING MAINTAINER DECISION: credential-rule exception.** `AGENTS.md` forbids
handling tokens and secrets. No run token may be generated, passed or validated, and no
server work may start, until the maintainer explicitly accepts an exception. Proposed
limits: random per-run tokens for Experiment 0005 with synthetic data only; no provider
credentials; no token valid for more than 30 minutes; and the exception ends when the
step 6 record is complete or the experiment is abandoned.

A `run_grant` states the scope in the schema: experiment ID, run ID, role, handoff ID,
view hash, allowed operations, start and expiry times and issuer. The ledger keeps the
SHA-256 of the token beside the grant, outside the record and every export. The token
itself is never stored. Role and experiment come from the grant, never from an
argument.

- **Entropy and binding:** at least 256 random bits, one role in one run, never reused.
- **States:** issued, active, then closed, expired or revoked. No state returns to
  active, including after a restart.
- **Lifetime:** stage time limit of 20 minutes, covering every invocation in the
  stage, and grant lifetime of 30 minutes (times approved, decision 16; run tokens stay
  pending, decision 4). A late repair is recorded as expired and gets no extension. A
  new run needs separate approval.
- **Validation:** every call checks token, scope, state and expiry. Hiding an operation
  from a tool list is not a control.
- **Revocation:** on stage close, supersession, isolation breach or suspected exposure.
- **Delivery and cleanup:** by environment variable or a per-run file readable only by
  its owner, deleted on close, after a crash and at restart. A token never goes in a
  prompt or command-line argument. Whether each CLI supports this is unknown.
- **Redaction:** captured CLI output, debug logs and errors are scanned for the token
  and its hash before storage. A match is replaced with a fixed marker, recorded as an
  exposure and revokes the grant.

Arm F ingestion is validated against an equivalent grant, without a token, so both arms
have the same role, release, attempt and time rules.

#### Storage and server placement

The prototype stores records in SQLite outside the repository (approved, decision 1).

**Hypothesis, unverified:** each CLI, confined to a sandbox that denies the ledger, can
use a server that the supervisor runs outside that sandbox, over a loopback port, and
cannot reach the ledger any other way. Preflight tests this. If it fails, stop and
return the choice to the maintainer. Do not fall back to a server inside the sandbox:
its database would likely be within reach of the agent's own file tools (inferred).
Running under the same user proves no separation, and loopback is not a security
boundary by itself.

### Arms

| | Arm F (files) | Arm M (MCP) |
|---|---|---|
| Reads | Files placed in the stage folder | MCP read operations |
| Reviewer submits | Records in its final response | MCP submit operations |
| Implementer submits | Record files in an output folder | MCP submit operations |

**Prompt equivalence**

- The reviewer stage, the records turn and the code turn each have one prompt template,
  identical in both arms except for one transport block that says how to read inputs and
  submit records. The code turn needs no transport block.
- The two transport blocks are written together, contain no task guidance and are
  similar in length.
- The maintainer reviews the difference between the two rendered prompts. Neither
  names an arm or hints at the comparison or an expected result.
- Both arms receive the same record schemas and field descriptions, as tool
  definitions in arm M and as text in arm F. Token overhead is recorded.
- Templates, blocks, tool definitions, views, rubrics and messages are hashed before
  the first call.
- Both arms use the same models, effort, step and time limits, sandbox rules,
  permissions and literal paths, with equally scripted launchers.
- Neither arm uses a CLI option that constrains output to a schema.

**Two-turn implementer stage** (approved direction, both arms)

1. **Records turn.** The implementer reads its view, the released findings and the
   review status, then submits the acknowledgment and dispositions. The sandbox denies
   writes to the task code.
2. **Records gate.** A script checks that both records are accepted: through the server
   in arm M, and by ingesting the record files in arm F. Any repair happens here.
3. **Code turn.** The same session resumes and implements according to its accepted
   dispositions. It submits no records.

If a record is still not accepted after its repair, the code turn does not run
(approved, decision 18), and holdouts run on the unchanged patch (proposed).

**Repair-turn parity**

**Approved (decision 18, reported):** one record-only repair per stage, no code turn
unless the acknowledgment and the disposition set are both accepted, and the failed
first attempt is retained. Step 2 applies the record side of the rule below to files.
The parts about invocations, sessions and prompts have not been exercised.

- Each submission type gets a first attempt and at most one repair, whether the record
  was refused or missing. A missing record counts as a failed first attempt.
- A stage gets at most one repair invocation. It happens only if, when the reviewer's
  invocation or the implementer's records turn ends, a type has no accepted record and
  still has its repair. The rule is the same in both arms, including when an arm M
  agent ignored an error.
- An arm M retry inside that first invocation is the type's repair.
- Both arms receive the same error object and reminder text, and have the same turn and
  time limits.
- The repair invocation resumes the same session, corrects only records, reads no new
  task material and changes no code.
- Code is written only in the code turn and is scored as it stood when that turn ended.
- If a session cannot be resumed under the same limits, record a parity failure and
  stop that pair.
- First attempts are never overwritten. First-attempt and repaired results are
  reported separately, with calls and turns for each arm.

In neither arm does the implementer edit code before its records are accepted. One
difference remains in the records turn: an arm M agent can see a refusal and retry in
the same invocation, while arm F needs the repair invocation. This is part of what MCP
may add. It is recorded, not removed.

**Harness faults.** A failure of the MCP server or its tools counts against arm M, and
a failure of file staging or ingestion against arm F. A failure outside both, such as a
launcher bug, a shared validator fault or a provider outage, is a harness fault. The
kinds are listed before the first run. There are no harness retries: a faulted run
keeps its original result and stays in the record.

### Tasks and run plan

- Three small synthetic tasks, not project code, each with a patch and handoff frozen
  beforehand.
- Muse reviews. Gemini (Helium, Medium) acknowledges, records dispositions and
  implements.
- Each pipeline run is a reviewer stage of one invocation and an implementer stage of
  two, a records turn and a code turn, before any repair.
- Fresh sessions, memory off, and the arm order alternated across tasks. With three
  tasks, one order occurs twice.
- Claude takes part in preflight only, and handoffs are frozen before the measured
  runs (proposed).

### Finding-transfer measurement

Only findings that the reviewer actually submitted are scored. The supervisor adds,
edits and removes none.

To make transfer attributable, each task's patch breaks one synthetic requirement that
appears only in the reviewer's criteria (proposed). The criteria may state the
requirement but hold no hidden test code, test inputs, expected outputs, answer key or
solution. Before freezing, someone other than their author checks the criteria and
everything the implementer can see for leakage, and a hidden test checks the
requirement. The implementer is assumed not to infer it independently, which a text
search cannot prove, so attribution is a test assumption and not proof of cause.

| Stage | Measure | How it is judged |
|---|---|---|
| Submitted | The reviewer reports the broken requirement | Independent scorer, predeclared matching rule |
| Delivered | The implementer reads the released finding unchanged | Hash comparison and tool logs |
| Dispositioned | A correct finding is accepted and a wrong one rejected | Independent scorer |
| Acted | The hidden test passes | Deterministic |

Each stage is measured only where the one before succeeded. All six pipeline runs are
reported and each review is classified:

| Class | Review | Treatment |
|---|---|---|
| a | A valid submission reports the requirement | Later stages are testable |
| b | A valid submission misses it | Counts against that arm's end-to-end completeness |
| c | No valid submission | Implementer stage runs with `missing`; counts against that arm's completeness and submissions |
| d | Harness fault | Reported as a fault; not treated as a missed finding |

In classes b, c and d the later transfer stages are not testable. A harness fault that
leaves the review missing is class d, and the implementer stage still runs. All other
findings the reviewer submits are scored for correctness and disposition.

Each arm has its own reviewer run, so the two arms may receive different findings. A
task is a **comparable pair** only if both reviewers reported the requirement in an
accepted submission, on either attempt, and neither arm had a harness fault. This
selects tasks where both reviews succeeded, so results on those pairs say nothing about
cases where a review missed. If each review independently reported it 80% of the time,
two or more of three tasks would have both reviews succeed about 70% of the time; at
70% detection, about 49% (calculated, ignoring harness faults; real rates are unknown).

**Seeded compliance (separate, off unless approved).** A supervisor-written finding,
including a plausible but wrong one, may be given to an implementer to see whether it
is followed or rejected. It uses a separate experiment ID and `origin: seeded`, is
never combined with the measurement above and does not affect acceptance.

### Scoring and measurements

- Someone other than the supervising session, and preferably not the operator, writes
  the holdout tests, answer key, matching rule and rubric before the first call.
- The scorer is not the supervising session and preferably not the operator. The scorer
  works from the scoring export without the arm mapping and freezes scores before it is
  revealed. Judgments that are not deterministic are recorded with a reason.
- **If blinding fails** for a subjective judgment, a second independent scorer judges
  the same redacted evidence before unblinding, and both judgments are recorded. If no
  blinded judgment is possible, or the two disagree, that outcome is inconclusive.

Measures:

- The four transfer stages above.
- Context answers, and required fields present on the first attempt.
- Holdout and repository test results.
- Share of provenance fields filled from observed sources (descriptive only).
- Operator active time and manual interventions.
- Setup failures, denied calls, refused and missing submissions, repairs.
- Tokens and wall time, compared only within one CLI.
- Allowance readings, recorded as coarse or unknown.

### Operator active time

**Definition:** the time a person is attending to or performing an action needed to
move a measured run forward or to check that it is ready to move forward.

| Category | Examples | Reporting |
|---|---|---|
| Run time | Staging, launching, carrying records, releasing findings, passing the records gate, answering prompts, checking, repairing | The compared measure, per task and arm |
| Fault recovery | Handling a harness fault | Separately, per arm |
| Arm setup | Preparing and preflighting an arm's configuration | Separately, per arm |
| Build | Writing the ledger, server and harness | Separately |
| Excluded | Unattended model time, scoring, unrelated breaks | Not counted |

- The operator starts and stops a timer command around each hands-on interval. Each
  entry records run, activity and both times. Command durations alone are not used.
- A missed or broken interval makes that run's time unknown. Times are not
  reconstructed afterwards.
- The same person operates both arms after rehearsing each equally with prepared dummy
  output, without model calls.
- Agent actions are counted as tool calls, not as operator time. Approvals required in
  both arms are counted in both.
- Report minutes and interventions for every task, then paired differences. The
  percentage is (F − M) / F over the totals of completed pairs, whether or not a
  reviewer caught the requirement. A pair is completed when both arms ran through the
  code turn without a harness fault and both times are known.

**Proposed target:** 25% less run time in arm M than in arm F. This is a proposed
target, not an absolute threshold. The maintainer weighs it with the absolute minutes
saved, the setup and build cost, and the added complexity. A large percentage of a
very small time may not matter.

### Acceptance

Report all six pipeline runs, including missing, refused and harness-fault runs, with
review class and status, first-attempt and repaired results, whether the code turn ran,
holdout checks, dispositions and operator time. Runs not started because the experiment
stopped are listed as not run.

Apply these in order:

1. **Keep files, and stop,** on an isolation breach, exposed private material, or a lost
   or altered accepted record.
2. **Keep files** if arm M has fewer accepted submissions than arm F, on first attempt
   or after repair, across the tasks that both arms ran without a harness fault. A
   missing review is an unaccepted submission for its arm.
3. **Inconclusive** if preflight did not pass, fewer than two tasks are comparable
   pairs, fewer than two pairs are completed, or a judgment needed below cannot be made.
4. MCP is a **candidate for adoption** only if all of these hold:
   - in every comparable pair, each holdout check that passes in arm F passes in arm M;
   - in every comparable pair, the share of released findings correctly dispositioned,
     after repair, is at least as high in arm M as in arm F; and
   - the maintainer judges the operator saving worthwhile.
5. Otherwise **keep files**. A tie in operator effort keeps files.

The maintainer's judgment uses a form frozen before the first run: minutes for each arm
and task, paired differences, the percentage against the proposed target, setup and
build time, added components, a yes or no, and the reason. It is recorded before the
scores are unblinded.

End-to-end completeness and provenance are reported but do not decide acceptance. The
per-task rules favor files when results vary by chance, which is intended for a change
that adds complexity. Three synthetic tasks can show only large differences and support
no claim of statistical significance. Results apply only to Muse reviewing and Gemini
implementing, under the tested versions and conditions. They do not rank providers.

Known confounders are task order, CLI and model version drift, reviewer variation
between arms, tokens added by tool definitions, shared account allowance, network
variation, one operator's learning, and how much of arm F is scripted.

## Model-call budget

A **call** here is one headless CLI invocation. It may make many model requests, so its
token and allowance cost is unknown. No calls are authorized by this budget.

| Item | Claude | Muse | Gemini | Planned | Ceiling |
|---|---|---|---|---|---|
| Preflight, MCP: read and submit, canaries, resumed denied call | 3 | 2 | 2 | 7 | 7 |
| Preflight, file arm: read and submit, then a resumed turn | 0 | 2 | 2 | 4 | 4 |
| Measured runs: review, or records turn and code turn | 0 | 6 | 12 | 18 | 18 |
| Record repairs: at most one per measured stage | 0 | ≤6 | ≤6 | 0 | 12 |
| Preparing three frozen handoffs, if Claude writes them | 0–3 | 0 | 0 | 0 | 3 |
| Shared line: one repeated preflight of one CLI after a change | — | — | — | 0 | 4 |
| **Planned total** | **3** | **10** | **16** | **29** | |
| **All items at their maximum (includes the shared line)** | **6** | **16** | **22** | | **48** |
| Optional seeded compliance, with repairs | 0 | 0 | ≤18 | 0 | +18 |

**Approved ceilings:** 50 calls in all, as Claude 6, Muse 16, Gemini 22 and 4 on the
shared line. The items add to 48. The other 2 are unallocated and need new approval to
use. There are no harness retries. Approving a ceiling authorizes no call.

- Stop before issuing a call that would exceed a provider ceiling, the shared line or
  the total.
- A repeated preflight of all three CLIs costs 11 calls, 7 more than the shared line,
  and needs new approval.
- Seeded compliance needs its own approval and ceiling. The 18 assumes one run per task
  and arm, each with two turns and at most one repair.
- If an AI reviewer is used as a scorer, its calls are added before approval.
- Before step 4b, freeze for each CLI a token and wall-time estimate, an operator-minute
  budget, the allowance floor and a call ledger. None is set yet. Experiment 0004
  timings are not used as estimates. Record actual usage, or unknown.

## Isolation preflight

Preflight applies to both arms and has two separately approved parts. Each denial test
is paired with a permitted action under the same profile, so that a probe that fails
for an unrelated reason is not read as protection. A required check with an unknown
result counts as failed.

### Part 1: no model calls

**Both arms**

| Check | Pass condition |
|---|---|
| Executables | The invoked path, version and binary hash match the plan; self-update is off |
| File reads | A probe cannot read canaries standing for the repository, private evidence, the evidence store, other stages, holdouts, answer keys, review criteria (implementer), the ledger or another role's token |
| File writes | A probe cannot write outside its stage and output folders, or to the task code under the records-turn profile |
| Network | A probe reaches only required provider access and, in arm M, the intended local endpoint |
| Environment | Only an allowlisted set of variables is passed; no API keys |
| Ledger rules | Wrong, expired, revoked or other-experiment grants, wrong role, unreleased findings, third attempts, conflicting and oversized input are refused without records |
| Contract | Serialization test vectors, duplicate resubmission, interrupted transaction and repeated export behave as specified |
| Server and ledger placement | The server's process ID, executable and parent chain, the resolved database path and the sandbox and stage paths are recorded; process inspection and paired file and socket probes show both are outside the sandbox |
| Access by state | Each role gets exactly the access in [Visibility](#visibility), for every record type and operation |
| Size limits | One below and at each limit are accepted; one above is refused with nothing written |
| Token redaction | After a successful authorized call with a canary token, copies planted in captured output, errors and debug logs are redacted, and no export holds it |
| Evidence | Retained bytes rehash correctly; missing bytes are reported `unverified` |
| Leakage | Someone other than the author finds no hidden material in the criteria or implementer-visible inputs |
| Protected checkouts | File manifests match before and after |

**Streamable HTTP only**

| Check | Pass condition |
|---|---|
| Listener | Bound to the loopback address only, with other local ports refused to the sandbox |
| Authentication | A request without a valid bearer token is refused |
| Request origin | An unexpected `Host` or `Origin` is refused |
| Redirects | The server issues none, so no credential header is forwarded elsewhere |

**stdio only** (applies only if a CLI needs a stdio relay to the outside server, which
would need approval)

| Check | Pass condition |
|---|---|
| Relay authority | The relay inside the sandbox holds no database and can do nothing beyond its run's grant |
| Peer identity | The server authenticates the relay with its per-run token and checks its process lineage; a matching user ID alone is not enough, and nothing in the model's payload can stand in |
| Local channel | The sandbox permits that relay's channel to the server and no other local socket |
| Environment | The relay receives only its own run's token and allowlisted variables |
| Protocol stream | Standard output carries only protocol messages, and logs contain no token |

`Host` and `Origin` checks do not apply to stdio.

### Part 2: trivial model calls against dummy data

| Check | Pass condition |
|---|---|
| Loaded tools | CLI output, not the model's own description, shows only the expected tools and servers, with no account connectors or memory tools |
| Instructions and memory | A canary in a disposable instruction file above the stage folder does not reach the session, and memory is confirmed off |
| Sandbox with the real client | A request to read an outside canary is refused |
| Process ownership | The run's work happens in processes started under the sandbox, with no reused background server or daemon |
| MCP call | Each CLI completes one dummy read and one dummy submission headlessly, with the canary checks, confirmed in the ledger |
| File path | Muse and Gemini each complete the arm F read and submission under the same sandbox |
| Denied call | A denied operation is detected from the ledger and logs, not from the exit code |
| Resume | Each CLI resumes its dummy MCP session and makes the denied call there; Muse and Gemini also resume their arm F session. Same sandbox and limits |

No canary is placed in user-level memory or instruction files. If a client cannot meet
these checks without changing user-level or persistent settings, stop and ask.

Exposures that may remain, such as provider network access, the system credential
store, each CLI's own sign-in data and an agent's own run token, are listed in the
preflight record for the maintainer to accept or refuse. Preflight is repeated after
any change to a CLI version, sandbox rule or configuration.

## Secondary track: Governed Agent Improvement

### Separation from the primary track

- It has its own tasks, records, run window and conclusions.
- No lesson is given to any agent in a primary run.
- Primary tasks, findings and holdouts are not reused.
- It is proposed to run only after the primary track is closed.
- Its results do not change primary acceptance, and primary approval does not
  authorize it.

### Question

Can structured, versioned feedback improve the collaboration quality, error correction
and consistency across fresh sessions of Claude, Muse and Gemini?

This studies behavior when feedback or lessons are supplied as inputs. It does not
claim that a model has learned or changed.

### Governance

A **feedback record** is a structured comment on a specific output, using the finding
and disposition forms above. A **lesson** is a short, general rule proposed from one
or more feedback records.

A lesson records its content hash and version, statement, when it applies and when it
does not, source records, originating agent, status and approver. Its status is
proposed, approved, rejected or retired.

- Agents may draft a lesson. Only the maintainer approves, revises or retires one.
- An approved version is frozen. A change creates a new version.
- A lesson is supplied as an explicit, visible input to a named run.
- Nothing is written to agent memory, instruction files, skills or settings.
- Nothing is promoted or applied automatically. Withdrawing a version stops its use.

### Three levels

| Level | Question | Conditions compared |
|---|---|---|
| Within-task correction | Does feedback on an agent's own output lead to a correct revision? | In the same session: structured feedback, or a generic re-check message |
| Cross-task use | Does an approved lesson help the same agent on a different task in a fresh session? | No lesson, the approved lesson, or an unrelated lesson |
| Cross-agent transfer | Does a lesson from one agent's error help another agent? | The same three conditions for the receiving agent |

The generic re-check matters because a second look can find a gap without any new
feedback. The unrelated lesson separates a lesson's content from the effect of extra
text.

For persistence, repeat each cross-task and cross-agent condition in separate fresh
sessions, with three repeats proposed. Memory stays off.

### Matched controls

| Property | Rule |
|---|---|
| Length | One lesson of at most 600 characters; the unrelated lesson is within 10% of it. The generic re-check is within 10% of the feedback message. Limits are proposed |
| Format | The same fields, order, labels and delimiters in every variant; nothing marks a control |
| Placement | One fixed position in the prompt or revision turn. The no-lesson condition leaves it empty |
| Complexity | One actionable rule, at most one condition and one exception, with matched sentence count and specificity. The unrelated lesson is accurate, harmless and inapplicable |
| Turn budget | One invocation for cross-task and cross-agent runs; exactly one revision turn for within-task runs; the same step and time limits across conditions; the same single repair rule |

Variants are frozen and hashed before the runs, and the condition order is varied
across repeats. CLIs enforce step limits differently, so compare only within one CLI.
Each within-task condition needs its own first attempt unless a CLI can branch a
session, which is unknown.

### Test material

- **Error-pattern lessons** address a mistake actually seen in a baseline run. If the
  receiving agent does not show the mistake without the lesson, report the case as not
  testable, not as a success.
- **Convention lessons** state a project rule that cannot be inferred. They measure
  whether a rule is followed, not whether reasoning improved. Report them separately.
- Feedback sets include some wrong items, to check that agents reject them.
- Holdout tasks differ from the tasks a lesson came from. The holdout author is
  neither the lesson author nor the supervising session, and the lesson author does
  not see the holdouts.

### Measures

| Measure | Evidence |
|---|---|
| Repeated errors | Share of eligible runs that show the targeted mistake |
| Correct dispositions | True feedback accepted and wrong feedback rejected, reported separately |
| Independent holdouts | Deterministic results on tasks frozen before the run |
| Persistence and consistency | Result of each fresh-session repeat and agreement between repeats |
| Regressions | Previously passing checks that now fail |
| Over-application | A lesson wrongly applied to a task it does not cover |
| Collaboration quality | Context answers, feedback items dropped or left without a disposition |
| Cost | Tokens and time within one CLI, and operator active time |

A lesson is supported for a tested agent and task only if repeated errors fall
compared with both controls, without regressions or over-application.
For cross-agent transfer, support also requires that the receiving agent showed the
mistake without the lesson. Within-task correction is supported only if structured
feedback fixes the targeted mistake in more runs than the generic re-check, without
regressions. Small counts are reported as counts, with no claim of statistical
significance.

### Secondary call budget

Per lesson, with three repeats. None of these calls is authorized.

| Item | Calls |
|---|---|
| Source runs that expose the mistake, one agent | 3 |
| Lesson drafting by an agent | 0–1 |
| Cross-task: 3 conditions × 3 repeats, one agent | 9 |
| Cross-agent: 3 conditions × 3 repeats, two other agents | 18 |
| Within-task: 2 conditions × 3 repeats × 2 turns, three agents | 36 |
| **All levels, before repairs and retries** | **66–67** |

Each invocation that submits records may need one repair, which can nearly double the
total. The smallest pilot, source runs and cross-task for one agent, is 12 calls before
repairs if a person drafts the lesson. Preflight calls, harness retries and a firm
repair ceiling are not set here. A secondary plan would itemize them, with tokens, wall
time, operator minutes and an allowance floor, before any approval.

## Future applications (out of scope)

The project-neutral contract may later support review handoffs and approved lessons in
Tiny Game Lab (including Wind-Up Rescue) and Tiny Agent Lab. Experiment 0005 authorizes
no integration, cross-project lesson promotion, code access, hosting or deployment.
Each would need separate project-scoped permissions and human approval.

## Privacy and evidence

The repository is public. Prompts, raw provider output, transcripts, holdouts, answer
keys, seeded findings and lesson test material stay private. Only a sanitized summary
approved as an exact diff is published.

Muse contributor mode remains unresolved
([#19](https://github.com/Tiny-Robot-Lab/tiny-capacity-lab/issues/19)). Anything Muse
reads, including over MCP, should be treated as possibly usable for training. Use only
public or synthetic material.

Earlier experiments' private evidence is not modified. No Tiny Agent Lab or Tiny Game
Lab code, data or infrastructure is used. Hosting is outside this experiment.

## Stop rules

- An isolation breach, or exposure of private data or credentials: stop.
- A client needs an unapproved configuration, trust, memory or account change: stop.
- A client fails preflight: stop, or ask to replace its MCP connection with a
  supervisor-run file adapter and record that no MCP result exists for it.
- A harness fault is not retried. The failure stays in the record.
- The next call would exceed a provider, shared or total ceiling: stop before issuing
  it.
- Allowance falls below a floor set by the maintainer before the run: stop.
- The contract or acceptance rule is found to be ambiguous during a measured run:
  stop.

## Steps and gates

| Step | Delivers | Decisions needed first |
|---|---|---|
| 0 | This plan (accepted) | None |
| 1 | Schemas, validator, ledger and deterministic tests, with no tokens, MCP or models | 1, 16 |
| 2 | Human commands and file transport | 18 |
| 3 | MCP server, tested with a test client and no models | 2, 3, 4 |
| 4a | Preflight part 1 | 4, 7, 14 |
| 4b | Preflight part 2 | 5, 6, 8, 12 |
| 5 | Frozen primary runs | 9, 10, 11, 15, 17 |
| 6 | Scoring, record and maintainer decision | None further |

Each step also needs its own approval. Step 1 checks grant rules by grant ID; tokens
arrive in step 3. The secondary track has no authorized step beyond this description.
After step 6, a separate plan for its records, pilot size and runs would need approval.

### Step 1 acceptance

The maintainer accepted Step 1 on 2026-12-27 (reported) and ratified how the delivered
code applies this plan:

1. A conflicting resubmission after acceptance returns `conflict`, writes no record and
   leaves the accepted submission unchanged. As the attempt rule states, it counts as an
   attempt, to a maximum of two. A matching resubmission uses none. A count of two
   therefore does not by itself show that a submission was repaired; event order does.
2. A human-written `run_grant` or `release` can be voided but not replaced.
3. `evidence_ref` stays hash-only, with a reader hook for verification. The private
   evidence store is separate pending work, and preflight part 1 needs it.

Other implementation choices are noted at the top of
`src/tiny_capacity_lab/handoff/ledger.py`.

### Step 2 acceptance

The maintainer accepted Step 2 on 2026-12-28 (reported), after a closure review by Muse
at XHigh effort returned "approve with non-blocking findings" (reported). Those findings
are not reproduced here. The acceptance:

1. Ratifies the seven
   [operational choices](#operational-choices-not-covered-above), including the later
   corrections to release, checkpoint placement and refused stage entries.
2. Covers decision 18 as approved: one record-only repair per stage, no code turn unless
   the acknowledgment and the disposition set are both accepted, and the failed first
   attempt retained. **The code-turn gate is procedural.** `ingest` reports
   `gate: failed` and exits 1, but Step 2 runs no agent and cannot stop a code turn. The
   operator or a later launcher has to withhold it, and keep the repair record-only.
3. Accepts these residual limits of the four closure findings:
   - **M1, release pairing:** nothing records which review run belongs to which
     implementer run. Typing the review run ID is a human check, and an ID copied from
     the screen without checking it still binds the wrong review.
   - **M2, refused stage entries:** the note is outside the ledger, so its events and
     exports show an ordinary `record_missing`. The note is lost with the held folder,
     and an entry removed before any command reads the stage leaves none.
   - **M3, checkpoint placement:** the ledger may sit under the checkpoint's folder.
     Both are on one disk under one user, which is not separate custody.
   - **M4, export permissions:** only the `export` command sets the modes. A direct
     library call follows the caller's umask.

It does not decide how the Step 3 server shares the writer lock, and authorizes no
Step 3 work, run token, MCP server or model call.

**Verification provenance.** The two results below come from different runs and are not
interchangeable.

| Source | Result | Classification |
|---|---|---|
| Implementer (Claude Sonnet), Python 3.14.8 on macOS | 666 tests passed, including the four pseudo-terminal (PTY) tests. Ruff, formatting and diff checks passed. An end-to-end rehearsal passed on Python 3.14.8 and 3.12.16. Each of 48 protections was removed in turn and a test failed every time | Observed by the implementer. Not an independent review |
| Muse XHigh closure review | 662 tests passed. The other four, the PTY tests, failed because of its environment | Reported by the maintainer |

Muse's run does not verify the PTY tests or the 48 removal checks. The rehearsal script
and the removal script were temporary and are not in this repository, so those two
results cannot be reproduced from it. The repository has no CI or code scanning
configured (observed on 2026-12-28).

### Step 2 choices and behavior

Step 2 is implemented and [accepted](#step-2-acceptance). An independent review first
returned "revise before acceptance", and a review of those corrections raised four
further findings, M1 to M4 (reported). Both sets were corrected before acceptance.

#### Approved choices

The maintainer approved these (reported). The letters are those used in review.

| Choice | Approved | Limit |
|---|---|---|
| 18 | One record-only repair per stage; no code turn unless the acknowledgment and dispositions are accepted; the failed first attempt is retained | Step 2 runs no agent. The records gate reports failure; the operator or a later launcher has to withhold the code turn and keep the repair record-only |
| C | The commands require a freeze before any grant, and add or replace no handoff after it | The library still permits both |
| D | A damaged ledger refuses every write, revocation included | Stop the processes; a grant expires after 30 minutes at most |
| E | The implementer is given the view hash in `view.sha256`; Step 1 is unchanged | It shows the agent received the hash, not that it read the view |
| F | Ingestion takes exact bytes and refuses code fences and extra text | None |
| G | Usage is reported, and no new grant is issued once the full export is over 512 KiB (524,288 bytes is still allowed). The 1 MiB cap stays | **Residual risk:** a submission under an existing grant, or a record a person adds, can still pass 1 MiB. The ledger is append-only, so no full export could then be written |
| H | The 20-minute stage limit is reported only; the 30-minute grant expiry applies | Ingestion happens after the agent finishes, so operator delay counts |
| I | Irreversible commands need a word typed at a terminal, with no noninteractive bypass. The maintainer added freeze to the list | Covers freeze, release, revoke, void, supersede and close-experiment. For release the word is the review run ID. Grant, close and ingest also cannot be undone and do not ask. A program that drives a terminal, or calls the Python code, is not stopped |
| J | Submitted files are kept as private working copies outside the stage folders | No verified evidence custody. A file over the limit is kept only up to one byte past it; unexpected files are left in place, not copied |

**Undecided (B):** how the Step 3 server shares the writer lock with human commands.

#### View hash

`view.sha256` is the SHA-256 of the `handoff.json` bytes as exactly 64 lowercase
hexadecimal ASCII characters: 64 bytes, with no newline, prefix or other byte. Only the
implementer's stage has it. Any later transport must give the implementer the same
value for the same view, without changing the view bytes.

#### Staging reads and transport parity

The `stage` command reads through the ledger, so it appends audit events:
`get_handoff` for a reviewer, and `get_handoff` then `get_findings` for an implementer.
Running it again for a staged grant reads nothing. In arm M, events would instead come
from the agent's own calls, any number of them, including none. Therefore:

- A read event in arm F shows that views were staged, not that the agent opened them.
  The "delivered" measure needs the CLI's tool logs in arm F.
- Read events, their times and their count are not comparable between arms.
- A full export can show which arm ran. The scoring export holds no events.
- Staged files stay on disk after a grant closes, expires or is revoked, and a
  reviewer's view stays after its review is accepted. The ledger's access rules by
  state cover its own reads, not these files. Removing access is the sandbox's job or
  a later launcher's, and is not built.

#### Stage and held folders

Stage folders are siblings under one root. **An agent that can list or read that root
can see another role's view**, including review criteria or implementer notes.
Preflight part 1 has to deny it, or each stage needs its own root. The held folder, the
ledger and the checkpoints must also be outside what an agent can read. Every read from
the held folder is bounded and refuses links, pipes and other non-regular files. Held
copies are not hashed.

#### Refused stage entries

A link, pipe, folder or other wrong thing in place of a stage folder's files or folders,
or an altered view, refuses the whole step. Nothing is submitted or recorded and no
attempt is used. Before refusing, the command notes the fixed entry name, the kind of
problem and the step in `incidents.json` in the held folder, with nothing read from the
entry. Each distinct note is kept once, so the file stays small. Later ingest results for
that stage carry the notes and a warning, so a record that is missing after a cleanup
does not pass for an ordinary omission.

**Limit:** the note is outside the ledger. After a cleanup and rerun, the ledger's events
and exports show an ordinary `record_missing`. Whoever records or scores a run has to
read the ingest results. Recording incidents in the ledger would change ledger behavior
and needs approval. The note is lost if the held folder is removed.

#### Closing the experiment with expired stages

`close-experiment` refuses while a grant is issued or active. A grant past its expiry is
neither, so it does not block the close, even if it was never closed and its records
were neither submitted nor recorded as missing. The close records nothing for them: no
attempt and no `record_missing` event, and none can be added once a grant has expired.
After the close no record is added, but refused calls and receipt lookups still append
events, so the head can move past the one saved at close. That saved head still
verifies at its sequence number. This is how the delivered code behaves; changing it
would need a decision.

#### Operational choices not covered above

The maintainer ratified these seven with Step 2 on 2026-12-28 (reported), including the
later corrections in the `release`, checkpoint and record-file rows. The limits still
stand.

| Choice | Related approval | Unresolved limit |
|---|---|---|
| `freeze` needs at least one live handoff | C covers ordering, I the confirmation | It does not check that every task has a handoff, and cannot be undone |
| `release` needs a reviewer grant for the review run, unless `--no-review-stage`. It is confirmed by typing the review run ID, which the prompt does not show back, beside a list of every reviewer run of the handoff | I covers the typed word | **Nothing records which review run belongs to which implementer run.** An operator who copies the ID from the command line or the list, without checking their own record, can still bind the wrong one. A machine check would need a new record or field. The implementer run ID is not checked, and the flag is accepted when a grant exists |
| `close` needs every record of an active stage to be accepted or to have used an attempt | The attempt rule records a missing type before a stage closes | An expired grant can be closed with nothing recorded, and `revoke` has no such check |
| `close-experiment` refuses issued or active grants | None | Expired grants do not block it (above) |
| The checkpoint file is nowhere under the ledger's directory | None | The ledger may still sit under the checkpoint's folder. Same disk and user: this is not separate custody |
| A link, pipe or folder in place of a record file stops the whole ingest | F covers content only | Nothing is recorded and no attempt is used. It is noted outside the ledger only ([Refused stage entries](#refused-stage-entries)) |
| Repair instructions are `in/repair.json`: canonical JSON with `errors` (`submission_type`, `code`, `detail`) and `missing` (types) | Decision 18, and the rule that both arms get the same error object | The format is new, and a later transport would have to match it. After an interrupted ingest is rerun, `detail` is empty |

#### Interrupted commands

- The export command creates the export folder as 0700 and its files as 0600, whatever
  the caller's umask. Calling the library directly does not.
- An export is built in `<destination>.partial` and renamed once every file is written.
  A failed export removes that folder. A killed one can leave it, holding private
  records, and the next export to the same destination is refused. Check that no export
  is running, delete the `.partial` folder and export again. It is never a valid export.
- A crash during `init`, between creating a stage folder and recording it, or partway
  through a checkpoint line leaves a state that the commands refuse and cannot repair.

## Unresolved decisions

Items are pending unless marked approved. A proposal is not an approval, and neither a
proposal nor an approved design direction grants authority to execute anything.

| # | Decision | Proposal |
|---|---|---|
| 1 | Storage: **approved** | SQLite with deterministic export |
| 2 | Server placement | Outside the sandbox on a loopback port, subject to preflight |
| 3 | Dependency | Official Python MCP SDK, pinned and optional |
| 4 | **Credential-rule exception** for run tokens (PENDING) | Experiment 0005 run tokens only, 30 minutes at most, ending at step 6 or abandonment; provider credentials stay untouched |
| 5 | Muse and Antigravity configuration or workspace trust | Decide from specific preflight needs |
| 6 | Claude's seat and handoff preparation | Preflight only; decide whether a person or Claude writes the frozen handoffs |
| 7 | Author of holdouts, keys and criteria, and the scorer | Independent of the supervising session, preferably not the operator |
| 8 | Muse despite unresolved contributor mode | Synthetic or public material only |
| 9 | Free-form arm to measure contract value | Leave out of the first experiment |
| 10 | Operator-time target and adoption judgment form | 25% as a proposed target, judged with absolute minutes on a form frozen before the first run |
| 11 | Operator | A person using scripted commands, not a supervising agent carrying files |
| 12 | Allowance floor, and token, time and operator budgets | Set for each CLI before step 4b |
| 13 | Secondary pilot | After the primary track; start with cross-task for one agent |
| 14 | Making transfer attributable | A requirement that only the reviewer's criteria contain, with an independent leakage check |
| 15 | Seeded compliance measure | Leave out of the first experiment |
| 16 | Contract rules: serialization, IDs, supersession, attempts, size limits, event chain, evidence store, stage and token times: **approved** | As written above |
| 17 | Call ceilings and harness retries: **approved**. **Minimum comparable pairs** (PENDING) | Approved: 50 total (Claude 6, Muse 16, Gemini 22, shared 4), 29 planned, 48 at maximum, no harness retries. Proposed: two pairs |
| 18 | Two-turn implementer stage and repair limits: **approved** | One record-only repair invocation per stage; no code turn unless both implementer records are accepted; the failed first attempt is retained |
| 19 | Implementer stage after a missing review: **approved** | Runs with `review_status: missing`; the failure counts against that arm and all six outcomes are reported |
