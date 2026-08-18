"""
modules/iteration_control.py
=============================
SRS Section 4.7 — Iteration & Loop Control

Responsibilities:
  - Record parent-child links between instructions across regen cycles
  - Retrieve the iteration chain for a given instruction
  - Maintain a full audit trail of every regen action

SRS Phase-1 constraint:
  The system must NOT make decisions or apply feedback automatically.
  This module only RECORDS what the user did — it never triggers
  any action, modification, or suggestion on its own.

Actions tracked:
  - "regen_after_feedback"   : user changed context after rating
  - "rollback"               : user reverted to a prior version
  - "variant_selected"       : user chose a structural variant
  - "manual_edit"            : user edited the assembled text directly
"""

import uuid
from datetime import datetime, timezone
from storage.db import get_conn

VALID_ACTIONS = {
    "regen_after_feedback",
    "rollback",
    "variant_selected",
    "manual_edit",
}


def save_iteration_link(
    parent_id: str,
    child_id:  str,
    action:    str,
) -> str:
    """
    Record a directed link from a parent instruction to its child.

    Args:
        parent_id: UUID of the instruction before the user action.
        child_id:  UUID of the instruction after the user action.
        action:    String describing what the user did (see VALID_ACTIONS).

    Returns:
        UUID string — the new iteration_link record's primary key.
    """
    link_id    = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()

    conn = get_conn()
    conn.execute(
        """
        INSERT INTO iteration_links (id, parent_id, child_id, action, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (link_id, parent_id, child_id, action, created_at)
    )
    conn.commit()
    conn.close()

    return link_id


def get_iteration_chain(instruction_id: str) -> list:
    """
    Retrieve all iteration links where instruction_id is the parent.

    Gives a forward view: what did the user do AFTER this instruction?

    Args:
        instruction_id: UUID of the parent instruction.

    Returns:
        List of dicts with keys: id, parent_id, child_id, action, created_at.
        Ordered by created_at ascending. Empty list if no links exist.
    """
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT id, parent_id, child_id, action, created_at
        FROM   iteration_links
        WHERE  parent_id = ?
        ORDER  BY created_at ASC
        """,
        (instruction_id,)
    ).fetchall()
    conn.close()

    return [
        {
            "id":         row[0],
            "parent_id":  row[1],
            "child_id":   row[2],
            "action":     row[3],
            "created_at": row[4],
        }
        for row in rows
    ]


def get_full_history(root_instruction_id: str) -> list:
    """
    Walk the full iteration chain from a root instruction forward.

    Follows parent → child links recursively to build the complete
    regen history as an ordered list.

    Args:
        root_instruction_id: UUID of the first instruction in the chain.

    Returns:
        List of iteration link dicts in chronological order.
    """
    history    = []
    current_id = root_instruction_id

    while True:
        links = get_iteration_chain(current_id)
        if not links:
            break
        link = links[0]   # follow the first child at each step
        history.append(link)
        current_id = link["child_id"]

    return history
