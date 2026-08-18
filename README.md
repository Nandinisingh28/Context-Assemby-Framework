# Context Assembly Framework (CAF)

**Classification:** Internal Engineering Tool – Confidential  
**For Internship Development Use Only**

## 1. Introduction

The **Context Assembly Framework (CAF)** is an internal instruction-structuring system designed to standardize how complex instructions are captured, organized, versioned, and reused across multiple downstream systems. It is primarily built to help generate deterministic Standard Operating Procedures (SOPs) based on user inputs.

**Design Intent:**  
CAF is designed as a generic infrastructure layer, independent of:
- Business domain
- Industry use case
- Specific AI models (except for extraction helpers)
- External APIs

*Note: All intelligence, optimization, and decision logic is handled outside this framework. Phase 1 focuses on structured inputs, deterministic instruction assembly, version control, and feedback capture.*

## 2. Technology Stack

- **Backend:** Python
- **UI Layer:** Streamlit
- **Storage:** Local SQLite (`caf.db`) / JSON configurations

## 3. Setup and Execution Instructions

### Prerequisites
- Python 3.8+
- Virtual Environment (recommended)

### Installation
1. Clone the repository and navigate to the project directory:
   ```bash
   cd /path/to/caf
   ```
2. Create and activate a virtual environment:
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows use `venv\Scripts\activate`
   ```
3. Install the dependencies from `requirements.txt`:
   ```bash
   pip install -r requirements.txt
   ```

### Running the Application
To start the Streamlit application, run:
```bash
streamlit run app.py
```
This will start the local server and open the CAF UI in your default web browser.

## 4. Environment and Configuration Details

The application can optionally use Google's Gemini API to pre-fill answers based on a free-text description of the required SOP. 

To configure this:
1. Copy the `.env.example` file to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Open the `.env` file and insert your Gemini API Key:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   ```
*Warning: Do not commit your `.env` file to version control. The repository is configured to keep `.env` files local and secure.*

## 5. System Overview and Modules

- **Question Intelligence Engine:** Located in `modules/question_engine.py` and `modules/gemini_prefill.py`. Captures user inputs securely either manually or through an AI-assisted plain-language extractor.
- **Context Builder Module:** Located in `modules/context_builder.py`. Converts raw answers into a structured, validated context object.
- **Instruction Assembly Engine:** Located in `modules/assembly_engine.py`. Generates instructions deterministically using predefined templates based on the context object.
- **Variant Generation:** Located in `modules/variant_generator.py`. Creates structural variations of the instructions.
- **Version Control System:** Located in `modules/version_control.py`. Tracks manual edits and automatically generated versions.
- **Feedback & Signal Capture:** Located in `modules/feedback.py`. Captures user satisfaction scores, tags, and metrics (like regeneration cycles and completion time).
- **Storage:** Database interactions are managed securely inside `storage/db.py`, which initializes the `caf.db` SQLite database locally.

## 6. Sample Outputs

The assembled instructions are generated based on a deterministic template. 

**Example Context Object (JSON):**
```json
{
  "sop_category": "Food Preparation Procedure",
  "objective": "Ensure all food items are prepared hygienically and within the safe temperature zone.",
  "audience": "Kitchen Staff (no formal training)",
  "tone": "Step-by-Step Instructional (for training material)",
  "output_format": "Numbered step-by-step procedure",
  "risk_level": "medium",
  "constraints": [
    "FSSAI compliance (India Food Safety)",
    "Temperature logging required"
  ]
}
```

**Example Assembled SOP Instruction Output:**
```text
Instruction Objective:
Ensure all food items are prepared hygienically and within the safe temperature zone.

Target Audience:
Kitchen Staff (no formal training)

Constraints:
- FSSAI compliance (India Food Safety)
- Temperature logging required

Tone:
Step-by-Step Instructional (for training material)

Expected Output Format:
Numbered step-by-step procedure
```

## 7. Ownership & Confidentiality

All code, documentation, and outputs produced under this project are the exclusive intellectual property of the Company and are governed by signed internship IP and confidentiality agreements.

*Internal Note: This system is an infrastructure layer, not a standalone product. Usage, intelligence, and optimization logic are managed separately.*
# Context-Assemby-Framework
