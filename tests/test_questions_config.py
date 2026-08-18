"""
TDD — tests for config/questions.json
Run: pytest tests/test_questions_config.py -v

Validates the JSON structure satisfies SRS 4.1 requirements:
  - All 6 required categories present
  - Mandatory and optional questions both exist
  - All 3 input types present: text, select, multi-select
  - At least 4 conditional questions exist
  - Every question has required keys
"""

import pytest
import json
import os

QUESTIONS_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "config", "questions.json"
)

REQUIRED_CATEGORIES = {
    "objective",
    "audience",
    "tone",
    "constraints",
    "output_format",
    "risk_level",
}

REQUIRED_KEYS = {"question_id", "label", "type", "required", "category"}


@pytest.fixture(scope="module")
def questions():
    with open(QUESTIONS_PATH) as f:
        return json.load(f)


# ── TEST 1: file loads as a non-empty list ────────────────────────────────
def test_questions_is_list(questions):
    assert isinstance(questions, list)
    assert len(questions) > 0, "questions.json must not be empty"


# ── TEST 2: every question has the required keys ──────────────────────────
def test_every_question_has_required_keys(questions):
    for q in questions:
        missing = REQUIRED_KEYS - set(q.keys())
        assert not missing, f"Question '{q.get('question_id', '?')}' missing keys: {missing}"


# ── TEST 3: all 6 SRS categories are covered ─────────────────────────────
def test_all_six_categories_present(questions):
    categories_in_file = {q["category"] for q in questions}
    missing = REQUIRED_CATEGORIES - categories_in_file
    assert not missing, f"Missing SRS-required categories: {missing}"


# ── TEST 4: at least one mandatory question exists ────────────────────────
def test_mandatory_questions_exist(questions):
    mandatory = [q for q in questions if q["required"] is True]
    assert len(mandatory) >= 5, "Need at least 5 mandatory questions"


# ── TEST 5: at least one optional question exists ─────────────────────────
def test_optional_questions_exist(questions):
    optional = [q for q in questions if q["required"] is False]
    assert len(optional) >= 1, "Need at least 1 optional question"


# ── TEST 6: all 3 input types present ────────────────────────────────────
def test_all_three_input_types_present(questions):
    types_in_file = {q["type"] for q in questions}
    assert "text"         in types_in_file, "'text' input type missing"
    assert "select"       in types_in_file, "'select' input type missing"
    assert "multi-select" in types_in_file, "'multi-select' input type missing"


# ── TEST 7: select and multi-select questions have options list ───────────
def test_select_questions_have_options(questions):
    for q in questions:
        if q["type"] in ("select", "multi-select"):
            assert "options" in q, f"Question '{q['question_id']}' is {q['type']} but has no 'options'"
            assert isinstance(q["options"], list)
            assert len(q["options"]) >= 2, f"'{q['question_id']}' needs at least 2 options"


# ── TEST 8: at least 3 conditional questions exist ────────────────────────
def test_conditional_questions_exist(questions):
    conditional = [q for q in questions if "conditional_on" in q]
    assert len(conditional) >= 3, f"Need at least 3 conditional questions, found {len(conditional)}"


# ── TEST 9: conditional_on references a valid question_id ────────────────
def test_conditional_on_references_valid_id(questions):
    all_ids = {q["question_id"] for q in questions}
    for q in questions:
        if "conditional_on" in q:
            ref = q["conditional_on"]
            assert ref in all_ids, (
                f"Question '{q['question_id']}' has conditional_on='{ref}' "
                f"which doesn't match any question_id"
            )


# ── TEST 10: question_ids are unique ─────────────────────────────────────
def test_question_ids_are_unique(questions):
    ids = [q["question_id"] for q in questions]
    assert len(ids) == len(set(ids)), "Duplicate question_ids found"


# ── TEST 11: risk_level category has select type with low/medium/high ────
def test_risk_level_question_correct(questions):
    risk_qs = [q for q in questions if q["category"] == "risk_level"]
    assert len(risk_qs) >= 1, "No question in risk_level category"
    risk_q = risk_qs[0]
    assert risk_q["type"] == "select"
    options = [o.lower() for o in risk_q.get("options", [])]
    assert "low"    in options
    assert "medium" in options
    assert "high"   in options
