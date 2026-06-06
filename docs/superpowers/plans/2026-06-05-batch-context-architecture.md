# Batch Context Architecture Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a batch v2 preparation flow that creates fixed-size worker pods, per-job reasoning packets, raw JD files, and a run manifest while preserving the existing resume quality workflow.

**Architecture:** Keep `SKILL.md` as the tailoring backbone and add deterministic preparation around it. `scripts/batch_read_excel.py` becomes importable without changing its legacy CLI behavior, and a new `scripts/batch_prepare_pods.py` creates `output/runs/{batch_id}` with job packets and pod prompts. Existing legacy summary-based batch commands remain supported.

**Tech Stack:** Python 3, `openpyxl`, `pyyaml`, `pytest`, existing `BATCH.md`, existing resume generator conventions.

---

## File Structure

- Modify `scripts/batch_read_excel.py`
  - Keep current CLI output and legacy `output/summaries/manifest.json` side effect.
  - Add importable `read_entries(xlsx_path)` and `write_manifest(entries, manifest_path)` functions.
- Create `scripts/batch_prepare_pods.py`
  - Generate `output/runs/{batch_id}/manifest.json`.
  - Generate `jobs/{slug}/jd.txt`.
  - Generate `jobs/{slug}/reasoning_packet.yaml`.
  - Generate `pods/pod_XX.md`.
  - Print a compact JSON result for the main agent.
- Create `tests/test_batch_prepare_pods.py`
  - Cover packet creation, pod grouping, duplicate slug support, no legacy artifact creation, and CLI behavior.
- Modify `tests/test_batch_read.py`
  - Add tests for the new importable parser functions.
- Modify `BATCH.md`
  - Add a v2 section explaining the pod workflow and artifact policy.

---

### Task 1: Make Excel Parsing Importable Without Breaking Legacy CLI

**Files:**
- Modify: `scripts/batch_read_excel.py`
- Modify: `tests/test_batch_read.py`

- [ ] **Step 1: Add failing tests for importable parser functions**

Append these tests to `tests/test_batch_read.py` after `test_skips_nan_like_company_values`:

```python
def test_read_entries_function_returns_entries_without_cli():
    """read_entries should expose the parser for batch v2 prep scripts."""
    from scripts import batch_read_excel

    entries = batch_read_excel.read_entries(FIXTURE)

    assert len(entries) == 3
    assert entries[0]["company"] == "TestCorp"
    assert entries[0]["slug"] == "testcorp"
    assert entries[0]["row_index"] == 2
    assert entries[0]["jd_text"]


def test_write_manifest_function_accepts_custom_path(tmp_path):
    """write_manifest should let v2 tests avoid the legacy output directory."""
    from scripts import batch_read_excel

    entries = [
        {"row_index": 2, "slug": "alpha"},
        {"row_index": 5, "slug": "beta"},
    ]
    manifest_path = tmp_path / "manifest.json"

    batch_read_excel.write_manifest(entries, manifest_path)

    with open(manifest_path) as handle:
        manifest = json.load(handle)
    assert manifest == {"2": "alpha", "5": "beta"}
```

- [ ] **Step 2: Run the new parser tests and verify failure**

Run:

```bash
python3 -m pytest tests/test_batch_read.py::test_read_entries_function_returns_entries_without_cli tests/test_batch_read.py::test_write_manifest_function_accepts_custom_path -q
```

Expected: FAIL because `scripts.batch_read_excel` does not yet expose `read_entries` and `write_manifest`.

- [ ] **Step 3: Refactor `scripts/batch_read_excel.py`**

Replace the body of `main()` with calls to new reusable functions. Add these functions above `main()`:

