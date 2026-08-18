"""
TDD — Day 8 Integration Tests
Run: pytest tests/test_integration.py -v

Tests cover:
  - Full end-to-end flow: questions → context → assemble → feedback
  - Edge cases: missing context_id, empty versions, stale session
  - SRS Section 7 — all 6 acceptance criteria verified programmatically
  - Navigation guards: no module crashes on missing session data
  - Determinism: same answers always produce same assembled output
  - Audit trail: iteration chain intact across full demo flow
"""

import pytest
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TEST_DB = "/tmp/caf_test_integration.db"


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
def allergen_answers():
    """Full allergen SOP answers — the demo story scenario."""
    return {
        "sop_category":       "Allergen & Safety Protocol",
        "task_objective":     "Prevent peanut cross-contamination in open kitchen",
        "target_audience":    "Kitchen Staff (no formal training)",
        "tone":               "Warning-Heavy (for safety-critical procedures)",
        "constraints":        ["FSSAI compliance (India Food Safety)", "HACCP standards (Hazard Analysis Critical Control Points)", "Allergen declaration mandatory"],
        "output_format":      "Numbered step-by-step procedure",
        "risk_level":         "high",
        "allergens_involved": ["Peanuts", "Tree Nuts"],
        "additional_notes":   "Post near prep station in Hindi and English.",
    }


@pytest.fixture
def low_risk_answers():
    """Minimal low-risk SOP answers."""
    return {
        "sop_category":    "Opening / Closing Checklist",
        "task_objective":  "Morning opening procedure for front-of-house",
        "target_audience": "Front-of-House / Waiting Staff",
        "tone":            "Checklist Style (for daily operational use)",
        "output_format":   "Checklist (tick-box format)",
        "risk_level":      "low",
    }


# ══════════════════════════════════════════════════════════════════════════
#  SRS SECTION 7 — ACCEPTANCE CRITERIA (all 6 must pass)
# ══════════════════════════════════════════════════════════════════════════

# ── AC1: Structured inputs can be collected via questions ─────────────────
def test_ac1_structured_inputs_collected(allergen_answers):
    from modules.question_engine import load_questions, validate_answers
    questions = load_questions()
    errors    = validate_answers(questions, allergen_answers)
    assert errors == [], f"AC1 FAILED — validation errors: {errors}"


# ── AC2: Context is generated and editable ────────────────────────────────
def test_ac2_context_generated_and_editable(allergen_answers):
    from modules.context_builder import build_context, validate_context
    ctx    = build_context(allergen_answers)
    errors = validate_context(ctx)
    assert errors == [], f"AC2 FAILED — context invalid: {errors}"
    # Editable — we can modify any field
    ctx["tone"] = "Simple & Direct (for ground-level staff)"
    assert ctx["tone"] == "Simple & Direct (for ground-level staff)"
    errors = validate_context(ctx)
    assert errors == [], "AC2 FAILED — context invalid after edit"


# ── AC3: Instructions assembled deterministically ─────────────────────────
def test_ac3_instructions_assembled_deterministically(allergen_answers):
    from modules.context_builder import build_context
    from modules.assembly_engine import assemble
    ctx      = build_context(allergen_answers)
    result_a = assemble(ctx)
    result_b = assemble(ctx)
    result_c = assemble(ctx)
    assert result_a == result_b == result_c, "AC3 FAILED — assembly is not deterministic"
    assert "{{" not in result_a, "AC3 FAILED — unfilled placeholder in output"


# ── AC4: Versions and variants are tracked ────────────────────────────────
def test_ac4_versions_and_variants_tracked(allergen_answers):
    from modules.context_builder import build_context, save_context
    from modules.assembly_engine import assemble, save_instruction, get_next_version
    from modules.version_control import get_versions
    from modules.variant_generator import generate_variants
    from storage.db import get_conn

    ctx    = build_context(allergen_answers)
    ctx_id = save_context(ctx)

    # Save 3 versions
    sop  = assemble(ctx)
    id1  = save_instruction(ctx_id, sop,               get_next_version(ctx_id), "Initial")
    id2  = save_instruction(ctx_id, sop + "\nv2 edit", get_next_version(ctx_id), "Manual edit", id1)
    id3  = save_instruction(ctx_id, sop + "\nv3 edit", get_next_version(ctx_id), "Regen",       id2)

    versions = get_versions(ctx_id)
    assert len(versions) == 3, f"AC4 FAILED — expected 3 versions, got {len(versions)}"
    assert versions[0]["version"] == 1
    assert versions[2]["version"] == 3

    # Generate variants
    variants = generate_variants(ctx, id1)
    assert len(variants) == 3, "AC4 FAILED — expected 3 variants"

    conn  = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM variants WHERE parent_instruction_id = ?", (id1,)).fetchone()[0]
    conn.close()
    assert count == 3, "AC4 FAILED — variants not persisted"


