"""
TDD — tests for modules/version_control.py
Run: pytest tests/test_version_control.py -v

SRS 4.4 requirements being tested:
  - Every instruction has version number, timestamp, change description
  - get_versions returns all versions for a context in order
  - diff_versions produces a meaningful diff between two contents
  - rollback retrieves correct content from a prior version
  - Manual edits are tracked per version
  - Version chain integrity — parent_id links preserved
"""

import pytest
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TEST_DB = "/tmp/caf_test_vc.db"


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
def context_id(monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.context_builder import save_context
    return save_context({
        "objective": "Test SOP", "audience": "Kitchen Staff",
        "tone": "Simple", "constraints": [], "output_format": "Steps",
        "risk_level": "low", "sop_category": "Food Prep",
        "allergens_involved": [], "emergency_type": "",
        "prior_experience": "", "additional_notes": "",
    })


@pytest.fixture
def three_versions(context_id, monkeypatch):
    """Save 3 versions for a context and return their IDs."""
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from modules.assembly_engine import save_instruction
    id1 = save_instruction(context_id, "Version 1 content - original SOP text", 1, "Initial assembly")
    id2 = save_instruction(context_id, "Version 2 content - added FSSAI step", 2, "Added compliance step", parent_id=id1)
    id3 = save_instruction(context_id, "Version 3 content - simplified language", 3, "Simplified for floor staff", parent_id=id2)
    return {"context_id": context_id, "id1": id1, "id2": id2, "id3": id3}


# ── TEST 1: get_versions returns a list ───────────────────────────────────
def test_get_versions_returns_list(three_versions):
    from modules.version_control import get_versions
    versions = get_versions(three_versions["context_id"])
    assert isinstance(versions, list)


# ── TEST 2: get_versions returns correct count ────────────────────────────
def test_get_versions_returns_all(three_versions):
    from modules.version_control import get_versions
    versions = get_versions(three_versions["context_id"])
    assert len(versions) == 3


# ── TEST 3: versions are ordered by version number ascending ──────────────
def test_get_versions_ordered_ascending(three_versions):
    from modules.version_control import get_versions
    versions = get_versions(three_versions["context_id"])
    nums = [v["version"] for v in versions]
    assert nums == sorted(nums)


# ── TEST 4: each version dict has required keys ───────────────────────────
def test_get_versions_has_required_keys(three_versions):
    from modules.version_control import get_versions
    versions = get_versions(three_versions["context_id"])
    required = {"id", "version", "content", "change_desc", "created_at"}
    for v in versions:
        missing = required - set(v.keys())
        assert not missing, f"Version dict missing keys: {missing}"


# ── TEST 5: version numbers are correct (1, 2, 3) ────────────────────────
def test_get_versions_correct_version_numbers(three_versions):
    from modules.version_control import get_versions
    versions = get_versions(three_versions["context_id"])
    assert versions[0]["version"] == 1
    assert versions[1]["version"] == 2
    assert versions[2]["version"] == 3


# ── TEST 6: change_desc is stored and retrieved correctly ─────────────────
def test_get_versions_correct_change_desc(three_versions):
    from modules.version_control import get_versions
    versions = get_versions(three_versions["context_id"])
    assert versions[0]["change_desc"] == "Initial assembly"
    assert versions[1]["change_desc"] == "Added compliance step"
    assert versions[2]["change_desc"] == "Simplified for floor staff"


# ── TEST 7: content is stored and retrieved correctly ─────────────────────
def test_get_versions_correct_content(three_versions):
    from modules.version_control import get_versions
    versions = get_versions(three_versions["context_id"])
    assert "Version 1 content" in versions[0]["content"]
    assert "Version 2 content" in versions[1]["content"]
    assert "Version 3 content" in versions[2]["content"]


# ── TEST 8: get_versions returns empty list for unknown context ───────────
def test_get_versions_empty_for_unknown_context():
    from modules.version_control import get_versions
    versions = get_versions("nonexistent-id-000")
    assert versions == []


# ── TEST 9: diff_versions returns a non-empty string ─────────────────────
def test_diff_versions_returns_string():
    from modules.version_control import diff_versions
    diff = diff_versions("line one\nline two\n", "line one\nline three\n")
    assert isinstance(diff, str)
    assert len(diff) > 0


# ── TEST 10: diff shows removed lines with minus sign ────────────────────
def test_diff_shows_removed_lines():
    from modules.version_control import diff_versions
    diff = diff_versions("alpha\nbeta\ngamma\n", "alpha\ngamma\n")
    assert "-" in diff


# ── TEST 11: diff shows added lines with plus sign ────────────────────────
def test_diff_shows_added_lines():
    from modules.version_control import diff_versions
    diff = diff_versions("alpha\n", "alpha\nnewline\n")
    assert "+" in diff


# ── TEST 12: diff of identical content is effectively empty ───────────────
def test_diff_identical_content_empty():
    from modules.version_control import diff_versions
    diff = diff_versions("same content\n", "same content\n")
    # unified diff of identical content has no +/- lines
    lines = [l for l in diff.splitlines() if l.startswith("+") or l.startswith("-")]
    assert len(lines) == 0


# ── TEST 13: get_version_by_id returns correct version ───────────────────
def test_get_version_by_id_returns_correct(three_versions):
    from modules.version_control import get_version_by_id
    v = get_version_by_id(three_versions["id2"])
    assert v is not None
    assert v["version"] == 2
    assert "Version 2 content" in v["content"]


# ── TEST 14: get_version_by_id returns None for unknown id ───────────────
def test_get_version_by_id_returns_none_for_unknown():
    from modules.version_control import get_version_by_id
    v = get_version_by_id("does-not-exist-000")
    assert v is None


# ── TEST 15: rollback returns content of the target version ───────────────
def test_rollback_returns_correct_content(three_versions):
    from modules.version_control import rollback
    content = rollback(three_versions["id1"])
    assert "Version 1 content" in content


# ── TEST 16: parent_id chain is intact in DB ──────────────────────────────
def test_parent_id_chain_intact(three_versions, monkeypatch):
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    from storage.db import get_conn
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, parent_id FROM instructions WHERE context_id = ? ORDER BY version",
        (three_versions["context_id"],)
    ).fetchall()
    conn.close()
    # v1 has no parent, v2's parent = v1, v3's parent = v2
    assert rows[0][1] is None
    assert rows[1][1] == three_versions["id1"]
    assert rows[2][1] == three_versions["id2"]


# ── TEST 17: get_latest_version returns the highest version ───────────────
def test_get_latest_version(three_versions):
    from modules.version_control import get_latest_version
    latest = get_latest_version(three_versions["context_id"])
    assert latest is not None
    assert latest["version"] == 3


# ── TEST 18: get_latest_version returns None for empty context ────────────
def test_get_latest_version_none_for_empty():
    from modules.version_control import get_latest_version
    latest = get_latest_version("nonexistent-000")
    assert latest is None
