# Batch Context Architecture Design

## Problem

Batch resume tailoring currently preserves quality by giving every sub-agent the
full single-resume workflow: `SKILL.md`, `career_ledger.yaml`, and the full JD.
That works, but it repeats the same context-loading and setup cost for every
resume. The main agent also accumulates verbose worker responses and legacy
artifacts, so token pressure grows quickly as batch size increases.

The quality constraint is important: scripts should not replace the agent's
judgment. Resume tailoring depends on interpreting the JD, choosing among
relevant and weakly relevant experiences, respecting `reframe_ceiling`, and
writing polished bullets under a one-page constraint. The redesign must preserve
that agent-led reasoning.

## Goals

- Keep `SKILL.md` as the quality backbone for every tailored resume.
- Reduce repeated context injection by assigning several resumes to one worker
  agent.
- Create factual, compact reasoning packets that brief workers without making
  final tailoring decisions for them.
- Replace default reliance on obsolete per-resume summary/report/grade artifacts
  with a run-level manifest and concise decision logs.
- Keep each tailored resume independent, with its own standalone generator file.
- Preserve the current legacy batch flow while adding a v2 flow.

## Non-Goals

- Do not rewrite `SKILL.md` into role-family variants.
- Do not use shared batch resume content modules for new batch runs.
- Do not script the final experience selection or bullet writing.
- Do not produce `output/grades/{slug}_grade.yaml` by default.
- Do not remove legacy `output/summaries` support in this first slice.

## Architecture

Batch v2 introduces a preparation layer that creates a run directory:

```text
output/runs/{batch_id}/
  manifest.json
  jobs/{slug}/jd.txt
  jobs/{slug}/reasoning_packet.yaml
  jobs/{slug}/decision_log.yaml      # written by worker, optional until complete
  pods/pod_01.md
  pods/pod_02.md
```

The preparation layer is deterministic. It reads the Excel input, stores raw JDs
on disk, creates compact job packets, and groups jobs into fixed-size pods. A
pod is the unit sent to a sub-agent.

The worker agent reads `SKILL.md` once, reads `career_ledger.yaml` once, then
tailors each job in its pod sequentially. The worker must treat every JD as an
independent tailoring task and must not reuse a prior resume's strategy unless
the current JD independently supports it.

## Reasoning Packet

The reasoning packet is a briefing memo, not a tailoring decision. It should
compress mechanical context while preserving worker judgment.

```yaml
version: 1
batch_id: batch_jds0601_20260605_153000
company: Example AI
slug: example_ai
row_index: 2
jd_path: output/runs/batch_jds0601_20260605_153000/jobs/example_ai/jd.txt
candidate_sources:
  skill_path: SKILL.md
  career_ledger_path: career_ledger.yaml
job_digest:
  probable_role_title: "Growth Engineer"
  top_keywords:
    - growth
    - automation
    - outbound
  hard_requirements_guess:
    - "Python"
    - "AI tools"
  possible_gaps_guess:
    - "HubSpot"
tailoring_guidance:
  packet_is_advisory: true
  worker_must_read_full_jd: true
  worker_must_verify_against_ledger: true
  do_not_copy_strategy_across_jobs: true
output_contract:
  generator_script: output/scripts/generate_example_ai_resume.js
  docx: output/doc/Example_AI_Resume.docx
  pdf: output/pdf/Example_AI_Resume.pdf
  decision_log: output/runs/batch_jds0601_20260605_153000/jobs/example_ai/decision_log.yaml
```

The packet may include lightweight keyword guesses and obvious gaps, but it must
avoid telling the worker which experiences or bullets to use. That keeps the
agent responsible for the final selection and phrasing.

## Pod Prompt

Each pod prompt contains:

- The absolute project root.
- Paths to `SKILL.md` and `career_ledger.yaml`.
- The pod's job packet paths.
- A strict instruction to read `SKILL.md` once, then tailor jobs sequentially.
- A context reset checklist between jobs.
- A concise return protocol.

The worker should produce normal resume outputs:

- `output/scripts/generate_{slug}_resume.js`
- `output/doc/{Company}_{Role}_Resume.docx`
- `output/pdf/{Company}_{Role}_Resume.pdf` when PDF verification is available
- `output/runs/{batch_id}/jobs/{slug}/decision_log.yaml`

The final worker chat response should be short: one line per job with status,
fit, output paths, and any unresolved gap.

## Decision Log

The decision log replaces default skill reports and summaries for v2:

```yaml
status: DOCX_SUCCESS
company: Example AI
role_title: Growth Engineer
fit_score: 84
selected_items:
  - AutismGPT
  - eCloud Technology Co., Ltd.
  - NuOnc
  - AI-Powered Networking & Outreach Automation Pipeline
cut_items:
  - item: China Construction Bank
    reason: "Lower JD overlap than selected AI/GTM evidence"
keywords_missing:
  - HubSpot
quality_notes:
  - "Kept eCloud over ModyLife because JD emphasized API automation."
outputs:
  generator_script: output/scripts/generate_example_ai_resume.js
  docx: output/doc/Example_AI_Resume.docx
  pdf: output/pdf/Example_AI_Resume.pdf
```

This file is intentionally compact. It records the actual tailoring decisions
without duplicating the full JD, resume, or phase report.

## Artifact Policy

New v2 batch runs should not create these by default:

- `output/summaries/{slug}.yaml`
- `output/reports/{slug}_skill_report.md`
- `output/grades/{slug}_grade.yaml`
- `output/scripts/_batch_resume_content_*.js`

Legacy commands may still use them until migrated. V2 uses the run manifest and
decision logs instead.

## Worker Horizon

The first version uses fixed-size pods, defaulting to five jobs per worker. This
matches the observed efficiency benefit: once a worker has loaded `SKILL.md`,
`career_ledger.yaml`, and the tailoring conventions, it gets faster and more
consistent across later jobs.

Domain-based grouping is deferred. It may improve quality later, but it also
requires classification prompts and can create new quality risk. Fixed-size pods
are simpler and keep the current skill instructions unchanged.

## Quality Guardrails

- The packet is advisory; the worker must read the full JD.
- The worker must inspect `career_ledger.yaml` before selecting experiences.
- Each resume receives its own standalone generator script.
- Shared batch content modules are prohibited for v2.
- The worker must record why key experiences were selected or cut.
- `estimatePageFill` is only a preflight signal. PDF-rendered line count and
  page count are the actual layout gate when conversion is available.
- If the PDF is too short, mark the job as `NEEDS_EXPANSION`; do not claim
  success.

## Initial Implementation Slice

The first implementation should add:

1. Reusable Excel parsing functions in `scripts/batch_read_excel.py`.
2. `scripts/batch_prepare_pods.py` to generate run manifests, job packets, raw
   JD files, and pod prompts.
3. Tests for packet creation, pod grouping, duplicate slug handling, and prompt
   content.
4. A v2 section in `BATCH.md` that explains pod-based worker dispatch and the
   new artifact policy.

This slice does not remove legacy summary merging. It creates the new workflow
surface safely while keeping existing tests and commands working.
