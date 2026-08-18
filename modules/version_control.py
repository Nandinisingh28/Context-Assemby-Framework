"""
modules/version_control.py
==========================
SRS Section 4.4 — Version Control System

Responsibilities:
  - Retrieve all versions for a context in ascending order
  - Produce a unified diff between any two instruction contents
  - Fetch a specific version by its instruction ID
  - Return the latest version for a context
  - Support rollback by returning the content of any prior version

Rules:
  - No Streamlit imports — UI lives in app.py
  - No write operations here — saving is done by assembly_engine.save_instruction
  - Read-only module: queries DB, returns structured dicts
"""

import difflib
from typing import Optional
from storage.db import get_conn


def get_versions(context_id: str) -> list:
    """
    Retrieve all instruction versions for a given context, ordered ascending.

    Args:
        context_id: UUID of the context.

    Returns:
        List of dicts with keys: id, version, content, change_desc, created_at.
        Empty list if no instructions exist for this context.
    """
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT id, version, content, change_desc, created_at
        FROM   instructions
        WHERE  context_id = ?
        ORDER  BY version ASC
        """,
        (context_id,)
    ).fetchall()
    conn.close()

    return [
        {
            "id":          row[0],
            "version":     row[1],
            "content":     row[2],
            "change_desc": row[3],
            "created_at":  row[4],
        }
        for row in rows
    ]


def get_version_by_id(instruction_id: str) -> Optional[dict]:
    """
    Retrieve a single instruction version by its UUID.

    Args:
        instruction_id: UUID of the instruction.

    Returns:
        Dict with keys: id, version, content, change_desc, created_at.
        None if not found.
    """
    conn = get_conn()
    row  = conn.execute(
        """
        SELECT id, version, content, change_desc, created_at
        FROM   instructions
        WHERE  id = ?
        """,
        (instruction_id,)
    ).fetchone()
    conn.close()

    if row is None:
        return None

    return {
        "id":          row[0],
        "version":     row[1],
        "content":     row[2],
        "change_desc": row[3],
        "created_at":  row[4],
    }


def get_latest_version(context_id: str) -> Optional[dict]:
    """
    Return the highest-versioned instruction for a context.

    Args:
        context_id: UUID of the context.

    Returns:
        Dict for the latest version, or None if no instructions exist.
    """
    versions = get_versions(context_id)
    if not versions:
        return None
    return versions[-1]


def diff_versions(content_a: str, content_b: str) -> str:
    """
    Produce a unified diff between two instruction content strings.

    Args:
        content_a: Older content (from version).
        content_b: Newer content (to version).

    Returns:
        Unified diff string. Empty string if contents are identical.
    """
    lines_a = content_a.splitlines(keepends=True)
    lines_b = content_b.splitlines(keepends=True)

    diff = difflib.unified_diff(
        lines_a,
        lines_b,
        fromfile="Previous Version",
        tofile="Current Version",
        lineterm="",
    )
    return "\n".join(diff)


def rollback(instruction_id: str) -> str:
    """
    Retrieve the content of a specific instruction version for rollback.

    This does NOT write anything to the DB. The caller (app.py) is
    responsible for saving a new version with the rolled-back content
    so the full audit trail is preserved.

    Args:
        instruction_id: UUID of the instruction to roll back to.

    Returns:
        Content string of that instruction. Empty string if not found.
    """
    version = get_version_by_id(instruction_id)
    if version is None:
        return ""
    return version["content"]
