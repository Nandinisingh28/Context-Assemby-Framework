"""
TDD -- tests for modules/gemini_prefill.py
Run: pytest tests/test_gemini_prefill.py -v

SRS 4.1: Gemini's role is on the Questions page ONLY.
  User describes SOP need in plain language
  -> Gemini extracts and pre-fills structured question answers
  -> User reviews and confirms

Tests cover:
  - Prompt construction (includes question schema, user description, options)
  - Response parsing (JSON extraction, markdown fencing, bad input)
  - Full extraction flow (mocked API, error handling)
  - API key loaded from environment variable (never from UI)
"""

import pytest
import os
import sys
import json
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def sample_questions():
    """Minimal subset of questions matching config/questions.json schema."""
    return [
        {
            "question_id": "sop_category",
            "label": "What type of SOP are you creating?",
            "type": "select",
            "required": True,
            "category": "objective",
            "options": [
                "Food Preparation Procedure",
                "Hygiene & Sanitation Protocol",
                "Allergen & Safety Protocol",
            ],
        },
        {
            "question_id": "task_objective",
            "label": "Describe the specific objective of this SOP",
            "type": "text",
            "required": True,
            "category": "objective",
        },
        {
            "question_id": "target_audience",
            "label": "Who will read and follow this SOP?",
            "type": "select",
            "required": True,
            "category": "audience",
            "options": [
                "Kitchen Staff (no formal training)",
                "Head Chef / Kitchen Manager",
            ],
        },
        {
            "question_id": "tone",
            "label": "What tone should this SOP use?",
            "type": "select",
            "required": True,
            "category": "tone",
            "options": [
                "Simple & Direct (for ground-level staff)",
                "Warning-Heavy (for safety-critical procedures)",
            ],
        },
        {
            "question_id": "constraints",
            "label": "Which compliance standards apply?",
            "type": "multi-select",
            "required": False,
            "category": "constraints",
            "options": [
                "FSSAI compliance (India Food Safety)",
                "HACCP standards (Hazard Analysis Critical Control Points)",
            ],
        },
        {
            "question_id": "output_format",
            "label": "What format should the SOP be structured in?",
            "type": "select",
            "required": True,
            "category": "output_format",
            "options": [
                "Numbered step-by-step procedure",
                "Checklist (tick-box format)",
            ],
        },
        {
            "question_id": "risk_level",
            "label": "What is the risk / sensitivity level?",
            "type": "select",
            "required": True,
            "category": "risk_level",
            "options": ["low", "medium", "high"],
        },
    ]


@pytest.fixture
def sample_description():
    return (
        "I need an SOP for handling peanut allergens in our open kitchen. "
        "It's for untrained kitchen staff and should be very safety-focused. "
        "We need to follow FSSAI and HACCP standards. High risk."
    )


@pytest.fixture
def mock_gemini_json_response():
    """Simulates a well-formed Gemini JSON response."""
    return json.dumps({
        "sop_category": "Allergen & Safety Protocol",
        "task_objective": "Prevent peanut cross-contamination in open kitchen",
        "target_audience": "Kitchen Staff (no formal training)",
        "tone": "Warning-Heavy (for safety-critical procedures)",
        "constraints": [
            "FSSAI compliance (India Food Safety)",
            "HACCP standards (Hazard Analysis Critical Control Points)",
        ],
        "output_format": "Numbered step-by-step procedure",
        "risk_level": "high",
    })


@pytest.fixture
def mock_gemini_fenced_response(mock_gemini_json_response):
    """Simulates a Gemini response wrapped in markdown code fencing."""
    return f"```json\n{mock_gemini_json_response}\n```"


# ======================================================================
#  PROMPT CONSTRUCTION TESTS (no API needed)
# ======================================================================

# -- TEST 1: build_extraction_prompt returns a non-empty string -----------
def test_build_extraction_prompt_returns_string(sample_questions, sample_description):
    from modules.gemini_prefill import build_extraction_prompt
    prompt = build_extraction_prompt(sample_description, sample_questions)
    assert isinstance(prompt, str)
    assert len(prompt) > 0


# -- TEST 2: prompt includes all question_ids from the schema -------------
def test_build_extraction_prompt_includes_all_question_ids(sample_questions, sample_description):
    from modules.gemini_prefill import build_extraction_prompt
    prompt = build_extraction_prompt(sample_description, sample_questions)
    for q in sample_questions:
        assert q["question_id"] in prompt, f"Missing question_id: {q['question_id']}"


