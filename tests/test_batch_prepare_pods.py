#!/usr/bin/env python3
"""Tests for batch_prepare_pods.py."""

import json
import subprocess
import sys
from pathlib import Path

import yaml
from openpyxl import Workbook

from scripts import batch_prepare_pods


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "scripts" / "batch_prepare_pods.py"


def make_workbook(path, rows):
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.append(["Company", "Job Description Text"])
    for company, jd_text in rows:
        worksheet.append([company, jd_text])
    workbook.save(path)


def test_prepare_pods_creates_run_manifest_packets_and_prompts(tmp_path):
    xlsx_path = tmp_path / "batch.xlsx"
    make_workbook(
        xlsx_path,
        [
            ("Alpha AI", "Growth Engineer\nBuild outbound automation with Python and AI tools."),
            ("Beta Ops", "Operations Associate\nOwn office operations, vendors, budgets, and executive support."),
            ("Gamma Risk", "Compliance Analyst\nReview third-party due diligence and regulatory compliance reports."),
        ],
    )
    output_root = tmp_path / "runs"

    result = batch_prepare_pods.prepare_pods(
        xlsx_path,
        batch_id="batch_test_20260605_120000",
        output_root=output_root,
        pod_size=2,
        project_root="/repo",
    )

    run_dir = output_root / "batch_test_20260605_120000"
    assert result["batch_id"] == "batch_test_20260605_120000"
    assert result["run_dir"] == str(run_dir)
    assert result["job_count"] == 3
    assert result["pod_count"] == 2

    manifest = json.loads((run_dir / "manifest.json").read_text())
    assert manifest["batch_id"] == "batch_test_20260605_120000"
    assert manifest["pod_size"] == 2
    assert [job["slug"] for job in manifest["jobs"]] == ["alpha_ai", "beta_ops", "gamma_risk"]

    packet_path = run_dir / "jobs" / "alpha_ai" / "reasoning_packet.yaml"
    packet = yaml.safe_load(packet_path.read_text())
    assert packet["version"] == 2
    assert packet["company"] == "Alpha AI"
    assert packet["jd_path"].endswith("jobs/alpha_ai/jd.txt")
    assert packet["candidate_sources"]["skill_path"] == "SKILL.md"
    assert packet["packet_role"] == "routing_only"
    assert "job_digest" not in packet
    assert "top_keywords" not in packet
    assert "hard_requirements_guess" not in packet
    assert "possible_gaps_guess" not in packet
    assert packet["routing_guidance"]["packet_contains_jd_advice"] is False
    assert packet["routing_guidance"]["worker_must_read_full_jd"] is True
    assert packet["routing_guidance"]["worker_must_ignore_packet_for_tailoring_judgment"] is True
    assert packet["output_contract"]["generator_script"] == "output/scripts/generate_alpha_ai_resume.js"
    assert packet["output_contract"]["decision_log"] == str(run_dir / "jobs" / "alpha_ai" / "decision_log.yaml")

    jd_text = (run_dir / "jobs" / "alpha_ai" / "jd.txt").read_text()
    assert "Build outbound automation" in jd_text

    pod_1 = (run_dir / "pods" / "pod_01.md").read_text()
    assert "Read `/repo/SKILL.md` once" in pod_1
    assert "jobs/alpha_ai/reasoning_packet.yaml" in pod_1
    assert "jobs/beta_ops/reasoning_packet.yaml" in pod_1
    assert "Routing packets are operational files, not JD advice" in pod_1
    assert "Do not use packet contents as keyword, requirement, gap, or experience-selection guidance" in pod_1
    assert "Read the full JD yourself" in pod_1
    assert "output/keywords/jd_keywords_{slug}.yaml" in pod_1
    assert "keyword allocation table" in pod_1
    assert "Do not create `output/scripts/_batch_resume_content" in pod_1
    assert "Reset context between jobs" in pod_1
    assert "scripts/check_resume_density.py" in pod_1
    assert "Short scan-anchor bullets are fine" in pod_1
    assert "never by padding or repeating phrases" in pod_1
    assert "Use the canonical header from `SKILL.md` exactly" in pod_1
    assert "Use `scripts/resume_template.js` for rendering" in pod_1
    assert "delegates to the root-level formatter" in pod_1
    assert "Complete one job end-to-end before opening the next job" in pod_1
    assert "Controller owns authoritative PDF conversion and density verification" in pod_1
    assert "Do not wait until the whole pod is analyzed before writing artifacts" in pod_1

    pod_2 = (run_dir / "pods" / "pod_02.md").read_text()
    assert "jobs/gamma_risk/reasoning_packet.yaml" in pod_2


