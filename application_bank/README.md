# Application Answer Bank

## Purpose

This directory is the narrative-layer twin of `career_ledger.yaml`. The ledger
remains the factual source of truth; the bank stores reusable prose atoms and
declarative assembly metadata for application answers.

## How To Use

1. Classify the question using `question_archetypes.yaml`.
2. Select a project brief by track and retrieval-tag overlap with the job
   description.
3. Pull only the fields and ordered skeleton specified by the selected
   archetype.
4. Use the model only for the final tailoring pass against the job description.
5. Enforce the length norm now. Treat rubric scoring and guidance as manual and
   incomplete until a human fills `rubric.yaml`.
6. Require mandatory human factual review before submission.

Answers must never auto-ship or auto-send. They are drafts until a human has
verified every fact, inference, metric, and claim against the source material.

## File Map

- `README.md`: operating guide, build status, and build report.
- `narrative_bank.yaml`: six ledger-grounded project briefs and retrieval
  metadata.
- `workflow_narrative.yaml`: reusable AI-assisted development workflow chunks
  plus a human-owned anecdote stub.
- `motivation_blocks.yaml`: generic motivation drafts, availability
  placeholders, and an empty company-specific list.
- `question_archetypes.yaml`: question classification, field-pull skeletons,
  rubric axes, and length norms.
- `rubric.yaml`: unfilled evaluation-axis scaffold.
- `behavioral_bank.yaml`: six unfilled behavioral STAR records.

`assemble.py` is deferred to phase 2 and does not exist now. The existing
`answer-questions` integration is unchanged.

## Accuracy And Maintenance

- Do not fabricate. Every factual claim must trace to `career_ledger.yaml`, its
  ledger references, and the applicable plausibility or reframe ceilings.
- Any inferred field with `draft_needs_confirmation` status requires owner
  confirmation before use.
- Use deterministic classification, retrieval, field selection, and validation;
  reserve the model for final judgment and tailoring.
- For project deep-dive answers, use one defensible metric when relevant and
  front-load the user, problem, decision, or result that directly answers the
  question. Workflow and motivation answers do not require a metric.
- Human factual review is mandatory before submission. Answers never auto-ship
  or auto-send.

Project briefs double as STAR sources. `architecture_decisions` can supply
Action material, while a verified outcome or `the_one_metric` can supply the
Result. `scale_failure_modes` support tradeoff and what-would-change reflection;
they must not be presented as observed Results unless confirmed.

## Live Build Status

- [x] Narrative data layer created with exactly six approved project briefs.
- [x] Workflow narrative chunks created with a human-owned anecdote stub.
- [x] Generic motivation blocks created with company and availability
  placeholders retained.
- [x] Three question archetypes and declarative assembly skeletons created.
- [x] Seven-axis rubric scaffold created with TODO guidance.
- [x] Six behavioral STAR stubs created.
- [x] YAML schema, ledger-reference, exclusion, and reconciliation contract
  tests added.
- [x] Operating README and build report added.
- [ ] Assembly helper: deferred to phase 2; `assemble.py` is unbuilt.

## Build Report

### Briefs Populated

- `resume_engine` - **Agent-Agnostic Resume Tailoring Engine**; track:
  `ai_engineer`; ledger refs: `agentagnostic_1`, `agentagnostic_2`,
  `agentagnostic_3`, `agentagnostic_4`, `agentagnostic_5`,
  `agentagnostic_6`.
- `networking_pipeline` - **AI-Powered Networking and Outreach Automation
  Pipeline**; tracks: `ai_engineer`, `gtm`; ledger refs: `aipowered_1`,
  `aipowered_2`, `aipowered_3`, `aipowered_4`, `aipowered_5`,
  `aipowered_6`.
- `ecloud_extraction` - **Multilingual PCB Order Extraction Pipeline**; track:
  `ai_engineer`; ledger refs: `ecloud_1`, `ecloud_2`, `ecloud_3`, `ecloud_4`,
  `ecloud_5`.
- `autismgpt_growth` - **AutismGPT Growth Systems**; track: `gtm`; ledger refs:
  `autismgpt_1`, `autismgpt_2`, `autismgpt_3`, `autismgpt_4`.
- `marketplace_roi` - **Marketplace Economics and Logistics ROI Analysis**;
  track: `analytical`; ledger refs: `marketplace_1`, `marketplace_2`,
  `marketplace_3`, `marketplace_4`.
- `ant_risk_analysis` - **Risk Operations Analysis and Investigation**; track:
  `analytical`; ledger refs: `ant_2`, `ant_3`.

### Inferred Fields

The marked `user_and_problem` and `why_i_built_it` fields, architecture decision
choices, reasons, and accepted tradeoffs, every scale failure mode, all workflow
narrative chunks, and generic motivation text may be inferred drafts. All are
marked `draft_needs_confirmation`.

### Stubs Left

- Rubric `weight`, `looks_like`, `anti_signal`, and `notes` values.
- All six behavioral STAR records and their `source_brief` values.
- The workflow review-discipline anecdote.
- The company-specific `per_company` list.
- Availability date and residency timing or duration placeholders.
- Company motivation placeholders: `{company}` and
  `{specific_thing_about_them}`.

### Reconciliation Flags

**A. NuOnc resume/ledger discrepancy:** The handoff reports a resume/ledger
discrepancy and says genuine technical agent work is unconfirmed. The current
sources inspected during this build contain no NuOnc entry in
`career_ledger.yaml`, and the current tracked resume-material search found no
NuOnc entry. No brief was created, no source was edited, and a human must
reconcile the handoff with the current resume/ledger state before any NuOnc
narrative is used.

**B. `networking_pipeline` current-architecture mismatch:** The ledger reflects
an earlier provider-heavy iteration, while the owner reports a newer four-stage
deterministic architecture. TODO: reconcile with the current architecture. The
brief remains bounded to ledger facts; the newer architecture is unverified,
and source files remain unchanged.

### Explicit Exclusion

No ModyLife brief was created at the owner's request.

### Validation Summary

- `pytest tests/test_application_bank.py -q`: 14 passed; one `pytest-asyncio`
  deprecation warning.
- Direct `yaml.safe_load` parse: all six YAML files reported `OK`.
- `git diff --check 229cac5..HEAD`: passed with no output.