# ── AC5: Feedback is stored consistently ─────────────────────────────────
def test_ac5_feedback_stored_consistently(allergen_answers):
    from modules.context_builder import build_context, save_context
    from modules.assembly_engine import assemble, save_instruction
    from modules.feedback import save_feedback, get_feedback

    ctx    = build_context(allergen_answers)
    ctx_id = save_context(ctx)
    sop    = assemble(ctx)
    iid    = save_instruction(ctx_id, sop, 1, "Initial")

    tags = ["allergen detail missing", "too technical for floor staff"]
    fid  = save_feedback(iid, 1, 3, tags, True, 2, 87.5)
    fb   = get_feedback(fid)

    assert fb["rating"]       == 3,    "AC5 FAILED — rating mismatch"
    assert fb["manual_edits"] == True, "AC5 FAILED — manual_edits mismatch"
    assert fb["regen_cycles"] == 2,    "AC5 FAILED — regen_cycles mismatch"
    assert "allergen detail missing" in fb["tags"], "AC5 FAILED — tag missing"


# ── AC6: No autonomous decision-making exists ─────────────────────────────
def test_ac6_no_autonomous_decisions():
    """
    Verify that no module contains any auto-apply, auto-optimize,
    auto-select, or auto-modify logic.
    """
    import ast
    import os

    FORBIDDEN_PATTERNS = [
        "auto_apply", "auto_optimize", "auto_select", "auto_modify",
        "apply_feedback", "optimize(", "self_modify", "reinforce",
        "random.choice", "random.shuffle", "random.sample",
    ]

    modules_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "modules")
    violations  = []

    for fname in os.listdir(modules_dir):
        if not fname.endswith(".py"):
            continue
        fpath = os.path.join(modules_dir, fname)
        with open(fpath) as f:
            source = f.read()
        for pattern in FORBIDDEN_PATTERNS:
            if pattern in source:
                violations.append(f"{fname}: contains '{pattern}'")

    assert not violations, f"AC6 FAILED — autonomous logic found:\n" + "\n".join(violations)


# ══════════════════════════════════════════════════════════════════════════
#  EDGE CASE TESTS
# ══════════════════════════════════════════════════════════════════════════

# ── EDGE 1: get_versions returns empty list — no crash ────────────────────
def test_edge_get_versions_empty_no_crash():
    from modules.version_control import get_versions
    result = get_versions("does-not-exist")
    assert result == []


# ── EDGE 2: get_latest_version returns None — no crash ───────────────────
def test_edge_get_latest_version_none_no_crash():
    from modules.version_control import get_latest_version
    result = get_latest_version("does-not-exist")
    assert result is None


# ── EDGE 3: rollback on unknown id returns empty string ──────────────────
def test_edge_rollback_unknown_id():
    from modules.version_control import rollback
    result = rollback("does-not-exist")
    assert result == ""


# ── EDGE 4: diff of empty strings doesn't crash ───────────────────────────
def test_edge_diff_empty_strings():
    from modules.version_control import diff_versions
    result = diff_versions("", "")
    assert isinstance(result, str)


# ── EDGE 5: build_context with no answers returns safe defaults ───────────
def test_edge_build_context_empty_answers():
    from modules.context_builder import build_context
    ctx = build_context({})
    assert isinstance(ctx, dict)
    assert isinstance(ctx["constraints"], list)
    assert ctx["risk_level"] == "low"


# ── EDGE 6: assemble with minimal context — no crash, no placeholders ─────
def test_edge_assemble_minimal_context():
    from modules.assembly_engine import assemble
    ctx = {
        "sop_category": "Food Prep", "objective": "Test",
        "audience": "Staff", "tone": "Simple",
        "constraints": [], "output_format": "Steps",
        "risk_level": "low", "allergens_involved": [],
        "emergency_type": "", "prior_experience": "",
        "additional_notes": "",
    }
    result = assemble(ctx)
    assert "{{" not in result
    assert isinstance(result, str)
    assert len(result) > 0


# ── EDGE 7: save_feedback invalid rating raises correctly ─────────────────
def test_edge_feedback_invalid_rating(allergen_answers):
    from modules.context_builder import build_context, save_context
    from modules.assembly_engine import assemble, save_instruction
    from modules.feedback import save_feedback

    ctx    = build_context(allergen_answers)
    ctx_id = save_context(ctx)
    iid    = save_instruction(ctx_id, assemble(ctx), 1, "Initial")

    with pytest.raises(ValueError):
        save_feedback(iid, 1, 0, [], False, 0, 0.0)
    with pytest.raises(ValueError):
        save_feedback(iid, 1, 6, [], False, 0, 0.0)


