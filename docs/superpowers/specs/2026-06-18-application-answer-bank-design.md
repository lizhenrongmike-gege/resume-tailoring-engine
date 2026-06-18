# Application Answer Bank Design

**Date:** 2026-06-18
**Status:** Approved

## Goal

Create a reusable narrative data layer for free-form job-application answers. The
bank will store verified project stories, stable workflow and motivation chunks,
question assembly skeletons, and clearly marked human-owned stubs.

The bank complements `career_ledger.yaml`: the ledger remains the source of truth
for factual resume atoms, while the new bank organizes those facts into prose
atoms suitable for application questions.

## Scope

Create `application_bank/` with:

- `README.md`
- `narrative_bank.yaml`
- `workflow_narrative.yaml`
- `motivation_blocks.yaml`
- `question_archetypes.yaml`
- `rubric.yaml`
- `behavioral_bank.yaml`

Do not create `assemble.py` in this phase. Do not modify the existing
`answer-questions` skill, resume files, or `career_ledger.yaml`.

## Project Briefs

Populate exactly six briefs:

1. `resume_engine`
2. `networking_pipeline`
3. `ecloud_extraction`
4. `autismgpt_growth`
5. `marketplace_roi`
6. `ant_risk_analysis`

NuOnc is excluded because genuine technical agent work is not confirmed.
ModyLife is excluded entirely at the owner's direction; no gated brief or stub
will be created.

## Data Rules

Every brief must include:

- `id`
- `title`
- `track`
- `ledger_refs`
- `one_liner`
- `user_and_problem`
- `why_i_built_it`
- two to four `architecture_decisions`
- one or more `scale_failure_modes`
- `the_one_metric`
- `proof_keywords`
- `retrieval_tags`
- `reframe_ceiling`
- `usage`

All factual claims must trace to the referenced ledger achievements, their
project-level `plausibility_ceiling`, or their achievement-level
`reframe_ceiling`.

Fields reasoned from the verified architecture rather than copied from the
ledger must carry `_status: draft_needs_confirmation`. This applies especially
to inferred agency narratives, architectural tradeoffs, failure modes, workflow
practice claims, and generic motivation statements.

The brief-level `reframe_ceiling` will consolidate the source project's
plausibility ceiling and relevant achievement ceilings without weakening any
restriction.

## Stable Narratives

`workflow_narrative.yaml` will contain composable chunks for AI-assisted coding:

- stack and iteration loop
- trust boundaries
- a review anecdote stub
- a reusable practice
- cost discipline

The review anecdote remains human-owned and uses explicit TODO values plus
`_status: draft_needs_confirmation`.

`motivation_blocks.yaml` will contain draft generic blocks for ownership,
trajectory, availability, and a company-tailored template. Since these are not
ledger facts, populated generic blocks will be marked
`draft_needs_confirmation`. `per_company` remains an empty human-owned list.

## Assembly Metadata

`question_archetypes.yaml` will define the three requested archetypes:

- `project_deep_dive`
- `ai_coding_workflow`
- `founder_motivation`

Each archetype will specify trigger phrases, rubric axes, word limits, ordered
field pulls, and its source bank. Selection remains declarative; no executable
retrieval code is part of this phase.

## Human-Owned Stubs

`rubric.yaml` will scaffold the seven evaluation axes with `TODO` weights and
notes. It will not contain scoring guidance.

`behavioral_bank.yaml` will seed six common behavioral patterns with empty STAR
content. `source_brief` values will remain TODO rather than implying an
unverified story match.

## Reconciliation Flags

The README build report will record:

1. NuOnc appears in ledger/resume material even though genuine technical agent
   work is unconfirmed. No brief is created and no source file is changed.
2. The networking pipeline ledger describes an earlier provider-heavy
   architecture. The current four-stage deterministic architecture is not
   silently asserted. The brief remains bounded to ledger facts and includes a
   human TODO to reconcile the architecture.

## Validation

Validation will:

- parse every YAML file with `yaml.safe_load`
- assert exactly six brief IDs and no NuOnc or ModyLife brief
- assert required fields on every brief
- assert every `ledger_ref` exists in `career_ledger.yaml`
- assert all three archetypes exist
- assert required TODO stubs remain
- scan for the two reconciliation flags in `README.md`

The final build report will identify populated briefs, inferred fields, retained
stubs, validation results, and reconciliation flags.
