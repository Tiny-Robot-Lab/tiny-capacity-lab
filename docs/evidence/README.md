# Evidence

This directory contains research and provider evidence for Tiny Capacity Lab.
The repository is public, so everything committed here is published.

## Research notebook

### Current public notebook

`AI-DEVELOPMENT-CAPACITY-RESEARCH-NOTEBOOK-v2.md`

Use this file for approved new research observations, consolidated findings,
accepted operating policies, and current experiment ideas.

Reconciliation is not complete. Some later observations have not yet been
reviewed or added, so a missing entry does not mean that nothing was observed.

### Historical archive

`AI-DEVELOPMENT-CAPACITY-RESEARCH-NOTEBOOK.md`

Frozen raw historical notebook.

Preserve this file as the chronological evidence archive. Do not append new
routine observations or rewrite historical measurements. When a consolidated
v2 statement needs historical verification, consult this archive.

## Experiment 0001 evidence

`EXPERIMENT-0001-antigravity-schema.md`

Provider-specific Antigravity schema evidence supporting Experiment 0001.

`EXPERIMENT-0001-muse-schema.md`

Provider-specific Muse schema evidence supporting Experiment 0001.

The experiment definition is maintained separately at:

`../experiments/EXPERIMENT-0001.md`

The formal software observation contract is maintained separately at:

`../contracts/CAPACITY-OBSERVATION-v1.md`

## Experiment 0005 evidence

`EXPERIMENT-0005-step1-verification.md`

Verification record for the Step 1 handoff contract and ledger. It uses synthetic data
only.

## Evidence rule

Evidence documents record observations and research findings. They do not
become authoritative software contracts merely because they are stored here.

## Publication rule

Publish only sanitized observations and findings. The human maintainer must
approve the exact public diff before it is committed.

Each new entry must give:

- the date of the observation, and the date added if that is later;
- the source, described without private paths or account details;
- a classification for each claim: observed, reported, inferred, or unknown;
- known uncertainty, including missing readings and quota resets.

Keep conflicting observations side by side rather than silently choosing one.

## Private evidence

Never commit raw evidence. Keep it outside the repository or in an ignored
local path such as `data/`. This includes:

- raw provider output, session exports, prompts, and unredacted transcripts;
- credentials, tokens, account identifiers, and personal information;
- private filesystem paths and sensitive operational records.

A public entry may say that private evidence exists, but must not include its
contents or location. Ignore rules help prevent accidental commits; they do
not replace human review.
