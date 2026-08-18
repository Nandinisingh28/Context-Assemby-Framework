"""
modules/assembly_engine.py
==========================
SRS Section 4.3 — Instruction Assembly Engine

Responsibilities:
  - Load the SOP template from templates/restaurant_sop.txt
  - Fill all placeholders deterministically from a context object
  - Save assembled instructions to DB with version tracking
  - Track next version number per context

Rules:
  - Template-based assembly ONLY — no string generation, no randomness
  - Every placeholder must be replaced — none may remain in output
  - No Streamlit imports — UI lives in app.py
  - Only calls storage.db for persistence
"""

import os
import uuid
from datetime import datetime, timezone

from storage.db import get_conn

TEMPLATE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "templates", "restaurant_sop.txt"
)

# Every placeholder the template uses — must all be filled
PLACEHOLDERS = [
    "{{sop_category}}",
    "{{objective}}",
    "{{audience}}",
    "{{tone}}",
    "{{constraints}}",
    "{{output_format}}",
    "{{risk_level}}",
    "{{allergens_involved}}",
    "{{additional_notes}}",
]


def load_template(path: str = TEMPLATE_PATH) -> str:
    """
    Read and return the raw SOP template string.

    Args:
        path: Path to the template file.

    Returns:
        Template string with placeholders intact.
    """
    with open(path, "r") as f:
        return f.read()


def _format_constraints(constraints: list) -> str:
    """Format constraints list into a numbered string for the template."""
    if not constraints:
        return "None specified."
    return "\n".join(f"  {i+1}. {c}" for i, c in enumerate(constraints))


def _format_allergens(allergens: list) -> str:
    """Format allergens list for the template."""
    if not allergens:
        return "No specific allergens flagged for this SOP."
    lines = ["The following allergens are involved in this procedure:"]
    lines += [f"  - {a}" for a in allergens]
    lines.append("")
    lines.append("  CRITICAL: Prevent cross-contamination at all stages.")
    return "\n".join(lines)


def assemble(ctx: dict, template_path: str = TEMPLATE_PATH) -> str:
    """
    Fill the SOP template with values from the context object.

    Deterministic — identical context always produces identical output.
    No randomness. No inference. No generation.
    All placeholders are replaced; none remain in the output.

    Args:
        ctx:           Normalized context dict from context_builder.
        template_path: Path to the template file.

    Returns:
        Fully assembled SOP instruction string.
    """
    result = load_template(template_path)

    # ── Format multi-value fields ─────────────────────────────────────────
    constraints_str = _format_constraints(ctx.get("constraints", []))
    allergens_str   = _format_allergens(ctx.get("allergens_involved", []))
    notes_str       = ctx.get("additional_notes", "").strip() or "None."

    # ── Replace every placeholder ─────────────────────────────────────────
    replacements = {
        "{{sop_category}}":    ctx.get("sop_category", ""),
        "{{objective}}":       ctx.get("objective", ""),
        "{{audience}}":        ctx.get("audience", ""),
        "{{tone}}":            ctx.get("tone", ""),
        "{{constraints}}":     constraints_str,
        "{{output_format}}":   ctx.get("output_format", ""),
        "{{risk_level}}":      ctx.get("risk_level", ""),
        "{{allergens_involved}}": allergens_str,
        "{{additional_notes}}":   notes_str,
    }

    for placeholder, value in replacements.items():
        result = result.replace(placeholder, str(value))

    return result


def get_next_version(context_id: str) -> int:
    """
    Return the next version number for a given context.
    Returns 1 if no instructions exist yet for this context.

    Args:
        context_id: UUID of the context.

    Returns:
        Integer — next version number.
    """
    conn = get_conn()
    row  = conn.execute(
        "SELECT MAX(version) FROM instructions WHERE context_id = ?",
        (context_id,)
    ).fetchone()
    conn.close()

    current_max = row[0] if row[0] is not None else 0
    return current_max + 1


def save_instruction(
    context_id:  str,
    content:     str,
    version:     int,
    change_desc: str,
    parent_id:   str = None,
) -> str:
    """
    Persist an assembled instruction to the instructions table.

    Args:
        context_id:  UUID of the associated context.
        content:     Full assembled SOP text.
        version:     Version number (use get_next_version() to get this).
        change_desc: Human-readable description of what changed.
        parent_id:   UUID of the parent instruction (for rollback chain).

    Returns:
        UUID string — the new instruction's primary key.
    """
    instr_id   = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()

    conn = get_conn()
    conn.execute(
        """
        INSERT INTO instructions
            (id, context_id, content, version, parent_id, change_desc, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (instr_id, context_id, content, version, parent_id, change_desc, created_at)
    )
    conn.commit()
    conn.close()

    return instr_id
