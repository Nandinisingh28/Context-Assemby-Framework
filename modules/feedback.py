"""
modules/feedback.py
===================
SRS Section 4.6 — Feedback & Signal Capture

Responsibilities:
  - Save user feedback signals to the feedback table
  - Retrieve feedback by ID or by instruction
  - Validate rating is within 1-5 range

Signals captured (SRS 4.6):
  - rating          : int 1-5
  - feedback_tags   : list of domain-specific tag strings
  - manual_edits    : bool — whether user edited the assembled SOP
  - regen_cycles    : int — how many times user regenerated before saving
  - time_to_finalize: float — seconds from assembly to save

Rules:
  - No Streamlit imports
  - No autonomous decisions — purely records what the user did
  - Tags stored as JSON, recovered as list
"""

import uuid
import json
from datetime import datetime, timezone
from typing import Optional
from storage.db import get_conn

# Restaurant-domain feedback tags (SRS 4.6 — domain-specific)
FEEDBACK_TAGS = [
    "too technical for floor staff",
    "missing a critical step",
    "compliance reference incorrect",
    "language too complex for non-English speakers",
    "steps are out of logical order",
    "allergen detail missing",
    "too long for daily operational use",
    "good — ready to use",
    "good — ready to laminate and post",
]


def save_feedback(
    instruction_id:   str,
    version:          int,
    rating:           int,
    tags:             list,
    manual_edits:     bool,
    regen_cycles:     int,
    time_to_finalize: float,
) -> str:
    """
    Persist a feedback record for an instruction version.

    Args:
        instruction_id:   UUID of the instruction being rated.
        version:          Version number of the instruction.
        rating:           Integer 1–5 (1 = poor, 5 = perfect).
        tags:             List of feedback tag strings.
        manual_edits:     True if the user manually edited the SOP.
        regen_cycles:     Number of times user regenerated before saving.
        time_to_finalize: Seconds from assembly to final save.

    Returns:
        UUID string — the new feedback record's primary key.

    Raises:
        ValueError: If rating is not between 1 and 5 inclusive.
    """
    if not (1 <= rating <= 5):
        raise ValueError(f"Rating must be between 1 and 5, got {rating}.")

    fid        = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()

    conn = get_conn()
    conn.execute(
        """
        INSERT INTO feedback
            (id, instruction_id, version, rating, feedback_tags,
             manual_edits, regen_cycles, time_to_finalize, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            fid,
            instruction_id,
            version,
            rating,
            json.dumps(tags),
            int(manual_edits),
            regen_cycles,
            time_to_finalize,
            created_at,
        )
    )
    conn.commit()
    conn.close()

    return fid


def get_feedback(feedback_id: str) -> Optional[dict]:
    """
    Retrieve a single feedback record by its UUID.

    Args:
        feedback_id: UUID of the feedback record.

    Returns:
        Dict with keys: id, instruction_id, version, rating, tags,
        manual_edits, regen_cycles, time_to_finalize, created_at.
        None if not found.
    """
    conn = get_conn()
    row  = conn.execute(
        """
        SELECT id, instruction_id, version, rating, feedback_tags,
               manual_edits, regen_cycles, time_to_finalize, created_at
        FROM   feedback
        WHERE  id = ?
        """,
        (feedback_id,)
    ).fetchone()
    conn.close()

    if row is None:
        return None

    return {
        "id":               row[0],
        "instruction_id":   row[1],
        "version":          row[2],
        "rating":           row[3],
        "tags":             json.loads(row[4]),
        "manual_edits":     bool(row[5]),
        "regen_cycles":     row[6],
        "time_to_finalize": row[7],
        "created_at":       row[8],
    }


def get_all_feedback_for_instruction(instruction_id: str) -> list:
    """
    Retrieve all feedback records for a given instruction.

    Args:
        instruction_id: UUID of the instruction.

    Returns:
        List of feedback dicts ordered by created_at ascending.
        Empty list if no feedback exists.
    """
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT id, instruction_id, version, rating, feedback_tags,
               manual_edits, regen_cycles, time_to_finalize, created_at
        FROM   feedback
        WHERE  instruction_id = ?
        ORDER  BY created_at ASC
        """,
        (instruction_id,)
    ).fetchall()
    conn.close()

    return [
        {
            "id":               row[0],
            "instruction_id":   row[1],
            "version":          row[2],
            "rating":           row[3],
            "tags":             json.loads(row[4]),
            "manual_edits":     bool(row[5]),
            "regen_cycles":     row[6],
            "time_to_finalize": row[7],
            "created_at":       row[8],
        }
        for row in rows
    ]
