# Application Answer Bank Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a validated, ledger-grounded narrative answer bank for six approved projects while leaving human-owned scoring, behavioral, company-specific, and anecdotal content as explicit stubs.

**Architecture:** Add a standalone `application_bank/` data directory whose YAML files separate verified project narratives, reusable workflow and motivation chunks, question archetype assembly metadata, and human-owned stubs. Add one focused pytest module that parses the data, checks schema invariants and ledger references, enforces exclusions, and confirms the reconciliation flags.

**Tech Stack:** YAML, Markdown, Python 3, PyYAML, pytest.

---

## Spec Reference

Design: `docs/superpowers/specs/2026-06-18-application-answer-bank-design.md`

## File Structure

**Create:**

- `application_bank/README.md` - operating instructions, live build status, human review rules, and build report.
- `application_bank/narrative_bank.yaml` - six ledger-grounded project briefs.
- `application_bank/workflow_narrative.yaml` - reusable AI-assisted development workflow chunks.
- `application_bank/motivation_blocks.yaml` - generic motivation drafts and empty company-specific list.
- `application_bank/question_archetypes.yaml` - deterministic assembly metadata for three question types.
- `application_bank/rubric.yaml` - seven human-owned rubric stubs.
- `application_bank/behavioral_bank.yaml` - six human-owned STAR stubs.
- `tests/test_application_bank.py` - structural, source-reference, exclusion, and stub validation.

**Do not create or modify:**

- `application_bank/assemble.py`
- `answer-questions/SKILL.md`
- `career_ledger.yaml`
- resume templates or generated resumes

### Task 1: Specify the Data Contract With Failing Tests

**Files:**

- Create: `tests/test_application_bank.py`

- [ ] **Step 1: Add YAML loading helpers and the required brief contract**

Create a pytest module that:

- resolves the repository root from `Path(__file__).resolve().parents[1]`
- loads YAML with `yaml.safe_load`
- defines the exact brief IDs:
  `resume_engine`, `networking_pipeline`, `ecloud_extraction`,
  `autismgpt_growth`, `marketplace_roi`, and `ant_risk_analysis`
- defines required brief keys from the design

- [ ] **Step 2: Add tests for parseability and exact scope**

Test that all six YAML files parse to mappings, `narrative_bank.yaml` contains
exactly the six approved IDs, and no serialized brief contains `nuonc` or
`modylife`.

- [ ] **Step 3: Add tests for brief completeness and ledger traceability**

For every brief, assert:

- all required keys exist
- `ledger_refs`, `architecture_decisions`, `scale_failure_modes`,
  `proof_keywords`, and `retrieval_tags` are non-empty lists
- every architecture decision has `choice`, `reason`, and `tradeoff_accepted`
- every failure mode has `bottleneck`, `why`, `what_id_change`, and
  `_status: draft_needs_confirmation`
- `one_liner` has no more than 25 whitespace-delimited words
- every ledger reference exists among achievements in `career_ledger.yaml`

- [ ] **Step 4: Add tests for archetypes, stubs, and reconciliation flags**

Assert:

- the archetype IDs are exactly `project_deep_dive`, `ai_coding_workflow`, and
  `founder_motivation`
- rubric axes are exactly the seven approved axes and every `weight` is `TODO`
- six behavioral entries exist and every STAR field plus `source_brief` is
  `TODO`
- the workflow anecdote is marked `draft_needs_confirmation` and retains TODO
  content
- `motivation.per_company` is empty
- README contains both the NuOnc and networking-pipeline reconciliation flags,
  the no-auto-ship rule, and the project-brief-as-STAR note

- [ ] **Step 5: Run the tests and confirm the expected failure**

Run:

```bash
pytest tests/test_application_bank.py -q
```

Expected: FAIL because `application_bank/` does not yet exist.

### Task 2: Scaffold Human-Owned and Assembly Files

**Files:**

- Create: `application_bank/rubric.yaml`
- Create: `application_bank/behavioral_bank.yaml`
- Create: `application_bank/question_archetypes.yaml`

- [ ] **Step 1: Create the rubric stub**

Add the axes `agency`, `judgment`, `failure_mode`, `honesty`, `ai_fluency`,
`compression`, and `fit`. Give each axis:

```yaml
weight: TODO
looks_like: TODO
anti_signal: TODO
notes: TODO
```

Do not add scoring guidance.

- [ ] **Step 2: Create six behavioral stubs**

Create entries for:

- `ambiguity_shifting_priorities`
- `hard_tradeoff`
- `failure_or_mistake`
- `conflict_or_pushback`
- `ownership_without_authority`
- `learning_under_pressure`

Each entry must have question-pattern triggers, four TODO STAR fields, and
`source_brief: TODO`.

- [ ] **Step 3: Create the three archetypes**

Implement the exact project, workflow, and founder archetypes from the handoff,
including trigger phrases, rubric axes, word ranges, ordered skeletons,
`pull_from`, and deterministic selection guidance. Add a top-level
`human_review_required: true`.

- [ ] **Step 4: Run the focused tests**

Run:

```bash
pytest tests/test_application_bank.py -q
```

Expected: still FAIL because the narrative, workflow, motivation, and README
files are absent.

### Task 3: Populate the Six Ledger-Grounded Project Briefs

