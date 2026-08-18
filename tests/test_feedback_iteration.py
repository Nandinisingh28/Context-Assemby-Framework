"""
TDD — tests for modules/feedback.py and modules/iteration_control.py
Run: pytest tests/test_feedback_iteration.py -v

SRS 4.6 + 4.7 requirements being tested:
  - Rating 1-5 stored correctly
  - Feedback tags stored as JSON list
  - Manual edit flag stored as 0/1
  - Regen cycles count stored
  - Time to finalize stored
  - Feedback linked to correct instruction_id and version
  - Iteration links track parent-child instruction chain
  - get_feedback retrieves saved feedback correctly
  - get_iteration_chain returns full chain in order
  - System stores NO automatic decisions — purely user-driven signals
"""

import pytest
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TEST_DB = "/tmp/caf_test_feedback.db"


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
def instruction_id(monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.context_builder import save_context
    from modules.assembly_engine import save_instruction
    ctx_id = save_context({
        "objective": "Test SOP", "audience": "Kitchen Staff",
        "tone": "Simple", "constraints": [], "output_format": "Steps",
        "risk_level": "low", "sop_category": "Food Prep",
        "allergens_involved": [], "emergency_type": "",
        "prior_experience": "", "additional_notes": "",
    })
    return save_instruction(ctx_id, "Base SOP content", 1, "Initial")


@pytest.fixture
def second_instruction_id(instruction_id, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.context_builder import save_context
    from modules.assembly_engine import save_instruction
    ctx_id = save_context({
        "objective": "Updated SOP", "audience": "Kitchen Staff",
        "tone": "Simple", "constraints": [], "output_format": "Steps",
        "risk_level": "medium", "sop_category": "Food Prep",
        "allergens_involved": [], "emergency_type": "",
        "prior_experience": "", "additional_notes": "",
    })
    return save_instruction(ctx_id, "Updated SOP content", 2, "Regen after feedback", parent_id=instruction_id)


# ══════════════════════════════════════════════════════════════════════════
#  FEEDBACK TESTS
# ══════════════════════════════════════════════════════════════════════════

# ── TEST 1: save_feedback returns a UUID ──────────────────────────────────
def test_save_feedback_returns_uuid(instruction_id):
    from modules.feedback import save_feedback
    fid = save_feedback(
        instruction_id=instruction_id, version=1, rating=4,
        tags=["good — ready to use"], manual_edits=False,
        regen_cycles=0, time_to_finalize=45.0
    )
    assert isinstance(fid, str) and len(fid) > 0


# ── TEST 2: feedback persisted to DB ─────────────────────────────────────
def test_save_feedback_persists_to_db(instruction_id, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.feedback import save_feedback
    from storage.db import get_conn
    fid = save_feedback(instruction_id, 1, 4, ["good — ready to use"], False, 0, 45.0)
    conn = get_conn()
    row  = conn.execute("SELECT id FROM feedback WHERE id = ?", (fid,)).fetchone()
    conn.close()
    assert row is not None


# ── TEST 3: rating stored correctly ──────────────────────────────────────
def test_save_feedback_rating_stored(instruction_id, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.feedback import save_feedback
    from storage.db import get_conn
    fid = save_feedback(instruction_id, 1, 5, [], False, 0, 10.0)
    conn = get_conn()
    row  = conn.execute("SELECT rating FROM feedback WHERE id = ?", (fid,)).fetchone()
    conn.close()
    assert row[0] == 5


# ── TEST 4: rating must be between 1 and 5 ───────────────────────────────
def test_save_feedback_invalid_rating_raises(instruction_id):
    from modules.feedback import save_feedback
    with pytest.raises(ValueError):
        save_feedback(instruction_id, 1, 6, [], False, 0, 0.0)
    with pytest.raises(ValueError):
        save_feedback(instruction_id, 1, 0, [], False, 0, 0.0)


# ── TEST 5: tags stored as JSON list and recovered correctly ──────────────
def test_save_feedback_tags_stored_as_json(instruction_id, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.feedback import save_feedback
    from storage.db import get_conn
    tags = ["missing a critical step", "too long for daily operational use"]
    fid  = save_feedback(instruction_id, 1, 3, tags, True, 1, 120.0)
    conn = get_conn()
    row  = conn.execute("SELECT feedback_tags FROM feedback WHERE id = ?", (fid,)).fetchone()
    conn.close()
    recovered = json.loads(row[0])
    assert recovered == tags


# ── TEST 6: manual_edits stored as integer 0 or 1 ────────────────────────
def test_save_feedback_manual_edits_stored(instruction_id, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.feedback import save_feedback
    from storage.db import get_conn
    fid  = save_feedback(instruction_id, 1, 4, [], True, 2, 60.0)
    conn = get_conn()
    row  = conn.execute("SELECT manual_edits FROM feedback WHERE id = ?", (fid,)).fetchone()
    conn.close()
    assert row[0] == 1


# ── TEST 7: regen_cycles stored correctly ────────────────────────────────
def test_save_feedback_regen_cycles_stored(instruction_id, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.feedback import save_feedback
    from storage.db import get_conn
    fid  = save_feedback(instruction_id, 1, 3, [], False, 5, 200.0)
    conn = get_conn()
    row  = conn.execute("SELECT regen_cycles FROM feedback WHERE id = ?", (fid,)).fetchone()
    conn.close()
    assert row[0] == 5


# ── TEST 8: time_to_finalize stored correctly ─────────────────────────────
def test_save_feedback_time_to_finalize_stored(instruction_id, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.feedback import save_feedback
    from storage.db import get_conn
    fid  = save_feedback(instruction_id, 1, 4, [], False, 0, 99.5)
    conn = get_conn()
    row  = conn.execute("SELECT time_to_finalize FROM feedback WHERE id = ?", (fid,)).fetchone()
    conn.close()
    assert row[0] == 99.5


# ── TEST 9: get_feedback returns correct record ───────────────────────────
def test_get_feedback_returns_correct_record(instruction_id):
    from modules.feedback import save_feedback, get_feedback
    tags = ["compliance reference incorrect"]
    fid  = save_feedback(instruction_id, 1, 2, tags, True, 3, 75.0)
    fb   = get_feedback(fid)
    assert fb is not None
    assert fb["rating"]        == 2
    assert fb["manual_edits"]  == True
    assert fb["regen_cycles"]  == 3
    assert "compliance reference incorrect" in fb["tags"]


# ── TEST 10: get_feedback returns None for unknown id ─────────────────────
def test_get_feedback_none_for_unknown():
    from modules.feedback import get_feedback
    assert get_feedback("nonexistent-000") is None


# ── TEST 11: get_all_feedback_for_instruction returns list ────────────────
def test_get_all_feedback_for_instruction(instruction_id):
    from modules.feedback import save_feedback, get_all_feedback_for_instruction
    save_feedback(instruction_id, 1, 3, ["verbose"], False, 0, 30.0)
    save_feedback(instruction_id, 1, 4, ["good — ready to use"], False, 1, 50.0)
    feedbacks = get_all_feedback_for_instruction(instruction_id)
    assert len(feedbacks) == 2


# ── TEST 12: empty list for instruction with no feedback ──────────────────
def test_get_all_feedback_empty_for_no_feedback(instruction_id):
    from modules.feedback import get_all_feedback_for_instruction
    feedbacks = get_all_feedback_for_instruction(instruction_id)
    assert feedbacks == []


# ══════════════════════════════════════════════════════════════════════════
#  ITERATION CONTROL TESTS
# ══════════════════════════════════════════════════════════════════════════

# ── TEST 13: save_iteration_link returns a UUID ───────────────────────────
def test_save_iteration_link_returns_uuid(instruction_id, second_instruction_id):
    from modules.iteration_control import save_iteration_link
    lid = save_iteration_link(instruction_id, second_instruction_id, "regen_after_feedback")
    assert isinstance(lid, str) and len(lid) > 0


# ── TEST 14: iteration link persisted to DB ───────────────────────────────
def test_save_iteration_link_persisted(instruction_id, second_instruction_id, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.iteration_control import save_iteration_link
    from storage.db import get_conn
    lid  = save_iteration_link(instruction_id, second_instruction_id, "regen_after_feedback")
    conn = get_conn()
    row  = conn.execute("SELECT id FROM iteration_links WHERE id = ?", (lid,)).fetchone()
    conn.close()
    assert row is not None


# ── TEST 15: action stored correctly ─────────────────────────────────────
def test_save_iteration_link_action_stored(instruction_id, second_instruction_id, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.iteration_control import save_iteration_link
    from storage.db import get_conn
    lid  = save_iteration_link(instruction_id, second_instruction_id, "regen_after_feedback")
    conn = get_conn()
    row  = conn.execute("SELECT action FROM iteration_links WHERE id = ?", (lid,)).fetchone()
    conn.close()
    assert row[0] == "regen_after_feedback"


# ── TEST 16: get_iteration_chain returns list with correct order ──────────
def test_get_iteration_chain_correct_order(instruction_id, second_instruction_id):
    from modules.iteration_control import save_iteration_link, get_iteration_chain
    save_iteration_link(instruction_id, second_instruction_id, "regen_after_feedback")
    chain = get_iteration_chain(instruction_id)
    assert isinstance(chain, list)
    assert len(chain) >= 1
    assert chain[0]["parent_id"] == instruction_id
    assert chain[0]["child_id"]  == second_instruction_id


# ── TEST 17: get_iteration_chain returns empty for no links ───────────────
def test_get_iteration_chain_empty_for_no_links(instruction_id):
    from modules.iteration_control import get_iteration_chain
    chain = get_iteration_chain(instruction_id)
    assert chain == []


# ── TEST 18: multiple links tracked correctly ─────────────────────────────
def test_multiple_iteration_links_tracked(instruction_id, second_instruction_id):
    from modules.iteration_control import save_iteration_link, get_iteration_chain
    from modules.context_builder import save_context
    from modules.assembly_engine import save_instruction
    ctx_id  = save_context({
        "objective": "v3", "audience": "Staff", "tone": "Simple",
        "constraints": [], "output_format": "Steps", "risk_level": "low",
        "sop_category": "Food Prep", "allergens_involved": [],
        "emergency_type": "", "prior_experience": "", "additional_notes": "",
    })
    third_id = save_instruction(ctx_id, "v3 content", 3, "Third regen")
    save_iteration_link(instruction_id,        second_instruction_id, "regen_1")
    save_iteration_link(second_instruction_id, third_id,             "regen_2")
    chain = get_iteration_chain(instruction_id)
    assert len(chain) == 1
    chain2 = get_iteration_chain(second_instruction_id)
    assert len(chain2) == 1
    assert chain2[0]["child_id"] == third_id
