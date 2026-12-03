#!/usr/bin/env python3
"""
Schema, RUBRIC v1.0 / v1.1 QA gate, duplicate, and PII validator for chem-rlhf-eval-suite.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATASET = ROOT_DIR / "data" / "chem_preferences.jsonl"

VALID_SUBDOMAINS = {
    "organic_stereochemistry",
    "analytical_stoichiometry",
    "physical_thermodynamics",
    "biochemistry_kinetics",
}

VALID_DIFFICULTIES = {
    "undergrad_core",
    "undergrad_advanced",
    "graduate_trap",
}

VALID_RUBRIC_VERSIONS = {"v1.0", "v1.1"}

VALID_FAILURE_MODES = {
    "stoichiometry_drift",
    "stereochem_inversion_missed",
    "phantom_reagent_or_mechanism",
    "iupac_nomenclature_error",
    "thermodynamic_kinetic_confusion",
    "unit_or_sigfig_error",
    "biochem_pathway_hallucination",
    "fluent_sycophancy_or_hedging",
}

VALID_ESCALATIONS = {"passed", "escalated_for_qa"}
VALID_NEGATIVE_SOURCES = {"model_output", "synthetic_hard_negative"}

SCORE_KEYS = {
    "scientific_accuracy",
    "stepwise_logic",
    "stereochem_iupac_precision",
    "instruction_following",
}

REQUIRED_FIELDS = {
    "task_id",
    "subdomain",
    "difficulty",
    "rubric_version",
    "prompt",
    "chosen",
    "rejected",
    "model_chosen",
    "model_rejected",
    "rubric_scores",
    "rejected_scores",
    "failure_modes",
    "confidence_score",
    "escalation_status",
    "human_justification",
}

PII_PATTERNS = [
    ("email address", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z\-_]{30,}\b")),
    ("secret token", re.compile(r"\b(?:sk|ghp|hf)_[0-9A-Za-z]{20,}\b")),
]


def _validate_scores(scores: Any, label: str, line_num: int) -> list[str]:
    errors: list[str] = []
    if not isinstance(scores, dict):
        return [f"Line {line_num}: '{label}' must be an object."]
    missing = SCORE_KEYS - set(scores.keys())
    extra = set(scores.keys()) - SCORE_KEYS
    if missing:
        errors.append(f"Line {line_num}: '{label}' missing keys: {sorted(missing)}")
    if extra:
        errors.append(f"Line {line_num}: '{label}' has unknown keys: {sorted(extra)}")
    for k in SCORE_KEYS & set(scores.keys()):
        val = scores[k]
        if not isinstance(val, int) or isinstance(val, bool) or not (1 <= val <= 5):
            errors.append(f"Line {line_num}: '{label}.{k}' must be an integer 1..5 (got {val!r}).")
    return errors


def validate_record(record: dict[str, Any], line_num: int = 1, seen_ids: set[str] | None = None) -> list[str]:
    errors: list[str] = []
    if not isinstance(record, dict):
        return [f"Line {line_num}: record must be a JSON object."]

    missing = REQUIRED_FIELDS - set(record.keys())
    if missing:
        errors.append(f"Line {line_num}: missing required fields: {sorted(missing)}")
        return errors

    task_id = record["task_id"]
    if not isinstance(task_id, str) or not task_id.strip():
        errors.append(f"Line {line_num}: 'task_id' must be a non-empty string.")
    elif seen_ids is not None:
        if task_id in seen_ids:
            errors.append(f"Line {line_num}: duplicate task_id '{task_id}'.")
        seen_ids.add(task_id)

    if record["subdomain"] not in VALID_SUBDOMAINS:
        errors.append(f"Line {line_num}: invalid subdomain '{record['subdomain']}'.")
    if record["difficulty"] not in VALID_DIFFICULTIES:
        errors.append(f"Line {line_num}: invalid difficulty '{record['difficulty']}'.")
    if record["rubric_version"] not in VALID_RUBRIC_VERSIONS:
        errors.append(f"Line {line_num}: invalid rubric_version '{record['rubric_version']}'.")
    if record["escalation_status"] not in VALID_ESCALATIONS:
        errors.append(f"Line {line_num}: invalid escalation_status '{record['escalation_status']}'.")

    if "negative_source" in record and record["negative_source"] not in VALID_NEGATIVE_SOURCES:
        errors.append(
            f"Line {line_num}: invalid negative_source '{record['negative_source']}' "
            f"(expected one of {sorted(VALID_NEGATIVE_SOURCES)})."
        )

    for text_field in ("prompt", "chosen", "rejected", "model_chosen", "model_rejected", "human_justification"):
        val = record[text_field]
        if not isinstance(val, str) or not val.strip():
            errors.append(f"Line {line_num}: '{text_field}' must be a non-empty string.")
        else:
            for pii_label, pattern in PII_PATTERNS:
                if pattern.search(val):
                    errors.append(f"Line {line_num}: potential {pii_label} detected in '{text_field}'.")

    if isinstance(record["chosen"], str) and isinstance(record["rejected"], str):
        if record["chosen"].strip() == record["rejected"].strip():
            errors.append(f"Line {line_num}: 'chosen' and 'rejected' cannot be identical.")

    score_errs = _validate_scores(record["rubric_scores"], "rubric_scores", line_num)
    score_errs += _validate_scores(record["rejected_scores"], "rejected_scores", line_num)
    errors.extend(score_errs)

    if not score_errs:
        c_scores = record["rubric_scores"]
        r_scores = record["rejected_scores"]
        if c_scores["scientific_accuracy"] < 4:
            errors.append(
                f"Line {line_num}: chosen scientific_accuracy ({c_scores['scientific_accuracy']}) "
                "violates >= 4 floor; use human_gold_rewrite."
            )
        margin = sum(c_scores.values()) - sum(r_scores.values())
        sci_win = c_scores["scientific_accuracy"] > r_scores["scientific_accuracy"]
        if margin < 2 and not sci_win:
            errors.append(
                f"Line {line_num}: preference margin ({margin}) is < 2 without a strict "
                "scientific_accuracy win."
            )

    fms = record["failure_modes"]
    if not isinstance(fms, list) or len(fms) == 0:
        errors.append(f"Line {line_num}: 'failure_modes' must be a non-empty list.")
    else:
        bad_fms = [fm for fm in fms if fm not in VALID_FAILURE_MODES]
        if bad_fms:
            errors.append(f"Line {line_num}: invalid failure_modes: {bad_fms}")

    conf = record["confidence_score"]
    if not isinstance(conf, (int, float)) or isinstance(conf, bool) or not (0.0 <= float(conf) <= 1.0):
        errors.append(f"Line {line_num}: 'confidence_score' must be a number in [0.0, 1.0].")
    elif float(conf) < 0.85 and record["escalation_status"] != "escalated_for_qa":
        errors.append(
            f"Line {line_num}: confidence_score {conf} < 0.85 requires "
            "escalation_status='escalated_for_qa'."
        )

    return errors


def validate_file(path: Path) -> tuple[int, int, list[str]]:
    if not path.exists():
        return 0, 0, [f"Dataset file not found: {path}"]

    all_errors: list[str] = []
    seen_ids: set[str] = set()
    total = 0
    escalated = 0

    with path.open("r", encoding="utf-8") as fh:
        for line_num, raw in enumerate(fh, start=1):
            line = raw.strip()
            if not line:
                continue
            total += 1
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                all_errors.append(f"Line {line_num}: invalid JSON ({exc}).")
                continue
            errs = validate_record(record, line_num=line_num, seen_ids=seen_ids)
            all_errors.extend(errs)
            if record.get("escalation_status") == "escalated_for_qa":
                escalated += 1

    if total == 0:
        all_errors.append(f"No records found in {path}.")
    return total, escalated, all_errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate chem-rlhf-eval-suite JSONL datasets.")
    parser.add_argument("--file", type=Path, default=DEFAULT_DATASET, help="Path to JSONL file.")
    args = parser.parse_args()

    total, escalated, errors = validate_file(args.file)
    print(f"Validated {total} record(s) in {args.file}")
    print(f"Escalated for QA: {escalated}")
    if errors:
        print("[FAIL] Validation errors detected:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print("[PASS] All records comply with RUBRIC v1.0/v1.1 schema and QA gates.")
    return 0


if __name__ == "__main__":
    sys.exit(main())