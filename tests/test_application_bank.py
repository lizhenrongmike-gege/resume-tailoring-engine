"""Contract tests for the application answer bank."""

import re
from pathlib import Path

import pytest
import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]
BANK_ROOT = REPO_ROOT / "application_bank"
YAML_FILES = (
    "narrative_bank.yaml",
    "workflow_narrative.yaml",
    "motivation_blocks.yaml",
    "question_archetypes.yaml",
    "rubric.yaml",
    "behavioral_bank.yaml",
)
BRIEF_IDS = {
    "resume_engine",
    "networking_pipeline",
    "ecloud_extraction",
    "autismgpt_growth",
    "marketplace_roi",
    "ant_risk_analysis",
}
REQUIRED_BRIEF_KEYS = {
    "id",
    "title",
    "track",
    "ledger_refs",
    "one_liner",
    "user_and_problem",
    "why_i_built_it",
    "architecture_decisions",
    "scale_failure_modes",
    "the_one_metric",
    "proof_keywords",
    "retrieval_tags",
    "reframe_ceiling",
    "usage",
}
LIST_BRIEF_KEYS = {
    "ledger_refs",
    "architecture_decisions",
    "scale_failure_modes",
    "proof_keywords",
    "retrieval_tags",
}
ARCHETYPE_IDS = {
    "project_deep_dive",
    "ai_coding_workflow",
    "founder_motivation",
}
RUBRIC_AXES = {
    "agency",
    "judgment",
    "failure_mode",
    "honesty",
    "ai_fluency",
    "compression",
    "fit",
}
BEHAVIORAL_IDS = {
    "ambiguity_shifting_priorities",
    "hard_tradeoff",
    "failure_or_mistake",
    "conflict_or_pushback",
    "ownership_without_authority",
    "learning_under_pressure",
}
STAR_FIELDS = {"situation", "task", "action", "result"}


def _load_yaml(filename):
    return yaml.safe_load((BANK_ROOT / filename).read_text(encoding="utf-8"))


def _mapping_list(data, collection_key):
    collection = data[collection_key]
    assert isinstance(collection, list), f"{collection_key} must be a list"
    assert all(
        isinstance(record, dict) for record in collection
    ), f"every {collection_key} entry must be a mapping"
    return collection


def _collect_achievement_ids(node):
    achievement_ids = set()
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "achievements":
                if isinstance(value, dict):
                    entries = value.values()
                elif isinstance(value, list):
                    entries = value
                else:
                    entries = ()
                for entry in entries:
                    if isinstance(entry, dict) and isinstance(entry.get("id"), str):
                        achievement_ids.add(entry["id"])
                    achievement_ids.update(_collect_achievement_ids(entry))
            else:
                achievement_ids.update(_collect_achievement_ids(value))
    elif isinstance(node, list):
        for value in node:
            achievement_ids.update(_collect_achievement_ids(value))
    return achievement_ids


@pytest.mark.parametrize("filename", YAML_FILES)
def test_yaml_files_parse_to_mappings(filename):
    assert isinstance(_load_yaml(filename), dict)


def test_narrative_bank_has_exact_approved_briefs_and_exclusions():
    briefs = _mapping_list(
        _load_yaml("narrative_bank.yaml"),
        "project_briefs",
    )

    assert len(briefs) == len(BRIEF_IDS)
    assert all(isinstance(brief.get("id"), str) for brief in briefs)
    assert {brief["id"] for brief in briefs} == BRIEF_IDS
    serialized_briefs = yaml.safe_dump(briefs).casefold()
    assert "nuonc" not in serialized_briefs
    assert "modylife" not in serialized_briefs