# -- TEST 3: prompt includes the user's plain-text description ------------
def test_build_extraction_prompt_includes_user_description(sample_questions, sample_description):
    from modules.gemini_prefill import build_extraction_prompt
    prompt = build_extraction_prompt(sample_description, sample_questions)
    assert sample_description in prompt


# -- TEST 4: prompt includes options for select/multi-select questions ----
def test_build_extraction_prompt_includes_options(sample_questions, sample_description):
    from modules.gemini_prefill import build_extraction_prompt
    prompt = build_extraction_prompt(sample_description, sample_questions)
    for q in sample_questions:
        if q["type"] in ("select", "multi-select") and "options" in q:
            for opt in q["options"]:
                assert opt in prompt, f"Missing option '{opt}' for question '{q['question_id']}'"


# ======================================================================
#  RESPONSE PARSING TESTS (no API needed)
# ======================================================================

# -- TEST 5: parse valid JSON response into a dict -----------------------
def test_parse_extraction_response_valid_json(mock_gemini_json_response):
    from modules.gemini_prefill import parse_extraction_response
    result = parse_extraction_response(mock_gemini_json_response)
    assert isinstance(result, dict)
    assert "sop_category" in result
    assert "task_objective" in result


# -- TEST 6: parsed keys are valid question_ids --------------------------
def test_parse_extraction_response_extracts_correct_keys(
    mock_gemini_json_response, sample_questions
):
    from modules.gemini_prefill import parse_extraction_response
    valid_ids = {q["question_id"] for q in sample_questions}
    result = parse_extraction_response(mock_gemini_json_response)
    for key in result:
        assert key in valid_ids, f"Unexpected key in response: {key}"


# -- TEST 7: handles markdown code fencing from Gemini -------------------
def test_parse_extraction_response_handles_markdown_fencing(mock_gemini_fenced_response):
    from modules.gemini_prefill import parse_extraction_response
    result = parse_extraction_response(mock_gemini_fenced_response)
    assert isinstance(result, dict)
    assert len(result) > 0
    assert "sop_category" in result


# -- TEST 8: returns empty dict on garbage input -------------------------
def test_parse_extraction_response_returns_empty_on_bad_json():
    from modules.gemini_prefill import parse_extraction_response
    result = parse_extraction_response("this is not json at all")
    assert result == {}


# ======================================================================
#  FULL EXTRACTION FLOW TESTS (API mocked)
# ======================================================================

# -- TEST 9: extract_answers returns a dict ------------------------------
def test_extract_answers_returns_dict(
    sample_questions, sample_description, mock_gemini_json_response
):
    from modules.gemini_prefill import extract_answers
    with patch("modules.gemini_prefill._call_gemini", return_value=mock_gemini_json_response):
        with patch("modules.gemini_prefill._get_api_key", return_value="fake-key"):
            result = extract_answers(sample_description, sample_questions)
    assert isinstance(result, dict)


# -- TEST 10: extracted keys are valid question_ids ----------------------
def test_extract_answers_maps_to_valid_question_ids(
    sample_questions, sample_description, mock_gemini_json_response
):
    from modules.gemini_prefill import extract_answers
    valid_ids = {q["question_id"] for q in sample_questions}
    with patch("modules.gemini_prefill._call_gemini", return_value=mock_gemini_json_response):
        with patch("modules.gemini_prefill._get_api_key", return_value="fake-key"):
            result = extract_answers(sample_description, sample_questions)
    for key in result:
        assert key in valid_ids, f"Unexpected key: {key}"


# -- TEST 11: returns empty dict on API failure --------------------------
def test_extract_answers_handles_api_error(sample_questions, sample_description):
    from modules.gemini_prefill import extract_answers
    with patch("modules.gemini_prefill._call_gemini", side_effect=Exception("API error")):
        with patch("modules.gemini_prefill._get_api_key", return_value="fake-key"):
            result = extract_answers(sample_description, sample_questions)
    assert result == {}


# ======================================================================
#  API KEY ENVIRONMENT VARIABLE TESTS
# ======================================================================

# -- TEST 12: _get_api_key reads from GEMINI_API_KEY env var -------------
def test_get_api_key_reads_env_var():
    from modules.gemini_prefill import _get_api_key
    with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key-12345"}):
        assert _get_api_key() == "test-key-12345"


# -- TEST 13: _get_api_key returns empty string when env var not set -----
def test_get_api_key_returns_empty_when_unset():
    from modules.gemini_prefill import _get_api_key
    with patch.dict(os.environ, {}, clear=True), patch("dotenv.load_dotenv"):
        result = _get_api_key()
        assert result == ""