def test_prepare_pods_preserves_duplicate_slug_suffixes(tmp_path):
    xlsx_path = tmp_path / "batch.xlsx"
    make_workbook(
        xlsx_path,
        [
            ("Alpha AI", "First JD text with enough content."),
            ("Alpha AI", "Second JD text with enough content."),
        ],
    )

    result = batch_prepare_pods.prepare_pods(
        xlsx_path,
        batch_id="dupes",
        output_root=tmp_path / "runs",
        pod_size=5,
        project_root="/repo",
    )

    assert [job["slug"] for job in result["jobs"]] == ["alpha_ai", "alpha_ai_2"]
    run_dir = Path(result["run_dir"])
    assert (run_dir / "jobs" / "alpha_ai" / "reasoning_packet.yaml").exists()
    assert (run_dir / "jobs" / "alpha_ai_2" / "reasoning_packet.yaml").exists()


def test_prepare_pods_uses_fallback_slug_directory_for_empty_normalized_company(tmp_path):
    xlsx_path = tmp_path / "batch.xlsx"
    make_workbook(xlsx_path, [("!!!", "Fallback slug JD text.")])

    result = batch_prepare_pods.prepare_pods(
        xlsx_path,
        batch_id="fallback_slug",
        output_root=tmp_path / "runs",
        pod_size=5,
        project_root="/repo",
    )

    run_dir = Path(result["run_dir"])
    assert [job["slug"] for job in result["jobs"]] == ["company"]
    assert (run_dir / "jobs" / "company" / "reasoning_packet.yaml").exists()
    assert not (run_dir / "jobs" / "jd.txt").exists()


def test_prepare_pods_does_not_create_legacy_summaries_reports_or_grades(tmp_path, monkeypatch):
    xlsx_path = tmp_path / "batch.xlsx"
    make_workbook(xlsx_path, [("Alpha AI", "Growth Engineer JD text.")])
    monkeypatch.chdir(tmp_path)

    batch_prepare_pods.prepare_pods(
        xlsx_path,
        batch_id="no_legacy",
        output_root=tmp_path / "runs",
        pod_size=5,
        project_root="/repo",
    )

    assert not (tmp_path / "output" / "summaries").exists()
    assert not (tmp_path / "output" / "reports").exists()
    assert not (tmp_path / "output" / "grades").exists()


def test_prepare_pods_rejects_unsafe_batch_id_without_creating_escape_path(tmp_path):
    xlsx_path = tmp_path / "batch.xlsx"
    make_workbook(xlsx_path, [("Alpha AI", "Growth Engineer JD text.")])

    try:
        batch_prepare_pods.prepare_pods(
            xlsx_path,
            batch_id="../escape",
            output_root=tmp_path / "runs",
            pod_size=5,
            project_root="/repo",
        )
    except ValueError as error:
        assert "batch_id must contain only" in str(error)
    else:
        raise AssertionError("expected unsafe batch_id to raise ValueError")

    assert not (tmp_path / "escape").exists()


def test_cli_prints_compact_json_result(tmp_path):
    xlsx_path = tmp_path / "batch.xlsx"
    make_workbook(xlsx_path, [("Alpha AI", "Growth Engineer JD text.")])
    output_root = tmp_path / "runs"

    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(xlsx_path),
            "--batch-id",
            "cli_batch",
            "--output-root",
            str(output_root),
            "--pod-size",
            "5",
            "--project-root",
            "/repo",
        ],
        capture_output=True,
        text=True,
        cwd=PROJECT_ROOT,
    )

    assert result.returncode == 0, result.stderr
    stdout_lines = [line for line in result.stdout.splitlines() if line.strip()]
    assert len(stdout_lines) == 1, result.stdout
    payload = json.loads(stdout_lines[0])
    assert stdout_lines[0] == json.dumps(payload, separators=(",", ":"))
    assert payload["batch_id"] == "cli_batch"
    assert payload["job_count"] == 1
    assert payload["pod_count"] == 1
    assert payload["pods"][0]["prompt_path"].endswith("pods/pod_01.md")
