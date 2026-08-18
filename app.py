"""
app.py
======
CAF -- Context Assembly Framework
Restaurant SOP Builder

Streamlit entry point -- routing and page functions only.
All business logic lives in modules/.
All DB access lives in storage/db.py.

Gemini AI is used ONLY on the Questions page for structured answer
extraction from plain-language input (SRS 4.1).
API key is read from the GEMINI_API_KEY environment variable.
"""

import streamlit as st
import time
from storage.db import init_db

init_db()

st.set_page_config(
    page_title="CAF -- Restaurant SOP Builder",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -- Session state defaults -------------------------------------------------
DEFAULTS = {
    "page":                "questions",
    "regen_cycles":        0,
    "answers":             {},
    "context":             {},
    "context_id":          None,
    "assembled":           None,
    "instruction_id":      None,
    "instruction_content": None,
    "manual_edit_flag":    False,
    "variants":            [],
    "assembly_start_time": None,
    "feedback_submitted":  False,
    "gemini_prefill":      {},
    "gemini_description":  "",
    "previous_page":       "questions",
}
for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

STEPS = ["questions", "context", "assemble", "feedback", "history", "variants"]
STEP_LABELS = {
    "questions": "1 - Questions",
    "context":   "2 - Context",
    "assemble":  "3 - Assemble",
    "feedback":  "4 - Feedback",
    "history":   "5 - History",
    "variants":  "6 - Variants",
}

# -- Sidebar ----------------------------------------------------------------
current = st.session_state["page"]

import streamlit.components.v1 as components

st.sidebar.title("CAF")
with st.sidebar.expander("About CAF", expanded=False):
    st.markdown(
        "The **Context Assembly Framework** is an engineering infrastructure layer designed to standardize "
        "how complex operational instructions are captured, assembled, and version-controlled.\n\n"
        "**AI Integration:**\n"
        "Powered by Google's `gemini-2.5-flash` model to intelligently translate natural language into "
        "strict, deterministic data structures."
    )

st.sidebar.divider()

for sk, sl in STEP_LABELS.items():
    if sk == current:
        st.sidebar.markdown(f"**> {sl}**")
    else:
        st.sidebar.markdown(f"&nbsp;&nbsp;&nbsp;{sl}")

st.sidebar.divider()
if current in STEPS:
    pct = (STEPS.index(current) + 1) / len(STEPS)
    st.sidebar.progress(pct, text=f"Step {STEPS.index(current)+1} of {len(STEPS)}")

# Quick-jump only to completed steps
st.sidebar.divider()
st.sidebar.caption("Quick Jump")
if st.session_state["context_id"] and st.sidebar.button("Version History", use_container_width=True):
    st.session_state["page"] = "history"
    st.rerun()
if st.session_state["instruction_id"] and st.sidebar.button("Variants", use_container_width=True):
    st.session_state["page"] = "variants"
    st.rerun()
if st.sidebar.button("Start Over", use_container_width=True):
    for k, v in DEFAULTS.items():
        st.session_state[k] = v
    st.rerun()

st.sidebar.divider()
st.sidebar.caption("Context Assembly Framework v1.0\nInternal Engineering Tool\nRestaurant SOP Builder")


# ============================================================================
#  GUARD: redirect to questions if required state is missing
# ============================================================================
def _require_context(page_name: str) -> bool:
    """Returns True if context_id is present, else redirects and returns False."""
    if not st.session_state.get("context_id"):
        st.warning(f"No context found. Complete Steps 1 and 2 before accessing {page_name}.")
        col1, _ = st.columns([1, 4])
        with col1:
            if st.button("Back to Questions", use_container_width=True):
                st.session_state["page"] = "questions"
                st.rerun()
        return False
    return True


def _require_instruction(page_name: str) -> bool:
    """Returns True if instruction_id is present, else redirects and returns False."""
    if not st.session_state.get("instruction_id"):
        st.warning(f"No saved instruction found. Complete Step 3 before accessing {page_name}.")
        col1, _ = st.columns([1, 4])
        with col1:
            if st.button("Back to Assembly", use_container_width=True):
                st.session_state["page"] = "assemble"
                st.rerun()
        return False
    return True


# ============================================================================
#  PAGE: QUESTIONS  (Day 2) -- Gemini AI prefill lives here
# ============================================================================
def show_questions():
    from modules.question_engine import load_questions, render_all_questions, validate_answers
    from modules.gemini_prefill import extract_answers

    col1, col2 = st.columns([3, 1])
    with col1:
        st.title("Restaurant SOP Builder")
        st.markdown(
            "Fill in the details below to build a structured Standard Operating Procedure. "
        )
    with col2:
        st.markdown(
            """
            <div style="display: flex; justify-content: flex-end; align-items: center; height: 100px; padding-top: 15px;">
                <iframe
                    src="https://lottie.host/embed/ade860bf-68ae-435e-812d-a12a300e068b/GRYlx4Klcp.lottie"
                    width="120"
                    height="120"
                    style="border: none;"
                    allow="autoplay">
                </iframe>
            </div>
            """,
            unsafe_allow_html=True
        )

    # -- Gemini AI Prefill Section ------------------------------------------
    st.divider()
    st.subheader("Describe Your SOP")
    st.caption(
        "Describe what SOP you need in plain language. "
        "Gemini will extract the structured answers for you to review. "
        "Requires GEMINI_API_KEY environment variable to be set."
    )

    description = st.text_area(
        "Describe your SOP need",
        value=st.session_state.get("gemini_description", ""),
        height=100,
        key="gemini_desc_input",
        placeholder="e.g. I need a safety SOP for handling peanut allergens in our open kitchen, aimed at untrained staff, following FSSAI and HACCP standards.",
    )

    col_ai1, col_ai2, _ = st.columns([1, 1, 2])
    extract_clicked = False
    with col_ai1:
        if st.button("Extract Answers with AI", type="secondary", use_container_width=True):
            extract_clicked = True

    with col_ai2:
        if st.session_state.get("gemini_prefill") and st.button("Clear Prefill", use_container_width=True):
            st.session_state["gemini_prefill"] = {}
            st.rerun()

    if extract_clicked:
        if not description.strip():
            st.warning("Please describe your SOP need first.")
        else:
            st.session_state["gemini_description"] = description
            with st.spinner("Gemini is extracting structured answers..."):
                questions = load_questions()
                prefilled = extract_answers(description, questions)
                if prefilled:
                    st.session_state["gemini_prefill"] = prefilled
                    # Apply to widget state exactly once upon extraction
                    for qid, val in prefilled.items():
                        st.session_state[qid] = val
                    st.success(f"Extracted {len(prefilled)} answer(s). Review below and adjust as needed.")
                else:
                    st.warning(
                        "Could not extract answers. "
                        "Check that GEMINI_API_KEY is set in your environment."
                    )

    # -- Question Form -------------------------------------------------------
    st.divider()

    questions = load_questions()

    answers = render_all_questions(questions)

    col1, _ = st.columns([1, 3])
    with col1:
        submitted = st.button("Build Context", type="primary", use_container_width=True)

    if submitted:
        errors = validate_answers(questions, answers)
        if errors:
            st.error("Please fix the following before continuing:")
            for e in errors:
                st.markdown(f"- {e}")
        else:
            st.session_state["answers"]  = answers
            st.session_state["context"]  = {}   # clear stale context
            st.session_state["page"]     = "context"
            st.rerun()


# ============================================================================
#  PAGE: CONTEXT  (Day 3)
# ============================================================================
def show_context():
    from modules.context_builder import build_context, validate_context, save_context

    st.title("Review & Edit Context")
    st.markdown(
        "Your answers have been normalized into the context object below. "
        "Review and edit any field before saving."
    )
    st.divider()

    # Build from answers if no draft exists
    if not st.session_state["context"]:
        if not st.session_state["answers"]:
            st.warning("No answers found. Please complete Step 1 first.")
            if st.button("Back to Questions"):
                st.session_state["page"] = "questions"
                st.rerun()
            return
        st.session_state["context"] = build_context(st.session_state["answers"])

    ctx = st.session_state["context"]

    SOC = ["Food Preparation Procedure","Hygiene & Sanitation Protocol","Customer Complaint Handling",
           "Opening / Closing Checklist","Allergen & Safety Protocol","Inventory & Stock Management",
           "Staff Onboarding Procedure","Emergency Response Procedure"]
    AUD = ["Kitchen Staff (no formal training)","Head Chef / Kitchen Manager",
           "Front-of-House / Waiting Staff","Housekeeping / Cleaning Staff",
           "Delivery & Packaging Staff","New Joinee (first week on job)",
           "External Auditor / Health Inspector"]
    TON = ["Simple & Direct (for ground-level staff)",
           "Formal & Regulatory (for auditors and compliance docs)",
           "Step-by-Step Instructional (for training material)",
           "Warning-Heavy (for safety-critical procedures)",
           "Checklist Style (for daily operational use)"]
    FMT = ["Numbered step-by-step procedure","Checklist (tick-box format)",
           "Do's and Don'ts table","Role and Responsibility matrix",
           "Timed schedule (e.g., every 2 hours)","Flowchart description (textual)"]
    CON = ["FSSAI compliance (India Food Safety)",
           "HACCP standards (Hazard Analysis Critical Control Points)",
           "Allergen declaration mandatory","Temperature logging required",
           "No single-use plastic (Swiggy / Zomato mandate)",
           "Municipal health department regulations","Halal / Kosher certification rules",
           "Max prep-to-serve time limits","Internal QC standards only"]

    def si(val, opts):
        return opts.index(val) if val in opts else 0

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Core Fields")
        ctx["sop_category"] = st.selectbox("SOP Category",    SOC, index=si(ctx.get("sop_category",""), SOC), key="ctx_sop")
        ctx["objective"]    = st.text_area( "Objective",       value=ctx.get("objective",""),  height=100, key="ctx_obj")
        ctx["audience"]     = st.selectbox("Target Audience",  AUD, index=si(ctx.get("audience",""),   AUD), key="ctx_aud")
        ctx["tone"]         = st.selectbox("Tone",             TON, index=si(ctx.get("tone",""),       TON), key="ctx_tone")
    with col2:
        st.subheader("Configuration")
        ctx["output_format"]    = st.selectbox("Output Format", FMT, index=si(ctx.get("output_format",""), FMT), key="ctx_fmt")
        ctx["risk_level"]       = st.selectbox("Risk Level", ["low","medium","high"],
                                               index=["low","medium","high"].index(ctx.get("risk_level","low")), key="ctx_risk")
        ctx["constraints"]      = st.multiselect("Constraints", CON,
                                                  default=[c for c in ctx.get("constraints",[]) if c in CON], key="ctx_con")
        ctx["additional_notes"] = st.text_area("Additional Notes (optional)",
                                               value=ctx.get("additional_notes",""), height=100, key="ctx_notes")

    st.divider()
    with st.expander("View raw context object (JSON)"):
        st.json(ctx)

    col_a, col_b, _ = st.columns([1, 1, 2])
    with col_a:
        if st.button("Save & Assemble", type="primary", use_container_width=True):
            errors = validate_context(ctx)
            if errors:
                st.error("Fix the following:")
                for e in errors:
                    st.markdown(f"- {e}")
            else:
                ctx_id = save_context(ctx)
                st.session_state.update({
                    "context":             ctx,
                    "context_id":          ctx_id,
                    "assembled":           None,
                    "assembly_start_time": time.time(),
                    "page":                "assemble",
                })
                st.rerun()
    with col_b:
        if st.button("Back to Questions", use_container_width=True):
            st.session_state["context"] = {}
            st.session_state["page"]    = "questions"
            st.rerun()


# ============================================================================
#  PAGE: ASSEMBLE  (Day 4) -- NO Gemini here
# ============================================================================
def show_assembly():
    from modules.assembly_engine import assemble, save_instruction, get_next_version

    st.title("Assembled SOP Instruction")
    st.markdown("Your context has been assembled into a full SOP. Edit the text directly before saving.")
    st.divider()

    if not _require_context("Assembly"):
        return

    ctx        = st.session_state["context"]
    context_id = st.session_state["context_id"]

    # Assemble once, cache in session
    if not st.session_state["assembled"]:
        st.session_state["assembled"]           = assemble(ctx)
        st.session_state["assembly_start_time"] = time.time()

    original = st.session_state["assembled"]
    edited   = st.text_area(
        "SOP Instruction (editable)",
        value=original, height=500, key="assembly_editor"
    )

    manual_edit = edited.strip() != original.strip()
    if manual_edit:
        st.info("Manual edits detected -- will be tracked in the version record.")

    st.divider()
    col1, col2, col3 = st.columns([1, 1, 2])

    with col1:
        if st.button("Save Version", type="primary", use_container_width=True):
            version     = get_next_version(context_id)
            change_desc = "Manual edit" if manual_edit else "Auto-assembled"
            parent_id   = st.session_state.get("instruction_id")
            iid         = save_instruction(context_id, edited, version, change_desc, parent_id)
            st.session_state.update({
                "instruction_id":      iid,
                "instruction_content": edited,
                "manual_edit_flag":    manual_edit,
                "variants":            [],
                "feedback_submitted":  False,
                "page":                "feedback",
            })
            st.rerun()

    with col2:
        if st.button("Regenerate", use_container_width=True):
            st.session_state["assembled"]           = None
            st.session_state["regen_cycles"]       += 1
            st.session_state["assembly_start_time"] = time.time()
            st.rerun()

    with col3:
        if st.button("Back to Context", use_container_width=True):
            st.session_state["page"] = "context"
            st.rerun()

    st.divider()
    col_a, col_b, col_c = st.columns(3)
    col_a.metric("Risk Level",   ctx.get("risk_level", "--").upper())
    col_b.metric("SOP Category", ctx.get("sop_category", "--"))
    col_c.metric("Regen Cycles", st.session_state["regen_cycles"])


# ============================================================================
#  PAGE: FEEDBACK  (Day 7) -- NO Gemini here
# ============================================================================
def show_feedback():
    from modules.feedback import save_feedback, get_all_feedback_for_instruction, FEEDBACK_TAGS
    from modules.iteration_control import save_iteration_link
    from modules.version_control import get_versions

    col1, col2 = st.columns([3, 1])
    with col1:
        st.title("Rate This SOP")
        st.markdown("Rate the assembled SOP and tag what needs improvement.")
    with col2:
        st.markdown(
            """
            <div style="display: flex; justify-content: flex-end; align-items: center; height: 100px; padding-top: 15px;">
                <iframe
                    src="https://lottie.host/embed/cc19a3b0-12d2-4ad3-a478-2cc2b48099a5/tvr4RVUYDe.lottie"
                    width="120"
                    height="120"
                    style="border: none;"
                    allow="autoplay">
                </iframe>
            </div>
            """,
            unsafe_allow_html=True
        )
    st.divider()

    if not _require_instruction("Feedback"):
        return

    instruction_id = st.session_state["instruction_id"]
    context_id     = st.session_state["context_id"]

    with st.expander("View the saved SOP", expanded=False):
        st.text(st.session_state.get("instruction_content", ""))

    st.divider()

    col1, col2 = st.columns([1, 2])
    with col1:
        st.subheader("Rating")
        rating = st.slider("How useful is this SOP?", 1, 5, 3, key="fb_rating",
                           help="1 = not useful at all   |   5 = ready to use immediately")
        rating_text = {1: "1/5", 2: "2/5", 3: "3/5", 4: "4/5", 5: "5/5"}
        st.markdown(f"**{rating_text[rating]}**")
    with col2:
        st.subheader("Feedback Tags")
        selected_tags = st.multiselect(
            "What needs attention?", options=FEEDBACK_TAGS, key="fb_tags",
            help="Select all that apply."
        )

    st.divider()
    col_a, col_b, col_c = st.columns(3)
    col_a.metric("Manual Edits",    "Yes" if st.session_state.get("manual_edit_flag") else "No")
    col_b.metric("Regen Cycles",    st.session_state.get("regen_cycles", 0))
    elapsed = round(time.time() - (st.session_state.get("assembly_start_time") or time.time()), 1)
    col_c.metric("Time on SOP (s)", elapsed)

    st.divider()

    versions = get_versions(context_id) if context_id else []
    version  = versions[-1]["version"] if versions else 1

    if st.button("Submit Feedback", type="primary"):
        save_feedback(
            instruction_id   = instruction_id,
            version          = version,
            rating           = rating,
            tags             = selected_tags,
            manual_edits     = st.session_state.get("manual_edit_flag", False),
            regen_cycles     = st.session_state.get("regen_cycles", 0),
            time_to_finalize = elapsed,
        )
        st.success("Feedback saved!")
        st.snow()
        st.session_state["feedback_submitted"] = True

    if st.session_state.get("feedback_submitted"):
        st.divider()
        st.subheader("What next?")
        col1, col2, col3 = st.columns(3)
        with col1:
            if st.button("Edit Context & Regenerate", use_container_width=True):
                prev_id = st.session_state.get("instruction_id")
                st.session_state.update({
                    "regen_cycles":       st.session_state["regen_cycles"] + 1,
                    "context":            {},
                    "assembled":          None,
                    "feedback_submitted": False,
                    "page":               "context",
                })
                st.rerun()
        with col2:
            if st.button("See Structural Variants", use_container_width=True):
                st.session_state["page"] = "variants"
                st.rerun()
        with col3:
            if st.button("View Version History", use_container_width=True):
                st.session_state["page"] = "history"
                st.rerun()

    past = get_all_feedback_for_instruction(instruction_id)
    if past:
        st.divider()
        st.subheader("Feedback History")
        for fb in reversed(past):
            rating_str = f"{fb['rating']}/5"
            tags  = ", ".join(fb["tags"]) if fb["tags"] else "No tags"
            st.markdown(
                f"**{rating_str}** &nbsp;|&nbsp; `{tags}` &nbsp;|&nbsp; "
                f"Edits: `{'Yes' if fb['manual_edits'] else 'No'}` &nbsp;|&nbsp; "
                f"Regens: `{fb['regen_cycles']}` &nbsp;|&nbsp; "
                f"Time: `{fb['time_to_finalize']}s` &nbsp;|&nbsp; "
                f"`{fb['created_at'][:19].replace('T',' ')} UTC`"
            )


# ============================================================================
#  PAGE: HISTORY  (Day 5)
# ============================================================================
def show_history():
    from modules.version_control import get_versions, diff_versions, rollback

    st.title("Version History")
    st.markdown("Every saved version of this SOP. Roll back or compare any two.")
    st.divider()

    if not _require_context("Version History"):
        return

    context_id = st.session_state["context_id"]
    versions   = get_versions(context_id)

    if not versions:
        st.info("No versions saved yet. Go to Step 3 and save a version first.")
        if st.button("Go to Assembly"):
            st.session_state["page"] = "assemble"
            st.rerun()
        return

    st.markdown(f"**{len(versions)} version(s) saved for this SOP.**")
    st.divider()

    for v in reversed(versions):
        label = f"v{v['version']}  -  {v['change_desc']}  -  {v['created_at'][:19].replace('T',' ')} UTC"
        with st.expander(label):
            st.text(v["content"])
            col1, _ = st.columns([1, 4])
            with col1:
                if st.button(f"Rollback to v{v['version']}", key=f"rb_{v['id']}", use_container_width=True):
                    content = rollback(v["id"])
                    st.session_state["assembled"]           = content
                    st.session_state["instruction_content"] = content
                    st.session_state["page"]                = "assemble"
                    st.rerun()

    if len(versions) >= 2:
        st.divider()
        st.subheader("Compare Two Versions")
        col1, col2 = st.columns(2)
        with col1:
            v_from = st.selectbox("From version", [v["version"] for v in versions], index=0, key="diff_from")
        with col2:
            v_to   = st.selectbox("To version",   [v["version"] for v in versions], index=len(versions)-1, key="diff_to")
        if st.button("Generate Diff"):
            c_from = next(v["content"] for v in versions if v["version"] == v_from)
            c_to   = next(v["content"] for v in versions if v["version"] == v_to)
            diff   = diff_versions(c_from, c_to)
            st.code(diff if diff.strip() else "No differences -- versions are identical.", language="diff")

    st.divider()
    col_nav1, col_nav2, col_nav3 = st.columns(3)
    with col_nav1:
        if st.button("Back to Feedback", use_container_width=True):
            st.session_state["page"] = "feedback"
            st.rerun()
    with col_nav2:
        if st.button("Back to Assembly", use_container_width=True):
            st.session_state["page"] = "assemble"
            st.rerun()
    with col_nav3:
        if st.button("Continue to Variants (Step 6)", type="primary", use_container_width=True):
            st.session_state["page"] = "variants"
            st.rerun()


# ============================================================================
#  PAGE: VARIANTS  (Day 6)
# ============================================================================
def show_variants():
    from modules.variant_generator import generate_variants

    st.title("SOP Variants")
    st.markdown(
        "Three structural variants -- same context, different section ordering. "
        "Pick the one that best fits how this SOP will be used."
    )
    st.divider()

    if not _require_instruction("Variants"):
        return

    ctx            = st.session_state["context"]
    instruction_id = st.session_state["instruction_id"]

    if not st.session_state["variants"]:
        with st.spinner("Generating 3 structural variants..."):
            st.session_state["variants"] = generate_variants(ctx, instruction_id)

    LABELS = ["Variant A", "Variant B", "Variant C"]
    for i, v in enumerate(st.session_state["variants"]):
        with st.expander(f"{v['label']}", expanded=(i == 0)):
            st.caption(v["description"])
            st.text(v["content"])
            col1, _ = st.columns([1, 4])
            with col1:
                if st.button("Use this variant", key=f"use_{v['id']}", use_container_width=True):
                    st.session_state["assembled"]           = v["content"]
                    st.session_state["instruction_content"] = v["content"]
                    st.session_state["page"]                = "assemble"
                    st.rerun()

    st.divider()
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("Regenerate Variants", use_container_width=True):
            st.session_state["variants"] = []
            st.rerun()
    with col2:
        if st.button("Back to History (Step 5)", use_container_width=True):
            st.session_state["page"] = "history"
            st.rerun()
    with col3:
        if st.button("Back to Assembly", use_container_width=True):
            st.session_state["page"] = "assemble"
            st.rerun()


# ============================================================================
#  ROUTER
# ============================================================================
page = st.session_state["page"]

if   page == "questions": show_questions()
elif page == "context":   show_context()
elif page == "assemble":  show_assembly()
elif page == "feedback":  show_feedback()
elif page == "history":   show_history()
elif page == "variants":  show_variants()
else:
    st.error(f"Unknown page: '{page}'. Resetting to start.")
    for k, v in DEFAULTS.items():
        st.session_state[k] = v
    st.rerun()

# ============================================================================
#  SCROLL-TO-TOP MECHANISM (Placed at bottom to prevent layout shifts)
# ============================================================================
if current != st.session_state["previous_page"]:
    components.html(
        f"""
        <script>
            // Target page: {current}
            const scrollUp = () => {{
                var parent = window.parent;
                if (!parent) return;

                parent.scrollTo(0, 0);

                var containers = [
                    parent.document.querySelector('.stApp'),
                    parent.document.querySelector('.main'),
                    parent.document.querySelector('[data-testid="stAppViewContainer"]'),
                    parent.document.querySelector('.stMainBlockContainer'),
                    parent.document.querySelector('.block-container')
                ];

                containers.forEach(c => {{
                    if (c) {{
                        c.scrollTo(0, 0);
                        c.scrollTop = 0;
                    }}
                }});

                var mainBlock = parent.document.querySelector('.stMainBlockContainer') || parent.document.querySelector('.block-container');
                if (mainBlock) {{
                    mainBlock.scrollIntoView({{behavior: 'instant', block: 'start'}});
                }}
            }};

            scrollUp();
            setTimeout(scrollUp, 100);
            setTimeout(scrollUp, 500);
            setTimeout(scrollUp, 1000);
        </script>
        """,
        height=0
    )
    st.session_state["previous_page"] = current
