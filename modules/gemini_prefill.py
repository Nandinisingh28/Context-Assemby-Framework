"""
modules/gemini_prefill.py
==========================
SRS Section 4.1 -- Question Intelligence Engine (Gemini Integration)

Single purpose: extract structured question answers from a plain-language
user description of their SOP need.

Flow:
  1. User types a free-text description on the Questions page
  2. build_extraction_prompt() combines the description with the question
     schema (IDs, labels, types, options)
  3. _call_gemini() sends the prompt to Gemini
  4. parse_extraction_response() converts the JSON response into a
     {question_id: value} dict
  5. extract_answers() is the public API -- called from app.py

Architecture:
  - API key read from GEMINI_API_KEY environment variable -- never in UI
  - _call_gemini() is the single API call point -- mockable in tests
  - Prompt builder and parser are pure functions -- testable without API
  - All errors caught and return empty dict -- UI never crashes
  - No enhancement, no compliance review, no suggestions
  - Domain-specific: restaurant SOP context in the prompt

Model: gemini-2.0-flash (fast, cost-efficient, sufficient for extraction)
"""

import json
import os
import re

GEMINI_MODEL = "gemini-2.5-flash"

# ====================================================================
#  API KEY (from environment variable -- never from frontend)
# ====================================================================

def _get_api_key() -> str:
    """
    Read the Gemini API key from the GEMINI_API_KEY environment variable.
    Automatically loads from a local .env file if present.

    Returns:
        API key string, or empty string if not set.
    """
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        print("DEBUG: GEMINI_API_KEY not found in environment or .env file.")
    return key


# ====================================================================
#  SINGLE API CALL POINT (mocked in tests)
# ====================================================================

def _call_gemini(prompt: str, api_key: str) -> str:
    """
    Make a single call to the Gemini API using the REST interface.
    This replaces the google-genai SDK to support older Python versions (3.8).

    Args:
        prompt:  The full prompt string to send.
        api_key: Gemini API key.

    Returns:
        Response text string from Gemini.

    Raises:
        Exception: Any network or API error.
    """
    import requests
    import json

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={api_key}"
    headers = {'Content-Type': 'application/json'}
    data = {
        "contents": [{
            "parts": [{"text": prompt}]
        }]
    }

    response = requests.post(url, headers=headers, data=json.dumps(data))

    if response.status_code != 200:
        raise Exception(f"API Error ({response.status_code}): {response.text}")

    result = response.json()
    try:
        return result['candidates'][0]['content']['parts'][0]['text']
    except (KeyError, IndexError):
        raise Exception("Unexpected API response structure")


# ====================================================================
#  PROMPT BUILDER (pure function -- no API, fully testable)
# ====================================================================

def build_extraction_prompt(user_description: str, questions: list) -> str:
    """
    Build a prompt that instructs Gemini to extract structured answers
    from a plain-language SOP description.

    The prompt includes:
      - The full question schema (IDs, labels, types, options)
      - The user's free-text description
      - Instructions to return a JSON object mapping question_id to value

    Args:
        user_description: Plain-language text from the user describing
                          what SOP they need.
        questions:        List of question dicts from config/questions.json.

    Returns:
        Full prompt string ready to send to Gemini.
    """
    schema_lines = []
    for q in questions:
        entry = f"  - question_id: \"{q['question_id']}\"\n"
        entry += f"    label: \"{q['label']}\"\n"
        entry += f"    type: \"{q['type']}\"\n"
        entry += f"    required: {q['required']}\n"
        if q["type"] in ("select", "multi-select") and "options" in q:
            opts_str = ", ".join(f'"{o}"' for o in q["options"])
            entry += f"    options: [{opts_str}]\n"
        schema_lines.append(entry)

    schema_block = "\n".join(schema_lines)

    return f"""You are an expert at structured information extraction for restaurant \
Standard Operating Procedures (SOPs).

A user has described their SOP need in plain language. Your job is to read their \
description and extract the answers to a set of structured questions.

QUESTION SCHEMA:
{schema_block}

RULES:
  - For "select" questions, the value MUST be one of the listed options exactly.
  - For "multi-select" questions, the value MUST be a JSON array of option strings \
(only from the listed options).
  - For "text" questions, extract a concise, specific answer from the description.
  - If the description does not contain enough information for a question, omit that \
question_id from the output.
  - Do NOT invent information that is not in the description.
  - Return ONLY a valid JSON object mapping question_id to extracted value.
  - No explanation, no preamble, no markdown formatting around the JSON.

USER DESCRIPTION:
---
{user_description}
---

Return the JSON object now."""


# ====================================================================
#  RESPONSE PARSER (pure function -- no API, fully testable)
# ====================================================================

def parse_extraction_response(raw_text: str) -> dict:
    """
    Parse a Gemini response into a {question_id: value} dict.

    Handles:
      - Clean JSON responses
      - Markdown-fenced JSON (```json ... ```)
      - Garbage input (returns empty dict)

    Args:
        raw_text: Raw response text from Gemini.

    Returns:
        Dict of {question_id: value}. Empty dict on parse failure.
    """
    text = raw_text.strip()

    # Strip markdown code fencing if present
    fenced = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
        return {}
    except (json.JSONDecodeError, ValueError):
        return {}


# ====================================================================
#  PUBLIC API (called from app.py show_questions)
# ====================================================================

def extract_answers(user_description: str, questions: list) -> dict:
    """
    Use Gemini to extract structured question answers from a plain-language
    SOP description.

    User control: extracted answers are shown as pre-filled form values.
    The user reviews and confirms before proceeding.

    Args:
        user_description: Free-text description of the SOP need.
        questions:        List of question dicts from config/questions.json.

    Returns:
        Dict of {question_id: value}. Empty dict on failure or missing key.
    """
    api_key = _get_api_key()
    if not api_key:
        return {}

    try:
        prompt = build_extraction_prompt(user_description, questions)
        raw = _call_gemini(prompt, api_key)
        extracted = parse_extraction_response(raw)

        # Filter and sanitize to match exact schema requirements (type and options)
        sanitized = {}
        for q in questions:
            qid = q["question_id"]
            if qid not in extracted:
                continue

            val = extracted[qid]
            q_type = q.get("type")
            options = q.get("options", [])

            if q_type == "select":
                # Must be a single string, and must be in allowed options
                if isinstance(val, list) and len(val) > 0:
                    val = val[0] # Take first item if list is returned

                if isinstance(val, str) and val in options:
                    sanitized[qid] = val
                else:
                    # Skip invalid single-select values to avoid Streamlit crash
                    pass

            elif q_type == "multi-select":
                # Must be a list, and all elements must be in allowed options
                if isinstance(val, str):
                    val = [val] # Wrap single string in a list

                if isinstance(val, list):
                    clean_list = [item for item in val if item in options]
                    if clean_list:
                        sanitized[qid] = clean_list

            elif q_type == "text":
                # Text fields can be anything, just coerce to string
                sanitized[qid] = str(val) if val is not None else ""

        return sanitized
    except Exception as e:
        print(f"Gemini Prefill Error: {e}")
        return {}
