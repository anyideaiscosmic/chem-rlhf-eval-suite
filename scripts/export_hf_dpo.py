#!/usr/bin/env python3
"""
Exports chem_preferences.jsonl into a clean Hugging Face Hub / TRL DPO bundle:
  - data/hf_export/train.jsonl (full TRL DPO + metadata)
  - data/hf_export/train_model_only.jsonl (strictly real model_output negatives)
  - data/hf_export/README.md (Hugging Face Dataset Card with YAML metadata)
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
PREFS_FILE = ROOT_DIR / "data" / "chem_preferences.jsonl"
EXPORT_DIR = ROOT_DIR / "data" / "hf_export"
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
pretty_name: Chemistry RLHF Preference & Error Taxonomy Suite
size_categories:
  - n<1K
---

# chem-rlhf-eval-suite (TRL DPO Preference Dataset)

An open-source, NDA-safe chemistry preference dataset engineered to catch fluent LLM hallucinations across **Organic Stereochemistry**, **Analytical Stoichiometry**, **Physical Thermodynamics**, and **Biochemistry Kinetics**.

## Usage with `datasets` & Hugging Face TRL

{FENCE}python
from datasets import load_dataset

ds = load_dataset("json", data_files="train.jsonl", split="train")
print(ds[0]["prompt"], ds[0]["chosen"], ds[0]["rejected"])
{FENCE}

## Splits & Hygiene
* **`train.jsonl`:** Full validated Batch 1 preference pairs (includes `negative_source` column so DPO pipelines can distinguish `"model_output"` vs. `"synthetic_hard_negative"`).
* **`train_model_only.jsonl`:** Filtered subset containing strictly live model rejections (`negative_source == "model_output"`).

## Schema
Each row follows TRL DPO conventions (`prompt`, `chosen`, `rejected`) plus chemistry QA audit metadata (`subdomain`, `difficulty`, `rubric_version`, `rubric_scores`, `rejected_scores`, `failure_modes`, `negative_source`, `confidence_score`, `escalation_status`, `human_justification`).

## Provenance & License
100% original academic/synthetic prompts and public model outputs; zero proprietary or NDA-protected client data. Licensed under **CC-BY-4.0**. Source repository: [github.com/anyideaiscosmic/chem-rlhf-eval-suite](https://github.com/anyideaiscosmic/chem-rlhf-eval-suite).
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