**Files:**

- Create: `application_bank/narrative_bank.yaml`

- [ ] **Step 1: Populate `resume_engine`**

Use `agentagnostic_1` through `agentagnostic_6`. Preserve the supplied worked
example's structure, verified metric, keywords, and honesty ceiling. Mark all
inferred architecture tradeoffs, agency prose, and failure modes with
`_status: draft_needs_confirmation`.

- [ ] **Step 2: Populate `networking_pipeline`**

Use `aipowered_1` through `aipowered_6`. Keep provider, cost, completion,
personalization, Gmail, OAuth2, and observability claims within ledger limits.
Add:

```yaml
reconciliation:
  note: "TODO: reconcile with current architecture"
  _status: draft_needs_confirmation
```

Do not silently assert the current discover-to-draft architecture as verified.

- [ ] **Step 3: Populate `ecloud_extraction`**

Use `ecloud_1` through `ecloud_5`. Center the verified 15-minute-to-30-second
metric, five input formats, 28+ fields, confidence scoring, source traceability,
multilingual normalization, human review, and FastAPI integration.

- [ ] **Step 4: Populate `autismgpt_growth`**

Use `autismgpt_1` through `autismgpt_4`. Frame this as GTM engineering and
growth systems. Preserve the contract scope and avoid sole-product,
company-strategy, causal, legal, clinical, or closed-revenue claims.

- [ ] **Step 5: Populate `marketplace_roi`**

Use `marketplace_1` through `marketplace_4`. Clearly identify Olist as a public
dataset analysis and distinguish simulations from realized operational results.

- [ ] **Step 6: Populate `ant_risk_analysis`**

Use only `ant_2` and `ant_3`. Frame it as analytical and operational
investigation rather than a software build or fraud-model development project.

- [ ] **Step 7: Run the focused tests**

Run:

```bash
pytest tests/test_application_bank.py -q
```

Expected: still FAIL only for the absent workflow, motivation, and README files.

### Task 4: Add Stable Workflow and Motivation Narratives

**Files:**

- Create: `application_bank/workflow_narrative.yaml`
- Create: `application_bank/motivation_blocks.yaml`

- [ ] **Step 1: Add workflow chunks**

Draft the stack-and-loop, trust-boundary, reusable-practice, and cost-discipline
chunks from repository-verifiable patterns. Mark inferred prose with
`_status: draft_needs_confirmation`.

Leave the concrete review anecdote as:

```yaml
review_discipline_anecdote:
  situation: TODO
  what_the_agent_produced: TODO
  how_i_caught_it: TODO
  correction_and_result: TODO
  _status: draft_needs_confirmation
```

- [ ] **Step 2: Add motivation chunks**

Draft ownership, trajectory, availability, and company-template blocks. Mark
each generic block `draft_needs_confirmation`, preserve `{company}` and
`{specific_thing_about_them}` placeholders in the template, and leave:

```yaml
per_company: []
```

- [ ] **Step 3: Run the focused tests**

Run:

```bash
pytest tests/test_application_bank.py -q
```

Expected: still FAIL only because README and its reconciliation/build-report
content are absent.

### Task 5: Write the Operating README and Build Report

**Files:**

- Create: `application_bank/README.md`

- [ ] **Step 1: Document purpose and data flow**

Explain:

1. classify the question by archetype
2. select a brief by track and retrieval-tag overlap
3. pull only the specified fields
4. tailor once against the JD
5. enforce rubric and length
6. require human factual review before submission

- [ ] **Step 2: Document accuracy and maintenance rules**

State that:

- `career_ledger.yaml` remains the factual source of truth
- inferred fields require confirmation
- models perform only the final tailoring pass
- answers must never auto-ship
- no NuOnc or ModyLife brief exists
- project briefs can supply Action/Result material for STAR answers

- [ ] **Step 3: Add the build-status checklist and report**

Mark completed data-layer items, identify `assemble.py` as deferred, list all six
populated briefs, enumerate inferred field categories, list retained stubs, and
record both reconciliation flags verbatim and prominently.

- [ ] **Step 4: Run the focused tests**

Run:

```bash
pytest tests/test_application_bank.py -q
```

Expected: PASS.

### Task 6: Final Validation

**Files:**

- Verify all files created in Tasks 1-5.

- [ ] **Step 1: Parse every bank YAML file directly**

Run:

```bash
python3 - <<'PY'
from pathlib import Path
import yaml

for path in sorted(Path("application_bank").glob("*.yaml")):
    data = yaml.safe_load(path.read_text())
    assert isinstance(data, dict), path
    print(f"{path}: OK")
PY
```

Expected: six `OK` lines.

- [ ] **Step 2: Run the focused test suite**

Run:

```bash
pytest tests/test_application_bank.py -q
```

Expected: all application-bank tests pass.

- [ ] **Step 3: Run repository hygiene checks**

Run:

```bash
git diff --check
git status --short
```

Expected: no whitespace errors. Existing unrelated working-tree changes remain
present and untouched.

- [ ] **Step 4: Review the final diff against the design**

Confirm:

- exactly six briefs exist
- ModyLife and NuOnc have no brief
- no `assemble.py` exists
- every inferred failure mode is marked
- human-owned stubs remain TODO
- README contains the complete build report
