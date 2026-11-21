#!/usr/bin/env python3
"""
Automated QA Validator for chem-rlhf-eval-suite (RUBRIC v1.0).
Validates JSONL schema, score gates, failure taxonomy, escalation logic, and PII leaks.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REQUIRED_FIELDS = {
    "task_id": str,
    "subdomain": str,
    "difficulty": str,
    "rubric_version": str,
    "prompt": str,
    "chosen": str,
    "rejected": str,
    "model_chosen": str,
    "model_rejected": str,
    "rubric_scores": dict,
    "rejected_scores": dict,
    "failure_modes": list,
    "confidence_score": (int, float),
    "escalation_status": str,
    "human_justification": str,
}

TASK_ID_PATTERN = re.compile(r"^CHEM-(ORG|ANA|PHY|BIO)-\d{3}$")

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

VALID_ESCALATION_STATUS = {"passed", "escalated_for_qa"}

SCORE_KEYS = {
    "scientific_accuracy",
    "stepwise_logic",
    "stereochem_iupac_precision",
    "instruction_following",
}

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

PII_PATTERNS = {
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "api_key": re.compile(r"\b(sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,})\b"),
    "phone": re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b"),
}


def validate_scores(scores: dict[str, Any], field_name: str, line_num: int) -> list[str]:
    errors: list[str] = []
    if set(scores.keys()) != SCORE_KEYS:
        errors.append(
            f"Line {line_num}: '{field_name}' keys mismatch. Expected {sorted(SCORE_KEYS)}, got {sorted(scores.keys())}."
        )
        return errors

    for key, val in scores.items():
        if not isinstance(val, int) or isinstance(val, bool) or not (1 <= val <= 5):
            errors.append(
                f"Line {line_num}: '{field_name}.{key}' must be an integer 1..5, got {val!r}."
            )
    return errors


def scan_pii(record: dict[str, Any], line_num: int) -> list[str]:
    errors: list[str] = []
    text_fields = ["prompt", "chosen", "rejected", "human_justification"]
    for field in text_fields:
        text = record.get(field, "")
        if not isinstance(text, str):
            continue
        for label, pattern in PII_PATTERNS.items():
            if pattern.search(text):
                errors.append(
                    f"Line {line_num}: Potential {label} leak detected in '{field}'."
                )
    return errors


def validate_record(record: dict[str, Any], line_num: int, seen_ids: set[str]) -> list[str]:
    errors: list[str] = []

    # 1. Required fields & types
    for field, expected_type in REQUIRED_FIELDS.items():
        if field not in record:
            errors.append(f"Line {line_num}: Missing required field '{field}'.")
        elif not isinstance(record[field], expected_type) or (
            expected_type == (int, float) and isinstance(record[field], bool)
        ):
            errors.append(
                f"Line {line_num}: Field '{field}' has invalid type {type(record[field]).__name__}."
            )

    if errors:
        return errors

    # 2. Task ID format & uniqueness
    task_id = record["task_id"]
    if not TASK_ID_PATTERN.match(task_id):
        errors.append(
            f"Line {line_num}: Invalid task_id '{task_id}'. Expected CHEM-(ORG|ANA|PHY|BIO)-NNN."
        )
    elif task_id in seen_ids:
        errors.append(f"Line {line_num}: Duplicate task_id '{task_id}'.")
    else:
        seen_ids.add(task_id)

    # 3. Enums
    if record["subdomain"] not in VALID_SUBDOMAINS:
        errors.append(f"Line {line_num}: Invalid subdomain '{record['subdomain']}'.")
    if record["difficulty"] not in VALID_DIFFICULTIES:
        errors.append(f"Line {line_num}: Invalid difficulty '{record['difficulty']}'.")
    if record["escalation_status"] not in VALID_ESCALATION_STATUS:
        errors.append(
            f"Line {line_num}: Invalid escalation_status '{record['escalation_status']}'."
        )

    # 4. Non-empty text fields & distinct responses
    for field in ("prompt", "chosen", "rejected", "human_justification"):
        if not record[field].strip():
            errors.append(f"Line {line_num}: Field '{field}' cannot be empty.")
    if record["chosen"].strip() == record["rejected"].strip():
        errors.append(f"Line {line_num}: 'chosen' and 'rejected' responses are identical.")

    # 5. Failure modes taxonomy
    if not record["failure_modes"]:
        errors.append(f"Line {line_num}: 'failure_modes' must contain at least one tag.")
    for tag in record["failure_modes"]:
        if tag not in VALID_FAILURE_MODES:
            errors.append(f"Line {line_num}: Unknown failure_mode '{tag}'.")

    # 6. Score validation & hard RUBRIC v1.0 gates
    score_errors = validate_scores(record["rubric_scores"], "rubric_scores", line_num)
    score_errors += validate_scores(record["rejected_scores"], "rejected_scores", line_num)
    errors.extend(score_errors)

    if not score_errors:
        chosen_scores = record["rubric_scores"]
        rejected_scores = record["rejected_scores"]
        chosen_total = sum(chosen_scores.values())
        rejected_total = sum(rejected_scores.values())

        if chosen_scores["scientific_accuracy"] < 4:
            errors.append(
                f"Line {line_num}: Chosen quality gate failed (scientific_accuracy={chosen_scores['scientific_accuracy']} < 4)."
            )

        margin = chosen_total - rejected_total
        beats_accuracy = (
            chosen_scores["scientific_accuracy"] > rejected_scores["scientific_accuracy"]
        )
        if margin < 2 and not beats_accuracy:
            errors.append(
                f"Line {line_num}: Preference separation gate failed (margin={margin}, chosen={chosen_total}, rejected={rejected_total})."
            )

    # 7. Confidence & HITL escalation gate
    conf = record["confidence_score"]
    if not (0.0 <= conf <= 1.0):
        errors.append(f"Line {line_num}: confidence_score {conf} out of range [0.0, 1.0].")
    elif conf < 0.85 and record["escalation_status"] != "escalated_for_qa":
        errors.append(
            f"Line {line_num}: confidence_score {conf} < 0.85 requires escalation_status='escalated_for_qa'."
        )

    # 8. PII / Secret scan
    errors.extend(scan_pii(record, line_num))

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate chem-rlhf-eval-suite JSONL dataset.")
    parser.add_argument(
        "--file",
        type=Path,
        default=Path("data/chem_preferences.jsonl"),
        help="Path to the JSONL dataset file.",
    )
    args = parser.parse_args()

    if not args.file.exists():
        print(f"[ERROR] File not found: {args.file}")
        return 1

    seen_ids: set[str] = set()
    all_errors: list[str] = []
    record_count = 0
    escalated_count = 0

    with args.file.open("r", encoding="utf-8") as fh:
        for line_num, raw_line in enumerate(fh, start=1):
            line = raw_line.strip()
            if not line:
                continue
            record_count += 1
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                all_errors.append(f"Line {line_num}: Invalid JSON ({exc}).")
                continue

            if not isinstance(record, dict):
                all_errors.append(f"Line {line_num}: JSON root must be an object.")
                continue

            if record.get("escalation_status") == "escalated_for_qa":
                escalated_count += 1

            all_errors.extend(validate_record(record, line_num, seen_ids))

    print(f"Validated {record_count} record(s) in {args.file}")
    print(f"Escalated for QA: {escalated_count}")

    if all_errors:
        print(f"\n[FAIL] Found {len(all_errors)} validation issue(s):")
        for err in all_errors:
            print(f"  - {err}")
        return 1

    if record_count == 0:
        print("[WARN] Dataset is empty.")
        return 1

    print("[PASS] All records comply with RUBRIC v1.0 schema and QA gates.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