```python
def read_entries(xlsx_path):
    """Return parsed JD entries from an Excel file.

    The workbook format is Column A = company and Column B = JD text, with a
    header row. Blank and NaN-like rows are skipped. Duplicate company slugs get
    _2, _3 suffixes in row order.
    """
    if not os.path.exists(xlsx_path):
        raise FileNotFoundError(xlsx_path)

    wb = load_workbook(xlsx_path)
    ws = wb.active

    entries = []
    slug_counts = {}

    for row in ws.iter_rows(min_row=2, values_only=False):
        company = normalize_cell_text(row[0].value)
        jd_text = normalize_cell_text(row[1].value)

        if not company or not jd_text:
            continue

        row_index = row[0].row
        base_slug = derive_slug(company)

        if base_slug in slug_counts:
            slug_counts[base_slug] += 1
            slug = f"{base_slug}_{slug_counts[base_slug]}"
        else:
            slug_counts[base_slug] = 1
            slug = base_slug

        entries.append({
            "company": company,
            "slug": slug,
            "row_index": row_index,
            "jd_text": jd_text,
        })

    if not entries:
        raise ValueError("no data rows found in Excel")

    return entries


def write_manifest(entries, manifest_path="output/summaries/manifest.json"):
    """Write the legacy row_index to slug manifest used by batch merge."""
    manifest_dir = os.path.dirname(str(manifest_path))
    if manifest_dir:
        os.makedirs(manifest_dir, exist_ok=True)

    manifest = {str(entry["row_index"]): entry["slug"] for entry in entries}
    with open(manifest_path, "w") as handle:
        json.dump(manifest, handle, indent=2)
    return manifest
```

Then replace `main()` with:

```python
def main():
    if len(sys.argv) < 2:
        print("Usage: batch_read_excel.py <path_to_xlsx>", file=sys.stderr)
        sys.exit(1)

    xlsx_path = sys.argv[1]

    try:
        entries = read_entries(xlsx_path)
    except FileNotFoundError:
        print(f"Error: file not found: {xlsx_path}", file=sys.stderr)
        sys.exit(1)
    except ValueError as error:
        print(f"Error: {error}", file=sys.stderr)
        sys.exit(1)

    write_manifest(entries)
    print(json.dumps(entries, indent=2))
```

- [ ] **Step 4: Run parser tests**

Run:

```bash
python3 -m pytest tests/test_batch_read.py -q
```

Expected: PASS, including the existing legacy CLI tests.

- [ ] **Step 5: Commit parser refactor**

Run:

```bash
git add scripts/batch_read_excel.py tests/test_batch_read.py
git commit -m "refactor(batch): expose reusable Excel parser"
```

---

### Task 2: Specify Pod Preparation Behavior With Tests

**Files:**
- Create: `tests/test_batch_prepare_pods.py`
- Create: `scripts/batch_prepare_pods.py`

- [ ] **Step 1: Create failing tests for batch v2 pod preparation**

Create `tests/test_batch_prepare_pods.py` with:

```python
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
    assert packet["version"] == 1
    assert packet["company"] == "Alpha AI"
    assert packet["jd_path"].endswith("jobs/alpha_ai/jd.txt")
    assert packet["candidate_sources"]["skill_path"] == "SKILL.md"
    assert packet["tailoring_guidance"]["packet_is_advisory"] is True
    assert packet["tailoring_guidance"]["worker_must_read_full_jd"] is True
    assert packet["output_contract"]["generator_script"] == "output/scripts/generate_alpha_ai_resume.js"
    assert packet["output_contract"]["decision_log"].endswith("jobs/alpha_ai/decision_log.yaml")

    jd_text = (run_dir / "jobs" / "alpha_ai" / "jd.txt").read_text()
    assert "Build outbound automation" in jd_text

    pod_1 = (run_dir / "pods" / "pod_01.md").read_text()
    assert "Read `/repo/SKILL.md` once" in pod_1
    assert "jobs/alpha_ai/reasoning_packet.yaml" in pod_1
    assert "jobs/beta_ops/reasoning_packet.yaml" in pod_1
    assert "Do not create `output/scripts/_batch_resume_content" in pod_1
    assert "Reset context between jobs" in pod_1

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


def test_prepare_pods_does_not_create_legacy_summaries_reports_or_grades(tmp_path):
    xlsx_path = tmp_path / "batch.xlsx"
    make_workbook(xlsx_path, [("Alpha AI", "Growth Engineer JD text.")])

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
    payload = json.loads(result.stdout)
    assert payload["batch_id"] == "cli_batch"
    assert payload["job_count"] == 1
    assert payload["pod_count"] == 1
    assert payload["pods"][0]["prompt_path"].endswith("pods/pod_01.md")
