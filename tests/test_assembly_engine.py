"""
TDD — tests for modules/assembly_engine.py
Run: pytest tests/test_assembly_engine.py -v

SRS 4.3 requirements being tested:
  - Template-based assembly only
  - Deterministic output — same context = same output every time
  - All context placeholders filled in output
  - No unfilled placeholders remain in output
  - Manual edits tracked
  - save_instruction writes to DB and returns UUID
  - Version number increments correctly per context
"""

import pytest
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TEST_DB = "/tmp/caf_test_assembly.db"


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


@pytest.fixture
def sample_ctx():
    return {
        "sop_category":       "Allergen & Safety Protocol",
        "objective":          "Prevent peanut cross-contamination in open kitchen",
        "audience":           "Kitchen Staff (no formal training)",
        "tone":               "Warning-Heavy (for safety-critical procedures)",
        "constraints":        ["FSSAI compliance", "HACCP standards", "Allergen declaration mandatory"],
        "output_format":      "Numbered step-by-step procedure",
        "risk_level":         "high",
        "allergens_involved": ["Peanuts", "Tree Nuts"],
        "emergency_type":     "",
        "prior_experience":   "",
        "additional_notes":   "Post near prep station in Hindi and English.",
    }


@pytest.fixture
def minimal_ctx():
    return {
        "sop_category":       "Opening / Closing Checklist",
        "objective":          "Morning opening procedure",
        "audience":           "Front-of-House / Waiting Staff",
        "tone":               "Checklist Style (for daily operational use)",
        "constraints":        [],
        "output_format":      "Checklist (tick-box format)",
        "risk_level":         "low",
        "allergens_involved": [],
        "emergency_type":     "",
        "prior_experience":   "",
        "additional_notes":   "",
    }


@pytest.fixture
def saved_context_id(sample_ctx, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.context_builder import save_context
    return save_context(sample_ctx)


# ── TEST 1: load_template returns a non-empty string ─────────────────────
def test_load_template_returns_string():
    from modules.assembly_engine import load_template
    tmpl = load_template()
    assert isinstance(tmpl, str)
    assert len(tmpl) > 0


# ── TEST 2: template contains all required placeholders ──────────────────
def test_template_has_all_placeholders():
    from modules.assembly_engine import load_template
    tmpl = load_template()
    required = [
        "{{sop_category}}", "{{objective}}", "{{audience}}",
        "{{tone}}", "{{constraints}}", "{{output_format}}",
        "{{risk_level}}", "{{additional_notes}}"
    ]
    for placeholder in required:
        assert placeholder in tmpl, f"Template missing placeholder: {placeholder}"


# ── TEST 3: assemble returns a non-empty string ───────────────────────────
def test_assemble_returns_string(sample_ctx):
    from modules.assembly_engine import assemble
    result = assemble(sample_ctx)
    assert isinstance(result, str)
    assert len(result) > 0


# ── TEST 4: assemble fills objective into output ──────────────────────────
def test_assemble_fills_objective(sample_ctx):
    from modules.assembly_engine import assemble
    result = assemble(sample_ctx)
    assert sample_ctx["objective"] in result


# ── TEST 5: assemble fills audience into output ───────────────────────────
def test_assemble_fills_audience(sample_ctx):
    from modules.assembly_engine import assemble
    result = assemble(sample_ctx)
    assert sample_ctx["audience"] in result


# ── TEST 6: assemble fills risk_level into output ─────────────────────────
def test_assemble_fills_risk_level(sample_ctx):
    from modules.assembly_engine import assemble
    result = assemble(sample_ctx)
    assert sample_ctx["risk_level"] in result


# ── TEST 7: assemble fills all constraints into output ────────────────────
def test_assemble_fills_constraints(sample_ctx):
    from modules.assembly_engine import assemble
    result = assemble(sample_ctx)
    for constraint in sample_ctx["constraints"]:
        assert constraint in result, f"Constraint missing from output: {constraint}"


# ── TEST 8: no unfilled placeholders remain in output ────────────────────
def test_assemble_no_remaining_placeholders(sample_ctx):
    from modules.assembly_engine import assemble
    result = assemble(sample_ctx)
    assert "{{" not in result, "Unfilled placeholder found in assembled output"
    assert "}}" not in result, "Unfilled placeholder found in assembled output"


# ── TEST 9: assemble is deterministic — same input = same output ──────────
def test_assemble_is_deterministic(sample_ctx):
    from modules.assembly_engine import assemble
    result_a = assemble(sample_ctx)
    result_b = assemble(sample_ctx)
    assert result_a == result_b, "Assembly is not deterministic — outputs differ"


# ── TEST 10: assemble handles empty constraints list cleanly ──────────────
def test_assemble_empty_constraints(minimal_ctx):
    from modules.assembly_engine import assemble
    result = assemble(minimal_ctx)
    assert "{{" not in result
    assert isinstance(result, str)


# ── TEST 11: assemble handles empty additional_notes cleanly ──────────────
def test_assemble_empty_additional_notes(minimal_ctx):
    from modules.assembly_engine import assemble
    result = assemble(minimal_ctx)
    assert "{{" not in result


# ── TEST 12: allergens appear in output when present ─────────────────────
def test_assemble_fills_allergens(sample_ctx):
    from modules.assembly_engine import assemble
    result = assemble(sample_ctx)
    for allergen in sample_ctx["allergens_involved"]:
        assert allergen in result, f"Allergen missing from output: {allergen}"


# ── TEST 13: save_instruction returns a UUID string ───────────────────────
def test_save_instruction_returns_uuid(saved_context_id):
    from modules.assembly_engine import save_instruction
    iid = save_instruction(
        context_id  = saved_context_id,
        content     = "Test SOP content",
        version     = 1,
        change_desc = "Initial"
    )
    assert isinstance(iid, str)
    assert len(iid) > 0


# ── TEST 14: save_instruction persists row to DB ──────────────────────────
def test_save_instruction_persists_to_db(saved_context_id, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.assembly_engine import save_instruction
    from storage.db import get_conn
    iid  = save_instruction(saved_context_id, "Test SOP content", 1, "Initial")
    conn = get_conn()
    row  = conn.execute(
        "SELECT id, version, content FROM instructions WHERE id = ?", (iid,)
    ).fetchone()
    conn.close()
    assert row is not None
    assert row[1] == 1
    assert row[2] == "Test SOP content"


# ── TEST 15: get_next_version returns 1 for first instruction ─────────────
def test_get_next_version_starts_at_one(saved_context_id):
    from modules.assembly_engine import get_next_version
    v = get_next_version(saved_context_id)
    assert v == 1


# ── TEST 16: get_next_version increments after each save ─────────────────
def test_get_next_version_increments(saved_context_id):
    from modules.assembly_engine import save_instruction, get_next_version
    save_instruction(saved_context_id, "v1 content", 1, "Initial")
    v = get_next_version(saved_context_id)
    assert v == 2
    save_instruction(saved_context_id, "v2 content", 2, "Edit")
    v = get_next_version(saved_context_id)
    assert v == 3


# ── TEST 17: save_instruction stores change_desc correctly ────────────────
def test_save_instruction_stores_change_desc(saved_context_id, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.assembly_engine import save_instruction
    from storage.db import get_conn
    iid  = save_instruction(saved_context_id, "content", 1, "Manual edit by user")
    conn = get_conn()
    row  = conn.execute(
        "SELECT change_desc FROM instructions WHERE id = ?", (iid,)
    ).fetchone()
    conn.close()
    assert row[0] == "Manual edit by user"
