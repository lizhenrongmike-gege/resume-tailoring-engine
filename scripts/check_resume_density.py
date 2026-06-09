#!/usr/bin/env python3
"""Check resume PDF density using visual rows and bullet-length signals."""

import argparse
import json
import math
import re
import sys
from pathlib import Path

try:
    import pdfplumber
except ImportError:  # pragma: no cover - exercised only when dependency missing
    pdfplumber = None


DEFAULT_MIN_VISUAL_ROWS = 54
DEFAULT_MAX_BOTTOM_WHITESPACE_INCHES = 1.25
DEFAULT_MIN_AVERAGE_BULLET_WORDS = 21.0
DEFAULT_SHORT_BULLET_WORDS = 18
DEFAULT_MAX_SHORT_BULLET_RATIO = 0.40
DEFAULT_Y_TOLERANCE = 2.0
POINTS_PER_INCH = 72.0
MIN_BULLETS_FOR_FULL_PAGE = 14


def count_words(text):
    """Count resume-style words, preserving common technical tokens."""
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9+.#'/-]*", text or ""))


def group_words_into_visual_rows(words, y_tolerance=DEFAULT_Y_TOLERANCE):
    """Group PDF words into human-visible text rows using Y coordinates."""
    rows = []
    sorted_words = sorted(words, key=lambda word: (word["top"], word.get("x0", 0)))

    for word in sorted_words:
        y_center = (word["top"] + word["bottom"]) / 2
        for row in rows:
            if abs(row["y"] - y_center) <= y_tolerance:
                row["words"].append(word)
                row["top"] = min(row["top"], word["top"])
                row["bottom"] = max(row["bottom"], word["bottom"])
                row["y"] = (row["top"] + row["bottom"]) / 2
                break
        else:
            rows.append(
                {
                    "y": y_center,
                    "top": word["top"],
                    "bottom": word["bottom"],
                    "words": [word],
                },
            )

    for row in rows:
        row["words"].sort(key=lambda word: word.get("x0", 0))
        row["text"] = " ".join(word.get("text", "") for word in row["words"]).strip()

    return rows


def median_row_gap(rows):
    """Return median distance between row centers in PDF points."""
    if len(rows) < 2:
        return 14.0
    centers = sorted(row["y"] for row in rows)
    gaps = [centers[index + 1] - centers[index] for index in range(len(centers) - 1)]
    gaps = [gap for gap in gaps if gap > 0]
    if not gaps:
        return 14.0
    gaps.sort()
    middle = len(gaps) // 2
    if len(gaps) % 2:
        return gaps[middle]
    return (gaps[middle - 1] + gaps[middle]) / 2


def effective_row_gap_points(rows):
    """Estimate one readable text row, ignoring large section gaps."""
    return min(max(median_row_gap(rows), 10.0), 14.0)


def compute_page_metrics(
    words,
    page_height,
    y_tolerance=DEFAULT_Y_TOLERANCE,
    max_bottom_whitespace_inches=DEFAULT_MAX_BOTTOM_WHITESPACE_INCHES,
):
    """Compute visual row count and remaining bottom whitespace for one page."""
    rows = group_words_into_visual_rows(words, y_tolerance=y_tolerance)
    if not rows:
        return {
            "visual_rows": 0,
            "text_top": None,
            "text_bottom": None,
            "occupied_height_points": 0,
            "bottom_whitespace_points": page_height,
            "bottom_whitespace_inches": round(page_height / POINTS_PER_INCH, 2),
            "extra_whitespace_inches": round(
                max(0, page_height / POINTS_PER_INCH - max_bottom_whitespace_inches),
                2,
            ),
            "approx_rows_to_add": None,
        }

    text_top = min(row["top"] for row in rows)
    text_bottom = max(row["bottom"] for row in rows)
    bottom_whitespace_points = max(0, page_height - text_bottom)
    bottom_whitespace_inches = bottom_whitespace_points / POINTS_PER_INCH
    extra_whitespace_inches = max(0, bottom_whitespace_inches - max_bottom_whitespace_inches)
    approx_rows_to_add = math.ceil((extra_whitespace_inches * POINTS_PER_INCH) / effective_row_gap_points(rows))

    return {
        "visual_rows": len(rows),
        "text_top": round(text_top, 1),
        "text_bottom": round(text_bottom, 1),
        "occupied_height_points": round(text_bottom - text_top, 1),
        "bottom_whitespace_points": round(bottom_whitespace_points, 1),
        "bottom_whitespace_inches": round(bottom_whitespace_inches, 2),
        "extra_whitespace_inches": round(extra_whitespace_inches, 2),
        "approx_rows_to_add": approx_rows_to_add,
    }