# ── EDGE 8: get_feedback returns None for unknown ID ─────────────────────
def test_edge_get_feedback_unknown_id():
    from modules.feedback import get_feedback
    assert get_feedback("unknown-000") is None


# ── EDGE 9: generate_variants called twice produces 6 rows — no overwrite ─
def test_edge_variants_no_overwrite(allergen_answers):
    from modules.context_builder import build_context, save_context
    from modules.assembly_engine import assemble, save_instruction
    from modules.variant_generator import generate_variants
    from storage.db import get_conn

    ctx    = build_context(allergen_answers)
    ctx_id = save_context(ctx)
    iid    = save_instruction(ctx_id, assemble(ctx), 1, "Initial")

    generate_variants(ctx, iid)
    generate_variants(ctx, iid)

    conn  = get_conn()
    count = conn.execute(
        "SELECT COUNT(*) FROM variants WHERE parent_instruction_id = ?", (iid,)
    ).fetchone()[0]
    conn.close()
    assert count == 6


# ── EDGE 10: init_db called multiple times — no duplicate tables ──────────
def test_edge_init_db_multiple_calls():
    from storage.db import init_db, get_conn
    init_db()
    init_db()
    init_db()
    conn   = get_conn()
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    conn.close()
    assert len(tables) == len(set(tables)), "Duplicate tables after multiple init_db calls"


# ══════════════════════════════════════════════════════════════════════════
#  FULL DEMO FLOW TEST
# ══════════════════════════════════════════════════════════════════════════

def test_full_demo_flow_allergen_sop(allergen_answers):
    """
    Runs the complete 13-step demo story from the build plan.
    Every module touched in sequence — proves end-to-end integrity.
    """
    from modules.question_engine  import load_questions, validate_answers
    from modules.context_builder  import build_context, validate_context, save_context
    from modules.assembly_engine  import assemble, save_instruction, get_next_version
    from modules.version_control  import get_versions, diff_versions
    from modules.variant_generator import generate_variants
    from modules.feedback         import save_feedback, get_feedback
    from modules.iteration_control import save_iteration_link, get_iteration_chain

    # Step 1-4: Questions validated
    questions = load_questions()
    errors    = validate_answers(questions, allergen_answers)
    assert errors == [], f"Step 1 failed: {errors}"

    # Step 5: Context built and saved
    ctx    = build_context(allergen_answers)
    errors = validate_context(ctx)
    assert errors == [], f"Step 5 failed: {errors}"
    ctx_id = save_context(ctx)
    assert ctx_id

    # Step 6: Instruction assembled
    sop = assemble(ctx)
    assert "{{" not in sop
    assert ctx["objective"] in sop

    # Step 7: Manual edit simulated
    sop_edited = sop + "\n\nSTAFF SIGN-OFF: All staff must acknowledge receipt."

    # Step 8: Version 1 saved
    v1_id = save_instruction(ctx_id, sop_edited, get_next_version(ctx_id), "Manual edit")
    assert v1_id
    versions = get_versions(ctx_id)
    assert len(versions) == 1
    assert versions[0]["version"] == 1

    # Step 9: Feedback submitted
    fid = save_feedback(v1_id, 1, 3, ["allergen detail missing"], True, 0, 45.0)
    fb  = get_feedback(fid)
    assert fb["rating"] == 3

    # Step 10: Regen — new context, new version
    ctx2      = dict(ctx)
    ctx2["constraints"] = ctx["constraints"] + ["Temperature logging required"]
    ctx2_id   = save_context(ctx2)
    sop2      = assemble(ctx2)
    v2_id     = save_instruction(ctx2_id, sop2, get_next_version(ctx2_id), "Regen after feedback")

    # Iteration link recorded
    lid = save_iteration_link(v1_id, v2_id, "regen_after_feedback")
    assert lid
    chain = get_iteration_chain(v1_id)
    assert len(chain) == 1
    assert chain[0]["child_id"] == v2_id

    # Step 11: Diff v1 → v2
    diff = diff_versions(sop_edited, sop2)
    assert isinstance(diff, str)

    # Step 12: Variants generated
    variants = generate_variants(ctx2, v2_id)
    assert len(variants) == 3
    labels = [v["label"] for v in variants]
    assert "Variant A — Procedure-First" in labels
    assert "Variant B — Role-First"      in labels
    assert "Variant C — Risk-First"      in labels

    # Step 13: Final feedback — rating 5
    fid2 = save_feedback(v2_id, 1, 5, ["good — ready to laminate and post"], False, 1, 120.0)
    fb2  = get_feedback(fid2)
    assert fb2["rating"] == 5
    assert "good — ready to laminate and post" in fb2["tags"]
