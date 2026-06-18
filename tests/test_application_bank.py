"""Contract tests for the application answer bank."""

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
STAR_FIELDS = {"situation", "task", "action", "result"}


def _load_yaml(filename):
    return yaml.safe_load((BANK_ROOT / filename).read_text(encoding="utf-8"))


def _normalize_records(data, collection_key):
    collection = data.get(collection_key, data)
    if isinstance(collection, list):
        return collection
    if isinstance(collection, dict):
        records = []
        for record_id, value in collection.items():
            if not isinstance(value, dict):
                continue
            record = dict(value)
            record.setdefault("id", record_id)
            records.append(record)
        return records
    return []


def _collect_achievement_ids(node, inside_achievements=False):
    achievement_ids = set()
    if isinstance(node, dict):
        if inside_achievements and isinstance(node.get("id"), str):
            achievement_ids.add(node["id"])
        for key, value in node.items():
            achievement_ids.update(
                _collect_achievement_ids(
                    value,
                    inside_achievements=inside_achievements
                    or key == "achievements",
                )
            )
    elif isinstance(node, list):
        for value in node:
            achievement_ids.update(
                _collect_achievement_ids(value, inside_achievements)
            )
    return achievement_ids


def _find_records_with_fields(node, required_fields):
    records = []
    if isinstance(node, dict):
        if required_fields.issubset(node):
            records.append(node)
        for value in node.values():
            records.extend(_find_records_with_fields(value, required_fields))
    elif isinstance(node, list):
        for value in node:
            records.extend(_find_records_with_fields(value, required_fields))
    return records


@pytest.mark.parametrize("filename", YAML_FILES)
def test_yaml_files_parse_to_mappings(filename):
    assert isinstance(_load_yaml(filename), dict)


def test_narrative_bank_has_exact_approved_briefs_and_exclusions():
    briefs = _normalize_records(_load_yaml("narrative_bank.yaml"), "briefs")

    assert len(briefs) == len(BRIEF_IDS)
    assert {brief["id"] for brief in briefs} == BRIEF_IDS
    serialized_briefs = yaml.safe_dump(briefs).casefold()
    assert "nuonc" not in serialized_briefs
    assert "modylife" not in serialized_briefs


def test_narrative_briefs_satisfy_schema_and_ledger_contract():
    briefs = _normalize_records(_load_yaml("narrative_bank.yaml"), "briefs")
    ledger = yaml.safe_load(
        (REPO_ROOT / "career_ledger.yaml").read_text(encoding="utf-8")
    )
    achievement_ids = _collect_achievement_ids(ledger)

    for brief in briefs:
        missing_keys = REQUIRED_BRIEF_KEYS - brief.keys()
        assert not missing_keys, f"{brief.get('id')}: missing {sorted(missing_keys)}"

        for key in LIST_BRIEF_KEYS:
            assert isinstance(brief[key], list), f"{brief['id']}.{key} must be a list"
            assert brief[key], f"{brief['id']}.{key} must not be empty"

        for decision in brief["architecture_decisions"]:
            assert {"choice", "reason", "tradeoff_accepted"}.issubset(decision)

        for failure_mode in brief["scale_failure_modes"]:
            assert {"bottleneck", "why", "what_id_change"}.issubset(failure_mode)
            assert failure_mode.get("_status") == "draft_needs_confirmation"

        assert len(brief["one_liner"].split()) <= 25
        unknown_refs = set(brief["ledger_refs"]) - achievement_ids
        assert not unknown_refs, f"{brief['id']}: unknown ledger refs {unknown_refs}"


def test_question_archetypes_have_exact_approved_ids():
    archetypes = _normalize_records(
        _load_yaml("question_archetypes.yaml"), "archetypes"
    )
    assert len(archetypes) == len(ARCHETYPE_IDS)
    assert {archetype["id"] for archetype in archetypes} == ARCHETYPE_IDS


def test_rubric_axes_are_exact_and_weights_remain_todo():
    rubric = _load_yaml("rubric.yaml")
    axes = rubric.get("axes", rubric)

    if isinstance(axes, list):
        normalized_axes = {
            axis.get("id", axis.get("axis")): axis for axis in axes
        }
    else:
        normalized_axes = axes

    assert len(normalized_axes) == len(RUBRIC_AXES)
    assert set(normalized_axes) == RUBRIC_AXES
    assert all(axis["weight"] == "TODO" for axis in normalized_axes.values())


def test_behavioral_bank_contains_six_unfilled_star_entries():
    behavioral = _load_yaml("behavioral_bank.yaml")
    entries = _find_records_with_fields(
        behavioral,
        STAR_FIELDS | {"source_brief"},
    )

    assert len(entries) == 6
    for entry in entries:
        assert all(entry[field] == "TODO" for field in STAR_FIELDS)
        assert entry["source_brief"] == "TODO"


def test_workflow_review_anecdote_remains_human_owned():
    workflow = _load_yaml("workflow_narrative.yaml")
    anecdote = workflow["review_discipline_anecdote"]

    expected_todo_fields = {
        "situation",
        "what_the_agent_produced",
        "how_i_caught_it",
        "correction_and_result",
    }
    assert all(anecdote[field] == "TODO" for field in expected_todo_fields)
    assert anecdote["_status"] == "draft_needs_confirmation"


def test_company_specific_motivation_blocks_remain_empty():
    motivation = _load_yaml("motivation_blocks.yaml")
    assert motivation["per_company"] == []


def test_readme_records_reconciliation_and_human_review_rules():
    readme = (BANK_ROOT / "README.md").read_text(encoding="utf-8").casefold()

    assert "nuonc" in readme
    assert "networking_pipeline" in readme
    assert "never auto-ship" in readme
    assert "human" in readme and "review" in readme
    assert "project briefs" in readme
    assert "star answers" in readme
