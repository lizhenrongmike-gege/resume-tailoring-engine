#!/usr/bin/env python3
"""Finalize one batch-v2 pod after its worker has produced scripts and DOCX files.

The controller owns authoritative PDF conversion, density checks, repair queue
generation, pod status, and decision-log reconciliation. This script operates
on one pod at a time so completed pods can be used before the full batch ends.
"""

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import yaml

try:
    from . import check_resume_density
except ImportError:
    import check_resume_density


DEFAULT_LIBREOFFICE_PROFILE = "file:///tmp/lo-batch-pod-finalizer"


def utc_timestamp():
    """Return a compact UTC timestamp for status files."""
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_yaml(path, default=None):
    """Load YAML from path, returning default when the file is absent or empty."""
    path = Path(path)
    if not path.exists():
        return default if default is not None else {}
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if data is not None else (default if default is not None else {})


def write_yaml(path, data):
    """Write YAML with stable block formatting."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")


def load_manifest(run_dir):
    """Load the batch manifest from a run directory."""
    manifest_path = Path(run_dir) / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"manifest not found: {manifest_path}")
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def find_pod(manifest, pod_id):
    """Return the pod record with the requested id."""
    for pod in manifest.get("pods", []):
        if pod.get("pod_id") == pod_id:
            return pod
    raise ValueError(f"pod_id not found in manifest: {pod_id}")


def jobs_by_slug(manifest):
    """Map manifest job records by slug."""
    return {job["slug"]: job for job in manifest.get("jobs", [])}


def project_path(project_root, relative_path):
    """Resolve a manifest/output path relative to project root."""
    return Path(project_root) / relative_path


def output_paths(project_root, slug):
    """Return expected script, DOCX, and PDF paths for a slug."""
    return {
        "script": project_path(project_root, f"output/scripts/generate_{slug}_resume.js"),
        "docx": project_path(project_root, f"output/doc/{slug}_resume.docx"),
        "pdf": project_path(project_root, f"output/pdf/{slug}_resume.pdf"),
    }


def convert_docx_to_pdf(docx_path, pdf_path, user_profile=DEFAULT_LIBREOFFICE_PROFILE):
    """Convert DOCX to PDF with LibreOffice into the expected output directory."""
    pdf_path = Path(pdf_path)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "libreoffice",
        f"-env:UserInstallation={user_profile}",
        "--headless",
        "--convert-to",
        "pdf",
        "--outdir",
        str(pdf_path.parent),
        str(docx_path),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    produced = pdf_path.parent / f"{Path(docx_path).stem}.pdf"
    if produced.exists() and produced != pdf_path:
        produced.replace(pdf_path)
    return {
        "ok": result.returncode == 0 and pdf_path.exists(),
        "stdout": result.stdout.strip(),
        "stderr": result.stderr.strip(),
        "returncode": result.returncode,
    }


def build_density_report(pdf_path, script_path):
    """Build the same density report as check_resume_density.py for one resume."""
    pages, page_metrics = check_resume_density.analyze_pdf(pdf_path)
    bullets = check_resume_density.extract_bullets_from_generator(script_path)
    bullet_density = check_resume_density.analyze_bullet_density(bullets)
    return check_resume_density.build_report(
        pdf_path=pdf_path,
        pages=pages,
        page_metrics=page_metrics,
        bullet_density=bullet_density,
    )


def summarize_density(report):
    """Return the compact density fields stored in decision logs and pod status."""
    return {
        "status": report.get("status"),
        "primary_issue": report.get("primary_issue"),
        "pages": report.get("pages"),
        "visual_rows": report.get("page_metrics", {}).get("visual_rows"),
        "bottom_whitespace_inches": report.get("page_metrics", {}).get("bottom_whitespace_inches"),
        "average_bullet_words": report.get("bullet_density", {}).get("average_words"),
        "short_bullet_ratio": report.get("bullet_density", {}).get("short_bullet_ratio"),
        "recommended_actions": report.get("recommended_actions", []),
    }


def non_density_blockers(blockers):
    """Keep blockers unrelated to controller conversion/density failures."""
    stale_tokens = ("pdf", "density", "conversion", "soffice", "libreoffice", "rendered")
    kept = []
    for blocker in blockers or []:
        lowered = str(blocker).lower()
        if any(token in lowered for token in stale_tokens):
            continue
        kept.append(blocker)
    return kept


def pass_status_for_log(log):
    """Choose PASS or PASS_WITH_GAPS after density has passed."""
    if log.get("keywords_missing") or non_density_blockers(log.get("blockers")):
        return "PASS_WITH_GAPS"
    previous = str(log.get("status", "")).upper()
    if "GAP" in previous:
        return "PASS_WITH_GAPS"
    return "PASS"


def update_decision_log(run_dir, slug, company, patch):
    """Merge controller finalization fields into a job decision log."""
    log_path = Path(run_dir) / "jobs" / slug / "decision_log.yaml"
    log = load_yaml(log_path, default={})
    log.setdefault("version", 1)
    log.setdefault("slug", slug)
    log.setdefault("company", company)
    log.update(patch)
    if "blockers" in log:
        log["blockers"] = non_density_blockers(log.get("blockers"))
    write_yaml(log_path, log)
    return log


def missing_repair(slug, company, issue, paths):
    """Build a repair item for missing artifacts."""
    return {
        "slug": slug,
        "company": company,
        "status": "NEEDS_REPAIR",
        "primary_issue": issue,
        "missing_artifacts": [
            name for name, path in paths.items()
            if name in ("script", "docx") and not Path(path).exists()
        ],
        "recommended_actions": ["generate_missing_worker_artifact"],
    }


def density_repair(slug, company, report):
    """Build a repair item for a density failure."""
    return {
        "slug": slug,
        "company": company,
        "status": "NEEDS_REPAIR",
        "primary_issue": report.get("primary_issue"),
        "density": summarize_density(report),
        "recommended_actions": report.get("recommended_actions", []),
    }


def conversion_repair(slug, company, conversion):
    """Build a repair item for a conversion failure."""
    return {
        "slug": slug,
        "company": company,
        "status": "NEEDS_REPAIR",
        "primary_issue": "pdf_conversion_failed",
        "conversion": conversion,
        "recommended_actions": ["rerun_controller_pdf_conversion", "inspect_docx_generation"],
    }


def write_repair_queue(run_dir, pod_id, repairs):
    """Write the per-pod repair queue and return its path."""
    queue = {
        "version": 1,
        "pod_id": pod_id,
        "status": "NEEDS_REPAIR" if repairs else "EMPTY",
        "updated_at": utc_timestamp(),
        "repairs": repairs,
    }
    path = Path(run_dir) / "pods" / f"{pod_id}_repair_queue.yaml"
    write_yaml(path, queue)
    return path


def update_pod_status(run_dir, pod_id, status, job_results, repair_queue_path):
    """Merge one pod's finalization status into pod_status.yaml."""
    status_path = Path(run_dir) / "pod_status.yaml"
    data = load_yaml(status_path, default={"version": 1, "pods": {}})
    data.setdefault("version", 1)
    data.setdefault("pods", {})

    ready_jobs = [job["slug"] for job in job_results if job["status"] in ("PASS", "PASS_WITH_GAPS")]
    failed_jobs = [job["slug"] for job in job_results if job["status"] == "NEEDS_REPAIR"]
    data["pods"][pod_id] = {
        "status": status,
        "updated_at": utc_timestamp(),
        "ready_jobs": ready_jobs,
        "failed_jobs": failed_jobs,
        "repair_queue": str(repair_queue_path),
        "jobs": job_results,
    }
    write_yaml(status_path, data)
    return status_path


