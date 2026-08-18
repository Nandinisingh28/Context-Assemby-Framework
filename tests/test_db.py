"""
TDD — tests for storage/db.py
Run: pytest tests/test_db.py -v
All tests must FAIL first, then PASS after implementation.
"""

import pytest
import sqlite3
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Use a separate test DB — never touch caf.db during tests
TEST_DB = "/tmp/caf_test.db"


@pytest.fixture(autouse=True)
def clean_db(monkeypatch):
    """Before each test: point DB_PATH to test DB and wipe it."""
    import storage.db as db
    monkeypatch.setattr(db, "DB_PATH", TEST_DB)
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)
    yield
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)


# ── TEST 1: init_db creates all 5 required tables ───────────────────────
def test_init_db_creates_all_tables():
    from storage.db import init_db, get_conn
    init_db()
    conn = get_conn()
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    )
    tables = [row[0] for row in cursor.fetchall()]
    conn.close()

    assert "contexts"        in tables, "contexts table missing"
    assert "instructions"    in tables, "instructions table missing"
    assert "variants"        in tables, "variants table missing"
    assert "feedback"        in tables, "feedback table missing"
    assert "iteration_links" in tables, "iteration_links table missing"


# ── TEST 2: init_db is idempotent — safe to call multiple times ──────────
def test_init_db_idempotent():
    from storage.db import init_db
    init_db()
    init_db()  # second call must not raise or duplicate tables


# ── TEST 3: contexts table has required columns ──────────────────────────
def test_contexts_table_columns():
    from storage.db import init_db, get_conn
    init_db()
    conn = get_conn()
    cols = [row[1] for row in conn.execute("PRAGMA table_info(contexts)")]
    conn.close()
    assert "id"         in cols
    assert "data"       in cols
    assert "created_at" in cols


# ── TEST 4: instructions table has required columns ──────────────────────
def test_instructions_table_columns():
    from storage.db import init_db, get_conn
    init_db()
    conn = get_conn()
    cols = [row[1] for row in conn.execute("PRAGMA table_info(instructions)")]
    conn.close()
    assert "id"          in cols
    assert "context_id"  in cols
    assert "content"     in cols
    assert "version"     in cols
    assert "parent_id"   in cols
    assert "change_desc" in cols
    assert "created_at"  in cols


# ── TEST 5: feedback table has all signal columns from SRS 4.6 ───────────
def test_feedback_table_columns():
    from storage.db import init_db, get_conn
    init_db()
    conn = get_conn()
    cols = [row[1] for row in conn.execute("PRAGMA table_info(feedback)")]
    conn.close()
    assert "rating"            in cols
    assert "feedback_tags"     in cols
    assert "manual_edits"      in cols
    assert "regen_cycles"      in cols
    assert "time_to_finalize"  in cols


# ── TEST 6: variants table links to parent instruction ───────────────────
def test_variants_table_columns():
    from storage.db import init_db, get_conn
    init_db()
    conn = get_conn()
    cols = [row[1] for row in conn.execute("PRAGMA table_info(variants)")]
    conn.close()
    assert "parent_instruction_id" in cols
    assert "content"               in cols


# ── TEST 7: iteration_links table has parent and child id columns ────────
def test_iteration_links_table_columns():
    from storage.db import init_db, get_conn
    init_db()
    conn = get_conn()
    cols = [row[1] for row in conn.execute("PRAGMA table_info(iteration_links)")]
    conn.close()
    assert "parent_id" in cols
    assert "child_id"  in cols
    assert "action"    in cols


# ── TEST 8: get_conn returns a live connection ────────────────────────────
def test_get_conn_returns_connection():
    from storage.db import init_db, get_conn
    init_db()
    conn = get_conn()
    assert conn is not None
    result = conn.execute("SELECT 1").fetchone()
    assert result[0] == 1
    conn.close()
