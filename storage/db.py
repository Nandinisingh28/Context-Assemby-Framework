"""
storage/db.py
=============
The ONLY file in this project that touches SQLite.
All other modules call get_conn() from here — never raw sqlite3.connect().

Tables (SRS Section 5):
  - contexts          : normalized context objects
  - instructions      : assembled SOP instructions + versions
  - variants          : structural variants of an instruction
  - feedback          : user ratings and signal capture
  - iteration_links   : parent-child chain across regeneration cycles
"""

import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "caf.db")


def get_conn() -> sqlite3.Connection:
    """Return a live SQLite connection to DB_PATH. Caller must close it."""
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def init_db() -> None:
    """
    Create all required tables if they do not exist.
    Safe to call multiple times (idempotent — uses IF NOT EXISTS).
    """
    conn = get_conn()
    c = conn.cursor()

    # ── contexts ─────────────────────────────────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS contexts (
            id         TEXT PRIMARY KEY,
            data       TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    # ── instructions ─────────────────────────────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS instructions (
            id          TEXT PRIMARY KEY,
            context_id  TEXT NOT NULL,
            content     TEXT NOT NULL,
            version     INTEGER NOT NULL DEFAULT 1,
            parent_id   TEXT,
            change_desc TEXT,
            created_at  TEXT NOT NULL,
            FOREIGN KEY (context_id) REFERENCES contexts(id)
        )
    """)

    # ── variants ─────────────────────────────────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS variants (
            id                     TEXT PRIMARY KEY,
            parent_instruction_id  TEXT NOT NULL,
            content                TEXT NOT NULL,
            created_at             TEXT NOT NULL,
            FOREIGN KEY (parent_instruction_id) REFERENCES instructions(id)
        )
    """)

    # ── feedback (SRS Section 4.6 signals) ───────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id                TEXT PRIMARY KEY,
            instruction_id    TEXT NOT NULL,
            version           INTEGER NOT NULL,
            rating            INTEGER NOT NULL,
            feedback_tags     TEXT NOT NULL,
            manual_edits      INTEGER NOT NULL DEFAULT 0,
            regen_cycles      INTEGER NOT NULL DEFAULT 0,
            time_to_finalize  REAL,
            created_at        TEXT NOT NULL,
            FOREIGN KEY (instruction_id) REFERENCES instructions(id)
        )
    """)

    # ── iteration_links (SRS Section 4.7 audit trail) ────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS iteration_links (
            id         TEXT PRIMARY KEY,
            parent_id  TEXT NOT NULL,
            child_id   TEXT NOT NULL,
            action     TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()
