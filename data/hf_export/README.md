---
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

```python
from datasets import load_dataset

ds = load_dataset("json", data_files="train.jsonl", split="train")
print(ds[0]["prompt"], ds[0]["chosen"], ds[0]["rejected"])
```

## Splits & Hygiene
* **`train.jsonl`:** Full validated Batch 1 preference pairs (includes `negative_source` column so DPO pipelines can distinguish `"model_output"` vs. `"synthetic_hard_negative"`).
* **`train_model_only.jsonl`:** Filtered subset containing strictly live model rejections (`negative_source == "model_output"`).

## Schema
Each row follows TRL DPO conventions (`prompt`, `chosen`, `rejected`) plus chemistry QA audit metadata (`subdomain`, `difficulty`, `rubric_version`, `rubric_scores`, `rejected_scores`, `failure_modes`, `negative_source`, `confidence_score`, `escalation_status`, `human_justification`).

## Provenance & License
100% original academic/synthetic prompts and public model outputs; zero proprietary or NDA-protected client data. Licensed under **CC-BY-4.0**. Source repository: [github.com/anyideaiscosmic/chem-rlhf-eval-suite](https://github.com/anyideaiscosmic/chem-rlhf-eval-suite).
