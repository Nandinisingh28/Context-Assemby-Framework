"""
TDD — tests for modules/context_builder.py
Run: pytest tests/test_context_builder.py -v

SRS 4.2 requirements being tested:
  - Raw answers normalize into canonical context schema
  - Context object has all required fields
  - Domain-specific fields stored (allergens, emergency_type, etc.)
  - Validation catches missing required fields
  - Validated context saves to DB and returns a UUID
  - Saved context can be retrieved from DB intact
  - No inference — values reflect user input only
"""

import pytest
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TEST_DB = "/tmp/caf_test_ctx.db"

# ── Fixture: point DB to test path and wipe before each test ─────────────
@pytest.fixture(autouse=True)
def clean_db(monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)
    from storage.db import init_db
    init_db()
    yield
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)


# ── Reusable sample answers ───────────────────────────────────────────────
@pytest.fixture
def full_answers():
    return {
        "sop_category":    "Allergen & Safety Protocol",
        "task_objective":  "Prevent peanut cross-contamination in open kitchen",
        "target_audience": "Kitchen Staff (no formal training)",
        "tone":            "Warning-Heavy (for safety-critical procedures)",
        "constraints":     ["FSSAI compliance (India Food Safety)", "HACCP standards"],
        "output_format":   "Numbered step-by-step procedure",
        "risk_level":      "high",
        "allergens_involved": ["Peanuts", "Tree Nuts"],
        "additional_notes": "Post this SOP near prep station in Hindi and English.",
    }


@pytest.fixture
def minimal_answers():
    """Only required fields filled — no optional fields."""
    return {
        "sop_category":    "Opening / Closing Checklist",
        "task_objective":  "Morning opening procedure for front-of-house",
        "target_audience": "Front-of-House / Waiting Staff",
        "tone":            "Checklist Style (for daily operational use)",
        "output_format":   "Checklist (tick-box format)",
        "risk_level":      "low",
    }


# ── TEST 1: build_context returns a dict ─────────────────────────────────
def test_build_context_returns_dict(full_answers):
    from modules.context_builder import build_context
    ctx = build_context(full_answers)
    assert isinstance(ctx, dict)


# ── TEST 2: all canonical base fields present ────────────────────────────
def test_build_context_has_all_base_fields(full_answers):
    from modules.context_builder import build_context
    ctx = build_context(full_answers)
    required_keys = {"objective", "audience", "tone", "constraints",
                     "output_format", "risk_level", "sop_category"}
    for key in required_keys:
        assert key in ctx, f"Missing base field: '{key}'"


# ── TEST 3: objective maps from task_objective ────────────────────────────
def test_build_context_maps_objective(full_answers):
    from modules.context_builder import build_context
    ctx = build_context(full_answers)
    assert ctx["objective"] == full_answers["task_objective"]


# ── TEST 4: audience maps from target_audience ───────────────────────────
def test_build_context_maps_audience(full_answers):
    from modules.context_builder import build_context
    ctx = build_context(full_answers)
    assert ctx["audience"] == full_answers["target_audience"]


# ── TEST 5: constraints is always a list ─────────────────────────────────
def test_build_context_constraints_is_list(full_answers):
    from modules.context_builder import build_context
    ctx = build_context(full_answers)
    assert isinstance(ctx["constraints"], list)


# ── TEST 6: constraints empty list when nothing selected ─────────────────
def test_build_context_constraints_empty_when_none(minimal_answers):
    from modules.context_builder import build_context
    ctx = build_context(minimal_answers)
    assert ctx["constraints"] == []


# ── TEST 7: risk_level is exactly low / medium / high ────────────────────
def test_build_context_risk_level_valid(full_answers):
    from modules.context_builder import build_context
    ctx = build_context(full_answers)
    assert ctx["risk_level"] in ("low", "medium", "high")


# ── TEST 8: domain-specific field allergens_involved stored ──────────────
def test_build_context_stores_allergens(full_answers):
    from modules.context_builder import build_context
    ctx = build_context(full_answers)
    assert "allergens_involved" in ctx
    assert isinstance(ctx["allergens_involved"], list)
    assert "Peanuts" in ctx["allergens_involved"]


# ── TEST 9: additional_notes stored when provided ────────────────────────
def test_build_context_stores_additional_notes(full_answers):
    from modules.context_builder import build_context
    ctx = build_context(full_answers)
    assert "additional_notes" in ctx
    assert ctx["additional_notes"] == full_answers["additional_notes"]


# ── TEST 10: additional_notes defaults to empty string when absent ────────
def test_build_context_additional_notes_defaults_empty(minimal_answers):
    from modules.context_builder import build_context
    ctx = build_context(minimal_answers)
    assert ctx.get("additional_notes", "") == ""


# ── TEST 11: validate_context passes on complete context ─────────────────
def test_validate_context_passes_complete(full_answers):
    from modules.context_builder import build_context, validate_context
    ctx    = build_context(full_answers)
    errors = validate_context(ctx)
    assert errors == [], f"Unexpected errors: {errors}"


# ── TEST 12: validate_context catches missing objective ───────────────────
def test_validate_context_catches_missing_objective(full_answers):
    from modules.context_builder import build_context, validate_context
    ctx = build_context(full_answers)
    ctx["objective"] = ""
    errors = validate_context(ctx)
    assert any("objective" in e.lower() for e in errors)


# ── TEST 13: validate_context catches missing risk_level ─────────────────
def test_validate_context_catches_missing_risk_level(full_answers):
    from modules.context_builder import build_context, validate_context
    ctx = build_context(full_answers)
    ctx["risk_level"] = ""
    errors = validate_context(ctx)
    assert any("risk" in e.lower() for e in errors)


# ── TEST 14: save_context returns a non-empty string UUID ─────────────────
def test_save_context_returns_uuid(full_answers):
    from modules.context_builder import build_context, save_context
    ctx    = build_context(full_answers)
    ctx_id = save_context(ctx)
    assert isinstance(ctx_id, str)
    assert len(ctx_id) > 0


# ── TEST 15: save_context writes a row to the contexts table ─────────────
def test_save_context_persists_to_db(full_answers, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.context_builder import build_context, save_context
    from storage.db import get_conn
    ctx    = build_context(full_answers)
    ctx_id = save_context(ctx)
    conn   = get_conn()
    row    = conn.execute(
        "SELECT id, data FROM contexts WHERE id = ?", (ctx_id,)
    ).fetchone()
    conn.close()
    assert row is not None, "No row found in contexts table after save"
    assert row[0] == ctx_id


# ── TEST 16: saved context data round-trips through JSON cleanly ──────────
def test_save_context_data_round_trips(full_answers, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.context_builder import build_context, save_context
    from storage.db import get_conn
    ctx    = build_context(full_answers)
    ctx_id = save_context(ctx)
    conn   = get_conn()
    row    = conn.execute(
        "SELECT data FROM contexts WHERE id = ?", (ctx_id,)
    ).fetchone()
    conn.close()
    recovered = json.loads(row[0])
    assert recovered["objective"]  == ctx["objective"]
    assert recovered["risk_level"] == ctx["risk_level"]
    assert recovered["audience"]   == ctx["audience"]


# ── TEST 17: two saves produce two different IDs ──────────────────────────
def test_save_context_unique_ids(full_answers):
    from modules.context_builder import build_context, save_context
    ctx  = build_context(full_answers)
    id1  = save_context(ctx)
    id2  = save_context(ctx)
    assert id1 != id2
