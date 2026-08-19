#!/usr/bin/env python3
"""Regression tests for SKILL.md density-gate guidance."""

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SKILL = PROJECT_ROOT / "SKILL.md"


def test_skill_gates_density_on_geometry_not_bullet_length():
    text = SKILL.read_text(encoding="utf-8")
    lowered = text.lower()

    # The rendered-geometry gate is the authority.
    assert "scripts/check_resume_density.py" in text
    assert "visual_rows" in text
    assert "bottom whitespace" in lowered
    # pdftotext line-count is explicitly NOT the density authority.
    assert "pdftotext" in text

    # The word-length gate has been removed: it induced bullet padding.
    assert "single_line_bullets_dominant" not in text
    assert "at least 21 words" not in text
    assert "22-32 word" not in text
    assert "Do not treat bullet count as the fix" not in text


def test_skill_defines_canonical_two_line_header():
    text = SKILL.read_text(encoding="utf-8")

    assert 'name: "Zhenrong Li"' in text
    assert '"Burlingame, CA | lizhenrongmike@gmail.com | 857-961-9115"' in text
    assert '"linkedin.com/in/mike-li-boston-college | github.com/lizhenrongmike-gege"' in text
    assert "do not collapse the contact array into one line" in text