```

- [ ] **Step 2: Create a minimal empty implementation file**

Create `scripts/batch_prepare_pods.py` with:

```python
#!/usr/bin/env python3
"""Prepare batch v2 pod prompts and reasoning packets."""
```

- [ ] **Step 3: Run pod preparation tests and verify failure**

Run:

```bash
python3 -m pytest tests/test_batch_prepare_pods.py -q
```

Expected: FAIL because `prepare_pods` does not exist.

- [ ] **Step 4: Commit failing tests**

Run:

```bash
git add tests/test_batch_prepare_pods.py scripts/batch_prepare_pods.py
git commit -m "test(batch): specify pod preparation"
```

---

### Task 3: Implement Pod Preparation Script

**Files:**
- Modify: `scripts/batch_prepare_pods.py`

- [ ] **Step 1: Implement constants, text helpers, and digest functions**

Replace `scripts/batch_prepare_pods.py` with the following structure and helper functions:

```python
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


PACKET_VERSION = 1
DEFAULT_POD_SIZE = 5
DEFAULT_OUTPUT_ROOT = Path("output/runs")

STOPWORDS = {
    "about", "across", "after", "against", "also", "and", "are", "based",
    "because", "build", "can", "companies", "company", "directly", "each",
    "engineer", "experience", "fast", "for", "from", "have", "help", "into",
    "job", "looking", "more", "our", "own", "product", "role", "strong",
    "team", "that", "the", "their", "this", "through", "using", "with",
    "work", "will", "you", "your",
}

ROLE_HINTS = (
    "engineer", "associate", "analyst", "manager", "generalist", "operator",
    "lead", "intern", "coordinator", "specialist", "strategist", "developer",
    "consultant", "representative",
)


def make_batch_id(input_path, now=None):
    """Create a stable-looking batch id from file stem and timestamp."""
    timestamp = (now or datetime.now()).strftime("%Y%m%d_%H%M%S")
    return f"{derive_slug(Path(input_path).stem)}_{timestamp}"


def relative_posix(path):
    """Return a POSIX string for generated manifests."""
    return Path(path).as_posix()


def normalize_space(text):
    """Collapse whitespace for digest extraction."""
    return re.sub(r"\s+", " ", text or "").strip()


def guess_role_title(jd_text):
    """Best-effort role title guess from the top of a JD."""
    lines = [line.strip(" :-\t") for line in jd_text.splitlines() if line.strip()]
    for line in lines[:12]:
        if len(line) > 90:
            continue
        lowered = line.lower()
        if lowered.startswith(("about ", "company ", "location ", "salary ", "compensation ")):
            continue
        if any(hint in lowered for hint in ROLE_HINTS):
            return line
    return "Tailored Resume"


def extract_keywords(jd_text, limit=15):
    """Extract lightweight keyword guesses without making tailoring decisions."""
    words = re.findall(r"[A-Za-z][A-Za-z0-9+.#/-]{2,}", jd_text)
    counts = {}
    original = {}
    for word in words:
        key = word.lower().strip("-/")
        if key in STOPWORDS or len(key) < 3:
            continue
        counts[key] = counts.get(key, 0) + 1
        original.setdefault(key, word)

    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [original[key] for key, _count in ranked[:limit]]


def guess_hard_requirements(jd_text):
    """Extract lines that look like must-have requirements."""
    requirement_lines = []
    for raw_line in jd_text.splitlines():
        line = raw_line.strip(" -•\t")
        if not line or len(line) > 180:
            continue
        lowered = line.lower()
        if any(token in lowered for token in ("required", "must", "need", "requirements", "what we're looking for")):
            requirement_lines.append(line)
        elif re.search(r"\b\d\+?\s+years?\b", lowered):
            requirement_lines.append(line)
    return requirement_lines[:8]


