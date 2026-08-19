#!/usr/bin/env python3
"""Prepare batch v2 pod prompts and reasoning packets.

This script does not tailor resumes. It creates compact, factual context files
so a worker agent can read SKILL.md and career_ledger.yaml once, then tailor a
small pod of independent resumes with less repeated prompt context.
"""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import yaml

try:
    from .batch_read_excel import derive_slug, read_entries
except ImportError:
    from batch_read_excel import derive_slug, read_entries


PACKET_VERSION = 2
DEFAULT_POD_SIZE = 5
DEFAULT_OUTPUT_ROOT = Path("output/runs")
BATCH_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


def make_batch_id(input_path, now=None):
    """Create a stable-looking batch id from file stem and timestamp."""
    timestamp = (now or datetime.now()).strftime("%Y%m%d_%H%M%S")
    return f"{derive_slug(Path(input_path).stem)}_{timestamp}"


def relative_posix(path):
    """Return a POSIX string for generated manifests."""
    return Path(path).as_posix()


def validate_batch_id(batch_id):
    """Reject batch ids that could create nested or escaped paths."""
    if not BATCH_ID_PATTERN.fullmatch(batch_id):
        raise ValueError("batch_id must contain only letters, numbers, underscores, and hyphens")
    return batch_id



def build_output_contract(run_dir, slug):
    """Return the expected artifact paths for one resume."""
    return {
        "generator_script": f"output/scripts/generate_{slug}_resume.js",
        "docx": f"output/doc/{slug}_resume.docx",
        "pdf": f"output/pdf/{slug}_resume.pdf",
        "decision_log": relative_posix(run_dir / "jobs" / slug / "decision_log.yaml"),
    }


def build_reasoning_packet(entry, batch_id, run_dir, project_root):
    """Build a routing-only packet for one job."""
    slug = entry["slug"]
    jd_path = run_dir / "jobs" / slug / "jd.txt"

    return {
        "version": PACKET_VERSION,
        "batch_id": batch_id,
        "company": entry["company"],
        "slug": slug,
        "row_index": entry["row_index"],
        "jd_path": relative_posix(jd_path),
        "candidate_sources": {
            "skill_path": "SKILL.md",
            "career_ledger_path": "career_ledger.yaml",
        },
        "packet_role": "routing_only",
        "routing_guidance": {
            "packet_contains_jd_advice": False,
            "worker_must_read_full_jd": True,
            "worker_must_ignore_packet_for_tailoring_judgment": True,
            "worker_must_verify_against_ledger": True,
            "do_not_copy_strategy_across_jobs": True,
        },
        "output_contract": build_output_contract(run_dir, slug),
        "project_root": str(project_root),
    }


def render_pod_prompt(pod_index, pod_jobs, project_root):
    """Render the markdown prompt sent to one worker agent."""
    lines = [
        f"# Batch v2 Pod {pod_index:02d}",
        "",
        "You are Worker for a deterministic batch v2 resume tailoring pod.",
        "",
        "## Shared Context",
        f"- Working directory: `{project_root}`",
        f"- Read `{project_root}/SKILL.md` once before starting. Follow it as the quality backbone for every resume.",
        "- Use the canonical header from `SKILL.md` exactly. Do not infer or rewrite the candidate name, location, phone, LinkedIn, or GitHub from file paths, PDFs, job locations, or prior generated resumes.",
        "- Use `scripts/resume_template.js` for rendering; this branch module delegates to the root-level formatter. Do not redefine formatting helpers, copy the template into generated scripts, or use alternate resume templates.",
        f"- Read `{project_root}/career_ledger.yaml` once as the source of truth. Re-open it when verifying evidence.",
        "- Routing packets are operational files, not JD advice. They only provide paths, source locations, and output contracts.",
        "- Do not use packet contents as keyword, requirement, gap, or experience-selection guidance. Read the full JD yourself and apply `SKILL.md`.",
        "- Complete one job end-to-end before opening the next job. Do not wait until the whole pod is analyzed before writing artifacts.",
        "- Controller owns authoritative PDF conversion and density verification. Worker-side PDF checks are optional diagnostics, not final truth.",
        "- Scripts are plumbing only. Prep (`batch_prepare_pods.py`) and the controller (PDF conversion + density check) are the ONLY batch scripts. You personally produce every resume's content — summary, skills, experience selection, bullet wording, projects, education — by reasoning through `SKILL.md`. Do NOT create, run, or import any script that authors, pads, expands, templates, or mutates resume content (no manual-plan materializer, no archetype / local-artifacts generator, no per-achievement suffix bank).",
        "- Repair underfill only by revising content: add a truthful high-relevance achievement, or accept the whitespace. Never pad, template, or blank a field to pass a check. Education `details` must always carry the ledger's canonical GPA + Coursework line — never blank.",
        "",
        "## Jobs In This Pod",
    ]
    for job in pod_jobs:
        lines.append(f"- {job['company']} (`{job['slug']}`): `{job['packet_path']}`")

    lines.extend([
        "",
        "## Required Workflow For Each Job",
        "1. Open the job's `reasoning_packet.yaml`.",
        "2. Open the packet's `jd_path` and read the full JD.",
        "3. Apply `SKILL.md` Phases 1-3 independently for this JD. In Phase 1.2, build the keyword allocation table and persist it to `output/keywords/jd_keywords_{slug}.yaml`; mark each keyword PLACED as you write the bullet that carries it, and re-check it in the Step 2.5 audit.",
        "4. Use `career_ledger.yaml` to verify every selected achievement and every reframe.",
        "5. Create a standalone `output/scripts/generate_{slug}_resume.js` file. Do not create `output/scripts/_batch_resume_content_*.js`.",
        "6. Run the generator and write the DOCX at the packet's `output_contract.docx` path.",
        "7. Write the compact decision log at the packet's `output_contract.decision_log` path before starting the next job.",
        "8. Do not block the pod on PDF conversion. If PDF tools work, you may generate a diagnostic PDF, but the controller will convert and density-check authoritatively.",
        "9. If you run a diagnostic check with `python3 scripts/check_resume_density.py {pdf_path} --script {generator_script} --pretty` and it reports a sparse page (`rendered_underfill` or `insufficient_selected_content`), add another high-relevance item or a distinct truthful achievement. Do not pad bullets or repeat phrases to raise word count.",
        "10. After the decision log is written, immediately move to the next assigned job.",
        "",
        "## Reset context between jobs",
        "- Re-read the current JD title and top requirements.",
        "- Re-score selected experiences for the current JD only.",
        "- Do not reuse a previous job's lead experience, project choice, or summary unless this JD independently supports it.",
        "- Keep unsupported keywords in `keywords_missing`; never fabricate experience.",
        "- Short scan-anchor bullets are fine; fill a sparse page with another item or a distinct achievement, never by padding or repeating phrases.",
        "",
        "## Do Not Create By Default",
        "- `output/summaries/{slug}.yaml`",
        "- `output/reports/{slug}_skill_report.md`",
        "- `output/grades/{slug}_grade.yaml`",
        "- `output/scripts/_batch_resume_content_*.js`",
        "",
        "## Final Response Protocol",
        "Return one line per job only:",
        "`{company} | {slug} | {status} | fit={score} | script={path} | docx={path} | pdf=controller_pending | gaps={comma-separated gaps}`",
        "",
    ])
    return "\n".join(lines)


