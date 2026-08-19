# Streaming Pod Finalization Design

## Goal

Make batch mode useful before the whole batch finishes. When one pod worker completes its assigned resumes, the controller can immediately convert, density-check, repair-queue, and reconcile logs for that pod only.

## Current Behavior

Workers run in parallel across pods and linearly within each pod. In batch-57, outputs were not usable until the controller performed a full-batch verification pass. This created two problems:

- Completed pods could not be confidently used before other pods finished.
- Worker-side PDF conversion and density checks were unreliable, leaving stale `PDF_BLOCKED` logs even when controller-side conversion worked.

## Target Behavior

Workers stay responsible for judgment-heavy tailoring. Each worker processes its pod strictly one job at a time and writes these artifacts before opening the next job:

- `output/scripts/generate_{slug}_resume.js`
- `output/doc/{slug}_resume.docx`
- `output/runs/{batch_id}/jobs/{slug}/decision_log.yaml`

The controller becomes authoritative for finalization. It can finalize any pod independently with:

```bash
python3 scripts/batch_finalize_pod.py output/runs/{batch_id} --pod-id pod_01
```

For that pod only, the controller:

- verifies required worker artifacts exist,
- converts DOCX to PDF,
- runs `scripts/check_resume_density.py` logic,
- writes `output/runs/{batch_id}/pods/{pod_id}_repair_queue.yaml`,
- updates `output/runs/{batch_id}/pod_status.yaml`,
- reconciles each job's `decision_log.yaml`.

## Status Semantics

Pod status:

- `READY`: all jobs in the pod have script, DOCX, PDF, and density `PASS`.
- `NEEDS_REPAIR`: at least one job has missing artifacts, conversion failure, or density failure.

Job decision-log status:

- `PASS`: final artifacts pass density and no remaining non-density gaps are recorded.
- `PASS_WITH_GAPS`: final artifacts pass density but `keywords_missing` or non-density `blockers` remain.
- `NEEDS_REPAIR`: missing artifact, conversion failure, or density failure.

## Repair Queue

Each pod repair queue contains only that pod's failed jobs. This lets the controller send a focused repair prompt back to one worker without waiting for the entire batch.

An empty queue is still written with `status: EMPTY` so the user can tell the pod has been finalized.

## Non-Goals

- No keyword audit in this iteration.
- No slug redesign in this iteration.
- No attempt to make workers run five resumes internally in parallel.
- No reliance on worker-side PDF conversion as the source of truth.
