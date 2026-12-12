# Auditing Fluent STEM Hallucinations in LLMs: Hard-Gate RLHF Evaluation & QA Pipeline (`chem-rlhf-eval-suite`)

[![Validate Dataset](https://github.com/anyideaiscosmic/chem-rlhf-eval-suite/actions/workflows/validate.yml/badge.svg)](https://github.com/anyideaiscosmic/chem-rlhf-eval-suite/actions/workflows/validate.yml)
[![License: MIT + CC-BY-4.0](https://img.shields.io/badge/License-MIT%20%2B%20CC--BY--4.0-blue.svg)](LICENSE)
[![Dataset: TRL DPO JSONL](https://img.shields.io/badge/Format-TRL%20DPO%20JSONL-22c55e.svg)](data/chem_preferences.jsonl)
[![Hugging Face Dataset](https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-Dataset-FFD21E.svg)](https://huggingface.co/datasets/anyideaiscosmic/chem-rlhf-eval-suite)

> **Executive Summary:** Generalist preference rating and uncalibrated LLM-as-a-Judge setups routinely reward polished, textbook-sounding STEM responses that contain silent stoichiometric, stereochemical, or thermodynamic errors. This repository is a production-style **domain evaluation benchmark, versioned hard-gate rubric (`v1.0 → v1.1`), Blind A/B annotation workbench, CI data-hygiene pipeline, and LLM-as-a-Judge audit harness** demonstrating how to turn raw model failures into clean, TRL-ready post-training data.

*Provenance Notice: 100% original synthetic/academic trap prompts and public model outputs. Zero proprietary, confidential, or NDA-protected client data.*

---

## 1. The Business Problem: Why Standard Evals Miss Scientific Failures

AI teams shipping domain-specific assistants, scientific copilots, or post-trained reasoning models face three recurring data and QA bottlenecks:

1. **Fluency Bias Masks Factual Decay:** Fast models produce clean formatting and confident prose while dropping a $1:2$ molar ratio, missing Walden inversion, or misconverting $\text{kJ}$ to $\text{J}$. Generalist raters frequently pick the smoother wrong answer, poisoning DPO reward signals.
2. **Saturated Prompts Create Noisy Preference Pairs:** When both candidate models solve an easy textbook prompt identically, forcing a preference label introduces random label noise instead of alignment signal.
3. **Uncalibrated Automated Judges Drift Silently:** Deploying an LLM-as-a-Judge without measuring agreement against domain-expert gold labels hides blind spots on multi-step logic.

---

## 2. Verified Case Study Results (Batch 1 Audit)

To isolate these failure modes under controlled conditions, I evaluated `gemini-3.5-flash-lite` (minimal thinking, temperature `0.2`) against `gemini-3.8-flash` (high thinking) across **12 adversarial multi-step chemistry prompts** spanning four domains—with **Search Grounding and Code Execution disabled** and internal reasoning traces (`include_thoughts=True`) logged for logic verification.

| Audit Metric | Verified Outcome | Operational Significance |
| :--- | :--- | :--- |
| **CI-Validated Preference Pairs** | **12 / 12 (`[PASS]`)** | Enforced via `scripts/validate_dataset.py`, `pytest`, and GitHub Actions CI |
| **Domain Coverage** | **4 Pillars (3 each)** | Organic Stereochemistry · Analytical Stoichiometry · Physical Thermodynamics · Biochemistry Kinetics |
| **Mean Rubric Separation** | **20.00 vs. 12.50 / 20 (`+7.50`)** | High-signal preference margin suitable for DPO reward modeling |
| **Human Gold Interventions** | **3 / 12 (25%)** | Triggered `human_gold_rewrite` whenever candidate outputs failed quality floors or saturated |
| **Controlled Failure Taxonomy** | **8 / 8 Categories (`19` tags)** | Led by `stoichiometry_drift` (5), `stereochem_inversion_missed` (3), and `iupac_nomenclature_error` (3) |
| **Guideline Governance** | **`v1.0 → v1.1` + Calibration Batch** | Formalized Zero-Margin Tie Protocol, guard-digit rules, and `negative_source` hygiene |

![Batch 1 Failure Mode Distribution](assets/failure_modes.png)

*Full per-task audit, reasoning-trace analysis, and LLM-as-a-Judge agreement breakdown: [CASE_STUDY.md](CASE_STUDY.md) · [notebooks/error_analysis.ipynb](notebooks/error_analysis.ipynb).*

---

## 3. Two Concrete Failure Modes Caught by Domain QA

* **Invented Chemistry Rules Under Multi-Step Stereochemistry (`CHEM-ORG-003`):** On an advanced $S_N2$ prompt where the incoming nucleophile shifts Cahn-Ingold-Prelog (CIP) priority, the minimal-thinking model recognized physical backside inversion—then fabricated an "effective atomic number" heuristic to rank $-\text{CN}$ above $-\text{COOCH}_3$, returning the wrong enantiomer (`(2S)` instead of `(2R)`). Auditing captured reasoning traces separated genuine CIP tie-breaking (`(O,O,O) > (N,N,N)`) from plausible-sounding rationalization.
* **Eliminating Label Noise on Saturated Prompts (`CHEM-ANA-001` → `RUBRIC v1.1`):** On a classic $\text{CaCO}_3$ back-titration, both models scored `20/20`. Rather than fabricating a nitpick to force a preference pair, this edge case drove a documented [`RUBRIC v1.0 → v1.1`](rubrics/CHANGELOG.md) revision introducing a **Zero-Margin Tie Protocol**, explicit `negative_source` tagging (`model_output` vs. `synthetic_hard_negative`), and a 4-row stratified `data/calibration_batch.jsonl`.

---

## 4. Production QA & Evaluation Architecture

Every deliverable in this repo mirrors how real evaluation and post-training teams keep datasets clean at scale:

```text
Adversarial Prompt Spec (data/prompts_raw.jsonl) + Versioned Rubric (RUBRIC_v1.1.md)
        │
        ▼
Locked Candidate Runner (scripts/fetch_candidates.py) ──► Outputs, Latency & Thinking Traces
        │
        ▼
Blind A/B Workbench (scripts/annotator_ui.py)         ──► Masked Evaluation + Live QA Gates
        │
        ▼
Validated Preference Dataset (data/chem_preferences.jsonl)
        ├──► CI Quality Gate (.github/workflows/validate.yml + pytest)
        ├──► Blind LLM-as-a-Judge Audit (scripts/run_llm_judge.py → data/llm_judge_audit.json)
        ├──► Error Analysis & Charts (notebooks/error_analysis.ipynb + assets/)
        └──► TRL / Hugging Face DPO Export (scripts/export_hf_dpo.py → data/hf_export/)
```

### Key Reliability Controls Built In
* **Hard Scientific Floor & Escalation Gates (`scripts/validate_dataset.py`):** Blocks any `chosen` record scoring `< 4/5` on `scientific_accuracy`, enforces a `>= 2`-point separation (or strict factual win over a fluent hallucination), auto-escalates records with `confidence_score < 0.85` to `escalated_for_qa`, and scans every text field for duplicate IDs, email PII, and leaked API keys.
* **Bias-Mitigated Local Annotator (`scripts/annotator_ui.py`):** Zero-dependency browser workbench featuring randomized **Blind A/B candidate masking**, thinking-trace inspection, and live schema validation prior to write.
* **LLM-as-a-Judge Calibration Harness (`scripts/run_llm_judge.py`):** Runs a blind, structured-output automated grader against human gold labels, computing pairwise preference agreement, **Cohen's $\kappa$**, and failure-mode Jaccard overlap (`data/llm_judge_audit.json`).
* **Clean Post-Training Handoff (`scripts/export_hf_dpo.py`):** Generates Hugging Face TRL-compatible splits (`train.jsonl` and `train_model_only.jsonl` filtered by `negative_source`) alongside a ready-to-publish Dataset Card.

![Local Blind A/B Annotator Workbench](assets/annotator_ui.png)

---

## 5. Repository Map & 60-Second Verification

```text
chem-rlhf-eval-suite/
├── CASE_STUDY.md                  # 3-minute executive breakdown of Batch 1 & judge audit
├── rubrics/
│   ├── RUBRIC_v1.0.md             # Baseline scoring anchors, QA gates, failure taxonomy
│   ├── RUBRIC_v1.1.md             # Post-Batch 1 calibration update (tie protocol & guard digits)
│   └── CHANGELOG.md               # Versioned guideline diff
├── data/
│   ├── prompts_raw.jsonl          # 12 high-trap prompts across 4 chemistry subdomains
│   ├── candidates_raw.jsonl       # Locked-config model outputs + thinking traces
│   ├── chem_preferences.jsonl     # Validated TRL-compatible DPO dataset (12/12)
│   ├── calibration_batch.jsonl    # 4-row stratified v1.1 calibration audit
│   ├── llm_judge_audit.json       # Blind LLM-as-a-Judge vs. human QA agreement log
│   └── hf_export/                 # TRL DPO splits + Hugging Face Dataset Card
├── scripts/
│   ├── fetch_candidates.py        # Locked-config Gemini API evaluation runner
│   ├── annotator_ui.py            # Local Blind A/B annotation workbench
│   ├── validate_dataset.py        # Schema, hard-gate, duplicate & PII linter
│   ├── run_llm_judge.py           # Blind structured-output judge + Cohen's kappa scorer
│   └── export_hf_dpo.py           # TRL / Hugging Face dataset exporter
├── tests/test_validator.py        # Pytest suite verifying QA gate & PII enforcement
└── notebooks/error_analysis.ipynb # Pre-rendered failure-mode and telemetry analysis
```

```bash
# 1. Run automated QA unit tests and dataset schema/gate validation
pytest -v
python scripts/validate_dataset.py --file data/chem_preferences.jsonl
python scripts/validate_dataset.py --file data/calibration_batch.jsonl

# 2. Launch the local Blind A/B annotation workbench
python scripts/annotator_ui.py

# 3. Export clean TRL DPO splits & Dataset Card
python scripts/export_hf_dpo.py
```

---

## 6. Full Post-Training & Evaluation Stack (Companion Case Studies)

This repository is part of a three-repo evaluation and post-training engineering suite covering the full model-reliability lifecycle:

| System | Scope | Verified Engineering Proof |
| :--- | :--- | :--- |
| **`chem-rlhf-eval-suite`** *(this repo)* | Domain RLHF, Hard Rubrics & Judge QA | 12-pair chemistry preference suite (`+7.50` margin), `v1.0 → v1.1` calibration, Blind A/B UI, CI linter, LLM-as-a-Judge audit |
| **[`cli-rlvr-bench`](https://github.com/anyideaiscosmic/cli-rlvr-bench)** | Containerized Agentic RLVR Benchmarks | 6 Harbor/Terminal-Bench 2.0+ Docker tasks, 12 automated Null/Oracle CI gates, anti-reward-hacking verifier suite, 50.0-point `pass@3` vs. `pass^3` Reliability Gap study |
| **[`redteam-to-dpo-loop`](https://github.com/anyideaiscosmic/redteam-to-dpo-loop)** | Closed-Loop Red-Teaming → QLoRA DPO | Unified vLLM Garak + 3-turn PyRIT harness, SHA-256 anti-leakage DPO pipeline, `-14.28 pp` in-distribution & `-3.03 pp` held-out Garak ASR reduction at `0.00%` FRR |

---

## 7. Work With Me — Fixed-Scope Evaluation & QA Engagements

If your team is shipping a technical, scientific, or agentic LLM product and needs trustworthy evals before scaling fine-tuning or customer traffic, I offer fixed-scope engineering sprints:

* **Domain Eval & Hard-Rubric Audit:** Custom adversarial test suite, versioned scoring rubric, failure taxonomy, and baseline model error report.
* **LLM-as-a-Judge Calibration & CI Quality Gate:** Calibrated automated grader benchmarked against a human-verified gold set (precision/recall/Cohen's $\kappa$) wired into GitHub Actions to block regressions on every PR.
* **RLHF / DPO Dataset QA & Pipeline Hardening:** Schema validation, Blind A/B tooling, leakage/PII gating, and clean TRL-ready dataset exports.

**Contact:** `[cosmic0411@gmail.com]` · **[LinkedIn](https://www.linkedin.com/in/muhammad-musa-ali-daud-iswandoko/)** · **[GitHub](https://github.com/anyideaiscosmic)**

---

## License

Source code (`scripts/`, `tests/`, `notebooks/`) is licensed under **MIT**. Datasets, rubrics, and case studies (`data/`, `rubrics/`, `CASE_STUDY.md`) are licensed under **CC-BY-4.0**. See [LICENSE](LICENSE).