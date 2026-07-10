#!/usr/bin/env python3
"""Tests for check_resume_density.py."""

import json
import subprocess
import sys
from pathlib import Path

from scripts import check_resume_density


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "scripts" / "check_resume_density.py"


def fake_word(text, top, bottom=None, x0=72):
    return {
        "text": text,
        "top": top,
        "bottom": bottom if bottom is not None else top + 10,
        "x0": x0,
    }


def test_group_words_into_visual_rows_clusters_words_by_y_position():
    words = [
        fake_word("Built", 100, x0=90),
        fake_word("pipeline", 101, x0=125),
        fake_word("Reduced", 116, x0=90),
        fake_word("processing", 117, x0=140),
    ]

    rows = check_resume_density.group_words_into_visual_rows(words, y_tolerance=2.0)

    assert len(rows) == 2
    assert rows[0]["text"] == "Built pipeline"
    assert rows[1]["text"] == "Reduced processing"


def test_compute_pdf_page_metrics_reports_rows_and_remaining_space():
    words = [
        fake_word("Header", 40, 52),
        fake_word("Middle", 320, 332),
        fake_word("Last", 600, 612),
    ]

    metrics = check_resume_density.compute_page_metrics(words, page_height=792, y_tolerance=2.0)

    assert metrics["visual_rows"] == 3
    assert metrics["text_top"] == 40
    assert metrics["text_bottom"] == 612
    assert round(metrics["bottom_whitespace_inches"], 2) == 2.50
    assert metrics["extra_whitespace_inches"] == 1.25
    assert metrics["approx_rows_to_add"] >= 7


def test_extract_bullets_from_generator_reads_bullet_arrays(tmp_path):
    script = tmp_path / "generate_test_resume.js"
    script.write_text(
        """
const content = {
  workExperience: [
    { bullets: [
      "Reduced order processing 97% by shipping a production document-processing pipeline for 28+ fields.",
      "Built an agentic extraction layer with confidence scoring and source traceability."
    ] },
  ],
  selectedProjects: [
    { bullets: [
      "Shipped deterministic DOCX generation through Word XML and docx-js."
    ] },
  ],
};
""",
        encoding="utf-8",
    )

    bullets = check_resume_density.extract_bullets_from_generator(script)

    assert bullets == [
        "Reduced order processing 97% by shipping a production document-processing pipeline for 28+ fields.",
        "Built an agentic extraction layer with confidence scoring and source traceability.",
        "Shipped deterministic DOCX generation through Word XML and docx-js.",
    ]


def test_analyze_bullet_density_flags_short_single_line_dominance():
    bullets = [
        "Reduced processing 97% by shipping structured extraction.",
        "Built FastAPI workflows with REST integrations.",
        "Integrated dashboards for funnel visibility.",
        "Designed source traceability for review.",
        "Validated outbound manually before automation.",
    ]

    density = check_resume_density.analyze_bullet_density(bullets)

    assert density["total_bullets"] == 5
    assert density["average_words"] < 10
    assert density["short_bullet_count"] == 5
    assert density["short_bullet_ratio"] == 1.0
    assert density["passes_average_words"] is False
    assert density["passes_short_bullet_ratio"] is False


def test_build_report_passes_full_page_even_with_short_bullets():
    # A geometrically full page must PASS regardless of bullet word length.
    # Short scan-anchor bullets are not a defect once the page renders full.
    page_metrics = {
        "visual_rows": 58,
        "bottom_whitespace_inches": 0.55,
        "extra_whitespace_inches": 0.0,
        "approx_rows_to_add": 0,
    }
    bullet_density = {
        "total_bullets": 18,
        "average_words": 15.0,
        "short_bullet_count": 12,
        "short_bullet_ratio": 0.67,
        "passes_average_words": False,
        "passes_short_bullet_ratio": False,
    }

    report = check_resume_density.build_report(
        pdf_path="resume.pdf",
        pages=1,
        page_metrics=page_metrics,
        bullet_density=bullet_density,
    )

    assert report["status"] == "PASS"
    assert report["primary_issue"] == "none"
    # never recommend padding existing bullets
    assert "expand_existing_bullets" not in report["recommended_actions"]


def test_build_report_flags_rendered_underfill_when_geometry_sparse():
    # Geometrically sparse page with plenty of bullets -> add distinct content,
    # not padding. The old "single_line_bullets_dominant" issue is gone.
    page_metrics = {
        "visual_rows": 50,
        "bottom_whitespace_inches": 2.0,
        "extra_whitespace_inches": 0.75,
        "approx_rows_to_add": 5,
    }
    bullet_density = {
        "total_bullets": 20,
        "average_words": 15.5,
        "short_bullet_count": 18,
        "short_bullet_ratio": 0.9,
        "passes_average_words": False,
        "passes_short_bullet_ratio": False,
    }

    report = check_resume_density.build_report(
        pdf_path="resume.pdf",
        pages=1,
        page_metrics=page_metrics,
        bullet_density=bullet_density,
    )

    assert report["status"] == "FAIL"
    assert report["primary_issue"] == "rendered_underfill"
    assert "expand_existing_bullets" not in report["recommended_actions"]
    assert "do_not_pad_or_repeat_phrases" in report["recommended_actions"]
    assert report["remaining_capacity"]["extra_whitespace_inches"] == 0.75


def test_build_report_identifies_low_item_count_when_bullets_are_not_short():
    page_metrics = {
        "visual_rows": 48,
        "bottom_whitespace_inches": 2.2,
        "extra_whitespace_inches": 0.95,
        "approx_rows_to_add": 6,
    }
    bullet_density = {
        "total_bullets": 12,
        "average_words": 24.0,
        "short_bullet_count": 2,
        "short_bullet_ratio": 0.17,
        "passes_average_words": True,
        "passes_short_bullet_ratio": True,
    }

    report = check_resume_density.build_report(
        pdf_path="resume.pdf",
        pages=1,
        page_metrics=page_metrics,
        bullet_density=bullet_density,
    )

    assert report["status"] == "FAIL"
    assert report["primary_issue"] == "insufficient_selected_content"
    assert "promote_or_add_relevant_content" in report["recommended_actions"]


def test_cli_returns_json_for_existing_resume_fixture():
    pdf_path = PROJECT_ROOT / "output" / "pdf" / "fieldai_resume.pdf"
    script_path = PROJECT_ROOT / "output" / "scripts" / "generate_fieldai_resume.js"
    if not pdf_path.exists() or not script_path.exists():
        return

    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(pdf_path),
            "--script",
            str(script_path),
        ],
        capture_output=True,
        text=True,
        cwd=PROJECT_ROOT,
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["pdf_path"].endswith("fieldai_resume.pdf")
    assert payload["pages"] >= 1
    assert "visual_rows" in payload["page_metrics"]
    assert "average_words" in payload["bullet_density"]
    assert "recommended_actions" in payload
