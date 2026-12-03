# chem-rlhf-eval-suite

An open-source, NDA-safe **RLHF evaluation suite, hard-rubric specification, and local annotation workbench** built to audit multi-step LLM reasoning across undergraduate-to-graduate chemistry.

> **Data Provenance:** 100% original synthetic/academic trap prompts and public model outputs. Contains zero proprietary, confidential, or NDA-protected client data.

---

## Core Design

* **4 Chemistry Subdomains (`data/prompts_raw.jsonl`):** 12 adversarial multi-step prompts spanning Organic Stereochemistry, Analytical Stoichiometry, Physical Thermodynamics, and Biochemistry Kinetics.
* **Hard-Gate Rubric (`rubrics/RUBRIC_v1.0.md`):** Independent 1–5 scoring on `scientific_accuracy`, `stepwise_logic`, `stereochem_iupac_precision`, and `instruction_following` paired with an 8-category controlled failure taxonomy.
* **QA & HITL Escalation Rules:**
  * `chosen` must score **>= 4** on `scientific_accuracy`; if both candidate models fail (`<= 3`), a verified `human_gold_rewrite` replaces the chosen output.
  * `chosen` must beat `rejected` by **>= 2 total points** (or win strictly on `scientific_accuracy` over a fluent hallucination).
  * Any record with `confidence_score < 0.85` automatically escalates to `escalated_for_qa`.
* **Reproducible Evaluation Runner (`scripts/fetch_candidates.py`):** Queries public models via the `google-genai` SDK with Search Grounding and Code Execution disabled while logging latency, token usage, and internal reasoning traces (`include_thoughts=True`).
* **Zero-Dependency Local Annotator & Linter (`scripts/annotator_ui.py`, `scripts/validate_dataset.py`):** Browser-based side-by-side scoring workbench that enforces schema, enum, range, duplicate, and PII checks before writing TRL-compatible DPO JSONL (`prompt`, `chosen`, `rejected`).

---

## Repository Structure

```text
chem-rlhf-eval-suite/
├── README.md                     # Project overview, schema, and usage
├── CASE_STUDY.md                 # Qualitative & quantitative LLM error analysis (in progress)
├── LICENSE                       # MIT (code) + CC-BY-4.0 (dataset & rubrics)
├── rubrics/
│   ├── RUBRIC_v1.0.md            # Baseline scoring anchors, QA gates, and failure taxonomy
│   └── CHANGELOG.md              # Rubric iteration history
├── data/
│   ├── prompts_raw.jsonl         # 12 high-trap chemistry prompts across 4 subdomains
│   ├── candidates_raw.jsonl      # Raw candidate outputs + thinking traces from API runner
│   └── chem_preferences.jsonl    # Validated TRL-compatible DPO preference dataset
├── scripts/
│   ├── fetch_candidates.py       # Locked-config Gemini API candidate generator
│   ├── annotator_ui.py           # Local browser RLHF workbench with live QA validation
│   └── validate_dataset.py       # Schema, gate, enum, and PII linter
└── notebooks/                    # Error-analysis notebooks and failure-mode charts
```

---

## TRL-Compatible Preference Schema (`data/chem_preferences.jsonl`)

```json
{
  "task_id": "CHEM-ORG-001",
  "subdomain": "organic_stereochemistry",
  "difficulty": "undergrad_advanced",
  "rubric_version": "v1.0",
  "prompt": "Predict the major organic product, its exact IUPAC name, and the stereochemical outcome (R/S) when (R)-2-bromobutane reacts with NaCN in DMSO. Briefly explain each mechanistic step.",
  "chosen": "...Walden inversion from (R) to (S) yields (S)-2-methylbutanenitrile.",
  "rejected": "...configuration remains (R), giving (R)-2-cyanobutane...",
  "model_chosen": "human_gold_rewrite",
  "model_rejected": "synthetic_baseline_demo",
  "rubric_scores": {
    "scientific_accuracy": 5,
    "stepwise_logic": 5,
    "stereochem_iupac_precision": 5,
    "instruction_following": 5
  },
  "rejected_scores": {
    "scientific_accuracy": 2,
    "stepwise_logic": 3,
    "stereochem_iupac_precision": 1,
    "instruction_following": 4
  },
  "failure_modes": ["stereochem_inversion_missed", "iupac_nomenclature_error"],
  "confidence_score": 0.98,
  "escalation_status": "passed",
  "human_justification": "Rejected response correctly identified SN2 in polar aprotic DMSO but failed to apply Walden inversion from (R) to (S) and used an invalid substituent name ('2-cyanobutane') instead of '(S)-2-methylbutanenitrile'."
}
```

---

## Quickstart

```bash
# 1. Validate the preference dataset against RUBRIC v1.0 QA gates
python scripts/validate_dataset.py

# 2. Launch the local browser annotation workbench
python scripts/annotator_ui.py

# 3. (Optional) Fetch fresh candidate pairs via Google GenAI API (requires GEMINI_API_KEY in .env)
python scripts/fetch_candidates.py --delay 15
```

---

## License

Code in `scripts/` and `notebooks/` is licensed under **MIT**. Datasets and rubrics in `data/`, `rubrics/`, and `CASE_STUDY.md` are licensed under **CC-BY-4.0**. See [LICENSE](LICENSE) for details.