def analyze_pdf(pdf_path, y_tolerance=DEFAULT_Y_TOLERANCE):
    """Analyze a rendered PDF and return page count plus first-page metrics."""
    if pdfplumber is None:
        raise RuntimeError("pdfplumber is required. Install it with `python3 -m pip install pdfplumber`.")

    with pdfplumber.open(pdf_path) as pdf:
        pages = len(pdf.pages)
        if pages == 0:
            raise ValueError(f"{pdf_path} has no pages")

        first_page = pdf.pages[0]
        words = first_page.extract_words(
            x_tolerance=1,
            y_tolerance=1,
            keep_blank_chars=False,
            use_text_flow=False,
        )
        page_metrics = compute_page_metrics(
            words,
            first_page.height,
            y_tolerance=y_tolerance,
        )

    return pages, page_metrics


def extract_bullets_from_generator(script_path):
    """Extract bullet strings from generated resume scripts."""
    text = Path(script_path).read_text(encoding="utf-8")
    bullets = []
    array_pattern = re.compile(r"bullets\s*:\s*\[(.*?)\]", re.DOTALL)
    string_pattern = re.compile(r'"((?:[^"\\]|\\.)*)"')

    for array_match in array_pattern.finditer(text):
        array_body = array_match.group(1)
        for string_match in string_pattern.finditer(array_body):
            bullet = bytes(string_match.group(1), "utf-8").decode("unicode_escape")
            if bullet.strip():
                bullets.append(bullet.strip())

    return bullets


def analyze_bullet_density(
    bullets,
    min_average_words=DEFAULT_MIN_AVERAGE_BULLET_WORDS,
    short_bullet_words=DEFAULT_SHORT_BULLET_WORDS,
    max_short_bullet_ratio=DEFAULT_MAX_SHORT_BULLET_RATIO,
):
    """Measure bullet word lengths and short-bullet dominance."""
    word_counts = [count_words(bullet) for bullet in bullets]
    total_bullets = len(word_counts)
    average_words = sum(word_counts) / total_bullets if total_bullets else 0
    short_bullet_count = sum(1 for count in word_counts if count < short_bullet_words)
    short_bullet_ratio = short_bullet_count / total_bullets if total_bullets else 0

    return {
        "total_bullets": total_bullets,
        "word_counts": word_counts,
        "average_words": round(average_words, 1),
        "short_bullet_threshold_words": short_bullet_words,
        "short_bullet_count": short_bullet_count,
        "short_bullet_ratio": round(short_bullet_ratio, 2),
        "passes_average_words": average_words >= min_average_words,
        "passes_short_bullet_ratio": short_bullet_ratio <= max_short_bullet_ratio,
    }


def passes_pdf_density(page_metrics, min_visual_rows, max_bottom_whitespace_inches):
    """Return whether rendered PDF density meets human-viewer thresholds."""
    return (
        page_metrics["visual_rows"] >= min_visual_rows
        and page_metrics["bottom_whitespace_inches"] <= max_bottom_whitespace_inches
    )


def choose_primary_issue(pages, page_metrics, bullet_density):
    """Classify the most likely reason a resume is visually sparse."""
    if pages != 1:
        return "page_count_not_one"

    if not bullet_density:
        if page_metrics["bottom_whitespace_inches"] > DEFAULT_MAX_BOTTOM_WHITESPACE_INCHES:
            return "rendered_underfill"
        return "none"

    many_short_bullets = (
        not bullet_density["passes_average_words"]
        or not bullet_density["passes_short_bullet_ratio"]
    )
    low_bullet_count = bullet_density["total_bullets"] < MIN_BULLETS_FOR_FULL_PAGE
    rendered_sparse = (
        page_metrics["visual_rows"] < DEFAULT_MIN_VISUAL_ROWS
        or page_metrics["bottom_whitespace_inches"] > DEFAULT_MAX_BOTTOM_WHITESPACE_INCHES
    )

    if rendered_sparse and many_short_bullets and not low_bullet_count:
        return "single_line_bullets_dominant"
    if rendered_sparse and low_bullet_count:
        return "insufficient_selected_content"
    if rendered_sparse:
        return "rendered_underfill"
    if many_short_bullets:
        return "bullet_density_weak"
    return "none"