def guess_possible_gaps(keywords, ledger_text):
    """Flag keyword guesses not found literally in the ledger text.

    This is intentionally conservative and advisory. The worker must verify
    gaps against the ledger and may override these guesses.
    """
    if not ledger_text:
        return []
    lowered_ledger = ledger_text.lower()
    gaps = []
    for keyword in keywords:
        if keyword.lower() not in lowered_ledger:
            gaps.append(keyword)
    return gaps[:8]
```

- [ ] **Step 2: Implement packet and prompt builders**

Add these functions below the helpers:

```python
def build_output_contract(batch_id, slug, company, role_title):
    """Return the expected artifact paths for one resume."""
    _ = company
    _ = role_title
    return {
        "generator_script": f"output/scripts/generate_{slug}_resume.js",
        "docx": f"output/doc/{slug}_resume.docx",
        "pdf": f"output/pdf/{slug}_resume.pdf",
        "decision_log": f"output/runs/{batch_id}/jobs/{slug}/decision_log.yaml",
    }


def build_reasoning_packet(entry, batch_id, run_dir, project_root, ledger_text):
    """Build an advisory packet for one job."""
    slug = entry["slug"]
    role_title = guess_role_title(entry["jd_text"])
    keywords = extract_keywords(entry["jd_text"])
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
        "job_digest": {
            "probable_role_title": role_title,
            "top_keywords": keywords,
            "hard_requirements_guess": guess_hard_requirements(entry["jd_text"]),
            "possible_gaps_guess": guess_possible_gaps(keywords, ledger_text),
        },
        "tailoring_guidance": {
            "packet_is_advisory": True,
            "worker_must_read_full_jd": True,
            "worker_must_verify_against_ledger": True,
            "do_not_copy_strategy_across_jobs": True,
        },
        "output_contract": build_output_contract(batch_id, slug, entry["company"], role_title),
        "project_root": str(project_root),
    }


def render_pod_prompt(pod_index, pod_jobs, project_root):
    """Render the markdown prompt sent to one worker agent."""
    lines = [
        f"# Batch v2 Pod {pod_index:02d}",
        "",
        "You are tailoring multiple resumes in one worker session.",
        "",
        "## Shared Context",
        f"- Working directory: `{project_root}`",
        f"- Read `{project_root}/SKILL.md` once before starting. Follow it as the quality backbone for every resume.",
        f"- Read `{project_root}/career_ledger.yaml` once as the source of truth. Re-open it when verifying evidence.",
        "- Reasoning packets are advisory briefings. They do not replace JD reading or ledger verification.",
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
        "3. Apply `SKILL.md` Phases 1-3 independently for this JD.",
        "4. Use `career_ledger.yaml` to verify every selected achievement and every reframe.",
        "5. Create a standalone `output/scripts/generate_{slug}_resume.js` file. Do not create `output/scripts/_batch_resume_content_*.js`.",
        "6. Generate the DOCX. Generate and verify the PDF if conversion tools are available.",
        "7. If the rendered PDF is too short, mark the job `NEEDS_EXPANSION`; do not claim success.",
        "8. Write the compact decision log at the packet's `output_contract.decision_log` path.",
        "",
        "## Reset context between jobs",
        "- Re-read the current JD title and top requirements.",
        "- Re-score selected experiences for the current JD only.",
        "- Do not reuse a previous job's lead experience, project choice, or summary unless this JD independently supports it.",
        "- Keep unsupported keywords in `keywords_missing`; never fabricate experience.",
        "",
        "## Do Not Create By Default",
        "- `output/summaries/{slug}.yaml`",
        "- `output/reports/{slug}_skill_report.md`",
        "- `output/grades/{slug}_grade.yaml`",
        "- `output/scripts/_batch_resume_content_*.js`",
        "",
        "## Final Response Protocol",
        "Return one line per job only:",
        "`{company} | {slug} | {status} | fit={score} | docx={path} | pdf={path_or_not_generated} | gaps={comma-separated gaps}`",
        "",
    ])
    return "\n".join(lines)
```

- [ ] **Step 3: Implement file writing and CLI**

Add these functions and the CLI entrypoint:

```python
def chunk_entries(entries, pod_size):
    """Yield fixed-size entry chunks."""
    for index in range(0, len(entries), pod_size):
        yield entries[index:index + pod_size]


