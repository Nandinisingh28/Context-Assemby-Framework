"""
TDD — tests for modules/question_engine.py
Run: pytest tests/test_question_engine.py -v

SRS 4.1 requirements being tested:
  - Questions grouped into 6 categories
  - Mandatory and optional questions handled
  - Conditional question visibility logic
  - All 3 input types supported
  - Validation catches missing required fields
"""

import pytest
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.question_engine import (
    load_questions,
    group_by_category,
    is_question_visible,
    validate_answers,
)


@pytest.fixture(scope="module")
def questions():
    return load_questions()


# ── TEST 1: load_questions returns a list ────────────────────────────────
def test_load_questions_returns_list(questions):
    assert isinstance(questions, list)
    assert len(questions) > 0


# ── TEST 2: group_by_category returns dict with all 6 categories ─────────
def test_group_by_category_has_all_categories(questions):
    groups = group_by_category(questions)
    required = {"objective", "audience", "tone", "constraints", "output_format", "risk_level"}
    assert required.issubset(set(groups.keys()))


# ── TEST 3: every question lands in exactly one group ────────────────────
def test_group_by_category_no_questions_lost(questions):
    groups = group_by_category(questions)
    total_in_groups = sum(len(qs) for qs in groups.values())
    assert total_in_groups == len(questions)


# ── TEST 4: non-conditional question is always visible ───────────────────
def test_non_conditional_question_always_visible(questions):
    non_conditional = [q for q in questions if "conditional_on" not in q]
    assert len(non_conditional) > 0
    for q in non_conditional:
        assert is_question_visible(q, {}) is True


# ── TEST 5: conditional question hidden when dependency not answered ──────
def test_conditional_question_hidden_when_dependency_empty(questions):
    conditional = [q for q in questions if "conditional_on" in q]
    assert len(conditional) > 0
    for q in conditional:
        # Pass empty answers — dependency not met
        assert is_question_visible(q, {}) is False


# ── TEST 6: conditional question visible when dependency IS answered ───────
def test_conditional_question_visible_when_dependency_met(questions):
    conditional = [q for q in questions if "conditional_on" in q]
    for q in conditional:
        dep_id = q["conditional_on"]
        req_val = q.get("conditional_value")
        # Simulate the dependency being answered
        mock_answers = {dep_id: req_val if req_val is not None else "Some answer"}
        assert is_question_visible(q, mock_answers) is True


# ── TEST 7: validate_answers catches missing required fields ──────────────
def test_validate_answers_catches_missing_required(questions):
    errors = validate_answers(questions, {})
    required_count = len([q for q in questions if q["required"]])
    assert len(errors) == required_count


# ── TEST 8: validate_answers returns empty list when all required filled ──
def test_validate_answers_passes_when_all_required_filled(questions):
    required_qs = [q for q in questions if q["required"]]
    full_answers = {q["question_id"]: "filled" for q in required_qs}
    errors = validate_answers(questions, full_answers)
    assert errors == []


# ── TEST 9: validate_answers ignores optional questions ───────────────────
def test_validate_answers_ignores_optional(questions):
    required_qs  = [q for q in questions if q["required"]]
    optional_qs  = [q for q in questions if not q["required"]]
    # Fill only required, leave optional empty
    answers = {q["question_id"]: "filled" for q in required_qs}
    errors  = validate_answers(questions, answers)
    assert errors == [], f"Optional fields should not trigger errors: {errors}"


# ── TEST 10: group order is deterministic across calls ───────────────────
def test_group_by_category_is_deterministic(questions):
    groups_a = list(group_by_category(questions).keys())
    groups_b = list(group_by_category(questions).keys())
    assert groups_a == groups_b


# ── TEST 11: conditional multi-select dep — visible when list non-empty ──
def test_conditional_visible_when_dependency_is_nonempty_list(questions):
    conditional = [q for q in questions if "conditional_on" in q]
    if not conditional:
        pytest.skip("No conditional questions found")
    q = conditional[0]
    dep_id = q["conditional_on"]
    req_val = q.get("conditional_value")
    mock_answers = {dep_id: [req_val, "item2"] if req_val is not None else ["item1", "item2"]}
    assert is_question_visible(q, mock_answers) is True


# ── TEST 12: conditional hidden when dependency is empty list ────────────
def test_conditional_hidden_when_dependency_is_empty_list(questions):
    conditional = [q for q in questions if "conditional_on" in q]
    if not conditional:
        pytest.skip("No conditional questions found")
    q = conditional[0]
    dep_id = q["conditional_on"]
    mock_answers = {dep_id: []}  # empty list = not answered
    assert is_question_visible(q, mock_answers) is False