def test_narrative_briefs_satisfy_schema_and_ledger_contract():
    briefs = _mapping_list(
        _load_yaml("narrative_bank.yaml"),
        "project_briefs",
    )
    ledger = yaml.safe_load(
        (REPO_ROOT / "career_ledger.yaml").read_text(encoding="utf-8")
    )
    achievement_ids = _collect_achievement_ids(ledger)

    for brief_index, brief in enumerate(briefs):
        brief_context = f"brief[{brief_index}] {brief.get('id')!r}"
        missing_keys = REQUIRED_BRIEF_KEYS - brief.keys()
        assert not missing_keys, f"{brief_context}: missing {sorted(missing_keys)}"

        for key in LIST_BRIEF_KEYS:
            assert isinstance(
                brief[key], list
            ), f"{brief_context}.{key} must be a list"
            assert brief[key], f"{brief_context}.{key} must not be empty"

        for decision_index, decision in enumerate(brief["architecture_decisions"]):
            decision_context = (
                f"{brief_context}.architecture_decisions[{decision_index}]"
            )
            assert isinstance(
                decision, dict
            ), f"{decision_context} must be a mapping"
            missing_decision_keys = {
                "choice",
                "reason",
                "tradeoff_accepted",
            } - decision.keys()
            assert not missing_decision_keys, (
                f"{decision_context}: missing {sorted(missing_decision_keys)}"
            )

        for failure_index, failure_mode in enumerate(brief["scale_failure_modes"]):
            failure_context = (
                f"{brief_context}.scale_failure_modes[{failure_index}]"
            )
            assert isinstance(
                failure_mode, dict
            ), f"{failure_context} must be a mapping"
            missing_failure_keys = {
                "bottleneck",
                "why",
                "what_id_change",
            } - failure_mode.keys()
            assert not missing_failure_keys, (
                f"{failure_context}: missing {sorted(missing_failure_keys)}"
            )
            assert failure_mode.get("_status") == "draft_needs_confirmation", (
                f"{failure_context}._status must be draft_needs_confirmation"
            )

        assert len(brief["one_liner"].split()) <= 25, (
            f"{brief_context}.one_liner exceeds 25 words"
        )
        unknown_refs = set(brief["ledger_refs"]) - achievement_ids
        assert not unknown_refs, f"{brief_context}: unknown ledger refs {unknown_refs}"


def test_question_archetypes_have_exact_approved_ids():
    archetypes = _mapping_list(_load_yaml("question_archetypes.yaml"), "archetypes")
    assert len(archetypes) == len(ARCHETYPE_IDS)
    assert all(isinstance(archetype.get("id"), str) for archetype in archetypes)
    assert {archetype["id"] for archetype in archetypes} == ARCHETYPE_IDS


def test_rubric_axes_are_exact_and_weights_remain_todo():
    rubric = _load_yaml("rubric.yaml")
    axes = _mapping_list(rubric, "rubric")
    axis_ids = [axis.get("axis") for axis in axes]

    assert len(axes) == len(RUBRIC_AXES)
    assert all(
        isinstance(axis_id, str) for axis_id in axis_ids
    ), "every rubric entry must have a string axis"
    assert len(axis_ids) == len(set(axis_ids))
    assert set(axis_ids) == RUBRIC_AXES
    for axis_index, axis in enumerate(axes):
        axis_context = f"rubric[{axis_index}] {axis['axis']!r}"
        assert "id" not in axis, f"{axis_context} must be identified only by axis"
        assert axis.get("weight") == "TODO", f"{axis_context}.weight must be TODO"


def test_behavioral_bank_contains_six_unfilled_star_entries():
    behavioral = _load_yaml("behavioral_bank.yaml")
    entries = _mapping_list(behavioral, "behavioral")
    entry_ids = [entry.get("id") for entry in entries]

    assert len(entries) == len(BEHAVIORAL_IDS), (
        f"expected {len(BEHAVIORAL_IDS)} behavioral entries, got {len(entries)}"
    )
    assert all(
        isinstance(entry_id, str) for entry_id in entry_ids
    ), "every behavioral entry must have a string id"
    assert len(entry_ids) == len(set(entry_ids)), "behavioral entry IDs must be unique"
    assert set(entry_ids) == BEHAVIORAL_IDS, (
        f"behavioral IDs mismatch: got {sorted(entry_ids)}"
    )

    for entry_index, entry in enumerate(entries):
        entry_context = f"behavioral[{entry_index}] {entry['id']!r}"
        missing_keys = {"question_pattern", "star", "source_brief"} - entry.keys()
        assert not missing_keys, f"{entry_context}: missing {sorted(missing_keys)}"
        assert isinstance(
            entry["question_pattern"], list
        ), f"{entry_context}.question_pattern must be a list"
        assert entry[
            "question_pattern"
        ], f"{entry_context}.question_pattern must not be empty"
        assert isinstance(
            entry["star"], dict
        ), f"{entry_context}.star must be a mapping"
        missing_star_fields = STAR_FIELDS - entry["star"].keys()
        assert not missing_star_fields, (
            f"{entry_context}.star: missing {sorted(missing_star_fields)}"
        )
        for field in STAR_FIELDS:
            assert entry["star"][field] == "TODO", (
                f"{entry_context}.star.{field} must be TODO"
            )
        assert entry["source_brief"] == "TODO", (
            f"{entry_context}.source_brief must be TODO"
        )