def load_ledger_text(project_root):
    """Load ledger text for advisory keyword gap guesses."""
    ledger_path = Path(project_root) / "career_ledger.yaml"
    if not ledger_path.exists():
        return ""
    return ledger_path.read_text(encoding="utf-8")


def prepare_pods(xlsx_path, batch_id=None, output_root=DEFAULT_OUTPUT_ROOT, pod_size=DEFAULT_POD_SIZE, project_root=None):
    """Create run manifest, reasoning packets, raw JDs, and pod prompts."""
    if pod_size < 1:
        raise ValueError("pod_size must be at least 1")

    project_root = Path(project_root or Path.cwd())
    output_root = Path(output_root)
    batch_id = batch_id or make_batch_id(xlsx_path)
    run_dir = output_root / batch_id
    jobs_dir = run_dir / "jobs"
    pods_dir = run_dir / "pods"
    jobs_dir.mkdir(parents=True, exist_ok=True)
    pods_dir.mkdir(parents=True, exist_ok=True)

    entries = read_entries(str(xlsx_path))
    ledger_text = load_ledger_text(project_root)

    job_records = []
    for entry in entries:
        slug = entry["slug"]
        job_dir = jobs_dir / slug
        job_dir.mkdir(parents=True, exist_ok=True)

        jd_path = job_dir / "jd.txt"
        jd_path.write_text(entry["jd_text"], encoding="utf-8")

        packet = build_reasoning_packet(entry, batch_id, run_dir, project_root, ledger_text)
        packet_path = job_dir / "reasoning_packet.yaml"
        packet_path.write_text(yaml.safe_dump(packet, sort_keys=False, allow_unicode=True), encoding="utf-8")

        job_records.append({
            "company": entry["company"],
            "slug": slug,
            "row_index": entry["row_index"],
            "jd_path": relative_posix(jd_path),
            "packet_path": relative_posix(packet_path),
            "decision_log": packet["output_contract"]["decision_log"],
            "probable_role_title": packet["job_digest"]["probable_role_title"],
        })

    pod_records = []
    for pod_number, pod_jobs in enumerate(chunk_entries(job_records, pod_size), start=1):
        prompt_path = pods_dir / f"pod_{pod_number:02d}.md"
        prompt_path.write_text(render_pod_prompt(pod_number, pod_jobs, project_root), encoding="utf-8")
        pod_records.append({
            "pod_id": f"pod_{pod_number:02d}",
            "prompt_path": relative_posix(prompt_path),
            "job_slugs": [job["slug"] for job in pod_jobs],
        })

    manifest = {
        "version": 1,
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
    parser = argparse.ArgumentParser(description="Prepare batch v2 pod prompts and reasoning packets.")
    parser.add_argument("xlsx_path", help="Excel file with Column A company and Column B JD text")
    parser.add_argument("--batch-id", default=None, help="Stable batch id to use for output/runs/{batch_id}")
    parser.add_argument("--output-root", default=str(DEFAULT_OUTPUT_ROOT), help="Directory that contains batch run folders")
    parser.add_argument("--pod-size", type=int, default=DEFAULT_POD_SIZE, help="Number of resumes per worker pod")
    parser.add_argument("--project-root", default=None, help="Project root shown in worker prompts")
    return parser.parse_args()


def main():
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

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run pod preparation tests**

Run:

```bash
python3 -m pytest tests/test_batch_prepare_pods.py -q
```

Expected: PASS.

- [ ] **Step 5: Run parser and pod tests together**

Run:

```bash
python3 -m pytest tests/test_batch_read.py tests/test_batch_prepare_pods.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit implementation**

Run:

```bash
git add scripts/batch_prepare_pods.py tests/test_batch_prepare_pods.py
git commit -m "feat(batch): prepare pod reasoning packets"
```

---

### Task 4: Document Batch v2 Workflow

**Files:**
- Modify: `BATCH.md`

- [ ] **Step 1: Add batch v2 documentation**

Add this section after the input file selection section in `BATCH.md`:

````markdown
## Batch v2: Pod-Based Context Architecture

Batch v2 keeps the single-resume `SKILL.md` quality process intact, but reduces
repeated context loading by assigning 3-5 independent resumes to one worker
agent. The worker reads `SKILL.md` and `career_ledger.yaml` once, then processes
each JD sequentially from compact reasoning packets.

Use v2 when the user asks for lower token use, longer worker horizons, or
pod-based batch tailoring.

```bash
python3 scripts/batch_prepare_pods.py inputs/batch_jds.xlsx \
  --pod-size 5 \
  --project-root "$(pwd)"
```

The command writes:

```text
output/runs/{batch_id}/manifest.json
output/runs/{batch_id}/jobs/{slug}/jd.txt
output/runs/{batch_id}/jobs/{slug}/reasoning_packet.yaml
output/runs/{batch_id}/pods/pod_01.md
```

Dispatch one sub-agent per `pods/pod_XX.md` file. Each pod prompt already points
to the raw JD files and reasoning packets. Do not paste full JDs into the chat
prompt unless a worker cannot access the files.

### v2 Artifact Policy

V2 workers should create one standalone generator per resume:

```text
output/scripts/generate_{slug}_resume.js
output/doc/{Company}_{Role}_Resume.docx
output/pdf/{Company}_{Role}_Resume.pdf
output/runs/{batch_id}/jobs/{slug}/decision_log.yaml
```

V2 workers should not create these by default:

```text
output/summaries/{slug}.yaml
output/reports/{slug}_skill_report.md
output/grades/{slug}_grade.yaml
output/scripts/_batch_resume_content_*.js
```

The reasoning packet is advisory. The worker must still read the full JD,
inspect `career_ledger.yaml`, choose experiences, write bullets, and enforce the
reframing rules from `SKILL.md`.
````

If Markdown fencing becomes nested incorrectly, use four backticks around the
outer code block in the file. The visible commands and paths must match the
section above.

- [ ] **Step 2: Run a smoke command that creates v2 artifacts**

Run:

```bash
python3 scripts/batch_prepare_pods.py tests/fixtures/sample_batch.xlsx --batch-id doc_smoke --output-root /tmp/batch_context_smoke --pod-size 2 --project-root "$(pwd)"
```

Expected: stdout JSON includes `"batch_id": "doc_smoke"`, `"job_count": 3`, and `"pod_count": 2`.

- [ ] **Step 3: Verify smoke artifacts exist**

Run:

```bash
test -f /tmp/batch_context_smoke/doc_smoke/manifest.json
test -f /tmp/batch_context_smoke/doc_smoke/jobs/testcorp/reasoning_packet.yaml
test -f /tmp/batch_context_smoke/doc_smoke/pods/pod_01.md
```

Expected: all commands exit 0.

- [ ] **Step 4: Run focused tests**

Run:

```bash
python3 -m pytest tests/test_batch_read.py tests/test_batch_merge.py tests/test_batch_prepare_pods.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit docs**

Run:

```bash
git add BATCH.md
git commit -m "docs(batch): add pod-based v2 workflow"
```

---

### Task 5: Final Verification

**Files:**
- Read only: `git status`
- Read only: generated smoke output under `/tmp/batch_context_smoke`

- [ ] **Step 1: Run final focused verification**

Run:

```bash
python3 -m pytest tests/test_batch_read.py tests/test_batch_merge.py tests/test_batch_prepare_pods.py -q
```

Expected: all tests pass.

- [ ] **Step 2: Verify Node resume template dependency still loads**

Run:

```bash
node -e "require('docx'); const t=require('./scripts/resume_template'); console.log(typeof t.buildDocument, typeof t.estimatePageFill)"
```

Expected stdout contains:

```text
function function
```

- [ ] **Step 3: Verify worktree diff is intentional**

Run:

```bash
git status --short
```

Expected: clean worktree after commits, or only intentionally untracked local smoke artifacts outside the repo.

- [ ] **Step 4: Report completion**

Report:

```text
Batch v2 pod preparation is implemented in the worktree.
Verified: batch parser tests, batch merge tests, pod preparation tests, and docx dependency load.
New command: python3 scripts/batch_prepare_pods.py <xlsx> --pod-size 5 --project-root "$(pwd)"
```