def finalize_pod(run_dir, pod_id, project_root=None):
    """Finalize one pod and return a compact status payload."""
    run_dir = Path(run_dir)
    manifest = load_manifest(run_dir)
    project_root = Path(project_root or manifest.get("project_root") or Path.cwd())
    pod = find_pod(manifest, pod_id)
    job_lookup = jobs_by_slug(manifest)
    repairs = []
    job_results = []

    for slug in pod.get("job_slugs", []):
        job = job_lookup.get(slug, {"slug": slug, "company": slug})
        company = job.get("company", slug)
        paths = output_paths(project_root, slug)
        relative_pdf = f"output/pdf/{slug}_resume.pdf"

        missing_required = [name for name in ("script", "docx") if not paths[name].exists()]
        if missing_required:
            repair = missing_repair(slug, company, f"missing_{missing_required[0]}", paths)
            repairs.append(repair)
            update_decision_log(
                run_dir,
                slug,
                company,
                {
                    "status": "NEEDS_REPAIR",
                    "pdf": None,
                    "density": {
                        "status": "NOT_RUN",
                        "primary_issue": repair["primary_issue"],
                    },
                },
            )
            job_results.append({"slug": slug, "company": company, "status": "NEEDS_REPAIR", "primary_issue": repair["primary_issue"]})
            continue

        conversion = convert_docx_to_pdf(paths["docx"], paths["pdf"])
        if not conversion.get("ok"):
            repair = conversion_repair(slug, company, conversion)
            repairs.append(repair)
            update_decision_log(
                run_dir,
                slug,
                company,
                {
                    "status": "NEEDS_REPAIR",
                    "pdf": None,
                    "density": {
                        "status": "NOT_RUN",
                        "primary_issue": "pdf_conversion_failed",
                    },
                },
            )
            job_results.append({"slug": slug, "company": company, "status": "NEEDS_REPAIR", "primary_issue": "pdf_conversion_failed"})
            continue

        report = build_density_report(paths["pdf"], paths["script"])
        density_summary = summarize_density(report)
        if report.get("status") != "PASS":
            repairs.append(density_repair(slug, company, report))
            update_decision_log(
                run_dir,
                slug,
                company,
                {
                    "status": "NEEDS_REPAIR",
                    "pdf": relative_pdf,
                    "density": density_summary,
                },
            )
            job_results.append({"slug": slug, "company": company, "status": "NEEDS_REPAIR", "primary_issue": report.get("primary_issue")})
            continue

        existing_log = load_yaml(run_dir / "jobs" / slug / "decision_log.yaml", default={})
        final_status = pass_status_for_log(existing_log)
        update_decision_log(
            run_dir,
            slug,
            company,
            {
                "status": final_status,
                "pdf": relative_pdf,
                "density": density_summary,
            },
        )
        job_results.append({"slug": slug, "company": company, "status": final_status, "primary_issue": "none"})

    queue_path = write_repair_queue(run_dir, pod_id, repairs)
    pod_status = "NEEDS_REPAIR" if repairs else "READY"
    status_path = update_pod_status(run_dir, pod_id, pod_status, job_results, queue_path)

    return {
        "pod_id": pod_id,
        "status": pod_status,
        "job_count": len(job_results),
        "repair_count": len(repairs),
        "repair_queue": str(queue_path),
        "pod_status_path": str(status_path),
        "jobs": job_results,
    }


def parse_args(argv):
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="Finalize one batch-v2 pod.")
    parser.add_argument("run_dir", help="Path to output/runs/{batch_id}")
    parser.add_argument("--pod-id", required=True, help="Pod id from manifest, e.g. pod_01")
    parser.add_argument("--project-root", default=None, help="Project root for output artifact paths")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON result")
    return parser.parse_args(argv)


def main(argv=None):
    """CLI entrypoint."""
    args = parse_args(argv or sys.argv[1:])
    try:
        result = finalize_pod(args.run_dir, args.pod_id, project_root=args.project_root)
    except (FileNotFoundError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    json.dump(result, sys.stdout, indent=2 if args.pretty else None)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