def chunk_entries(entries, pod_size):
    """Yield fixed-size entry chunks."""
    for index in range(0, len(entries), pod_size):
        yield entries[index:index + pod_size]


def prepare_pods(xlsx_path, batch_id=None, output_root=DEFAULT_OUTPUT_ROOT, pod_size=DEFAULT_POD_SIZE, project_root=None):
    """Create run manifest, reasoning packets, raw JDs, and pod prompts."""
    if pod_size < 1:
        raise ValueError("pod_size must be at least 1")

    project_root = Path(project_root or Path.cwd())
    output_root = Path(output_root)
    batch_id = validate_batch_id(batch_id) if batch_id else make_batch_id(xlsx_path)
    run_dir = output_root / batch_id
    jobs_dir = run_dir / "jobs"
    pods_dir = run_dir / "pods"
    jobs_dir.mkdir(parents=True, exist_ok=True)
    pods_dir.mkdir(parents=True, exist_ok=True)

    entries = read_entries(str(xlsx_path))
    job_records = []
    for entry in entries:
        slug = entry["slug"]
        job_dir = jobs_dir / slug
        job_dir.mkdir(parents=True, exist_ok=True)

        jd_path = job_dir / "jd.txt"
        jd_path.write_text(entry["jd_text"], encoding="utf-8")

        packet = build_reasoning_packet(entry, batch_id, run_dir, project_root)
        packet_path = job_dir / "reasoning_packet.yaml"
        packet_path.write_text(
            yaml.safe_dump(packet, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )

        job_records.append({
            "company": entry["company"],
            "slug": slug,
            "row_index": entry["row_index"],
            "jd_path": relative_posix(jd_path),
            "packet_path": relative_posix(packet_path),
            "decision_log": packet["output_contract"]["decision_log"],
        })

    pod_records = []
    for pod_number, pod_jobs in enumerate(chunk_entries(job_records, pod_size), start=1):
        prompt_path = pods_dir / f"pod_{pod_number:02d}.md"
        prompt_path.write_text(
            render_pod_prompt(pod_number, pod_jobs, project_root),
            encoding="utf-8",
        )
        pod_records.append({
            "pod_id": f"pod_{pod_number:02d}",
            "prompt_path": relative_posix(prompt_path),
            "job_slugs": [job["slug"] for job in pod_jobs],
        })

    manifest = {
        "version": PACKET_VERSION,
        "batch_id": batch_id,
        "source_xlsx": str(xlsx_path),
        "project_root": str(project_root),
        "pod_size": pod_size,
        "jobs": job_records,
        "pods": pod_records,
        "artifact_policy": {
            "default_summary_yaml": False,
            "default_skill_report": False,
            "default_grade_yaml": False,
            "shared_batch_content_module": False,
        },
    }
    manifest_path = run_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return {
        "batch_id": batch_id,
        "run_dir": relative_posix(run_dir),
        "manifest_path": relative_posix(manifest_path),
        "job_count": len(job_records),
        "pod_count": len(pod_records),
        "jobs": job_records,
        "pods": pod_records,
    }


def parse_args():
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="Prepare batch v2 pod prompts and reasoning packets.")
    parser.add_argument("xlsx_path", help="Excel file with Column A company and Column B JD text")
    parser.add_argument("--batch-id", default=None, help="Stable batch id to use for output/runs/{batch_id}")
    parser.add_argument("--output-root", default=str(DEFAULT_OUTPUT_ROOT), help="Directory that contains batch run folders")
    parser.add_argument("--pod-size", type=int, default=DEFAULT_POD_SIZE, help="Number of resumes per worker pod")
    parser.add_argument("--project-root", default=None, help="Project root shown in worker prompts")
    return parser.parse_args()


def main():
    """CLI entrypoint."""
    args = parse_args()
    try:
        result = prepare_pods(
            args.xlsx_path,
            batch_id=args.batch_id,
            output_root=Path(args.output_root),
            pod_size=args.pod_size,
            project_root=args.project_root,
        )
    except (FileNotFoundError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        raise SystemExit(1)

    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    main()
