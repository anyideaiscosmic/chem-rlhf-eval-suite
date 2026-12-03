# chem-rlhf-eval-suite

[![Validate Dataset](https://github.com/anyideaiscosmic/chem-rlhf-eval-suite/actions/workflows/validate.yml/badge.svg)](https://github.com/anyideaiscosmic/chem-rlhf-eval-suite/actions/workflows/validate.yml)
[![License: MIT + CC-BY-4.0](https://img.shields.io/badge/License-MIT%20%2B%20CC--BY--4.0-blue.svg)](LICENSE)
[![Dataset: TRL DPO JSONL](https://img.shields.io/badge/Format-TRL%20DPO%20JSONL-22c55e.svg)](data/chem_preferences.jsonl)

An open-source, NDA-safe **RLHF evaluation suite, hard-rubric specification, and local annotation workbench** built to audit multi-step LLM reasoning across undergraduate-to-graduate chemistry.

> **Data Provenance:** 100% original synthetic/academic trap prompts and public model outputs. Contains zero proprietary, confidential, or NDA-protected client data.

---

## Batch 1 Evaluation Highlights

| Metric | Batch 1 Result |
| :--- | :--- |
| **Validated Preference Pairs** | **12 / 12** (`[PASS]` under `scripts/validate_dataset.py`) |
| **Subdomain Coverage** | Organic Stereochemistry (3) · Analytical Stoichiometry (3) · Physical Thermodynamics (3) · Biochemistry Kinetics (3) |
| **Mean Rubric Score (Chosen vs. Rejected)** | **20.00 / 20** vs. **12.50 / 20** (Mean Margin: **+7.50**) |
| **Chosen Source Split** | `gemini-3.8-flash (thinking=high)`: **9 (75%)** · `human_gold_rewrite`: **3 (25%)** |
| **Failure Taxonomy Coverage** | **8 / 8** controlled failure modes triggered (`19` total tags; led by `stoichiometry_drift`) |
| **Rubric Iterations** | `v1.0` baseline → [`v1.1`](rubrics/RUBRIC_v1.1.md) (Zero-Margin Tie Protocol & guard-digit policy) |

![Failure Mode Distribution](assets/failure_modes.png)

*See the full qualitative and quantitative breakdown in [CASE_STUDY.md](CASE_STUDY.md) and [notebooks/error_analysis.ipynb](notebooks/error_analysis.ipynb).*

---

## Core Design
![Local Blind A/B Annotator Workbench](assets/annotator_ui.png)
* **4 Chemistry Subdomains (`data/prompts_raw.jsonl`):** 12 adversarial multi-step prompts targeting Walden inversion, CIP priority swaps, chair-conformer E2 constraints, back-titrations, buffer-capacity overflow, ultra-dilute acid $K_w$ equilibria, thermodynamics unit traps, and enzyme kinetics.
* **Versioned Hard-Gate Rubric ([`RUBRIC_v1.0.md`](rubrics/RUBRIC_v1.0.md) → [`RUBRIC_v1.1.md`](rubrics/RUBRIC_v1.1.md)):** Independent 1–5 scoring on `scientific_accuracy`, `stepwise_logic`, `stereochem_iupac_precision`, and `instruction_following` paired with an 8-category controlled failure taxonomy and documented [CHANGELOG.md](rubrics/CHANGELOG.md).
* **QA & HITL Escalation Rules:**
  * `chosen` must score **>= 4** on `scientific_accuracy`; if both candidate models fail (`<= 3`), a verified `human_gold_rewrite` replaces the chosen output.
  * `chosen` must beat `rejected` by **>= 2 total points** (or win strictly on `scientific_accuracy` over a fluent hallucination).
  * Any record with `confidence_score < 0.85` automatically escalates to `escalated_for_qa`.
* **Reproducible Evaluation Runner (`scripts/fetch_candidates.py`):** Queries public Gemini models via the `google-genai` SDK with Search Grounding and Code Execution disabled while logging latency, token usage, and internal reasoning traces (`include_thoughts=True`).
* **Zero-Dependency Local Annotator & Linter (`scripts/annotator_ui.py`, `scripts/validate_dataset.py`):** Browser-based side-by-side scoring workbench that auto-loads fetched pairs and thinking traces and enforces schema, enum, range, duplicate, and PII checks before exporting TRL-compatible DPO JSONL (`prompt`, `chosen`, `rejected`).

---

## Repository Structure

```text
chem-rlhf-eval-suite/
├── README.md                     # Executive summary, Batch 1 metrics, schema, and usage
├── CASE_STUDY.md                 # 3-minute qualitative & quantitative LLM error analysis
├── LICENSE                       # MIT (code) + CC-BY-4.0 (dataset & rubrics)
├── assets/
│   ├── failure_modes.png         # Batch 1 failure-mode frequency chart
│   └── subdomain_scores.png      # Chosen vs. Rejected scores across 4 chemistry pillars
├── rubrics/
│   ├── RUBRIC_v1.0.md            # Baseline scoring anchors, QA gates, and failure taxonomy
│   ├── RUBRIC_v1.1.md            # Post-Batch 1 calibration update (tie protocol & guard digits)
│   └── CHANGELOG.md              # Explicit diff between v1.0 and v1.1
├── data/
│   ├── prompts_raw.jsonl         # 12 high-trap chemistry prompts across 4 subdomains
│   ├── candidates_raw.jsonl      # Raw API candidate outputs + thinking traces
│   └── chem_preferences.jsonl    # Validated TRL-compatible DPO preference dataset (12/12)
├── scripts/
│   ├── fetch_candidates.py       # Locked-config Gemini API candidate generator
│   ├── annotator_ui.py           # Local browser RLHF workbench with live QA validation
│   └── validate_dataset.py       # Schema, gate, enum, and PII linter
└── notebooks/
    └── error_analysis.ipynb      # Pre-rendered error analysis and API telemetry notebook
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