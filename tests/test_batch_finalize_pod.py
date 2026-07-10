#!/usr/bin/env python3
"""Tests for controller-side streaming pod finalization."""

import json
from pathlib import Path

import yaml

from scripts import batch_finalize_pod


def write_manifest(run_dir, jobs, pods):
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "manifest.json").write_text(
        json.dumps(
            {
                "batch_id": "stream_batch",
                "project_root": str(run_dir.parents[2]),
                "jobs": jobs,
                "pods": pods,
            },
        ),
        encoding="utf-8",
    )


def make_job(project_root, run_dir, slug, company=None, with_script=True, with_docx=True, keywords_missing=None):
    (run_dir / "jobs" / slug).mkdir(parents=True, exist_ok=True)
    (project_root / "output" / "scripts").mkdir(parents=True, exist_ok=True)
    (project_root / "output" / "doc").mkdir(parents=True, exist_ok=True)
    (project_root / "output" / "pdf").mkdir(parents=True, exist_ok=True)

    if with_script:
        (project_root / "output" / "scripts" / f"generate_{slug}_resume.js").write_text(
            "const content = { workExperience: [{ bullets: [\"Built a tested workflow with enough context for density verification.\"] }] };",
            encoding="utf-8",
        )
    if with_docx:
        (project_root / "output" / "doc" / f"{slug}_resume.docx").write_text("docx", encoding="utf-8")

    log = {
        "version": 1,
        "batch_id": "stream_batch",
        "slug": slug,
        "company": company or slug.title(),
        "status": "WORKER_DONE",
        "fit_score": 80,
        "generator_script": f"output/scripts/generate_{slug}_resume.js",
        "docx": f"output/doc/{slug}_resume.docx",
        "pdf": None,
        "density": {"status": "CONTROLLER_PENDING"},
        "keywords_missing": keywords_missing or [],
        "blockers": [],
    }
    (run_dir / "jobs" / slug / "decision_log.yaml").write_text(
        yaml.safe_dump(log, sort_keys=False),
        encoding="utf-8",
    )

    return {
        "company": company or slug.title(),
        "slug": slug,
        "decision_log": str(run_dir / "jobs" / slug / "decision_log.yaml"),
    }


def pass_report(pdf_path):
    return {
        "status": "PASS",
        "pdf_path": str(pdf_path),
        "pages": 1,
        "page_metrics": {
            "visual_rows": 56,
            "bottom_whitespace_inches": 0.9,
        },
        "bullet_density": {
            "average_words": 22.1,
            "short_bullet_ratio": 0.0,
        },
        "primary_issue": "none",
        "recommended_actions": [],
    }


def fail_report(pdf_path):
    report = pass_report(pdf_path)
    report.update(
        {
            "status": "FAIL",
            "primary_issue": "rendered_underfill",
            "recommended_actions": ["add_another_high_relevance_item_or_distinct_achievement"],
        },
    )
    report["page_metrics"]["visual_rows"] = 51
    report["bullet_density"]["average_words"] = 18.2
    return report


