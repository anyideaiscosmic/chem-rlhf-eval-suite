import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from validate_dataset import validate_record  # noqa: E402


def base_record() -> dict:
    return {
        "task_id": "CHEM-TEST-001",
        "subdomain": "organic_stereochemistry",
        "difficulty": "undergrad_advanced",
        "rubric_version": "v1.1",
        "prompt": "Predict the SN2 product of (R)-2-bromobutane with NaCN in DMSO.",
        "chosen": "SN2 backside attack inverts (R) to (S)-2-methylbutanenitrile.",
        "rejected": "SN2 retains configuration, yielding (R)-2-cyanobutane.",
        "model_chosen": "gemini-3.8-flash (thinking=high)",
        "model_rejected": "gemini-3.5-flash-lite (thinking=minimal)",
        "negative_source": "model_output",
        "rubric_scores": {
            "scientific_accuracy": 5,
            "stepwise_logic": 5,
            "stereochem_iupac_precision": 5,
            "instruction_following": 5,
        },
        "rejected_scores": {
            "scientific_accuracy": 2,
            "stepwise_logic": 3,
            "stereochem_iupac_precision": 1,
            "instruction_following": 4,
        },
        "failure_modes": ["stereochem_inversion_missed", "iupac_nomenclature_error"],
        "confidence_score": 0.96,
        "escalation_status": "passed",
        "human_justification": "Rejected missed Walden inversion and principal-group nitrile naming.",
    }


def test_valid_record_passes():
    assert validate_record(base_record(), line_num=1, seen_ids=set()) == []


def test_rejects_low_chosen_scientific_accuracy():
    rec = base_record()
    rec["rubric_scores"]["scientific_accuracy"] = 3
    errs = validate_record(rec, line_num=1, seen_ids=set())
    assert any("violates >= 4 floor" in e for e in errs)


def test_requires_escalation_below_confidence_threshold():
    rec = base_record()
    rec["confidence_score"] = 0.80
    rec["escalation_status"] = "passed"
    errs = validate_record(rec, line_num=1, seen_ids=set())
    assert any("escalated_for_qa" in e for e in errs)


def test_catches_duplicate_task_id():
    seen = {"CHEM-TEST-001"}
    errs = validate_record(base_record(), line_num=2, seen_ids=seen)
    assert any("duplicate task_id" in e for e in errs)


def test_catches_pii_and_api_keys():
    rec = base_record()
    rec["human_justification"] = "Contact annotator@example.com with key AIzaSyD1234567890123456789012345678901"
    errs = validate_record(rec, line_num=1, seen_ids=set())
    assert any("email address" in e for e in errs)
    assert any("Google API key" in e for e in errs)


def test_rejects_invalid_negative_source():
    rec = base_record()
    rec["negative_source"] = "random_source"
    errs = validate_record(rec, line_num=1, seen_ids=set())
    assert any("invalid negative_source" in e for e in errs)