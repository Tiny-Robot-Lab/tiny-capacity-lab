# Tiny Capacity Lab Research Notebook v2

## Purpose and evidence rules

This notebook (v2) is a consolidated, decision-ready working research notebook synthesized from the raw experimental records of Tiny Capacity Lab. It does not replace the raw historical observations; rather, it distills durable engineering findings, operational policies, consolidated task outcomes, and cross-task analyses into an accessible, working reference.

Evidence rules governing this notebook:

- **Observation vs. cost**: Provider-reported capacity represents observed quota metrics (percentages, fractions, credits), not financial cost or direct compute expenditure.
- **Window independence**: Rolling five-hour allowance windows and fixed weekly quota windows operate independently; consumption in one does not imply proportional consumption in the other.
- **Reset boundaries are hard fences**: Never subtract or calculate net differences across reset boundaries.
- **Workload indicators**: Arithmetic sums across distinct reset segments do not represent continuous window utilization; they may serve only as explicitly labeled accumulated-workload indicators.
- **Non-monotonic readings preserved**: Observations where remaining capacity increases unexpectedly or resets shift are recorded honestly without inventing reconciliation mechanisms or external causes.
- **Missing data remains missing**: Unknown, missing, or unobserved metrics remain unknown; zero usage, full capacity, or arbitrary defaults must never be fabricated.
- **Provenance preservation**: Provider-reported metrics and derived values (such as percentages calculated from fractions) must remain clearly distinguishable.
- **Outcome over quota**: Task value is evaluated using verified engineering outcomes, test suites, and rework evidence, not quota movement alone.
- **Claims require verification**: Agent completion claims are hypotheses until independently verified by automated test suites, static analysis, or human review.
- **Final accepted disposition**: For synthesis purposes, the final accepted human disposition supersedes interim or superseded checkpoints, while the raw interim history remains intact in v1.

## Archive boundary

Detailed observations collected before this notebook are preserved in:

`AI-DEVELOPMENT-CAPACITY-RESEARCH-NOTEBOOK.md`

This v2 notebook carries forward consolidated findings and final dispositions.
The v1 notebook remains authoritative for raw historical checkpoints.

## Corrections and superseded statuses

Added 2026-12-26. This section corrects figures and statuses published earlier
in this notebook. The original wording stays in place and is marked where it is
superseded. Where a task entry and this section disagree, use this section.

How to read an entry:

- **Source**: "v1" is `AI-DEVELOPMENT-CAPACITY-RESEARCH-NOTEBOOK.md`, with line
  numbers. "Unpublished working notes" are private notes that are described
  here but not reproduced. "GitHub" is the public issue or pull request record.
- **Classification**: observed, reported, inferred, or unknown, as defined for
  this directory.
- **Reason**: for C-01 through C-10, the published figure does not match the
  readings recorded in v1. How the published figures arose is unknown.
- Percentages are rounded to two decimals; v1 keeps full precision. "Points"
  means percentage points. Muse reports whole percentages only.

### Corrected measurements

**C-01: Tiny Agent Lab #221, Gemini weekly**

- Superseded: 78.50% to 67.57% remaining, 10.93 points across seven phases.
- Corrected: 79.04% to 67.65% remaining, 11.39 points across phases 1 to 7. A
  later correction pass used a further 2.74 points (100% to 97.26%) in a new
  weekly window. Do not add the two segments as one window's usage.
- Source: v1 lines 2989, 3459, 3694 to 3706.
- Status: superseded. Classification: observed.
- Reason: endpoints and total do not match v1, and the later window was omitted.

**C-02: Tiny Agent Lab #221, Gemini five-hour**

- Superseded: 26.41 points in window 1 and 23.36 points in window 2.
- Corrected: 5.78 points measured before the reset, then 22.10 points measured
  in the window resetting at 2026-11-21T10:22:28Z. The later correction pass
  used 9.10 points from a new 100% baseline.
- Unknown: usage during the initial implementation, because the window changed
  during that phase.
- Source: v1 lines 3020, 3052, 3084 to 3088, 3131, 3211, 3466, 3707.
- Status: superseded. Classification: observed; the two window totals are sums
  of v1's per-phase movements.
- Reason: neither published window total matches v1.

**C-03: Tiny Agent Lab #221, independent reviews**

- Superseded: Muse 19% five-hour and 4% weekly; Fusion about 20 credits.
- Corrected: Muse 5 points in the current window (0% to 5% used) and 2 points
  weekly (13% to 15% used). Fusion 6.5 credits: 5.2 for the failed first
  attempt and 1.3 for the successful retry.
- Source: v1 lines 3369 to 3379, 3677 to 3679.
- Status: superseded. Classification: observed.
- Reason: the published figures do not match v1.

**C-04: Tiny Agent Lab #222, Muse**

- Superseded: a correction pass that used 20 points in a fresh five-hour
  window, tracked across two windows.
- Corrected: all recorded passes fall in one current window, which went from 0%
  to 16% used (implementation), stayed at 16% (Redis migration), then reached
  20% and 23% (two correction passes). Weekly use went from 15% to 23%.
- Source: v1 lines 3761 to 3766, 3822 to 3831, 3913 to 3925, 4046 to 4059.
- Status: superseded. Classification: observed. No movement in the Redis
  migration pass does not prove zero use.
- Reason: 20% was a cumulative reading, not the usage of one pass, and v1
  records the window reset as unchanged.

**C-05: Tiny Agent Lab #223, Gemini**

- Superseded: about 8 to 12% five-hour, measured within a single window.
- Corrected: implementation used 42.24 points five-hour and 12.66 points
  weekly. The later correction pass used 3.61 points weekly and crossed a
  five-hour reset, so its five-hour total is unknown.
- Source: v1 lines 4149 to 4150, 4193 to 4212.
- Status: superseded. Classification: observed.
- Reason: the published range does not match v1, and the work was not confined
  to one five-hour window.

**C-06: LANRoster #10, Muse**

- Superseded: initial pass 12% five-hour and 1% weekly; correction pass 10%
  five-hour and 1% weekly.
- Corrected: initial pass 10 points current-window and 3 points weekly;
  correction pass 3 points current-window and 2 points weekly.
- Source: v1 lines 1675 to 1676, 1733 to 1734.
- Status: superseded. Classification: observed.
- Reason: the published figures do not match v1.

**C-07: LANRoster #11, Muse**

- Superseded: 11% five-hour and 2% weekly.
- Corrected: 3 points current-window (16% to 19% used) and 1 point weekly (12%
  to 13% used).
- Source: v1 lines 1808 to 1822.
- Status: superseded. Classification: observed.
- Reason: the published figures do not match v1.

**C-08: LANRoster #12, Gemini**

- Superseded: 3.29 points five-hour and 1.13 points weekly.
- Corrected: 4.75 points five-hour and 1.21 points weekly.
- Source: v1 lines 1885 to 1902.
- Status: superseded. Classification: observed.
- Reason: the published figures do not match v1.

**C-09: LANRoster #13, Gemini weekly**

- Superseded: 81.06% to 79.52% remaining, about 1.53 points.
- Corrected: 81.06% to 77.92% remaining, 3.14 points across four phases.
- Source: v1 lines 2680, 2768, 2788.
- Status: superseded. Classification: observed.
- Reason: the published endpoint and total do not match v1.

**C-10: Cross-repository governance audit, Gemini**

- Superseded: about 8.4 points five-hour and 2.4 points weekly.
- Corrected: 4.10 points five-hour (3.10 initial, 1.00 correction) and 1.83
  points weekly. The correction pass showed no weekly movement at the
  precision reported.
- Source: v1 lines 2102 to 2119, 2178 to 2195.
- Status: superseded. Classification: observed.
- Reason: the published figures do not match v1.

**C-11: ADR-0007, Fusion**

- Superseded: "initial draft 10.0 credits".
- Corrected: 10.0 credits covers three passes: initial draft 3.1, human-review
  revision 2.2, and validation of the Argon findings 4.7. The published
  17.3-credit total is unchanged.
- Source: v1 lines 130 to 135, 222 to 228.
- Status: label superseded, total confirmed. Classification: observed.
- Reason: a combined figure was labeled as a single pass.

**C-12: Tiny Agent Lab #220, Gemini interim and final totals**

- Superseded: "initial pass" 7.73 points weekly, and 11.45 points for
  five-hour window 2. Both were interim totals at a mid-task checkpoint.
- Corrected, weekly before the reset: 70.48% to 56.54% remaining, 13.94 points
  at the last recorded checkpoint.
- Corrected, five-hour before the weekly reset: window 1 used 16.62 points, as
  published. Window 2 reached 30.91 points at the last recorded checkpoint.
- Confirmed, after the weekly reset: 13.96 points weekly and 46.36 points
  five-hour, as published. This is a separate segment. Do not add it to the
  totals above.
- Reset boundaries: the weekly reset shown was 2026-11-20T22:52:22Z before the
  reset and 2026-11-24T23:41:47Z after it. The first five-hour reset shown
  after it was 2026-11-18T04:41:47Z. No reset time is recorded for five-hour
  windows 1 and 2.
- Unknown: any use between the last checkpoint and the weekly reset. The 13.94
  points also include 1.27 points between two checkpoints (61.42% to 60.16%)
  that v1 does not assign to a pass.
- Source: v1 lines 720 to 730, 741, 754, 816 to 824, 835, 861, 873 to 877, 927,
  955 to 956, 967 to 976, 1215 to 1216.
- Status: superseded in part. Classification: observed; the 1.27-point interval
  is calculated from two observed readings.
- Reason: v1 labels the published figures as movement "so far", and later
  checkpoints in the same windows recorded higher totals.

**C-13: Tiny Capacity Lab Antigravity adapter, Gemini**

- Superseded: about 1.7 to 2.5 points weekly across both passes, and a
  five-hour reset between the initial and correction passes.
- Corrected, weekly: 0.85 points for the correction pass (86.53% to 85.68%
  remaining).
- Corrected, five-hour: 1.72 points for the initial pass and 1.59 points for
  the correction pass, 3.31 points in one window.
- Reset boundaries: the five-hour reset came before the initial-pass
  checkpoint, not between the passes. Both passes show a five-hour reset of
  2026-11-18T09:41:47Z and a weekly reset of 2026-11-24T23:41:47Z.
- Unknown: weekly use in the initial pass, because v1 records no weekly reading
  taken before it. The two-pass weekly total is therefore also unknown.
- Source: v1 lines 1274 to 1291, 1306, 1324 to 1346.
- Status: superseded. Classification: observed. That the published 1.7 came
  from the 1.72-point five-hour figure is inferred, not confirmed.
- Reason: v1 supports a weekly figure for one pass only, and records both
  passes in the same five-hour window.

**C-14: Tiny Capacity Lab Muse adapter, Gemini**

- Superseded: weekly remaining moved from about 85.68% to about 84.2%.
- Corrected, weekly: 85.68% to 85.13% remaining, 0.55 points (0.26 initial,
  0.29 correction).
- Corrected, five-hour: 3.15 points (1.92 initial, 1.24 correction). The parts
  do not add exactly because of rounding.
- Provider: these are Antigravity Gemini readings, because Antigravity did the
  work. They are not Muse usage.
- Reset boundaries: both passes show a five-hour reset of 2026-11-18T09:41:47Z
  and a weekly reset of 2026-11-24T23:41:47Z.
- Source: v1 lines 1408 to 1419, 1430 to 1431, 1484 to 1503, 1515 to 1516.
- Status: superseded. Classification: observed.
- Reason: the published endpoint does not match v1.

### Quota windows and comparisons to avoid

| Quota | Reset shown | Entries measured against it | Source and classification |
| :--- | :--- | :--- | :--- |
| Gemini weekly | 2026-11-20T22:52:22Z | #219; #220 before its weekly reset | v1 lines 501, 722; observed |
| Gemini weekly | 2026-11-24T23:41:47Z | #220 after its weekly reset; both Tiny Capacity Lab adapters; LANRoster #12, #13, #41; governance audit; #221 phases 1 to 7 | v1 lines 955, 1290, 1430, 1887, 2104, 2371, 2682, 3461; observed |
| Gemini weekly | 2026-11-28T23:02:21Z | #224 | v1 lines 4240, 4244; observed |
| Gemini weekly | 2026-12-04T00:10:02Z | Issue #34, during the collaboration sprint | Unpublished working notes; reported |
| Muse weekly | 2026-11-23T00:00:00Z | LANRoster #10, #11; #222 | v1 lines 1665, 1811, 3825; observed |
| Muse weekly | 2026-11-30T00:00:00Z | Issue #34, during the collaboration sprint | Unpublished working notes; reported |
| Fusion monthly | Nov 30 at 4:00 PM, time zone not recorded | All Fusion readings in this notebook | v1 ADR-0007 entries; observed |