def recommendations_for_issue(issue):
    """Map primary issue to deterministic next actions for the agent."""
    if issue == "single_line_bullets_dominant":
        return [
            "expand_existing_bullets",
            "target_22_to_32_words_per_bullet",
            "add_method_context_and_distinct_outcome",
            "avoid_add_more_bullets_first",
        ]
    if issue == "insufficient_selected_content":
        return [
            "promote_or_add_relevant_content",
            "expand_strongest_selected_role_or_project",
            "keep_truthfulness_and_relevance_gate",
        ]
    if issue == "rendered_underfill":
        return [
            "inspect_rendered_pdf",
            "expand_high_relevance_content",
            "rerun_density_check",
        ]
    if issue == "bullet_density_weak":
        return [
            "rewrite_short_bullets_before_pdf_regeneration",
            "target_22_to_32_words_per_bullet",
        ]
    if issue == "page_count_not_one":
        return [
            "trim_or_merge_lowest_relevance_content",
            "rerun_pdf_conversion",
        ]
    return []


def build_report(
    pdf_path,
    pages,
    page_metrics,
    bullet_density=None,
    min_visual_rows=DEFAULT_MIN_VISUAL_ROWS,
    max_bottom_whitespace_inches=DEFAULT_MAX_BOTTOM_WHITESPACE_INCHES,
):
    """Build a JSON-serializable density report."""
    pdf_density_pass = passes_pdf_density(
        page_metrics,
        min_visual_rows,
        max_bottom_whitespace_inches,
    )
    bullet_density_pass = True
    if bullet_density:
        bullet_density_pass = (
            bullet_density["passes_average_words"]
            and bullet_density["passes_short_bullet_ratio"]
        )
    status = "PASS" if pages == 1 and pdf_density_pass and bullet_density_pass else "FAIL"
    primary_issue = choose_primary_issue(pages, page_metrics, bullet_density)

    return {
        "status": status,
        "pdf_path": str(pdf_path),
        "pages": pages,
        "thresholds": {
            "required_pages": 1,
            "min_visual_rows": min_visual_rows,
            "max_bottom_whitespace_inches": max_bottom_whitespace_inches,
            "min_average_bullet_words": DEFAULT_MIN_AVERAGE_BULLET_WORDS,
            "short_bullet_words": DEFAULT_SHORT_BULLET_WORDS,
            "max_short_bullet_ratio": DEFAULT_MAX_SHORT_BULLET_RATIO,
        },
        "page_metrics": page_metrics,
        "bullet_density": bullet_density,
        "remaining_capacity": {
            "extra_whitespace_inches": page_metrics["extra_whitespace_inches"],
            "approx_rows_to_add": page_metrics["approx_rows_to_add"],
        },
        "primary_issue": primary_issue,
        "recommended_actions": recommendations_for_issue(primary_issue),
    }


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Check rendered resume density.")
    parser.add_argument("pdf", help="Path to rendered resume PDF.")
    parser.add_argument("--script", help="Path to generate_{slug}_resume.js for bullet-density checks.")
    parser.add_argument("--min-visual-rows", type=int, default=DEFAULT_MIN_VISUAL_ROWS)
    parser.add_argument(
        "--max-bottom-whitespace-inches",
        type=float,
        default=DEFAULT_MAX_BOTTOM_WHITESPACE_INCHES,
    )
    parser.add_argument("--fail-on-density", action="store_true", help="Exit 1 when density fails.")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv or sys.argv[1:])
    pdf_path = Path(args.pdf)
    pages, page_metrics = analyze_pdf(pdf_path)
    bullet_density = None

    if args.script:
        bullets = extract_bullets_from_generator(args.script)
        bullet_density = analyze_bullet_density(bullets)

    report = build_report(
        pdf_path=pdf_path,
        pages=pages,
        page_metrics=page_metrics,
        bullet_density=bullet_density,
        min_visual_rows=args.min_visual_rows,
        max_bottom_whitespace_inches=args.max_bottom_whitespace_inches,
    )

    json.dump(report, sys.stdout, indent=2 if args.pretty else None, sort_keys=False)
    sys.stdout.write("\n")
    if args.fail_on_density and report["status"] != "PASS":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