def test_finalize_pod_marks_one_pod_ready_without_waiting_for_other_pods(tmp_path, monkeypatch):
    project_root = tmp_path
    run_dir = project_root / "output" / "runs" / "stream_batch"
    alpha = make_job(project_root, run_dir, "alpha", "Alpha AI")
    beta = make_job(project_root, run_dir, "beta", "Beta Ops", keywords_missing=["Temporal"])
    gamma = make_job(project_root, run_dir, "gamma", "Gamma Risk")
    write_manifest(
        run_dir,
        jobs=[alpha, beta, gamma],
        pods=[
            {"pod_id": "pod_01", "job_slugs": ["alpha", "beta"]},
            {"pod_id": "pod_02", "job_slugs": ["gamma"]},
        ],
    )

    def fake_convert(docx_path, pdf_path, user_profile=None):
        Path(pdf_path).write_text("pdf", encoding="utf-8")
        return {"ok": True, "stdout": "converted", "stderr": ""}

    monkeypatch.setattr(batch_finalize_pod, "convert_docx_to_pdf", fake_convert)
    monkeypatch.setattr(batch_finalize_pod, "build_density_report", lambda pdf, script: pass_report(pdf))

    result = batch_finalize_pod.finalize_pod(run_dir, "pod_01", project_root=project_root)

    assert result["status"] == "READY"
    assert [job["slug"] for job in result["jobs"]] == ["alpha", "beta"]

    repair_queue = yaml.safe_load((run_dir / "pods" / "pod_01_repair_queue.yaml").read_text())
    assert repair_queue["status"] == "EMPTY"
    assert repair_queue["repairs"] == []

    pod_status = yaml.safe_load((run_dir / "pod_status.yaml").read_text())
    assert pod_status["pods"]["pod_01"]["status"] == "READY"
    assert pod_status["pods"]["pod_01"]["ready_jobs"] == ["alpha", "beta"]
    assert "pod_02" not in pod_status["pods"]

    alpha_log = yaml.safe_load((run_dir / "jobs" / "alpha" / "decision_log.yaml").read_text())
    beta_log = yaml.safe_load((run_dir / "jobs" / "beta" / "decision_log.yaml").read_text())
    assert alpha_log["status"] == "PASS"
    assert beta_log["status"] == "PASS_WITH_GAPS"
    assert alpha_log["pdf"] == "output/pdf/alpha_resume.pdf"
    assert alpha_log["density"]["status"] == "PASS"


def test_finalize_pod_writes_repair_queue_for_missing_artifacts_and_density_failures(tmp_path, monkeypatch):
    project_root = tmp_path
    run_dir = project_root / "output" / "runs" / "stream_batch"
    missing = make_job(project_root, run_dir, "missing", "Missing Co", with_docx=False)
    sparse = make_job(project_root, run_dir, "sparse", "Sparse Co")
    write_manifest(
        run_dir,
        jobs=[missing, sparse],
        pods=[{"pod_id": "pod_01", "job_slugs": ["missing", "sparse"]}],
    )

    def fake_convert(docx_path, pdf_path, user_profile=None):
        Path(pdf_path).write_text("pdf", encoding="utf-8")
        return {"ok": True, "stdout": "converted", "stderr": ""}

    monkeypatch.setattr(batch_finalize_pod, "convert_docx_to_pdf", fake_convert)
    monkeypatch.setattr(batch_finalize_pod, "build_density_report", lambda pdf, script: fail_report(pdf))

    result = batch_finalize_pod.finalize_pod(run_dir, "pod_01", project_root=project_root)

    assert result["status"] == "NEEDS_REPAIR"
    repair_queue = yaml.safe_load((run_dir / "pods" / "pod_01_repair_queue.yaml").read_text())
    assert repair_queue["status"] == "NEEDS_REPAIR"
    assert [repair["slug"] for repair in repair_queue["repairs"]] == ["missing", "sparse"]
    assert repair_queue["repairs"][0]["primary_issue"] == "missing_docx"
    assert repair_queue["repairs"][1]["primary_issue"] == "rendered_underfill"

    pod_status = yaml.safe_load((run_dir / "pod_status.yaml").read_text())
    assert pod_status["pods"]["pod_01"]["status"] == "NEEDS_REPAIR"
    assert pod_status["pods"]["pod_01"]["failed_jobs"] == ["missing", "sparse"]

    missing_log = yaml.safe_load((run_dir / "jobs" / "missing" / "decision_log.yaml").read_text())
    sparse_log = yaml.safe_load((run_dir / "jobs" / "sparse" / "decision_log.yaml").read_text())
    assert missing_log["status"] == "NEEDS_REPAIR"
    assert missing_log["density"]["primary_issue"] == "missing_docx"
    assert sparse_log["status"] == "NEEDS_REPAIR"
    assert sparse_log["density"]["primary_issue"] == "rendered_underfill"
