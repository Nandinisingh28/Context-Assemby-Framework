"""
modules/variant_generator.py
=============================
SRS Section 4.5 — Variant Generation Module

Responsibilities:
  - Generate exactly 3 structural variants of a given instruction
  - Variants share the same base context — only section ordering differs
  - Link every variant to its parent instruction ID in the DB
  - No automatic ranking or selection of variants

The 3 variants (restaurant domain):
  A — Procedure-First  : Objective → Steps → Constraints → Audience → Risk
  B — Role-First       : Audience → Objective → Constraints → Steps → Risk
  C — Risk-First       : Risk → Why it matters → Constraints → Objective → Steps

Rules:
  - No randomness — same context always produces same 3 variants
  - No Streamlit imports
  - Only storage.db for persistence
"""

import uuid
from datetime import datetime, timezone
from storage.db import get_conn


# ── Section builders ─────────────────────────────────────────────────────
# Each returns a formatted string block for one context field.

def _section_objective(ctx: dict) -> str:
    return (
        "OBJECTIVE\n"
        + "-" * 40 + "\n"
        + ctx.get("objective", "")
    )


def _section_audience(ctx: dict) -> str:
    return (
        "TARGET AUDIENCE\n"
        + "-" * 40 + "\n"
        + ctx.get("audience", "")
    )


def _section_constraints(ctx: dict) -> str:
    constraints = ctx.get("constraints", [])
    body = (
        "\n".join(f"  {i+1}. {c}" for i, c in enumerate(constraints))
        if constraints else "  None specified."
    )
    return "CONSTRAINTS & COMPLIANCE\n" + "-" * 40 + "\n" + body


def _section_steps(ctx: dict) -> str:
    allergens = ctx.get("allergens_involved", [])
    allergen_note = (
        "\nAllergens involved: " + ", ".join(allergens)
        if allergens else ""
    )
    notes = ctx.get("additional_notes", "").strip()
    notes_block = f"\nAdditional Notes:\n{notes}" if notes else ""
    return (
        "PROCEDURE\n"
        + "-" * 40 + "\n"
        + f"Format : {ctx.get('output_format', '')}\n"
        + f"Tone   : {ctx.get('tone', '')}"
        + allergen_note
        + notes_block
    )


def _section_risk(ctx: dict) -> str:
    risk = ctx.get("risk_level", "low").upper()
    messages = {
        "LOW":    "Standard operational risk. Follow procedure as written.",
        "MEDIUM": "Moderate risk. Supervisor sign-off required before proceeding.",
        "HIGH":   "CRITICAL RISK. Any deviation must be reported immediately to the manager.",
    }
    return (
        "RISK & SENSITIVITY\n"
        + "-" * 40 + "\n"
        + f"Level   : {risk}\n"
        + f"Guidance: {messages.get(risk, '')}"
    )


def _section_sop_meta(ctx: dict) -> str:
    return (
        "SOP INFORMATION\n"
        + "-" * 40 + "\n"
        + f"Category: {ctx.get('sop_category', '')}\n"
        + f"Risk    : {ctx.get('risk_level', '')}"
    )


# ── Variant definitions ───────────────────────────────────────────────────
# Each variant is a label + ordered list of section-builder functions.

VARIANTS = [
    {
        "label": "Variant A — Procedure-First",
        "description": "Leads with the objective and steps. Best for training material.",
        "sections": [
            _section_sop_meta,
            _section_objective,
            _section_steps,
            _section_constraints,
            _section_audience,
            _section_risk,
        ],
    },
    {
        "label": "Variant B — Role-First",
        "description": "Leads with who is responsible. Best for role-specific handouts.",
        "sections": [
            _section_sop_meta,
            _section_audience,
            _section_objective,
            _section_constraints,
            _section_steps,
            _section_risk,
        ],
    },
    {
        "label": "Variant C — Risk-First",
        "description": "Leads with risk level and danger context. Best for high-risk SOPs.",
        "sections": [
            _section_sop_meta,
            _section_risk,
            _section_constraints,
            _section_objective,
            _section_audience,
            _section_steps,
        ],
    },
]


def _build_variant_content(ctx: dict, section_fns: list) -> str:
    """
    Assemble a variant's content by calling each section builder in order.

    Args:
        ctx:         Normalized context dict.
        section_fns: Ordered list of section-builder functions.

    Returns:
        Fully assembled variant content string.
    """
    separator = "\n\n"
    header = (
        "=" * 56 + "\n"
        "STANDARD OPERATING PROCEDURE\n"
        + "=" * 56
    )
    footer = "=" * 56 + "\nEND OF SOP\n" + "=" * 56

    sections = [header]
    for fn in section_fns:
        sections.append(fn(ctx))
    sections.append(footer)

    return separator.join(sections)


def generate_variants(ctx: dict, parent_instruction_id: str) -> list:
    """
    Generate 3 structural variants of a SOP from the same context.

    Saves all 3 to the variants table linked to parent_instruction_id.
    Does NOT rank or select — returns all 3 equally.

    Args:
        ctx:                   Normalized context dict.
        parent_instruction_id: UUID of the instruction these variants belong to.

    Returns:
        List of 3 dicts, each with keys: id, label, description, content.
    """
    results    = []
    created_at = datetime.now(timezone.utc).isoformat()
    conn       = get_conn()

    for variant_def in VARIANTS:
        content    = _build_variant_content(ctx, variant_def["sections"])
        variant_id = str(uuid.uuid4())

        conn.execute(
            """
            INSERT INTO variants (id, parent_instruction_id, content, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (variant_id, parent_instruction_id, content, created_at)
        )

        results.append({
            "id":          variant_id,
            "label":       variant_def["label"],
            "description": variant_def["description"],
            "content":     content,
        })

    conn.commit()
    conn.close()

    return results
