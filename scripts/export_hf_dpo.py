#!/usr/bin/env python3
"""
Exports chem_preferences.jsonl into a clean Hugging Face Hub / TRL DPO bundle:
  - data/hf_export/train.jsonl (full TRL DPO + metadata, 12 rows)
  - data/hf_export/train_model_only.jsonl (strictly real model_output negatives, 9 rows)
  - data/hf_export/README.md (Hugging Face Dataset Card with explicit configs YAML)
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
PREFS_FILE = ROOT_DIR / "data" / "chem_preferences.jsonl"
EXPORT_DIR = ROOT_DIR / "data" / "hf_export"
HF_NAMESPACE = "anyideaiscosmic"
HF_REPO_ID = f"{HF_NAMESPACE}/chem-rlhf-eval-suite"
FENCE = chr(96) * 3

DATASET_CARD = f"""---
license: cc-by-4.0
task_categories:
  - text-generation
language:
  - en
tags:
  - rlhf
  - dpo
  - chemistry
  - stem-evaluation
  - preference-dataset
  - llm-as-a-judge
pretty_name: Chemistry RLHF Preference & Error Taxonomy Suite
size_categories:
  - n<1K
configs:
  - config_name: default
    default: true
    data_files:
      - split: train
        path: train.jsonl
  - config_name: model_only
    data_files:
      - split: train
        path: train_model_only.jsonl
---

# chem-rlhf-eval-suite (TRL DPO Preference Dataset)

An open-source, NDA-safe chemistry preference dataset engineered to catch fluent LLM hallucinations across **Organic Stereochemistry**, **Analytical Stoichiometry**, **Physical Thermodynamics**, and **Biochemistry Kinetics**.

* **Source Code, Rubrics (`v1.0 -> v1.1`), Blind A/B UI & CI Linter:** [github.com/anyideaiscosmic/chem-rlhf-eval-suite](https://github.com/anyideaiscosmic/chem-rlhf-eval-suite)
* **Error Analysis & LLM-as-a-Judge Audit:** [CASE_STUDY.md](https://github.com/anyideaiscosmic/chem-rlhf-eval-suite/blob/main/CASE_STUDY.md)

## Quickstart (`datasets` & Hugging Face TRL)

{FENCE}python
from datasets import load_dataset

# 1. Full validated Batch 1 suite (12 pairs, includes negative_source tag)
ds_full = load_dataset("{HF_REPO_ID}", split="train")
print(len(ds_full), ds_full[0]["task_id"], ds_full[0]["failure_modes"])

# 2. Strictly live model rejections only (9 pairs; excludes synthetic hard negatives)
ds_model_only = load_dataset("{HF_REPO_ID}", "model_only", split="train")
print(len(ds_model_only))
{FENCE}

## Configurations & Hygiene

| Config Name | File | Rows | Description |
| :--- | :--- | ---: | :--- |
| `default` | `train.jsonl` | 12 | Full validated Batch 1 preference pairs (includes `negative_source` column distinguishing `"model_output"` vs. `"synthetic_hard_negative"`). |
| `model_only` | `train_model_only.jsonl` | 9 | Filtered subset containing strictly live model rejections (`negative_source == "model_output"`). |

## Batch 1 Highlights

* **Mean Rubric Margin:** `20.00 / 20` (Chosen) vs. `12.50 / 20` (Rejected), `+7.50` mean separation.
* **Failure Taxonomy Coverage:** `8 / 8` controlled failure modes triggered (`19` total tags; led by `stoichiometry_drift`).
* **Human Gold Rewrites:** `25%` (`3 / 12`) verified `human_gold_rewrite` pairs where baseline outputs missed the chemistry trap.
* **QA Gates:** Enforced via automated pytest + GitHub Actions schema/PII/gate validation (`scientific_accuracy >= 4` floor; `confidence_score < 0.85` HITL escalation).

## Schema

Each row follows TRL DPO conventions (`prompt`, `chosen`, `rejected`) plus domain QA audit metadata (`task_id`, `subdomain`, `difficulty`, `rubric_version`, `model_chosen`, `model_rejected`, `rubric_scores`, `rejected_scores`, `failure_modes`, `negative_source`, `confidence_score`, `escalation_status`, `human_justification`).

## Provenance & License

100% original academic/synthetic prompts and public model outputs; zero proprietary, confidential, or NDA-protected client data. Dataset and rubrics are licensed under **CC-BY-4.0** (source code in the GitHub repository is licensed under **MIT**).

## Citation

{FENCE}bibtex
@misc{{anyideaiscosmic2026chemrlhf,
  title        = {{chem-rlhf-eval-suite: Hard-Gate Chemistry RLHF Preference & Error Taxonomy Suite}},
  author       = {{anyideaiscosmic}},
  year         = {{2026}},
  howpublished = {{\\url{{https://huggingface.co/datasets/{HF_REPO_ID}}}}},
  note         = {{GitHub: https://github.com/anyideaiscosmic/chem-rlhf-eval-suite}}
}}
{FENCE}
"""


def main() -> None:
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(l) for l in PREFS_FILE.read_text(encoding="utf-8").splitlines() if l.strip()]

    full_path = EXPORT_DIR / "train.jsonl"
    model_only_path = EXPORT_DIR / "train_model_only.jsonl"
    card_path = EXPORT_DIR / "README.md"

    full_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    model_rows = [r for r in rows if r.get("negative_source", "model_output") == "model_output"]
    model_only_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in model_rows) + "\n", encoding="utf-8"
    )
    card_path.write_text(DATASET_CARD.strip() + "\n", encoding="utf-8")

    print(f"[PASS] Exported {len(rows)} total rows -> {full_path}")
    print(f"[PASS] Exported {len(model_rows)} model-only rows -> {model_only_path}")
    print(f"[PASS] Wrote Hugging Face Dataset Card -> {card_path}")


if __name__ == "__main__":
    main()