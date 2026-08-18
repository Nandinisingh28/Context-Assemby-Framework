"""
modules/context_builder.py
==========================
SRS Section 4.2 — Context Builder Module

Responsibilities:
  - Convert raw question answers into a normalized context object
  - Validate the context object before saving
  - Save context to SQLite and return a UUID
  - No inference or interpretation — values reflect user input only

Context object schema (SRS 4.2):
  {
    "objective":          str,
    "audience":           str,
    "tone":               str,
    "constraints":        list[str],
    "output_format":      str,
    "risk_level":         "low" | "medium" | "high",
    "sop_category":       str,
    # domain-specific extras (restaurant):
    "allergens_involved": list[str],
    "emergency_type":     str,
    "prior_experience":   str,
    "additional_notes":   str,
  }

Rules:
  - No DB logic except calling storage.db functions
  - No Streamlit imports — UI lives in app.py
  - All values come directly from user answers, zero inference
"""

import uuid
import json
from datetime import datetime, timezone

from storage.db import get_conn

# Required fields for validation
REQUIRED_CONTEXT_FIELDS = [
    "objective",
    "audience",
    "tone",
    "output_format",
    "risk_level",
    "sop_category",
]


def build_context(answers: dict) -> dict:
    """
    Map raw question answers to the canonical context schema.

    Handles:
      - Direct field mappings (objective ← task_objective)
      - constraints always normalized to a list
      - Domain-specific optional fields stored when present
      - All missing optional fields default to empty string or empty list

    Args:
        answers: Dict of {question_id: answer_value} from the Question Engine.

    Returns:
        Normalized context dict. No inference — only what the user provided.
    """
    # ── Constraints: always a list ────────────────────────────────────────
    raw_constraints = answers.get("constraints", [])
    if isinstance(raw_constraints, str):
        # handle edge case where a text answer was passed
        constraints = [c.strip() for c in raw_constraints.split(",") if c.strip()]
    elif isinstance(raw_constraints, list):
        constraints = [c.strip() for c in raw_constraints if c.strip()]
    else:
        constraints = []

    # ── Base context (SRS 4.2 schema) ────────────────────────────────────
    ctx = {
        "objective":     answers.get("task_objective", "").strip(),
        "audience":      answers.get("target_audience", "").strip(),
        "tone":          answers.get("tone", "").strip(),
        "constraints":   constraints,
        "output_format": answers.get("output_format", "").strip(),
        "risk_level":    answers.get("risk_level", "low").strip().lower(),
        "sop_category":  answers.get("sop_category", "").strip(),
    }

    # ── Domain-specific extras (restaurant) ──────────────────────────────
    # Allergens — only present when SOP category is allergen-related
    allergens = answers.get("allergens_involved", [])
    ctx["allergens_involved"] = allergens if isinstance(allergens, list) else []

    # Emergency type — only present for emergency SOPs
    ctx["emergency_type"] = answers.get("emergency_type", "").strip() \
        if isinstance(answers.get("emergency_type", ""), str) else ""

    # Prior experience — only present when audience is New Joinee
    ctx["prior_experience"] = answers.get("prior_experience", "").strip() \
        if isinstance(answers.get("prior_experience", ""), str) else ""

    # Additional notes — optional free text
    ctx["additional_notes"] = answers.get("additional_notes", "").strip() \
        if isinstance(answers.get("additional_notes", ""), str) else ""

    return ctx


def validate_context(ctx: dict) -> list:
    """
    Check that all required context fields are non-empty.

    Args:
        ctx: Context dict from build_context().

    Returns:
        List of error message strings. Empty list = validation passed.
    """
    errors = []

    for field in REQUIRED_CONTEXT_FIELDS:
        val = ctx.get(field)
        if val is None or (isinstance(val, str) and val.strip() == ""):
            errors.append(f"Context field '{field}' is required but missing or empty.")

    # risk_level must be one of the three allowed values
    if ctx.get("risk_level") not in ("low", "medium", "high"):
        errors.append(
            f"'risk_level' must be low, medium, or high — got '{ctx.get('risk_level')}'."
        )

    return errors


def save_context(ctx: dict) -> str:
    """
    Persist a validated context object to the contexts table.

    Args:
        ctx: Normalized context dict from build_context().

    Returns:
        UUID string — the new context's primary key.
    """
    ctx_id     = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()

    conn = get_conn()
    conn.execute(
        "INSERT INTO contexts (id, data, created_at) VALUES (?, ?, ?)",
        (ctx_id, json.dumps(ctx), created_at)
    )
    conn.commit()
    conn.close()

    return ctx_id


def load_context(ctx_id: str) -> dict:
    """
    Retrieve a context object from the DB by its ID.

    Args:
        ctx_id: UUID string returned by save_context().

    Returns:
        Context dict, or empty dict if not found.
    """
    conn = get_conn()
    row  = conn.execute(
        "SELECT data FROM contexts WHERE id = ?", (ctx_id,)
    ).fetchone()
    conn.close()

    if row is None:
        return {}
    return json.loads(row[0])
