#!/usr/bin/env python3
"""Regression tests for SKILL.md density-gate guidance."""

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SKILL = PROJECT_ROOT / "SKILL.md"


def test_skill_requires_deterministic_density_script_over_pdftotext_only():
    text = SKILL.read_text(encoding="utf-8")
    lowered = text.lower()

    assert "scripts/check_resume_density.py" in text
    assert "single_line_bullets_dominant" in text
    assert "bottom whitespace" in lowered
    assert "average bullet" in lowered
    assert "Do not treat bullet count as the fix" in text


def test_skill_defines_canonical_two_line_header():
    text = SKILL.read_text(encoding="utf-8")

    assert 'name: "Zhenrong Li"' in text
    assert '"San Mateo, CA | lizhenrongmike@gmail.com | 857-961-9115"' in text
    assert '"linkedin.com/in/mike-li-boston-college | github.com/lizhenrongmike-gege"' in text
    assert "do not collapse the contact array into one line" in text
