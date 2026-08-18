"""
modules/question_engine.py
==========================
SRS Section 4.1 — Question Intelligence Engine

Responsibilities:
  - Load questions from config/questions.json
  - Group questions by category (6 SRS-required categories)
  - Determine conditional question visibility based on prior answers
  - Render each question as the correct Streamlit widget
  - Validate that all required questions are answered

Rules:
  - No logic in app.py — all question logic lives here
  - No DB access — this module only reads config and manages UI state
"""

import json
import os
from typing import Any

# ── Category display config ───────────────────────────────────────────────
# Defines label, icon, and render order for all 6 SRS-required categories
CATEGORY_CONFIG = {
    "objective":     {"label": "Task Objective",             "icon": "", "order": 1},
    "audience":      {"label": "Target Audience",            "icon": "", "order": 2},
    "tone":          {"label": "Tone & Style",               "icon": "", "order": 3},
    "constraints":   {"label": "Constraints & Limitations",  "icon": "", "order": 4},
    "output_format": {"label": "Output Structure",           "icon": "", "order": 5},
    "risk_level":    {"label": "Risk / Sensitivity Level",   "icon": "", "order": 6},
}

QUESTIONS_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "config", "questions.json"
)


def load_questions(path: str = QUESTIONS_PATH) -> list:
    """
    Load and return all question definitions from the JSON config.

    Args:
        path: Path to questions.json. Defaults to config/questions.json.

    Returns:
        List of question dicts, each with keys:
        question_id, label, type, required, category.
    """
    with open(path, "r") as f:
        return json.load(f)


def group_by_category(questions: list) -> dict:
    """
    Group questions by their category, in the order defined by CATEGORY_CONFIG.

    Args:
        questions: Full list of question dicts.

    Returns:
        OrderedDict-like dict: {category_key: [question, ...]}
        Categories appear in the order defined in CATEGORY_CONFIG.
        Unknown categories are appended at the end.
    """
    # Build ordered skeleton from CATEGORY_CONFIG
    ordered = {
        cat: []
        for cat in sorted(CATEGORY_CONFIG, key=lambda c: CATEGORY_CONFIG[c]["order"])
    }

    for q in questions:
        cat = q["category"]
        if cat not in ordered:
            ordered[cat] = []   # handle unknown categories gracefully
        ordered[cat].append(q)

    # Remove empty categories so UI stays clean
    return {cat: qs for cat, qs in ordered.items() if qs}


def is_question_visible(q: dict, answers: dict) -> bool:
    """
    Determine whether a question should be shown based on prior answers.

    A question is visible if:
      - It has no conditional_on key (always visible), OR
      - Its conditional_on dependency is answered (non-empty string or non-empty list)

    Args:
        q:       Question dict.
        answers: Current answers dict {question_id: value}.

    Returns:
        True if the question should be rendered, False if it should be hidden.
    """
    if "conditional_on" not in q:
        return True

    dep_id  = q["conditional_on"]
    dep_val = answers.get(dep_id)

    if dep_val is None:
        return False

    req_val = q.get("conditional_value")
    if req_val is not None:
        if isinstance(dep_val, list):
            return req_val in dep_val
        return dep_val == req_val

    if isinstance(dep_val, list):
        return len(dep_val) > 0
    if isinstance(dep_val, str):
        return dep_val.strip() != ""
    return bool(dep_val)


def render_question(q: dict, answers: dict) -> Any:
    """
    Render a single question as a Streamlit widget and return its value.

    Supports all 3 SRS-required input types:
      - text        → st.text_area
      - select      → st.selectbox
      - multi-select → st.multiselect

    Args:
        q:       Question dict.
        answers: Current answers dict (used to check conditional visibility).

    Returns:
        The widget value, or None if the question is not visible.
    """
    import streamlit as st

    if not is_question_visible(q, answers):
        return None

    qid     = q["question_id"]
    label   = q["label"] + (" *" if q["required"] else "")
    helper  = q.get("helper", "")

    if q["type"] == "text":
        val = st.text_area(
            label,
            key=qid,
            help=helper,
            placeholder=q.get("placeholder", ""),
        )

    elif q["type"] == "select":
        val = st.selectbox(
            label,
            options=q["options"],
            index=None,
            key=qid,
            help=helper,
        )

    elif q["type"] == "multi-select":
        val = st.multiselect(
            label,
            options=q["options"],
            key=qid,
            help=helper,
        )

    else:
        val = None

    return val


def render_all_questions(questions: list) -> dict:
    """
    Render all questions grouped by category with section headers.
    Handles conditional visibility — questions only appear when their
    dependency is answered.

    Args:
        questions: Full list of question dicts from load_questions().

    Returns:
        Dict of {question_id: answer_value} for all visible, answered questions.
    """
    import streamlit as st

    answers = {}
    groups  = group_by_category(questions)

    for category, qs in groups.items():
        cfg    = CATEGORY_CONFIG.get(category, {"label": category.title(), "icon": ""})
        icon   = cfg['icon']
        header = f"{icon}  {cfg['label']}" if icon else cfg['label']
        st.subheader(header)

        for q in qs:
            val = render_question(q, answers)
            # Only store if answered (non-empty)
            if val is not None and val != "" and val != []:
                answers[q["question_id"]] = val

        st.divider()

    return answers


def validate_answers(questions: list, answers: dict) -> list:
    """
    Check that all required questions have been answered.

    Args:
        questions: Full list of question dicts.
        answers:   Current answers dict {question_id: value}.

    Returns:
        List of error message strings. Empty list means validation passed.
    """
    errors = []
    for q in questions:
        if not q["required"]:
            continue

        val = answers.get(q["question_id"])
        is_empty = (
            val is None
            or val == ""
            or val == []
        )

        if is_empty:
            clean_label = q["label"].replace("*", "").strip()
            errors.append(f"Required: '{clean_label}'")

    return errors
