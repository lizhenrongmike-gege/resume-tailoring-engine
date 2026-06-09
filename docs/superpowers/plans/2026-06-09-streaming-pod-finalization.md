# Streaming Pod Finalization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add controller-side per-pod finalization so completed pods become usable immediately without waiting for the whole batch.

**Architecture:** Pod workers remain responsible for tailored script and DOCX generation. A new controller script reads the existing manifest, finalizes one pod at a time, writes repair queues, updates pod status, and reconciles decision logs.

**Tech Stack:** Python, YAML, JSON, LibreOffice CLI, existing `scripts/check_resume_density.py`, existing batch manifest format.

---

### Task 1: Worker Prompt Incremental Mode

**Files:**
- Modify: `scripts/batch_prepare_pods.py`
- Modify: `tests/test_batch_prepare_pods.py`

- [ ] Add a failing test that generated pod prompts require job-by-job output before opening the next job.
- [ ] Update `render_pod_prompt()` so workers produce `script + DOCX + decision_log` for each slug before starting the next slug.
- [ ] State that controller owns authoritative PDF conversion and density checks.
- [ ] Run `python3 -m pytest tests/test_batch_prepare_pods.py -q`.

### Task 2: Controller Pod Finalizer

**Files:**
- Create: `scripts/batch_finalize_pod.py`
- Create: `tests/test_batch_finalize_pod.py`

- [ ] Add tests for finalizing only one pod from a multi-pod manifest.
- [ ] Add tests for missing artifacts and density failures producing a repair queue.
- [ ] Implement manifest loading, pod selection, artifact validation, DOCX-to-PDF conversion, density report generation, repair queue writing, pod status writing, and decision-log reconciliation.
- [ ] Run `python3 -m pytest tests/test_batch_finalize_pod.py -q`.

### Task 3: Verification

**Files:**
- Existing tests only.

- [ ] Run `python3 -m pytest tests/test_batch_prepare_pods.py tests/test_batch_finalize_pod.py tests/test_resume_density.py tests/test_skill_density_guidance.py -q`.
- [ ] Confirm no full-batch wait is required by documenting the command `python3 scripts/batch_finalize_pod.py output/runs/{batch_id} --pod-id pod_01`.