- **The Gemini weekly allowance can return to 100% before the reset shown.** v1
  records this during #220 (lines 927 to 955), while the reset shown was
  2026-11-20 and the five-hour window ended on 2026-11-18. A 100% baseline also
  appears after #221 phase 7 (line 3694), ahead of the 2026-11-24 reset
  (inferred from entry order and the 2026-11-22 five-hour reset in #223). The
  cause is unknown.
- **Do not subtract across these boundaries**: #220 weekly before and after its
  reset; #221 five-hour during initial implementation; #221 phase 7 and its
  later correction pass; #223 five-hour during the correction pass.
- **No Gemini weekly reset is recorded for November 30.** The November 30
  resets belong to Muse (weekly) and Fusion (monthly).
- **Not recorded**: the exact Gemini weekly reset shown for #223 and for the
  #221 correction pass after phase 7.

### Unresolved readings

**U-01: Gemini weekly remaining, late November**

- Published: a final observed reading of about 2.6%, in the collaboration
  sprint section.
- Also recorded: 3.13%, then 1.48% after a reconnaissance task, at the start of
  the Issue #35 session.
- Source: this notebook; unpublished working notes.
- Status: unresolved; all three readings are kept. Classification: reported.
- Reason: exact times were not recorded, so the order of the 2.6% reading
  relative to the other two is unknown.

**U-02: Fusion credit movements with no recorded task**

- 239.0 credits used after the #223 review, then 1,010.0 before an Issue #229
  investigation: 771.0 credits.
- 1,024.8 credits used after that investigation, then 1,069.8 before the next
  recorded run: 45.0 credits.
- Source: v1 line 4159 for 239.0; unpublished working notes for the rest.
- Status: unresolved. Classification: 239.0 observed; other readings reported;
  cause unknown.
- Reason: no recorded task covers these intervals. The sprint section's remark
  about Copilot code review gives no credit readings, so it does not establish
  a cause.

### Superseded statuses

Checked against GitHub on 2026-12-26. Times are UTC. Classification: observed.

| ID | Issue | Published status | Status now | Source |
| :--- | :--- | :--- | :--- | :--- |
| S-01 | Tiny Agent Lab #224 | Final merge pending | Closed as completed 2026-11-23T18:12:58Z | [Issue #224](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/issues/224), [PR #232](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/232) |
| S-02 | Tiny Agent Lab #35 | Next substantive v0.6.0 capability | Closed as completed 2026-11-29T23:33:24Z | [Issue #35](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/issues/35), [PR #259](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/259) |
| S-03 | Tiny Agent Lab #36 | Later observational tracing capability | Closed as completed 2026-12-02T08:04:25Z | [Issue #36](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/issues/36), [PR #273](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/273) |
| S-04 | Tiny Agent Lab #37 | Narrowed to work after #35 | Closed as completed 2026-11-30T04:38:41Z | [Issue #37](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/issues/37), [PR #260](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/260) |

Reason for S-01: v1 ended before the merge. Reason for S-02 through S-04: the
issues closed after the sprint section was written.

## Durable findings

### Capacity measurement

- **Zero-overhead querying**: Native CLI structured interfaces (`agy -p /usage --output-format json` and `muse usage --json`) reliably report capacity without consuming model tokens or invocation quota.
- **Provider measurement anomalies**: Provider quota systems exhibit non-monotonic behavior. In LANRoster #41, Gemini weekly remaining capacity increased by 0.5262 percentage points between checkpoints without reset; in #224, it increased by 0.3710 percentage points. Preserving raw provider observations without fabricating reconciliation causes is critical for trustworthy measurement.
- **Incommensurability of units**: Antigravity percentages, Muse percentages, and Copilot Fusion credits reflect disparate metering models. Attempting to convert them to equivalent token counts, dollars, or unified units creates false precision.

### Reset-window handling

- **Independent cadence**: Rolling 5-hour windows reset multiple times per day, while weekly windows follow distinct fixed schedules.
- **Cross-reset invalidity**: Calculating quota consumption across a reset boundary produces mathematically invalid results. Multi-session tasks crossing reset boundaries must be segmented into distinct measurement epochs.
- **Accumulated workload accounting**: Adding percentages across reset boundaries is valid only as a rough indicator of total task effort across sessions, never as a measure of peak utilization against a single allowance.

### Tool and model selection

- **Risk-aligned routing**: Tool and model choices should match the architectural and security risk of the task, rather than developer familiarity or transient promotional quotas.
- **High-reasoning leverage**: High-reasoning modes (Gemini 3.8 Flash High, Muse Spark 1.3 High, Muse Neon 1.0 High) proved essential for intricate architectural and security tasks (such as atomic Redis Lua scripting and network boundary design).
- **Read-only architecture inspections**: Read-only architectural and test-gap inspections (such as #224) consume minimal quota (<1% 5-hour window) while yielding comprehensive acceptance matrices and gap identification that prevent expensive implementation rework.

### Human verification

- **Agent completion reports are claims**: Agents frequently report tasks as complete while omitting critical edge cases, grant-scoping invariants, or infrastructure seams.
- **Targeted human review**: Direct human inspection consistently identified critical architectural defects before commit, including assignment-scoped grant leakage in #220, public IPv4 risks in #13, and raw delimiter misinterpretation in #41.
- **Bounded correction passes**: Providing focused, bounded human steering on uncommitted branches produced high-quality code and robust test coverage without open-ended agent churn.

### Independent review

- **Cross-model review efficacy**: Independent adversarial reviews conducted by a different model family (e.g. Gemini 4 Argon reviewing Copilot Fusion on ADR-0007; Muse Neon reviewing Antigravity on #13; Muse and Fusion reviewing Gemini on #221; Fusion reviewing Muse on #222) consistently surfaced critical failure modes that the implementing agent rationalized or missed.
- **Adversarial framing**: Review prompts instructed to find omissions or adopt an adversarial posture ("Reject with prejudice" in #13, concurrency edge probing in #221 and #222). Independent reviewers using distinct tools and roles reduced single-reviewer confirmation risk and repeatedly identified non-overlapping defects.

### Real infrastructure validation

- **In-memory fakes conceal atomicity defects**: In-memory mocks and fake Redis implementations repeatedly passed tests despite underlying Lua syntax and type mismatches.
- **Real Redis 7 enforcement**: Running tests against live Redis 7 (DB 15) exposed critical Lua integer-vs-string type coercion errors (#221) and race conditions in child completion notification (#222). Real infrastructure validation is required where acceptance depends on infrastructure-specific semantics not faithfully exercised by deterministic doubles.

### Session/context quality

- **Context contamination**: Extended interactive sessions spanning multiple iterations accumulate stale assumptions and instruction drift.
- **Fresh-session boundary benefits**: Starting fresh sessions for major task phases or independent review rounds cleared context clutter, eliminated hallucinations of superseded contracts, and improved model adherence to rigid constraints.

### Documentation and visual workflows

- **Terminal and visual deception**: Terminal rendering and markdown viewers can visually distort source characters (e.g., ASCII backticks U+0060 appearing as backslashes in #41). Rigorous byte-level inspection and character-code regression tests are necessary when diagnosing syntax issues.
- **Privacy hazards in documentation**: Documentation tasks carry a high risk of leaking private environment details, local IP addresses, and subnets (#10) unless explicit privacy constraints and automated review are enforced.

## Accepted operating policies

1. **Risk-based tool selection**: Choose tools, models, and reasoning tiers based on verified task risk and empirical evidence, not recent habit or quota availability.
2. **Mandatory independent review**: High-risk architectural, protocol, or security designs require adversarial review by an independent model or tool family before acceptance.
3. **Real infrastructure acceptance**: Real infrastructure validation is required where acceptance depends on infrastructure-specific semantics not faithfully exercised by deterministic doubles.
4. **Separation of review and implementation roles**: Avoid having the same agent session implement code and evaluate its own readiness; keep reviewer and implementer roles distinct.
5. **Frozen acceptance boundaries**: Define explicit acceptance criteria, file boundaries, and non-goals prior to task execution; reject unprompted scope creep or opportunistic refactoring.
6. **Bounded correction and stopping rules**: Limit agent correction passes to bounded, single-turn prompts with explicit stopping rules; halt immediately upon unexpected failure or contract ambiguity.
7. **Human maintainer authority**: The human maintainer retains sole authority for architecture decisions, security tradeoffs, and final merge approval. Agent completion claims are never accepted without verification.
8. **Verification preceding staging**: Code and documentation must pass automated tests, linting, and working-tree clean checks before staging; no file is staged or committed on unverified agent self-reports.
9. **Fresh-session preference**: Prefer fresh, clean sessions when initiating new tasks, major phases, or independent reviews to prevent context degradation.
10. **Pre- and post-task capacity logging**: Record structured quota readings immediately before and after meaningful engineering tasks where practical.
11. **No frivolous consumption**: Never consume provider capacity merely to use up expiring quota or idle windows; preserve capacity for grounded engineering work.

## Consolidated historical task index

| Task | Primary tools | Work type | Final disposition | Durable lesson |
| :--- | :--- | :--- | :--- | :--- |
| ADR-0007 | Copilot Fusion (GPT-6 Luna); Reviewer: Antigravity (Gemini 4 Argon High) | Architecture documentation | Accepted & merged | Independent adversarial review prevents drafting architectural abstractions detached from live repository code. |
| Tiny Agent Lab #219 | Antigravity (Gemini High) | Storage foundation & persistence | Accepted & merged (PR #226) | Foundational persistence requires rigid immutability and atomic storage contracts before implementing orchestration. |
| Tiny Agent Lab #220 | Antigravity (Gemini High); Pyrefly inspection | Protocol runtime & authentication | Accepted & merged | Complex security protocols require multi-pass human review; agents consistently miss grant-scoping and credential defaults on initial passes. |
| Tiny Agent Lab #221 | Antigravity (Gemini 3.8 Flash High); Reviewers: Muse Code (Spark 1.3 High), Copilot Fusion | Distributed coordination & delegation | Accepted & merged | In-memory fakes hide Redis Lua type-coercion bugs; real infrastructure validation and multi-model review are essential. |
| Tiny Agent Lab #222 | Muse Code (Spark 1.3 High); Reviewer: Copilot Fusion | Authenticated child completion & execution runtime | Accepted & merged | Adversarial review and real-Redis validation ensure authenticated completion fencing and replay safety. |
| Tiny Agent Lab #223 | Antigravity (Gemini 3.8 Flash Medium); Reviewer: Copilot Fusion | Continuation resumption & wiring | Accepted & merged | Resumption paths require explicit fail-closed timeout and expiration recovery; PR-readiness review catches omitted operational edges. |
| Tiny Agent Lab #224 | Antigravity (Gemini 3.8 Flash High); Reviewer: Muse Code (Spark 1.3 High) | Architecture & test-gap inspection | Inspection and review recorded in v1; final merge pending post-archive recording | Read-only architecture inspection consumes minimal quota (<1% 5h) while identifying structural gaps before costly coding. |
| Tiny Capacity Lab Antigravity adapter | Antigravity (Gemini Medium); Human review | Normalization adapter & contracts | Accepted & merged (PR #2) | Provider formatting quirks (e.g. bucket prefixes) must not be treated as authoritative; preserve exact provider arithmetic and fail closed. |
| Tiny Capacity Lab Muse adapter | Antigravity (Gemini Medium); Human review | Normalization adapter & contracts | Accepted & validated | Shared contracts must remain provider-neutral and honest; never coerce one provider's native metrics into another's schema. |
| LANRoster #10 | Muse Code (Medium effort); Human review | Documentation alignment | Accepted & merged | Documentation tasks require strict privacy boundaries to prevent accidental leakage of local network and environment details. |
| LANRoster #11 | Muse Code (Spark 1.3 Medium) | Packaging & rootless CI | Accepted & merged | Tooling and packaging infrastructure changes must be strictly isolated from application runtime logic. |
| LANRoster #12 | Antigravity (Gemini 3.8 Flash High) | Security binding configuration | Accepted & merged | Network-facing applications must default to localhost-first bindings and be tested without live network side effects. |
| LANRoster #13 | Antigravity (Gemini 3.8 Flash High); Reviewer: Muse Code (Neon 1.0 High) | Security architecture (ADR 0001) | Accepted & merged | Adversarial review ("Reject with prejudice") is critical for security architecture; caught public-IP scanning risks before implementation. |
| LANRoster #41 | Antigravity (Gemini 3.8 Flash Medium) | Bug diagnosis & markup repair | Accepted & merged | Inspect raw code points and UTF-8 bytes directly; terminal rendering can deceive both human and automated inspectors. |
| Cross-repository GitHub governance audit | Antigravity (Gemini 3.8 Flash High); Human maintainer | Security & governance audit | Accepted (Audit matrix delivered) | Governance audits must be grounded in verified repository API evidence rather than generic boilerplate checklists. |

*Status update 2026-12-26: Tiny Agent Lab #224 is closed and merged; see S-01 under Corrections and superseded statuses.*

## Consolidated task observations

### ADR-0007: Durable Task Continuations

- **Task objective**: Draft prospective ADR-0007 (Durable Task Continuations and Platform-Governed Asynchronous Resumption) for Tiny Agent Lab.
- **Primary tools / roles**: GitHub Copilot Fusion (GPT-6 Luna, Fusion Standard) for drafting and revisions; Google Antigravity (Gemini 4 Argon High) for independent adversarial review; Human maintainer for live repository grounding.
- **Reset boundary**: Tracked across Copilot monthly credit ledger (186.7 $\rightarrow$ 204.0 / 1,500 credits; monthly reset Nov 30 at 4:00 PM).
- **Significant measured capacity**: Incremental credit usage: initial draft 10.0 credits (186.7 $\rightarrow$ 196.7), revision 5.1 credits (196.7 $\rightarrow$ 201.8), consistency correction 1.6 credits (201.8 $\rightarrow$ 203.4), acceptance recording 0.6 credits (203.4 $\rightarrow$ 204.0). Total consumption: 17.3 credits.
  - *Superseded 2026-12-26: see C-11 under Corrections and superseded statuses.*
- **Most important review finding**: Independent Argon review revealed that the initial Fusion draft drifted from repository reality, assuming an in-memory orchestrator, missing active Redis Lua persistence, and ignoring existing `TaskInput`/`StageArtifact` contracts. Human maintainer enforced line-by-line reconciliation against live code.
- **Final verified outcome**: ADR-0007 accepted and recorded in the repository with complete architectural alignment to durable Redis Lua storage.
- **Durable lesson**: Architecture decisions must be grounded in live repository state; independent cross-model review prevents formalizing non-existent abstractions.
- **Raw evidence pointers**:
  - `## Task observation: Prospective ADR-0007 draft`
  - `## Revision pass`
  - `## Live-repository validation of Argon review`
  - `## Final ADR-0007 architecture revision`
  - `## Final ADR-0007 consistency correction`
  - `## ADR-0007 acceptance recording`

### Tiny Agent Lab #219: Durable Continuation Storage Foundation

- **Task objective**: Implement durable continuation storage foundation, including `TaskInput`, `StageArtifact`, `TaskContinuation`, root-authority records, canonical serialization, and atomic Redis Lua scripts.
- **Primary tools / roles**: Google Antigravity (Gemini High); Human maintainer review gates.
- **Reset boundary**: Measured within weekly quota window (reset Nov 20 at 22:52:22Z).
- **Significant measured capacity**: Gemini weekly moved from 87.82% remaining (12.18% used) to 70.34% remaining (29.66% used), consuming 17.48 percentage points. Provider query cost was 0 model tokens.
- **Most important review finding**: Multiple human review gates rejected initial mutable collections and partial writes, mandating deep immutability, canonical serialization, and atomic Lua execution with contiguous version streams.
- **Final verified outcome**: PR #226 squashed and merged after passing CI, CodeQL, and Redis concurrency/replay test suites.
- **Durable lesson**: Foundational storage and state models require strict immutability and atomic persistence contracts before higher-level workflow orchestration is introduced.
- **Raw evidence pointer**:
  - `### Antigravity capacity observation after Issue #219`

### Tiny Agent Lab #220: Authenticated Pull-Claim and Assignment

- **Task objective**: Implement authenticated pull-claim, private `TaskAssignment`, detached assignment proof, fencing, root delegation grant, wake-up hints, acknowledgement, and authenticated artifact staging.
- **Primary tools / roles**: Google Antigravity (Gemini High); Pyrefly static analysis; Human maintainer architecture review.
- **Reset boundary**: Work spanned multiple five-hour windows. Window 1 consumed 16.62 percentage points; Window 2 consumed 11.45 percentage points; subsequent post-reset hardening consumed 46.36 percentage points of a fresh 5-hour window.
  - *Superseded in part 2026-12-26: see C-12 under Corrections and superseded statuses.*
- **Significant measured capacity**: Initial pass consumed 7.73 percentage points weekly; complete post-reset hardening segment consumed 13.96 percentage points weekly and 46.36 percentage points in the active 5-hour window.
  - *Superseded in part 2026-12-26: see C-12 under Corrections and superseded statuses.*
- **Most important review finding**: Human inspection detected critical security and lifecycle defects before commit: authority grants were incorrectly scoped to the root session rather than the individual assignment, fixed production secret defaults were present, and continuation versions lacked integer-only type contracts.
- **Final verified outcome**: Feature branch hardened through focused correction passes, achieving assignment-scoped immutable grants, constant-time proof verification, and strict type safety before merge.
- **Durable lesson**: Broad runtime security PRs cannot be validated in a single pass; human review of grant lifecycles and secret handling catches critical vulnerabilities that agent self-validation overlooks.
- **Raw evidence pointers**:
  - `#220 Phase 1 starting checkpoint`
  - `### Issue #220 interim Antigravity checkpoint`
  - `### Issue #220 Pyrefly and security inspection checkpoint`
  - `### Issue #220 cumulative Antigravity capacity observation`
  - `#### Issue #220 consolidated correction pass`
  - `#### Issue #220 Pyrefly and correction-safety review`
  - `#### Issue #220 continuation-version numeric hardening`
  - `#### Issue #220 continuation-version type-contract correction`
  - `#### Issue #220 final capability-boundary corrections`
  - `#### Issue #220 RequiredCapabilityRecord contract hardening`

### Tiny Agent Lab #221: Atomic Delegation and Pending Child Claimability

- **Task objective**: Implement atomic Research $\rightarrow$ Analysis delegation acceptance, claimable pending child generation, parent checkpointing and yielding, single-wave delegation grant consumption, and deterministic replay.
- **Primary tools / roles**: Google Antigravity (Gemini 3.8 Flash High); independent reviewers: Muse Code (Spark 1.3 High) and Copilot Fusion (GPT-6 Luna Standard).
- **Reset boundary**: Spanned pre-reset and post-reset 5-hour segments. Weekly capacity moved from 78.50% to 67.57% remaining (10.93 percentage points consumed).
  - *Superseded 2026-12-26: see C-01 and C-02 under Corrections and superseded statuses.*
- **Significant measured capacity**: Antigravity Gemini weekly: 10.93 percentage points consumed across 7 phases; 5-hour window 1: 26.41 percentage points; 5-hour window 2: 23.36 percentage points. Muse review: 19% 5h used, 4% weekly used. Fusion review: 2 review attempts (~20 credits).
  - *Superseded 2026-12-26: see C-01, C-02, and C-03 under Corrections and superseded statuses.*
- **Most important review finding**: Human maintainer mandated testing against real Redis 7 (DB 15), exposing Lua string-vs-int parsing errors that in-memory fakes passed. Muse review exposed duplicate-request idempotency gaps and unhandled resume timeouts; Fusion review identified race conditions in grant verification.
- **Final verified outcome**: PR accepted and merged after 7 phases, real-Redis test execution, and full multi-reviewer remediation.
- **Durable lesson**: In-memory test fakes mask Redis Lua type-coercion bugs; real infrastructure validation is required where acceptance depends on infrastructure-specific semantics not faithfully exercised by deterministic doubles.
- **Raw evidence pointers**:
  - `## Task observation: Tiny Agent Lab issue #221`
  - `### Baseline before issue #221 work`
  - `## Phase 1: Repository-grounded implementation planning` through `## Phase 6: Redis-specific validation correction`
  - `## Aggregate capacity accounting`
  - `### Independent Muse Code review`
  - `### Phase 7: Muse-findings correction`
  - `### Initial Copilot Fusion review attempt`
  - `### Copilot Fusion final review`
  - `### Post-reset Fusion-findings correction`

### Tiny Agent Lab #222: Child Claim and Execution Runtime

- **Task objective**: Implement Analysis child task claim, authenticated and fenced completion, canonical TaskResult / TerminalOutcome consistency, Analysis runtime migration, replay safety, and real-Redis completion validation.
- **Primary tools / roles**: Muse Code (muse-spark-1.3 High reasoning) for implementation; Copilot Fusion for independent adversarial review.
- **Reset boundary**: Tracked across two Muse 5-hour windows. Initial implementation consumed 16 percentage points (0% $\rightarrow$ 16%) 5h and 6 percentage points weekly (15% $\rightarrow$ 21%); correction pass consumed 20 percentage points in a fresh 5h window.
  - *Superseded 2026-12-26: see C-04 under Corrections and superseded statuses.*
- **Significant measured capacity**: Muse: 16% + 20% across two 5-hour windows; Copilot Fusion: 2 adversarial review sessions.
  - *Superseded 2026-12-26: see C-04 under Corrections and superseded statuses.*
- **Most important review finding**: Fusion adversarial review identified race conditions in child completion notification and missing replay safety protections. Human review enforced authenticated completion fencing, canonical TaskResult / TerminalOutcome consistency, and real-Redis completion validation.
- **Final verified outcome**: Implementation accepted after Muse completed Fusion-directed corrections and verified real-Redis integration.
- **Durable lesson**: Independent reviewers using distinct tools and roles reduced single-reviewer confirmation risk and repeatedly identified non-overlapping defects in child completion and replay safety.
- **Raw evidence pointers**:
  - `### Issue #222 Muse implementation`
  - `### Issue #222 Muse real-Redis migration correction`
  - `### Issue #222 Fusion adversarial review`
  - `### Issue #222 Muse correction of Fusion findings`
  - `### Issue #222 focused Fusion follow-up review`
  - `### Issue #222 final Muse correction`

### Tiny Agent Lab #223: Resumed Research Continuation and Production Wiring

- **Task objective**: Close resumed Research continuation production-wiring gaps, implement governed continuation-context retrieval, add dedicated real-Redis tests, and validate timeout recovery.
- **Primary tools / roles**: Google Antigravity (Gemini 3.8 Flash Medium); Copilot Fusion for PR-readiness review.
- **Reset boundary**: Measured within single Antigravity Gemini window.
  - *Superseded 2026-12-26: see C-05 under Corrections and superseded statuses.*
- **Significant measured capacity**: Antigravity Gemini 5-hour consumption moderate (~8-12%); Fusion consumed 1 PR-readiness review run.
  - *Superseded 2026-12-26: see C-05 under Corrections and superseded statuses.*
- **Most important review finding**: Fusion review caught missing recovery logic for expired continuations and omitted telemetry attributes; Gemini implemented targeted corrections prior to staging.
- **Final verified outcome**: Resumed Research continuation wiring verified fail-closed, real-Redis tests passed, and PR finalized.
- **Durable lesson**: Resumption and continuation mechanisms must explicitly handle expiration and timeout recovery paths before production wiring is considered complete.
- **Raw evidence pointers**:
  - `### Issue #223 Gemini continuation and production-wiring pass`
  - `### Issue #223 Fusion PR-readiness review`
  - `### Issue #223 Gemini correction of Fusion findings`

### Tiny Agent Lab #224: Research-to-Analysis Architecture and Gap Inspection

- **Task objective**: Perform read-only inspection of Research $\rightarrow$ Analysis $\rightarrow$ Research lifecycle, establish acceptance matrix, and identify missing seams without mutating the repository.
- **Primary tools / roles**: Google Antigravity (Gemini 3.8 Flash High) for inspection; Muse Code (muse-spark-1.3 High) for independent review.
- **Reset boundary**: Observed non-monotonic provider measurement: Gemini weekly remaining increased by +0.37 percentage points (69.60% $\rightarrow$ 69.97%), while five-hour capacity consumed 0.64 percentage points (76.55% $\rightarrow$ 75.91%).
- **Significant measured capacity**: Gemini 5-hour consumed 0.64 percentage points; Muse review consumed 5% of 5-hour window and 1% of weekly allowance.
- **Most important review finding**: Gemini identified missing pull-claim and delegation seams and absent 3-outcome orchestration tests. Muse issued "Accept with changes", establishing mandatory prerequisites for proposal replay and leakage scans.
- **Final verified outcome**: v1 contains inspection and independent-review evidence for #224, but ends before the final merged #224 disposition. The final #224 outcome is post-archive evidence to be recorded later in v2 New chronological observations.
  - *Status update 2026-12-26: closed and merged; see S-01 under Corrections and superseded statuses.*
- **Durable lesson**: Read-only inspection passes consume minimal quota (<1% 5h) while providing high-leverage architectural clarity that prevents implementation waste.
- **Raw evidence pointers**:
  - `### Issue #224 read-only architecture and test-gap inspection`
  - `### Issue #224 independent Muse review`

### Tiny Capacity Lab Antigravity Adapter

- **Task objective**: Implement bounded Experiment 0001 vertical slice: normalize structured Antigravity quota responses (`agy -p /usage --output-format json`) into Capacity Observation v1 immutable models.
- **Primary tools / roles**: Google Antigravity (Gemini Medium); Human maintainer review.
- **Reset boundary**: Gemini 5-hour reset occurred between initial pass and correction pass; initial pass consumed 1.72% in fresh 5h window, weekly remaining 86.53%.
  - *Superseded in part 2026-12-26: see C-13 under Corrections and superseded statuses.*
- **Significant measured capacity**: Gemini weekly consumed ~1.7 to 2.5 percentage points across initial pass and correction pass; query cost was 0 model tokens.
  - *Superseded in part 2026-12-26: see C-13 under Corrections and superseded statuses.*
- **Most important review finding**: Human review rejected bucket-prefix group ID inference, removed 4-decimal rounding (enforced exact floating-point arithmetic), eliminated dual return/raise error behavior (enforced fail-fast `AntigravityResponseError`), rejected naive datetimes, and eliminated speculative extraction of undocumented timestamps.
- **Final verified outcome**: Adapter accepted and merged (PR #2); verified with 45 unit tests, ruff clean, and zero staged changes.
- **Durable lesson**: Do not infer architectural semantics from provider formatting quirks (bucket prefixes); preserve exact provider arithmetic and fail closed on invalid provider output.
- **Raw evidence pointers**:
  - `## Tiny Capacity Lab Antigravity adapter: first implementation pass`
  - `### Antigravity adapter focused correction pass`

### Tiny Capacity Lab Muse Adapter

- **Task objective**: Implement second bounded Experiment 0001 vertical slice: normalize structured Muse Code responses (`muse usage --json`) into shared Capacity Observation v1 models.
- **Primary tools / roles**: Google Antigravity (Gemini Medium); Human maintainer review.
- **Reset boundary**: Gemini weekly remaining moved from ~85.68% to ~84.2%.
  - *Superseded 2026-12-26: see C-14 under Corrections and superseded statuses.*
- **Significant measured capacity**: Moderate Antigravity quota consumed across initial pass and correction pass; zero model tokens consumed by CLI queries.
- **Most important review finding**: Human maintainer required generalizing `ProviderWindowValue` provenance (`used_percent` and `resets_at_ms` without fabricating `remaining_fraction`), normalizing reset timestamps to timezone-aware UTC datetimes across both adapters, field-aware epoch conversion error handling, and immutable defensive `MappingProxyType` metadata.
- **Final verified outcome**: Muse adapter accepted; verified with 108 tests passing across Antigravity, Muse, and shared contract models.
- **Durable lesson**: Shared contracts must remain provider-neutral and honest; never coerce one provider's native metrics into another's schema.
- **Raw evidence pointers**:
  - `## Tiny Capacity Lab Muse adapter: first implementation pass`
  - `### Muse adapter and shared-contract correction pass`

### LANRoster #10: Documentation Alignment

- **Task objective**: Align LANRoster documentation with released v0.2.0 implementation without altering `ROADMAP.md` or application code.
- **Primary tools / roles**: Muse Code (Medium effort); Human maintainer review.
- **Reset boundary**: Measured within Muse 5-hour window.
- **Significant measured capacity**: Initial pass consumed 12% 5-hour used, 1% weekly used; correction pass consumed 10% 5-hour used, 1% weekly used.
  - *Superseded 2026-12-26: see C-06 under Corrections and superseded statuses.*
- **Most important review finding**: Human maintainer rejected unauthorized `ROADMAP.md` edits, caught accidental leakage of private local subnet/IP addresses in example markdown, and enforced strict localhost-only documentation.
- **Final verified outcome**: Documentation aligned, privacy leaks remediated, and branch merged.
- **Durable lesson**: Documentation tasks require strict privacy boundaries; language models readily leak real local environment details unless explicitly constrained.
- **Raw evidence pointers**:
  - `## Task observation: LANRoster issue #10 documentation alignment`
  - `### Human-directed privacy correction pass`

### LANRoster #11: Packaging and CI Tooling

- **Task objective**: Add standard Python packaging (`pyproject.toml`, build tooling), reproducible development environment, rootless CI matrix, and distributable artifact validation.
- **Primary tools / roles**: Muse Code (muse-spark-1.3 Medium effort).
- **Reset boundary**: Measured within single Muse 5-hour window.
- **Significant measured capacity**: 5-hour window used: 11%; weekly window used: 2%.
  - *Superseded 2026-12-26: see C-07 under Corrections and superseded statuses.*
- **Most important review finding**: Human maintainer required pure tooling configuration without touching application scanning code, ensuring all tests run rootless in containerized CI.
- **Final verified outcome**: Packaging and CI infrastructure accepted and merged; passing clean on GitHub Actions.
- **Durable lesson**: Packaging and CI modernizations should be decoupled from application runtime changes to maintain clean auditability.
- **Raw evidence pointer**:
  - `## Task observation: LANRoster issue #11 packaging and CI`

### LANRoster #12: Localhost-First Binding

- **Task objective**: Change LANRoster web server default binding to localhost (127.0.0.1) and require explicit `--lan` flag for 0.0.0.0 network exposure.
- **Primary tools / roles**: Google Antigravity (Gemini 3.8 Flash High reasoning).
- **Reset boundary**: Single Gemini 5-hour window.
- **Significant measured capacity**: Gemini 5-hour consumed 3.29 percentage points; weekly consumed 1.13 percentage points.
  - *Superseded 2026-12-26: see C-08 under Corrections and superseded statuses.*
- **Most important review finding**: Verified localhost-first binding and CLI options through unit tests without spawning live network-scanning processes.
- **Final verified outcome**: Feature accepted and merged; verified secure default configuration.
- **Durable lesson**: Security defaults must be fail-safe (localhost-first) and validated through automated unit tests without live network probing.
- **Raw evidence pointer**:
  - `## Task observation: LANRoster issue #12 localhost-first binding`

### LANRoster #13: Allowed Subnet and Scan-Target Security Architecture

- **Task objective**: Define allowed subnet and scan-target policy (ADR 0001); obtain independent adversarial review and reconcile findings.
- **Primary tools / roles**: Google Antigravity (Gemini 3.8 Flash High) for drafting and refinement; Muse Code (muse-neon-1.0 High) for independent review.
- **Reset boundary**: Antigravity Gemini weekly moved from 81.06% to 79.52% (~1.53 percentage points consumed across 4 phases).
  - *Superseded 2026-12-26: see C-09 under Corrections and superseded statuses.*
- **Significant measured capacity**: Antigravity: 1.53 percentage points weekly; Muse Neon: 2 review passes.
  - *Superseded 2026-12-26: see C-09 under Corrections and superseded statuses.*
- **Most important review finding**: Independent Neon review issued "Reject with prejudice" on the initial ADR draft for failing to forbid public IPv4, allowing arbitrary subnet sizes (/8), and omitting carrier-grade NAT restrictions. Human maintainer directed full reconciliation: constrained subnets to RFC 1918 private /24-/16, banned public IPs, and required explicit interface binding. Neon review approved revised ADR.
- **Final verified outcome**: ADR 0001 accepted and merged; established strict security envelope before scanning implementation.
- **Durable lesson**: Adversarial security reviews with strict rejection criteria are invaluable for network tools; caught dangerous public-IP scanning vectors before code was written.
- **Raw evidence pointers**:
  - `### LANRoster issue #13 ADR refinement`
  - `## Task observation: LANRoster issue #13 architecture decision`
  - `### Tool roles` through `### Final Neon verification and human decision`

### LANRoster #41: Malformed-Markup Diagnosis and Repair

- **Task objective**: Investigate and repair suspected malformed source markup (delimiters appearing corrupted in terminal displays) in LANRoster.
- **Primary tools / roles**: Google Antigravity (Gemini 3.8 Flash Medium reasoning).
- **Reset boundary**: Crossed 5-hour reset boundary; observed provider reconciliation anomaly where Gemini weekly remaining increased by +0.5262 percentage points (82.15% $\rightarrow$ 82.68%).
- **Significant measured capacity**: Gemini 5-hour consumed 3.77 percentage points; weekly consumed 1.67 percentage points.
- **Most important review finding**: Initial diagnosis suspected corrupted backslash escaping. Raw byte-level inspection revealed characters were standard ASCII backticks (U+0060, byte 0x60) rendered strangely by terminal styling, but root cause was unescaped template interpolation causing malformed DOM markup. Added byte-level regression tests.
- **Final verified outcome**: Focused bugfix accepted and merged without modifying network scanning logic.
- **Durable lesson**: Inspect raw code points and bytes directly when diagnosing syntax anomalies; terminal presentation can deceive both human developers and language models.
- **Raw evidence pointers**:
  - `## Capacity checkpoint: LANRoster issue #41 malformed-markup repair` (both entries)
  - `## Task observation: LANRoster issue #41 malformed-markup repair`
  - `## Task observation: LANRoster issue #41 malformed-markup investigation`

### Cross-Repository GitHub Governance Audit

- **Task objective**: Conduct read-only audit of GitHub security, branch protection, CodeQL, and merge governance across 4 repositories (autonomous-agent-lab, tiny-capacity-lab, tinyrobotlab-site, LANRoster).
- **Primary tools / roles**: Google Antigravity (Gemini 3.8 Flash High reasoning); Human maintainer.
- **Reset boundary**: Single Gemini 5-hour window.
- **Significant measured capacity**: Gemini 5-hour consumed ~8.4 percentage points; weekly consumed ~2.4 percentage points across initial and correction passes.
  - *Superseded 2026-12-26: see C-10 under Corrections and superseded statuses.*
- **Most important review finding**: Initial pass generated generic recommendations based on unwarranted assumptions about deployment pipelines. Human correction pass grounded recommendations strictly in actual repository risk profiles and verified GitHub API configuration evidence.
- **Final verified outcome**: Cross-repository governance audit matrix completed; established baseline policies without mutating remote configurations.
- **Durable lesson**: Multi-repository governance audits must ground findings in repository-specific configuration evidence rather than generic boilerplate checklists.
- **Raw evidence pointers**:
  - `## Task observation: cross-repository GitHub governance audit, initial pass`
  - `### Human-directed governance-audit correction pass`

## Cross-task observations

*Note: The following observations represent comparative qualitative patterns synthesized across engineering tasks. They are observational comparisons from working developer sessions, not controlled model benchmarks.*

### Documentation versus implementation work

- Documentation and architecture tasks (such as ADR-0007, #10, and #13) consume less overall quota than deep implementation tasks, but carry high risk of subtle conceptual drift or environment leakage.
- When drafting documentation, models tend to invent idealized interfaces or formalize unverified abstractions unless explicitly grounded in live source code.
- In implementation tasks (such as #219, #220, #221, #222), quota consumption is dominated by iterative test execution, static analysis remediation, and multi-turn refactoring.

### Initial passes versus correction passes

- Initial implementation passes consistently exhibit broad structural competence but miss fine-grained boundary conditions, lifecycle invariants, and error contracts.
- Targeted, human-guided correction passes consume significantly less quota than initial passes while accounting for the majority of verified security and correctness improvements.
- Attempting to have an agent perform self-directed open-ended correction often results in churn; human maintainer steering is required to freeze boundaries and focus the edit.

### Independent-review value

- Independent reviewers using distinct tools and roles reduced single-reviewer confirmation risk and repeatedly identified non-overlapping defects.
- Reviewers from independent model families reliably identified severe flaws—such as missing Redis atomicity (#221), child completion notification race conditions and replay safety gaps (#222), and dangerous public-IP scanning allowances (#13)—that the implementing agent failed to detect during self-reflection.
- The highest-leverage reviews utilized explicit adversarial framing ("find unhandled edge cases" or "evaluate with strict rejection criteria").

### Context-confusion and fresh-session effects

- Long, multi-turn sessions (e.g. #220 and multi-phase #221) exhibited context degradation, where agents reintroduced superseded terminology or attempted to satisfy obsolete constraints.
- Initiating fresh sessions with clean working-tree baselines consistently restored strict instruction adherence and eliminated hallucinated contracts.
- Preserving an explicit boundary between implementation sessions and review sessions proved critical for objective analysis.

### Real infrastructure versus fake/in-memory validation

- In-memory test doubles and mock objects provided a false sense of security, readily passing tests that failed immediately upon execution against live infrastructure.
- In #221 and #222, live Redis 7 testing uncovered critical Lua script parsing errors, type mismatches (string vs integer in Redis keys), and timing race conditions.
- Real infrastructure validation is required where acceptance depends on infrastructure-specific semantics not faithfully exercised by deterministic doubles.

### Capacity movement versus validated outcome

- Quota consumption does not correlate with engineering value. A task consuming substantial quota (e.g., iterative refactoring during #220) may represent extensive rework of basic invariants, whereas a low-quota task (e.g., read-only inspection #224 consuming <1% 5h) can produce crucial architectural breakthroughs.
- Evaluating agent productivity by token volume or quota movement is fundamentally misleading; progress can only be measured by validated, tested engineering outcomes and low rework rates.

## Operational experiments

### Layered monitoring

Controlled failure testing was conducted against the configured external monitoring path for Tiny Agent Lab services:

- **Application-down test**: The Tiny Agent Lab Orchestrator was stopped while Cloudflare Tunnel remained active. Layer 2 external monitoring correctly detected the service failure, UptimeRobot dispatched down notifications via email, and recovery was confirmed upon Orchestrator restart.
- **Tunnel-down test**: Cloudflare Tunnel was halted while the local application remained running. Cloudflare issued tunnel-down alerts, external monitoring reported public path unavailability, and UptimeRobot dispatched alerts. Following restart, transient DNS recovery was observed before full recovery.
- **Independent notification paths**: The experiment verified that Cloudflare Tunnel and external health monitors provide independent, non-correlated failure detection boundaries.
- **Polling interval**: Monitors operated on a 5-minute polling interval; exact detection latency was treated as uninformative because events can happen at any offset in the polling cycle.
- **Final service state**: Final verification confirmed full recovery at `2026-11-24T06:38:49+00:00`, with all Compose services healthy and `https://agents.tinyrobotlab.com/health` returning `{"status":"ok"}`.

### Markdown/source fidelity

A future controlled experiment is planned to evaluate character fidelity and delimiter parsing in language model pipelines, specifically addressing edge cases where visual styling or terminal presentation diverges from underlying UTF-8 byte representations (as observed in LANRoster #41).

## Open questions and planned experiments

1. **Cross-provider capacity normalization**: Can provider quota metrics (percentages, fractions, credits) be correlated with objective engineering effort or task complexity without introducing invalid cost models?
2. **Reconciliation frequency**: What causes provider-side non-monotonic quota adjustments (such as observed capacity increases in LANRoster #41 and #224)? How frequently do providers reconcile usage ledgers?
3. **Independent review capacity justification**: When does an additional independent model review provide enough incremental evidence to justify its capacity cost?
4. **Context degradation metrics**: At what turn count or token threshold does multi-turn context degradation begin to degrade code correctness in complex architectural tasks?
5. **Infrastructure validation boundaries**: Determine which behaviors require real infrastructure validation and which remain efficiently covered by deterministic in-memory tests.

## New chronological observations

New detailed observations after the v1 archive boundary are recorded here.

### November 24 to 29, 2026: reconciled observations

Added 2026-12-26 from unpublished working notes written during the period. This
section adds detail that the collaboration sprint section below does not have.
It does not change that section or any entry under Corrections and superseded
statuses.

How to read it:

- **Capacity readings are reported.** They come from the working notes, not
  from v1 or raw provider output kept in this repository.
- **Issue, pull request, and CI outcomes are observed** in the linked GitHub
  records, checked on 2026-12-26. GitHub times are UTC. Section dates are the
  dates used in the notes.
- **Test counts and review verdicts are reported.** Most also appear in the
  linked pull request descriptions. They were not rerun for this entry.
- "Points" means percentage points. Percentages are rounded to two decimals,
  and movements were calculated before rounding.
- A movement is given only between two readings. Where no reset time was
  recorded, the two readings are not confirmed to share one quota window.

#### November 24 to 25: mixed development session

The session covered a routing-classifier experiment, Redis access-control work
for Issue #229, and architecture review. It was not a controlled benchmark, and
before-and-after readings were not taken for every tool.

Gemini 4 Hydrogen in Antigravity, remaining capacity (reported):

| Reading | Weekly | Five-hour |
| :--- | ---: | ---: |
| First | 85% | 40% |
| Second | 83% | 36% |
| Later | 65% | 25% |

- The first two readings differ by 2 points weekly and 4 points five-hour. No
  reset times were recorded with any of the three.
- The first reading is higher than the last #224 weekly reading of 69.97%
  remaining. The notes record no reset between them, so that interval is
  unknown. Do not subtract across it.
- Hydrogen seemed faster than Gemini 3.8 Flash in use, and seemed to draw down
  the shared Gemini allowance faster. This is an impression, not a measurement.

Other tools (reported):

- **Copilot Fusion Standard** stopped at a required architecture checkpoint
  after 24 steps and 2 minutes 50 seconds, with no files changed. It had found
  a dispatch path that prevented proof of the replay inventory assumed by ADR
  0009. No credit reading was taken for this run.
- **Gemini 4 Neon High** reviewed the draft of
  [ADR 0009](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/blob/main/docs/adr/0009-disabled-default-user-write-only-aof-replay-authority.md)
  and returned "acceptable with required revisions". The ADR was revised before
  acceptance and records the same verdict. No capacity reading was taken.
- **Muse** showed 0% of the current window used at the start. No later reading
  was taken, so no usage can be stated.

Local classifier result, published in
[PR #239](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/239): a
small supervised SetFit model scored 32 of 36 (88.9%) on withheld validation
cases. Median decision time was about 0.05 seconds on the CPU of a small x86-64
machine. That record
describes this as a diagnostic result, not production accuracy, and keeps
deterministic routing authoritative.

#### November 24 to 25: Issue #229 implementation, review, and closure

Outcome (observed): Issue
[#229](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/issues/229) closed
2026-11-26T04:56:03Z through
[PR #240](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/240). The
pull request changed 72 files (16,032 additions, 568 deletions). Its main
enforcement commit changed 35 files (9,327 additions, 500 deletions).

Fusion credits (reported):

| Run | Before | After | Movement | Result |
| :--- | ---: | ---: | ---: | :--- |
| Read-only replay-inventory investigation, Fusion Standard | 1,010.0 | 1,024.8 | 14.8 | Narrow ADR clarification required |
| Implementation pass, Fusion Standard with MAI Code 2 Flash | 1,069.8 | 1,074.4 | 4.6 | Substantial progress, not complete |

The credits used before the first run and between the two runs are covered by
U-02. Their cause is still unknown.

Gemini 4 Hydrogen at Medium reasoning, remaining capacity (reported):

| Checkpoint | Weekly | Five-hour | Weekly movement | Five-hour movement |
| :--- | ---: | ---: | ---: | ---: |
| Start | 65.40% | 100% | | |
| Repository-wide validation of review findings | 63.59% | 92.76% | 1.81 | 7.24 |
| Main corrective implementation | 59.60% | 76.77% | 4.00 | 15.99 |
| Narrow truncated-tail policy review | 58.59% | 75.76% | 1.00 | 1.01 |
| First Linux portability correction | 55.65% | 63.99% | 2.94 | 11.77 |
| Replay-seal test correction | 54.81% | 60.61% | 0.84 | 3.37 |
| During CodeQL remediation | 54.30% | 58.57% | 0.51 | 2.04 |

- Weekly movement from first to last reading was 11.11 points. No reset times
  were recorded with these readings.
- The Claude/GPT group stayed at 100% weekly and five-hour throughout.
- Broad implementation and cross-platform debugging moved the meter more than
  the narrow read-only review. Task size and context were not controlled.

Review and CI findings:

- Muse High returned "changes required" after about 6 minutes (reported). It
  found gaps in CI coverage, replay-selector evidence, and exception handling.
  No Muse capacity reading was taken.
- Muse also suggested removing write selectors kept for the disabled default
  Redis user. Validation against the repository and Redis behavior found that
  this could break replay, so the suggestion was rejected (reported). ADR 0009
  is the governing decision.
- The first three commits checked by CI on PR #240 failed "Test and Lint". The
  fourth passed it but still failed CodeQL. The fifth passed both (observed).
  The notes attribute the test failures to Linux file ownership, replay-seal
  inspection, and packaging checks that local macOS runs had not exposed.
- Final reported results: 2,079 default tests passed, 22 live Redis ACL tests
  passed, and 7 live rotation and replay tests passed.

#### November 26 to 28: Issue #34 bounded multi-child delegation

Outcome (observed): accepted
[ADR 0011](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/blob/main/docs/adr/0011-bounded-multi-child-delegation-waves-and-authoritative-barrier-resolution.md)
and four increments were merged. Issue
[#34](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/issues/34) closed
2026-11-28T02:33:22Z.

| Step | Pull request | Merged (UTC) | Independent review (reported) | First CI run (observed) |
| :--- | :--- | :--- | :--- | :--- |
| ADR 0011 | [#245](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/245) | 2026-11-27T06:20:07Z | Gemini 4 Neon High; findings incorporated | Passed |
| Increment 1: contracts and policy | [#246](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/246) | 2026-11-27T07:06:56Z | Reviewed and accepted; reviewer not recorded | Passed |
| Increment 2: wave acceptance | [#247](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/247) | 2026-11-27T08:55:58Z | Gemini 4 Hydrogen High: correction required (five blockers), then approve | Failed, then passed |
| Increment 3: barrier resolution | [#248](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/248) | 2026-11-27T17:24:45Z | Muse Spark 1.3 High: approve; Hydrogen High: approve | Failed, then passed |
| Increment 4: timeout, cancellation, recovery | [#249](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/249) | 2026-11-28T02:33:20Z | Muse High: approve; Fusion: one blocker, then ready to accept | Failed, then passed |

Gemini remaining capacity (reported):

| Checkpoint | Weekly | Five-hour | Resets recorded |
| :--- | ---: | ---: | :--- |
| Increment 2, first retained reading | 84.47% | 71.28% | None |
| Increment 2, later | 75.75% | 38.59% | None |
| Increment 2, later | 73.66% | 29.67% | None |
| Increment 2, last retained reading | 72.75% | 23.29% | None |
| After Increment 3 implementation | 61.17% | 54.92% | Weekly 2026-12-04T00:10:02Z; five-hour 2026-11-27T20:37:07Z |
| After Hydrogen High review of Increment 3 | 59.30% | 45.56% | Unchanged from the previous row |
| Final PR correction, Increment 4 | About 30.18% | Not recorded | None |

- **Increment 2**: 11.73 points weekly and 48.00 points five-hour between the
  first and last retained readings. This covers corrections, review, live Redis
  tests, and CI fixes. No reading was kept from before the work began.
- **Increment 3 implementation**: weekly remaining was 11.58 points lower than
  the last Increment 2 reading. The five-hour window had reset, so its
  five-hour usage is unknown.
- **Hydrogen High review of Increment 3**: 1.87 points weekly and 9.37 points
  five-hour. This is the only pair here confirmed to share both windows.
- **Increment 4 corrections with Gemini 3.8 Flash Medium**: about 0.66 points
  weekly and 2.92 five-hour for client fixes, and about 0.98 weekly and 2.15
  five-hour for a stale test. The notes give these movements without endpoints.
- The first Increment 2 reading is higher than the last #229 reading of 54.30%.
  No reset was recorded between them. Do not subtract across that interval.

Muse used capacity (reported, whole percentages):

| Checkpoint | Current window | Weekly |
| :--- | ---: | ---: |
| After Increment 3 review | 18% | 32% |
| After broad Increment 4 review | 19% | 38% |
| After focused version-2 context check | 25% | 40% |

- The first row was read at 2026-11-27T16:48:02Z. Its window reset was
  2026-11-27T21:29:02Z and its weekly reset 2026-11-30T00:00:00Z. No reset times
  were kept for the other rows, so the current-window values may span a reset
  and should not be subtracted.
- Muse returned no usage data just before the Increment 3 review. The cost of
  that review is therefore unknown. It took 18 minutes 47 seconds, with
  contributor mode off.
- The 6-point weekly change during the Increment 4 review includes other
  activity and cannot be assigned to the review alone.

Fusion credits (reported): 1,074.4 before the whole-issue review, 1,075.0 after
it, and 1,075.6 after the final follow-up, or 1.2 credits in total. For the
follow-up, the account total moved 0.6 while the per-request display showed 0.5.
Both are kept because the displays use different precision.

Review and validation findings:

- Fusion's whole-issue review found that the public resumed-continuation context
  still supported only version 1. The earlier Increment 4 reviews had not
  reported it. Muse confirmed the fix and found two small client defects.
- The three failed CI runs came from missing replay evidence for new key
  families, a test fixture without a continuation version, and a test
  expectation that version-2 state had made stale (reported). Follow-up commits
  passed (observed).
- For one large file, the default Git diff showed 5,475 additions and 2,315
  deletions. A patience diff of the same change showed 3,173 and 13. For large
  embedded-script insertions, check a patience diff before concluding that
  existing code was rewritten.

#### November 27: capacity ledger for the lifecycle validation increments

This ledger covers the first two Issue #250 increments:
[PR #251](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/251), merged
2026-11-28T05:41:22Z, and
[PR #252](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/252), merged
2026-11-28T07:26:39Z. All Gemini rows used Gemini 3.8 Flash Medium (reported).

| Work segment | Weekly remaining | Weekly movement | Five-hour remaining after |
| :--- | ---: | ---: | ---: |
| Start of segment | 30.0% | | 96% |
| Initial investigation | 29.7% | 0.3 | Not recorded |
| Increment 1 design and implementation | 25.3% | 4.4 | 78% |
| Increment 1 cleanup and Redis investigation | 24.4% | 0.9 | 75% |
| Increment 2 design | 23.5% | 0.9 | 71% |
| Increment 2 implementation | 20.3% | 3.2 | 57% |
| Increment 2 correction pass | 19.4% | 0.9 | 53% |
| **Total** | **30.0% to 19.4%** | **10.6** | |

- No reset times were recorded in the ledger. The notes say the five-hour window
  was close to a reset, so its readings are not a task total.
- **Model attribution**: the ledger also labels the roughly 70 points used on
  Issue #34 as Hydrogen High. The detailed notes show Hydrogen at both Medium
  and High, plus Flash Medium corrections. Treat about 70 points as the total
  for the issue, not as the cost of one model or reasoning level. The "about
  100%" starting point is approximate, and the first retained reading was
  84.47%.
- Antigravity reports one shared Gemini pool, so it cannot separate Hydrogen
  from Flash.
- **Muse High** stayed at 41% weekly used across the recorded reviews, while the
  current window went from 1% to 3% used. Whole-percentage readings do not prove
  zero weekly use.
- **Fusion** was not used. The ledger says about one-third of the allowance
  remained. The last reading, 1,075.6 of 1,500 credits, leaves 28.29%. Both are
  kept.

Muse High approved Increment 1 with non-blocking notes. It blocked Increment 2
because incomplete state could be shown as valid, then approved the correction.
PR #252 records the same sequence. The initial implementation had already passed
its focused tests.

#### November 29: Issue #35 specialist-result aggregation

Outcome (observed): accepted
[ADR 0012](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/blob/main/docs/adr/0012-authoritative-multi-child-specialist-result-aggregation.md)
and four increments were merged. Closure is recorded in S-02. The final commits
of all five pull requests passed CI and CodeQL.

| Step | Pull request | Merged (UTC) |
| :--- | :--- | :--- |
| ADR 0012 | [#255](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/255) | 2026-11-29T09:11:31Z |
| Increment 1: contribution contracts | [#256](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/256) | 2026-11-29T19:11:37Z |
| Increment 2: bundle assembly, not yet active | [#257](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/257) | 2026-11-29T21:16:20Z |
| Increment 3: activation and synthesis | [#258](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/258) | 2026-11-29T22:34:34Z |
| Increment 4: test-only acceptance | [#259](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/259) | 2026-11-29T23:33:23Z |

Gemini 3.8 Flash Medium (reported):

- One reconnaissance task moved weekly remaining from 3.13% to about 1.48%, and
  five-hour remaining from 100% to 94.39%. U-01 covers how these weekly readings
  relate to the 2.6% reading. No reset times were recorded.
- The task ran on an outdated checkout at `b5a84fb`, the merge of PR #252. That
  checkout lacked PRs #253 and #254, and the report wrongly said that #254 was
  not merged. The notes attribute the error to the checkout, not to the model's
  reasoning.
- Flash was not used again in this session. The remainder was kept to observe
  what happens at exhaustion. The sprint section records the opposite policy, to
  use the quota until exhausted. Both are kept as dated decisions.

Muse Spark 1.3 High (reported) did the repository validation, drafting,
implementation, and independent reviews, with fresh sessions for review:

- Weekly used: 44%, 45%, 47%, 50%, 52%, 62%, 63%.
- Current window used: 1%, 3%, 8%, 16%, 20%, 50%, 53%.
- Weekly use rose 19 points between the first and last readings. No reset times
  were recorded.
- The five merges span more than 14 hours, longer than one five-hour window. The
  current-window readings cannot be treated as one window's usage.
- The largest rise came during Increment 3, which changed the most production
  behavior.
- Contributor mode was off at first and turned on later. There was no controlled
  comparison, so its effect is unknown.

Validation and acceptance:

- PR #259 reports 28 of 28 new acceptance tests passing and a full run of 2,418
  passed, 1 skipped, and 124 deselected. Four network tests could not run in the
  Muse sandbox.
- Live Redis and ACL validation was not available in that environment, and the
  acceptance evidence did not claim it.
- The final Muse High review returned "approve with non-blocking notes" and no
  blockers. The notes describe a separate human gate for each increment
  (reported). ADR 0012 records human acceptance of the architecture (observed).
- Reviews found problems that passing tests had missed. Examples are oversized
  bundle limits, identity fields allowed inside free-form sources, and missing
  tests for state changes during assembly.

#### Interim statuses superseded within this period

| Interim status in the notes | Superseded by |
| :--- | :--- |
| Issue #229 implementation pass "not final completion" | PR #240 merged 2026-11-26T04:56:01Z |
| Issue #34 Increment 3 uncommitted, awaiting review and acceptance | PR #248 merged 2026-11-27T17:24:45Z |
| Timeout, cancellation, and recovery left for Increment 4 | PR #249 merged 2026-11-28T02:33:20Z |
| Issue #35 bundle delivery present but not active | PR #258 merged 2026-11-29T22:34:34Z |

#### Lessons from this period

These are inferred from uncontrolled work. They do not rank providers.

- **Check the checkout first.** Before repository-grounded work on another
  machine, confirm that local `main` matches `origin/main`. Capable reasoning on
  outdated files still gives wrong answers.
- **Validate review findings too.** Independent review found real defects, but
  one suggestion on Issue #229 would have weakened replay safety.
- **Use different reviewers for different scopes.** The whole-issue review found
  a gap between increments that increment-level reviews had not reported.
- **Treat local success as partial evidence.** Linux CI exposed failures that
  macOS runs had hidden.
- **Keep prompts narrow once the architecture is settled.** Narrow reviews and
  corrections moved the meter less than broad passes in these notes.
- **Record the reset time with every reading.** Most movements above cannot be
  confirmed within one window because it is missing. Also record the tool,
  model, reasoning level, task scope, elapsed time, and outcome.

Open comparisons suggested by this period, none started: contributor mode on
and off for the same task, and Muse Medium, High, and xhigh on one fixed review.

### December 5, 2026: Issue #280 capacity and outcome

Added 2026-12-26 from unpublished working notes. This entry covers capacity
readings for Increments 5 and 6 of Tiny Agent Lab
[Issue #280](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/issues/280),
and the final outcome of the issue. The work kept the index of claimable tasks
consistent with authoritative task state.

**December coverage is incomplete.** This entry is not a December total. Other
December work and readings are not included here.

How to read it:

- **Reported**: capacity readings, reset times, and tool verdicts from the
  working notes. No raw provider output is kept in this repository.
- **Observed**: issue, pull request, commit, and release records on GitHub,
  checked on 2026-12-26. Test counts in those records are the maintainer's
  statements and were not rerun.
- **Calculated**: differences between two reported readings, kept in separate
  tables. "Points" means percentage points.
- **Unknown**: not recorded, and not estimated.
- All times are UTC.

#### Gemini 4 Hydrogen High, Increment 6

Remaining capacity (reported). Each reading ends one step and starts the next:

| Checkpoint | Weekly remaining | Five-hour remaining |
| :--- | ---: | ---: |
| Before reconnaissance | 71.17288112640381% | 62.04926371574402% |
| After reconnaissance | 66.46800041198730% | 45.229747891426086% |
| After guard implementation | 63.46799731254578% | 33.278852701187134% |
| After closure tests | 58.56573581695557% | 12.827813625335693% |

- Reset times recorded with all four readings (reported): weekly
  2026-12-10T00:08:21Z, five-hour 2026-12-05T09:14:41Z.
- The time of each reading is unknown.

Movement (calculated). Both reset times are the same at every checkpoint:

| Step | Weekly points | Five-hour points |
| :--- | ---: | ---: |
| Reconnaissance | 4.70 | 16.82 |
| Guard implementation | 3.00 | 11.95 |
| Closure tests | 4.90 | 20.45 |
| All three steps | 12.61 | 49.22 |

- Movements were calculated at full precision and then rounded.
- Antigravity reports one shared Gemini pool. These are pool movements during
  the work, not a proven cost of one model or task.
- **Conflicting weekly reset times:** the Issue #34 readings above recorded a
  weekly reset of 2026-12-04T00:10:02Z. The readings here recorded
  2026-12-10T00:08:21Z. Both are kept as reported. The reason for the
  difference is unknown, and nothing is subtracted between the two sets.

#### Muse XHigh, independent reviews

Used capacity (reported, whole percentages):

| Review | Provider time | Current window used | Weekly used |
| :--- | :--- | ---: | ---: |
| Increment 5, before | 2026-12-05T06:27:25Z | 1% | 16% |
| Increment 5, after | 2026-12-05T06:34:20Z | 1% | 16% |
| Increment 6, before | 2026-12-05T07:38:26Z | 1% | 16% |
| Increment 6, after | 2026-12-05T07:48:35Z | 2% | 16% |

- Reset times recorded with all four readings (reported): current window
  2026-12-05T08:31:31Z, weekly 2026-12-07T00:00:00Z.
- Muse-reported work time: 5 minutes 21 seconds for Increment 5, and 8 minutes
  26 seconds for Increment 6.

Displayed movement (calculated):

| Review | Current-window points | Weekly points |
| :--- | ---: | ---: |
| Increment 5 | 0 | 0 |
| Increment 6 | 1 | 0 |

- Muse reports whole percentages. An unchanged reading does not prove zero use,
  and a one-point change does not measure the exact amount used.

#### Copilot Fusion, Increment 5

Account credits used in one monthly cycle (reported):

| Checkpoint | Credits used |
| :--- | ---: |
| Before Increment 5 | 359.3 |
| After the first, incomplete pass | 367.5 |
| After the continuation | 485.3 |

Movement (calculated):

| Segment | Credits |
| :--- | ---: |
| First pass | 8.2 |
| Continuation | 117.8 |
| Observed segment | 126.0 |

- The 126.0 credits are **account movement** between readings. They are not
  proven billing for any prompt or session.
- The times of these readings are unknown. The notes place all three after the
  November 30 monthly reset, so they are not compared with earlier credit
  readings.

#### Outcome

Observed on GitHub:

| Event | Time (UTC) | Record |
| :--- | :--- | :--- |
| Increment 5 accepted by the maintainer | 2026-12-05T06:37:33Z | [Acceptance comment](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/issues/280#issuecomment-7433490320) |
| Increment 6 accepted by the maintainer | 2026-12-05T07:59:01Z | [Acceptance comment](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/issues/280#issuecomment-7434535464) |
| All seven increments merged | 2026-12-06T03:56:34Z | [PR #288](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/288) |
| Issue #280 closed as completed | 2026-12-06T03:56:35Z | [Issue #280](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/issues/280) |
| v0.6.0 released | 2026-12-06T07:50:08Z | [Release](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/releases/tag/v0.6.0) |

- CI and CodeQL passed on the final pull request commit.
- Both acceptance comments record a Muse XHigh verdict of "approve with
  non-blocking findings".
- Muse could not rerun the Docker-backed tests for Increment 6. It reviewed the
  test code and reran the replay and static checks.
- PR #288 states that its default test suite had 3,142 passed, 1 skipped, and
  277 deselected.
- PR #288 states that Claude Code Opus 5.5 Medium implemented Increment 7, the
  final increment. Its capacity use is unknown.
- [Issue #281](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/issues/281),
  which covers runtime activation of this index, was still open when checked.

#### Interim statuses and conclusions superseded

| Interim record in the notes | Superseded by |
| :--- | :--- |
| Fusion's first Increment 5 pass reported the work complete | Repository inspection found missing changes and tests; a continuation followed (reported) |
| Fusion ended Increment 5 as "not ready" because one standalone encoding test was missing | Muse judged the existing real-Redis tests sufficient, and the maintainer accepted the increment on 2026-12-05 (observed) |
| Issue #280 open, nothing pushed, no pull request | PR #288 merged and the issue closed on 2026-12-06 (observed) |
| Increment 7 still required before v0.6.0 | Increment 7 merged in PR #288, and v0.6.0 released on 2026-12-06 (observed) |

Gemini points, Muse points, and Fusion credits are different units and cover
different work. This entry does not rank the tools.

### December 6 to 26, 2026: capacity readings and coverage gaps

Added 2026-12-26 from unpublished working notes. This entry adds 13 dated
records, D01 to D13. It does not repeat or change the December 5 entry above.

**December coverage is still incomplete.** No readings were found for December
16 to 20 or December 22 to 25. Nothing is estimated for those dates.

How to read it:

- **Reported**: readings, reset times, and tool names from the working notes.
  D01 to D12 were matched to command output pasted into chats at the time. D13
  is a reported outcome with no raw quota record.
- **Observed**: pull request records on GitHub, checked on 2026-12-26.
- **Calculated**: differences between two reported readings, kept in a separate
  table. "Points" means percentage points.
- **Inferred**: the lessons at the end.
- **Unknown**: not recorded, and not estimated.
- Dates are conversation dates, not measurement times. Only D12 has a provider
  time. Reset times are UTC.
- Task descriptions are generalized.

#### December 6 to 15: Gemini shared pool

Remaining capacity, as reported fractions where 1 means 100%:

| ID | Date | Weekly remaining | Five-hour remaining | Five-hour reset |
| :--- | :--- | ---: | ---: | :--- |
| D01 | December 6 | 0.9743909239768982 | 0.9275638461112976 | 2026-12-06T13:39:42Z |
| D02 | December 9 or 10 | 0.9356493353843689 | 1.0 | 2026-12-10T07:20:49Z |
| D03 | December 9 or 10 | 0.9188035726547241 | 0.9326171875 | 2026-12-10T07:22:03Z |
| D04 | December 9 or 10 | 0.8787702918052673 | 0.8075962662696838 | 2026-12-10T07:22:03Z |
| D05 | December 9 or 10 | 0.8053034543991089 | 0.51372891664505 | 2026-12-10T07:22:03Z |
| D06 | December 10 | 0.680669903755188 | 1.0 | 2026-12-10T12:22:03Z |
| D07 | December 10 | 0.651619553565979 | 0.8505537509918213 | 2026-12-10T12:22:03Z |
| D08 | December 12 | 0.11150063574314117 | 0.5212624073028564 | 2026-12-12T05:54:54Z |
| D09 | December 15 | 0.9434274435043335 | 0.7951307892799377 | 2026-12-15T11:10:45Z |

- Weekly reset (reported): 2026-12-13T08:39:42Z for D01 to D08, and
  2026-12-21T04:43:28Z for D09.
- The notes name Hydrogen as the model in use for D02 to D09. D01 names only the
  Gemini group.
- **Conflicting weekly reset times:** the December 5 entry recorded a weekly
  reset of 2026-12-10T00:08:21Z. D01 to D08 recorded 2026-12-13T08:39:42Z. Both
  are kept as reported. The reason for the difference is unknown.

#### December 21: Gemini shared pool, before and after one review

Remaining capacity, as reported fractions:

| ID | Checkpoint | Weekly remaining | Five-hour remaining | Five-hour reset |
| :--- | :--- | ---: | ---: | :--- |
| D10 | Before a Hydrogen review | 1.0 | 1.0 | 2026-12-21T12:17:01Z |
| D11 | After the review | 0.9799666404724121 | 0.9498666524887085 | 2026-12-21T12:17:48Z |

- Weekly reset (reported): 2026-12-28T04:43:28Z for both.
- The five-hour reset times differ by 47 seconds, so no five-hour movement is
  calculated.

#### Calculated Gemini movements

Each window is compared only where its own recorded reset time is the same:

| Interval | Weekly points | Five-hour points |
| :--- | ---: | ---: |
| D01 to D02 | 3.87 | Not calculated |
| D02 to D03 | 1.68 | Not calculated |
| D03 to D04 | 4.00 | 12.50 |
| D04 to D05 | 7.35 | 29.39 |
| D05 to D06 | 12.46 | Not calculated |
| D06 to D07 | 2.91 | 14.94 |
| D07 to D08 | 54.01 | Not calculated |
| D08 to D09 | Not calculated | Not calculated |
| D09 to D10 | Not calculated | Not calculated |
| D10 to D11 | 2.00 | Not calculated |

- Movements were calculated at full precision and then rounded.
- Antigravity reports one shared Gemini pool. These are pool movements, not
  proven costs of one model or task.
- No readings were kept between D07 and D08. The work behind that 54.01-point
  movement is unknown.

#### December 26: Muse and Gemini Helium

Muse used capacity (reported, whole percentages):

| ID | Provider time | Current window used | Weekly used | Current-window reset | Weekly reset |
| :--- | :--- | ---: | ---: | :--- | :--- |
| D12 | 2026-12-26T08:12:19Z | 1% | 4% | 2026-12-26T11:41:17Z | 2026-12-28T00:00:00Z |

- The notes also say that weekly use rose from 3% to 4% across four background
  review passes. The model was not fixed for those passes, and the 3% reading
  has no recorded reset time. This is one total, not four measurements.

Gemini Helium High pilot review, D13 (reported outcome):

| Item | Reported value |
| :--- | :--- |
| Five-hour remaining, before and after | 100% and 99% |
| Weekly remaining | Unknown |
| Reset times | Unknown |
| Elapsed time | 74.8 seconds |
| Tokens | 42,047 |
| File reads | 5 |
| Retries | None |
| Result | Four non-blocking risks; no new confirmed defect |

- The model name came from the client and was not confirmed by the server.
- No movement is calculated, because no reset times were recorded.

#### Related engineering outcomes

Observed in Tiny Agent Lab pull requests. The review verdicts are the pull
request authors' statements. **None of these is matched to a reading above.**

| Pull request | Merged (UTC) | Independent review recorded there |
| :--- | :--- | :--- |
| [#328](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/328) | 2026-12-21T05:53:32Z | Muse Spark 1.3 XHigh: approve with non-blocking findings; one requested correction included |
| [#344](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/344) | 2026-12-26T07:10:39Z | Muse XHigh, on the design and each increment: approve with non-blocking findings |
| [#346](https://github.com/Tiny-Robot-Lab/autonomous-agent-lab/pull/346) | 2026-12-27T01:54:30Z | Gemini Helium High: revise the proposal, then approve the final change with non-blocking findings |

The #346 record lists different findings from the D13 pilot, so the two are not
treated as the same review.

#### Coverage and gaps

| Dates | Coverage |
| :--- | :--- |
| December 6 to 15 | Gemini readings on some dates only; no Muse readings |
| December 16 to 20 | No readings found |
| December 21 | One Gemini pair |
| December 22 to 25 | No readings found |
| December 26 | One Muse reading and one reported Helium outcome |

No Claude Code or Copilot Fusion readings were found for December 6 to 26. That
does not mean those tools were unused.

#### Lessons from these records

These are inferred from uncontrolled work. They do not rank providers.

- **Compare reset times before subtracting.** Readings in one conversation had
  different five-hour reset times, by 74 seconds for D02 and D03 and by 47
  seconds for D10 and D11.
- **Check each window separately.** Two readings can share a weekly reset but
  not a five-hour reset.
- **Do not turn pool movement into model cost.** A shared pool does not show
  which model or task used it. A client-reported model name is also weaker
  evidence than one confirmed by the server.
- **Judge a review by its findings, not its quota movement.** The pull requests
  above record corrections and accepted changes. The capacity readings show
  neither.
- **Take readings often enough to explain them.** The largest movement here fell
  in an interval with no readings, so it cannot be explained.

## Archive and provenance

- **Authoritative archive**: `AI-DEVELOPMENT-CAPACITY-RESEARCH-NOTEBOOK.md` (v1) remains the permanent, immutable, byte-for-byte authoritative chronological ledger of raw capacity measurements and task notes.
- **Working synthesis**: `AI-DEVELOPMENT-CAPACITY-RESEARCH-NOTEBOOK-v2.md` (v2) provides a consolidated synthesis of completed tasks, durable findings, and forward-looking observations.
- **Contract separation**: Capacity Observation v1 (`docs/contracts/CAPACITY-OBSERVATION-v1.md`) is a formal software data contract and remains completely separate from this research notebook.
- **Conflict resolution**: If any statement or summary in v2 appears to conflict with raw historical checkpoints, inspect v1 before altering any conclusion.
- **No historical rewriting**: Historical observations and raw provider metrics must never be rewritten or retroactively adjusted.

### Multi-agent collaboration sprint and provider-capacity observation

Period:
- 2026-11-24 through 2026-11-28

Projects:
- Tiny Agent Lab
- Tiny Capacity Lab observational evidence

Primary engineering objective:
- Complete and validate the bounded multi-child collaboration lifecycle for
  Tiny Agent Lab v0.6.0.
- Exercise the assembled system rather than relying only on focused contracts,
  in-memory tests, Redis/Lua tests, CI, and architecture review.

#### Delivered collaboration work

Issue #34:
- Bounded multi-child delegation waves completed and accepted.
- Exact-rational WAIT_ALL and PARTIAL barrier behavior completed.
- Authoritative barrier resolution, timeout, cancellation, execution expiry,
  recovery, residual closure, and parent resumability completed.
- Issue #34 closed after Increment 4 and complete implementation acceptance.

Issue #250 validation sequence:
- PR #251:
  - normal Research runtime creates one immutable three-child Analysis wave;
  - Analysis children are independently claimable and executable;
  - WAIT_ALL reaches authoritative SATISFIED;
  - Research resumes through continuation version 2;
  - resumed Research remains lifecycle-only;
  - no Issue #35 aggregation, ranking, attribution, or synthesis.
- PR #252:
  - Prototype Console gained an authoritative collaboration read projection;
  - parent, children, barrier policy, child states, wave resolution, residual
    closure, and parent completion became human-visible.
- PR #253:
  - Compose now passes the Research delegation mode;
  - local authenticated-runtime credential bootstrap added;
  - production root-authority ingestion aligned with the accepted wave policy;
  - claim-time and delegation-time v1/v2 compatibility aligned;
  - stale exact-bounds tests corrected.
- PR #254:
  - deterministic adverse-lifecycle E2E scenarios added:
    - PARTIAL 2/3 satisfaction and residual closure;
    - canonical failed child under WAIT_ALL;
    - acknowledged execution expiry to recovery_required;
    - authorized restore_claimable recovery and epoch-2 reclaim;
    - wave timeout and residual closure.

Human acceptance:
- WAIT_ALL scenario observed through the real Prototype Console:
  - three Analysis children completed;
  - WAIT_ALL;
  - SATISFIED;
  - Research parent completed.
- PARTIAL scenario observed through the real Prototype Console:
  - two Analysis children completed;
  - one child displayed as RESIDUAL CLOSED;
  - PARTIAL;
  - SATISFIED;
  - Research parent completed.
- Issue #35 aggregation boundary remained explicitly visible in the final
  lifecycle acknowledgment.

Portability evidence:
- Happy-path acceptance was completed on the Mac.
- PARTIAL/residual acceptance was completed on the PC.
- The PC generated its own git-ignored runtime and Redis credentials.
- No secrets were copied between machines.
- Main synchronized cleanly through GitHub between Mac and PC.

Final repository outcome:
- Issue #33 parent tracker reconciled and closed after #219 through #224 were
  confirmed closed.
- Issue #38 reconciled as completed by the newer validation sequence.
- Issue #37 narrowed to post-#35 display of structured specialist
  contributions.
  *Status update 2026-12-26: closed; see S-04.*
- Issue #250 updated with final evidence and closed.
- Issue #35 is now the next substantive v0.6.0 capability.
  *Status update 2026-12-26: closed; see S-02.*
- Issue #36 remains the later observational tracing capability.
  *Status update 2026-12-26: closed; see S-03.*

#### Integration findings

The real assembled-system exercise found gaps that earlier focused validation
had not exposed:

1. Compose did not pass the Research collaboration mode.
2. Local authenticated-claim execution lacked a reproducible credential
   bootstrap.
3. Preserved Redis AOF state could not replay under the current ACL policy.
4. The replay-integrity health gate correctly refused to report Redis healthy.
5. Existing local environment settings initially selected Tavily and
   Cloudflare rather than the intended stub providers.
6. Normal root-task ingestion still created a v1 authority incompatible with a
   three-child wave.
7. The earlier E2E fixture had masked that defect by manually replacing the
   production-created authority.
8. Claim persistence and delegation acceptance had drifted in their v1/v2
   compatibility behavior.
9. Full CI found stale pre-v2 assumptions not reached by the focused suites.
10. Live Redis execution continued to provide evidence not available from
    in-memory implementations alone.

Engineering principle reinforced:
- The pipeline does not end at a green check.
- Agent completion reports are claims to verify, not proof.
- Human acceptance and real integration testing uncover different classes of
  defects than unit, contract, and CI validation.
- Every issue should leave the development system slightly better at choosing,
  building, verifying, and explaining the next issue.

#### Antigravity capacity observations

Primary Antigravity models during this period:
- Gemini 4 Hydrogen High for selected deep architecture/review work.
- Gemini 3.8 Flash Medium/High for bounded planning, implementation, and
  correction work.

Hydrogen observation:
- Approximately 70% of the Gemini weekly allowance was consumed during the
  intensive Issue #34 work over roughly two days.
- Hydrogen appeared materially more quota-expensive than earlier Flash work.
- Decision:
  - avoid Hydrogen for the remainder of the weekly window;
  - use Gemini 3.8 Flash for routine and bounded implementation;
  - reserve deeper models for architecture decisions where the added reasoning
    value justifies the cost.

Late-window checkpoints:
- Gemini weekly remaining: approximately 12% before the live 409 investigation.
- Gemini weekly remaining: approximately 7% after the Fix A+ implementation.
- Gemini weekly remaining: approximately 6% after the compatibility correction.
- Gemini weekly remaining: approximately 5% before the Issue #250 Increment 3
  read-only plan.
- Gemini weekly remaining: approximately 3% after Increment 3A implementation.
- Final observed Gemini weekly remaining: approximately 2.6%.
  *Note 2026-12-26: other readings exist and their order is unknown; see U-01.*
- Gemini five-hour capacity remained materially higher than the weekly bucket,
  showing that the weekly allowance became the governing constraint.

Third-party Antigravity bucket:
- Claude/GPT weekly remaining stayed at 100%.
- Claude/GPT five-hour remaining stayed at 100%.
- No third-party Antigravity model consumption was observed during this sprint.

Operational decision:
- Treat weekly quota as a hard development-capacity constraint.
- Continue useful work until the quota is exhausted rather than preserving a
  small unusable remainder.
- If Gemini capacity exhausts:
  - preserve the current working tree;
  - transfer the exact unfinished scope to Muse;
  - do not restart repository archaeology from the beginning.
- For the six days until reset, prefer Gemini 3.8 Flash over Hydrogen.
- Ignore Claude models for Tiny Robot Lab work for the next five months unless
  explicitly reconsidered.

Promotional-plan question:
- Current Google AI / Antigravity access is provided through a six-month
  Verizon promotion.
- It remains unverified whether the promotional entitlement permits buying
  additional AI credits for Antigravity overage.
- Planned observation:
  - allow the Gemini weekly bucket to reach exhaustion;
  - inspect the actual account UI for top-up or overage options;
  - do not infer promotional-plan behavior from ordinary paid-plan guidance.

#### Muse capacity and outcome observations

Muse configuration:
- Muse Code High Usage.
- muse-spark-1.3 High for independent review and bounded correction.
- Contributor mode used for repository work intended for GitHub and containing
  no private or secret data.

Observed Muse checkpoints:
- Weekly usage remained approximately 42% to 43% during the late collaboration
  sprint.
- Short-window usage commonly remained around 0% to 2% for focused reviews.
- Multiple reviews completed with very small displayed movement.

Muse work performed:
- Independent review of the production wave HTTP 409 diagnosis.
- Review identified that changing root ingestion alone would break
  single-child delegation.
- Recommended the paired Fix A+:
  - v2 root baseline for new roots;
  - dual-version tolerance in the single-child authority gate.
- Independent implementation review approved Fix A+ with non-blocking notes.
- CI-failure diagnosis found a real claim-time/delegation-time compatibility
  mismatch rather than merely stale tests.
- Exact-bounds failure diagnosis found one stale pre-v2 test case.
- Independent review of Issue #250 Increment 3A approved all four adverse
  lifecycle scenarios with no blockers.

Tool-selection observation:
- Muse delivered strong adversarial review value per displayed quota movement.
- Muse was especially effective for:
  - read-only architecture validation;
  - code/Lua authority review;
  - compatibility analysis;
  - identifying inconsistencies between test doubles and production;
  - bounded corrections after CI findings.
- Contributor mode is appropriate only when repository content is intended for
  contribution and no private data, secrets, or local-only material is in
  scope.

#### Comparative workflow observations

Flash:
- Effective for repository inspection, bounded implementation, and focused
  correction.
- Increment 3A was completed with low remaining weekly capacity.
- A clear capacity-exhaustion handoff protocol reduced the risk of losing work.

Hydrogen:
- Useful for deep architecture/reasoning.
- Too expensive for routine work under the observed weekly quota.

Muse:
- Strong independent reviewer and viable implementation fallback.
- Displayed capacity movement was much smaller than Gemini for several focused
  reviews.
- Separate provider accounting preserved optionality when Gemini approached
  exhaustion.

Fusion:
- Monthly reset remained available as a separate future capacity pool.
- GitHub Copilot code review was deliberately avoided because prior use
  coincided with a large Copilot Pro credit increase.
- Prefer bounded local reviews unless GitHub Copilot review is explicitly
  justified.

Human role:
- Human review selected architecture, scope, exception handling, release
  evidence, and acceptance boundaries.
- Human testing found production defects after extensive automated success.
- Human observation prevented:
  - premature acceptance of a green test suite;
  - unsafe broad fixes;
  - accidental external-provider use;
  - misleading issue dependencies;
  - duplicated roadmap scope.

#### Tiny Capacity Lab candidate experiments parked during the sprint

1. Google Apps Script:
- Potential Gmail notification normalization.
- Potential Google Sheets-backed observation collection.
- Potential lightweight webhook or Google-side automation bridge.
- Must remain observational or integrative, not authoritative.

2. Cloudflare Vectorize / Search for Agents:
- Evaluate candidate retrieval over public Tiny Robot Lab documentation.
- Source documents and provenance remain authoritative.
- Vector similarity is candidate retrieval only, never truth, permissions, or
  task state.

3. GCP Free Tier / home-core-dev:
- Leading candidate for a persistent pre-production environment.
- Candidate services include:
  - one e2-micro VM;
  - Cloud Run;
  - Cloud Run functions;
  - Firestore;
  - Cloud Storage;
  - BigQuery;
  - Cloud Build and Artifact Registry;
  - Secret Manager;
  - Pub/Sub;
  - Cloud Logging and Monitoring.
- Required controls:
  - billing account alerts and low thresholds;
  - free-tier-eligible region and disk type;
  - strict network-egress awareness;
  - no accidental NAT, load balancer, paid image, or oversized disk;
  - explicit resource teardown and image retention policy.
- Evaluate actual Tiny Agent Lab memory, CPU, swap, disk, restart/replay, and
  task-latency behavior rather than assuming an e2-micro is sufficient.

4. AWS and Azure comparison:
- Compare temporary free/credit VM options with the GCP always-free candidate.
- Evaluate on actual cost guardrails, persistence, Docker usability, network
  limits, monitoring, and ease of preventing accidental charges.

5. SAP BTP interoperability:
- Future governed experiment through an open external-tool boundary.
- Keep Tiny Agent Lab SAP-independent.
- Use BTP only as an experimental external capability.
- Validate free-tier/trial service limits before selecting a scenario.

6. Local model experiment:
- After Tiny Agent Lab v0.6.0, evaluate PrismML Ternary Bonsai 2.5 27B as a
  local agentic coding and private-knowledge specialist.
- Compare against cloud tools on bounded real Tiny Robot Lab tasks.
- Measure quality, tool use, time, quota, local resource use, and human
  acceptance.

#### Practical conclusion

The nominal 80% Tiny Agent Lab / 20% Tiny Capacity Lab allocation was not
followed as a strict daily accounting rule during the collaboration sprint.

However, the sprint generated substantial Tiny Capacity Lab evidence:

- provider quota movement;
- reset-window behavior;
- model/tool-routing decisions;
- quality-per-capacity observations;
- cross-provider fallback strategy;
- human correction value;
- integration-test value;
- portability evidence across Mac and PC;
- future cloud-cost and infrastructure experiments.

Do not attempt to repay skipped Tiny Capacity Lab time by mechanically working
120% to 140%.

Instead:
- use the next dedicated Tiny Capacity Lab session to normalize and harvest
  the accumulated evidence;
- update the research notebook and structured observations;
- select one small experiment, likely Google Apps Script observation
  collection or the GCP home-core-dev feasibility spike;
- keep Tiny Agent Lab #35 architecture work separate from the Tiny Capacity
  Lab session.
