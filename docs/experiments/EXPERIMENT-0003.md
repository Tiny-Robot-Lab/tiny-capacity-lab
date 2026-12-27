# Experiment 0003: Cross-Provider Review of Claude Code Work

- **Status:** Closed by the maintainer. Phase 2c is not authorized.
- **Reported observation date:** 2026-12-26 (US Pacific)
- **Source:** Private local run records and phase reports, summarized here. Raw
  evidence is not published.

Claims are classified as follows:

- **Observed:** checked against saved run records.
- **Reported:** stated by a tool, a provider or an earlier phase report, and not
  independently verified.
- **Inferred:** a conclusion drawn from the evidence.
- **Unknown:** not established.

## Objective

Find out whether an independent review by a second provider's CLI improves small,
well-specified work done by Claude Code, and whether work can be handed between the
CLIs reliably.

## Scope

- **Phase 1:** a read-only survey of the installed CLIs and possible handoff routes
  (reported).
- **Phase 2a:** one parser fix, done by Claude alone and then revisited after a Muse
  review.
- **Phase 2b:** one review each by Muse and Claude of the same synthetic patch.

No Gemini or Antigravity model was called. Nothing was merged, published or deployed.

## Methodology

**Tools (observed).** Claude Code 2.1.358 with `claude-opus-5-6`, and Muse Code
1.5.5-R11585.1 with `muse-spark-1.3`, both set to medium effort. Tests ran on
Python 3.14.8 only.

**Phase 2a.** The task was to make both quota adapters raise their own parse error for
input that cannot be decoded as JSON. Two isolated clones started from public commit
`b9f2ac2`. A fresh Claude session produced Patch A, which was assessed before any
review. Muse then reviewed Patch A. Another fresh Claude session received Patch A and
Muse's review, and produced Patch B.

**Phase 2b.** A small invented parser, unrelated to this project's code, was patched
with three known defects. Deterministic tests confirmed each defect before review. The
review input, answer key and scoring rules were fixed and hashed in advance. Each
reviewer received the same input once, without seeing the other's findings.

## Measured outcomes

### Phase 2a (observed)

| | Patch A: Claude alone | Patch B: after Muse review and a second Claude session |
|---|---|---|
| Four acceptance criteria | Met | Met |
| Tests | 112 passed | 114 passed |
| Lint | Clean | Clean |
| Additional robustness checks | One of two input categories handled | Both categories handled |
| Model run time | 29 s | 108 s in total (29 + 27 + 52) |

Muse accepted Patch A with no findings. The second Claude session identified the
remaining robustness gap itself, so Patch B's extra coverage is not attributable to
Muse's findings.

### Phase 2b (observed)

| | Muse | Claude |
|---|---|---|
| Known defects found | 3 of 3 | 3 of 3 |
| False positives | 0 | 0 |
| Additional valid findings | 0 | 1 (missing test coverage) |
| Review time | 47 s | 14 s |
| Structured output | Valid | Valid |

Following one of Muse's three fix suggestions literally would have corrected the defect
but introduced a different unhandled error. Claude's suggestions did not have this
problem in the same checks.

### Handoffs (observed)

A handoff here means that output produced by one model session was delivered to a
different session, which then completed its step. Two events qualify, both in Phase 2a:

1. **Claude to Muse:** Patch A was delivered to Muse, which returned a valid structured
   review.
2. **Muse to Claude:** Muse's review was delivered to a fresh Claude session, which
   completed its step. The review contained no findings, so passing on actionable
   findings was not tested.

Both succeeded on the first attempt. A supervising Claude session prepared the inputs
and started each step. The CLIs did not call each other directly.

The two Phase 2b runs are counted as review executions, not handoffs, because both
reviewers received the same prepared input. Both completed on the first attempt.

Separately, one Muse safety test failed to launch because the test's own file
restrictions blocked access Muse needed to sign in. It launched after they were
corrected.

### Allowance

Both CLIs exposed some allowance data (observed). The readings are withheld. They were
too coarse, or too confounded by other use of the same account, to give a per-task cost.
No Muse reading was available before its first use, and Claude's five-hour window reset
between Phases 2a and 2b.

## Human decisions

The maintainer made these decisions:

- **Patch A:** accepted as the Phase 2a experimental result.
- **Patch B:** retained as research evidence.
- **Phase 2b:** accepted.
- **Experiment 0003:** closed. Phase 2c is not authorized.

Accepting Patch A as an experimental result does not authorize it as a repository fix.
Neither patch is authorized for merge or publication.

## Privacy and containment

- **Contributor mode is unresolved (unknown).** Every Muse model run passed the
  documented `--contributor-mode off` flag (observed). That is not proof of an
  account-level opt-out. Meta's terms, as read on the observation date, say that
  subscription use is Contributor by default, that an account setting controls it, and
  that Contributor content may be used for training (reported). Whether the per-run flag
  satisfies that setting was not established. Content sent to Muse in either phase
  should be treated as possibly usable for training. The maintainer accepted this risk
  for Phase 2b.
- **Review content was limited (observed).** Muse's reviews received only public
  repository material, the experimental patch, or invented code. Its safety tests
  contained no project code, though one prompt included a local filesystem path.
- **Disabling tools by flag was not sufficient (observed).** With write, shell and web
  tools disabled, Muse still had file-read and memory tools. Operating-system rules were
  added to block access to other files, and test reads of a blocked file failed.
- **One preset gave a conflicting answer (reported by the model).** Under one built-in
  Muse preset, the model listed shell and write tools despite the disable flags. It
  called none of them, and the preset was not used for any review.
- **Some exposure remained (observed).** Each CLI process could still access its own
  sign-in data, which it needs to run.
- **Protected checkout (observed).** A file manifest of the protected checkout matched
  before Phase 2a and after Phase 2b, as did the commit and status of its linked
  worktrees.
- **Private preservation copies (unknown).** The four private preservation copies were
  not inspected, so this record makes no claim about their state.

## Limitations

- Phase 2a was one run per arm. It had no control for a second Claude session without a
  Muse review.
- Phase 2b was a single paired observation. It does not rank the providers.
- Both reviewers found every known defect, so the test did not separate their detection
  ability.
- A Claude session wrote the synthetic defects, answer key and scoring, which may have
  favored the Claude reviewer.
- Each review time is a single sample, and the two Phase 2b reviews ran at the same time.
- Patch A already covered one of the additional robustness checks, so Muse and the
  second Claude session both saw it.
- Some robustness results depend on the Python version and platform.

## Conclusions

1. **CLI handoffs worked in the two cases tried (observed).** No MCP integration or
   orchestration framework was needed. Two cases do not establish general reliability,
   and passing on actionable findings remains untested.
2. **Routine Muse review has not demonstrated incremental value (observed).** Muse
   reported no defect that Claude missed in either phase. This does not show that it
   never would.
3. **A second look may matter more than a second provider (inferred).** The one extra
   gap closed in Phase 2a was found by a fresh Claude session. This was not tested
   directly.
4. **Containment should come from the operating system (inferred).** CLI flags are useful
   as an additional layer.
5. **Current approach:** use Claude Code with deterministic tests and human approval, and
   do not add a routine Muse review step on this evidence.

## Publication caveats

- Raw evidence stays private. This record gives aggregate results only.
- The parser fix was not merged as part of this experiment. This record does not
  authorize or schedule one.
- The description of Meta's terms reflects one reading on the observation date. The
  terms may change.
