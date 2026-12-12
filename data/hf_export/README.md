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

```python
from datasets import load_dataset

# 1. Full validated Batch 1 suite (12 pairs, includes negative_source tag)
ds_full = load_dataset("anyideaiscosmic/chem-rlhf-eval-suite", split="train")
print(len(ds_full), ds_full[0]["task_id"], ds_full[0]["failure_modes"])

# 2. Strictly live model rejections only (9 pairs; excludes synthetic hard negatives)
ds_model_only = load_dataset("anyideaiscosmic/chem-rlhf-eval-suite", "model_only", split="train")
print(len(ds_model_only))
```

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

```bibtex
@misc{anyideaiscosmic2026chemrlhf,
  title        = {chem-rlhf-eval-suite: Hard-Gate Chemistry RLHF Preference & Error Taxonomy Suite},
  author       = {anyideaiscosmic},
  year         = {2026},
  howpublished = {\url{https://huggingface.co/datasets/anyideaiscosmic/chem-rlhf-eval-suite}},
  note         = {GitHub: https://github.com/anyideaiscosmic/chem-rlhf-eval-suite}
}
```
