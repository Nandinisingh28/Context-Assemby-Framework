"""
TDD — tests for modules/variant_generator.py
Run: pytest tests/test_variant_generator.py -v

SRS 4.5 requirements being tested:
  - Exactly 3 variants generated per instruction
  - All variants share the same base context values
  - Each variant has a visibly different section ordering
  - All variants linked to parent_instruction_id in DB
  - No automatic ranking or selection
  - Each variant has a label describing its structure
"""

import pytest
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TEST_DB = "/tmp/caf_test_variants.db"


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
        "constraints":        ["FSSAI compliance", "HACCP standards"],
        "output_format":      "Numbered step-by-step procedure",
        "risk_level":         "high",
        "allergens_involved": ["Peanuts", "Tree Nuts"],
        "emergency_type":     "",
        "prior_experience":   "",
        "additional_notes":   "Post near prep station.",
    }


@pytest.fixture
def parent_instruction_id(sample_ctx, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.context_builder import save_context
    from modules.assembly_engine import save_instruction
    ctx_id = save_context(sample_ctx)
    return save_instruction(ctx_id, "Base SOP content", 1, "Initial")


# ── TEST 1: generate_variants returns a list ──────────────────────────────
def test_generate_variants_returns_list(sample_ctx, parent_instruction_id):
    from modules.variant_generator import generate_variants
    variants = generate_variants(sample_ctx, parent_instruction_id)
    assert isinstance(variants, list)


# ── TEST 2: exactly 3 variants generated ─────────────────────────────────
def test_generate_variants_returns_three(sample_ctx, parent_instruction_id):
    from modules.variant_generator import generate_variants
    variants = generate_variants(sample_ctx, parent_instruction_id)
    assert len(variants) == 3


# ── TEST 3: each variant has required keys ────────────────────────────────
def test_generate_variants_has_required_keys(sample_ctx, parent_instruction_id):
    from modules.variant_generator import generate_variants
    variants = generate_variants(sample_ctx, parent_instruction_id)
    required = {"id", "label", "content"}
    for v in variants:
        missing = required - set(v.keys())
        assert not missing, f"Variant missing keys: {missing}"


# ── TEST 4: each variant has non-empty content ────────────────────────────
def test_generate_variants_non_empty_content(sample_ctx, parent_instruction_id):
    from modules.variant_generator import generate_variants
    variants = generate_variants(sample_ctx, parent_instruction_id)
    for v in variants:
        assert len(v["content"].strip()) > 0, f"Variant '{v['label']}' has empty content"


# ── TEST 5: each variant has a non-empty label ────────────────────────────
def test_generate_variants_has_labels(sample_ctx, parent_instruction_id):
    from modules.variant_generator import generate_variants
    variants = generate_variants(sample_ctx, parent_instruction_id)
    for v in variants:
        assert isinstance(v["label"], str)
        assert len(v["label"]) > 0


# ── TEST 6: all 3 variant labels are distinct ─────────────────────────────
def test_generate_variants_distinct_labels(sample_ctx, parent_instruction_id):
    from modules.variant_generator import generate_variants
    variants = generate_variants(sample_ctx, parent_instruction_id)
    labels = [v["label"] for v in variants]
    assert len(labels) == len(set(labels)), "Variant labels must be unique"


# ── TEST 7: all 3 variant contents are different from each other ──────────
def test_generate_variants_contents_differ(sample_ctx, parent_instruction_id):
    from modules.variant_generator import generate_variants
    variants = generate_variants(sample_ctx, parent_instruction_id)
    contents = [v["content"] for v in variants]
    assert contents[0] != contents[1], "Variant A and B must differ"
    assert contents[1] != contents[2], "Variant B and C must differ"
    assert contents[0] != contents[2], "Variant A and C must differ"


# ── TEST 8: all variants contain the objective ────────────────────────────
def test_generate_variants_all_contain_objective(sample_ctx, parent_instruction_id):
    from modules.variant_generator import generate_variants
    variants = generate_variants(sample_ctx, parent_instruction_id)
    for v in variants:
        assert sample_ctx["objective"] in v["content"], \
            f"Variant '{v['label']}' missing objective"


# ── TEST 9: all variants contain the audience ─────────────────────────────
def test_generate_variants_all_contain_audience(sample_ctx, parent_instruction_id):
    from modules.variant_generator import generate_variants
    variants = generate_variants(sample_ctx, parent_instruction_id)
    for v in variants:
        assert sample_ctx["audience"] in v["content"], \
            f"Variant '{v['label']}' missing audience"


# ── TEST 10: all variants contain the risk_level ─────────────────────────
def test_generate_variants_all_contain_risk_level(sample_ctx, parent_instruction_id):
    from modules.variant_generator import generate_variants
    variants = generate_variants(sample_ctx, parent_instruction_id)
    for v in variants:
        assert sample_ctx["risk_level"] in v["content"], \
            f"Variant '{v['label']}' missing risk_level"


# ── TEST 11: all 3 variants saved to DB ───────────────────────────────────
def test_generate_variants_persisted_to_db(sample_ctx, parent_instruction_id, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.variant_generator import generate_variants
    from storage.db import get_conn
    variants = generate_variants(sample_ctx, parent_instruction_id)
    conn = get_conn()
    rows = conn.execute(
        "SELECT id FROM variants WHERE parent_instruction_id = ?",
        (parent_instruction_id,)
    ).fetchall()
    conn.close()
    assert len(rows) == 3


# ── TEST 12: variants linked to correct parent_instruction_id ─────────────
def test_generate_variants_correct_parent_link(sample_ctx, parent_instruction_id, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.variant_generator import generate_variants
    from storage.db import get_conn
    generate_variants(sample_ctx, parent_instruction_id)
    conn = get_conn()
    rows = conn.execute(
        "SELECT parent_instruction_id FROM variants WHERE parent_instruction_id = ?",
        (parent_instruction_id,)
    ).fetchall()
    conn.close()
    for row in rows:
        assert row[0] == parent_instruction_id


# ── TEST 13: variant IDs are unique ──────────────────────────────────────
def test_generate_variants_unique_ids(sample_ctx, parent_instruction_id):
    from modules.variant_generator import generate_variants
    variants = generate_variants(sample_ctx, parent_instruction_id)
    ids = [v["id"] for v in variants]
    assert len(ids) == len(set(ids)), "Variant IDs must be unique"


# ── TEST 14: no placeholder remains in any variant ───────────────────────
def test_generate_variants_no_unfilled_placeholders(sample_ctx, parent_instruction_id):
    from modules.variant_generator import generate_variants
    variants = generate_variants(sample_ctx, parent_instruction_id)
    for v in variants:
        assert "{{" not in v["content"], f"Unfilled placeholder in variant '{v['label']}'"
        assert "}}" not in v["content"], f"Unfilled placeholder in variant '{v['label']}'"


# ── TEST 15: calling twice produces 6 rows total (no overwrite) ───────────
def test_generate_variants_does_not_overwrite(sample_ctx, parent_instruction_id, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.variant_generator import generate_variants
    from storage.db import get_conn
    generate_variants(sample_ctx, parent_instruction_id)
    generate_variants(sample_ctx, parent_instruction_id)
    conn = get_conn()
    count = conn.execute(
        "SELECT COUNT(*) FROM variants WHERE parent_instruction_id = ?",
        (parent_instruction_id,)
    ).fetchone()[0]
    conn.close()
    assert count == 6