def test_workflow_review_anecdote_remains_human_owned():
    workflow_data = _load_yaml("workflow_narrative.yaml")
    workflow = workflow_data["workflow"]
    assert isinstance(workflow, dict), "workflow must be a mapping"
    anecdote = workflow["review_discipline_anecdote"]
    assert isinstance(
        anecdote, dict
    ), "workflow.review_discipline_anecdote must be a mapping"

    expected_todo_fields = {
        "situation",
        "what_the_agent_produced",
        "how_i_caught_it",
        "correction_and_result",
    }
    assert all(anecdote[field] == "TODO" for field in expected_todo_fields)
    assert anecdote["_status"] == "draft_needs_confirmation"


def test_company_specific_motivation_blocks_remain_empty():
    motivation_data = _load_yaml("motivation_blocks.yaml")
    motivation = motivation_data["motivation"]
    assert isinstance(motivation, dict), "motivation must be a mapping"
    assert motivation["per_company"] == []


def test_readme_records_reconciliation_and_human_review_rules():
    readme = (BANK_ROOT / "README.md").read_text(encoding="utf-8").casefold()

    semantic_units = []
    active_heading = ""
    for paragraph in re.split(r"\n\s*\n", readme):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        headings = re.findall(r"^\s*#{1,6}\s+(.+)$", paragraph, re.MULTILINE)
        if headings:
            active_heading = headings[-1]
        semantic_units.append(f"{active_heading}\n{paragraph}")

    def has_semantic_unit(*concepts):
        return any(
            all(
                any(
                    re.search(pattern, unit, re.DOTALL)
                    for pattern in alternatives
                )
                for alternatives in concepts
            )
            for unit in semantic_units
        )

    assert has_semantic_unit(
        (r"\bnuonc\b",),
        (r"\bunconfirmed\b", r"\bnot confirmed\b", r"\bdiscrepanc\w*\b"),
        (
            r"\bno (?:project )?brief\b",
            r"\bbrief\b.*\bnot created\b",
            r"\bnot creat\w*\b.*\bbrief\b",
        ),
    )
    assert has_semantic_unit(
        (r"\bnetworking_pipeline\b",),
        (r"\bcurrent\b",),
        (r"\barchitecture\b",),
        (r"\breconcil\w*\b", r"\btodo\b", r"\bmismatch\b"),
    )
    assert any(
        re.search(pattern, unit, re.DOTALL)
        for unit in semantic_units
        for pattern in (
            r"\bhuman (?:factual )?review (?:is|remains) "
            r"(?:required|mandatory)\b.*\b(?:before|prior to) "
            r"(?:submission|submitting)\b",
            r"\b(?:must|shall) (?:undergo|receive) human "
            r"(?:factual )?review\b.*\b(?:before|prior to) "
            r"(?:submission|submitting)\b",
            r"\b(?:before|prior to) (?:submission|submitting)\b.*"
            r"\bhuman (?:factual )?review (?:is|remains) "
            r"(?:required|mandatory)\b",
            r"\b(?:before|prior to) (?:submission|submitting)\b.*"
            r"\b(?:must|shall) (?:undergo|receive) human "
            r"(?:factual )?review\b",
        )
    )
    assert any(
        re.search(pattern, unit, re.DOTALL)
        for unit in semantic_units
        for pattern in (
            r"\bnever auto[- ]ship\b",
            r"\bmust not auto[- ]ship\b",
            r"\bcannot auto[- ]ship\b",
            r"\bauto[- ]shipping (?:is|remains) "
            r"(?:prohibited|disabled)\b",
        )
    )
    assert any(
        re.search(pattern, unit, re.DOTALL)
        for unit in semantic_units
        for pattern in (
            r"\bproject briefs double as star\b",
            r"\bproject briefs (?:can|may) be reused "
            r"(?:as|for) star\b",
            r"\bproject briefs (?:supply|provide)\b.*\bstar\b",
            r"\b(?:for|as) star\b.*\bproject briefs "
            r"(?:can|may) be reused\b",
        )
    )
