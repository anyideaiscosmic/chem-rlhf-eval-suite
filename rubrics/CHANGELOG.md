# Rubric Changelog

All notable updates to the `chem-rlhf-eval-suite` evaluation guidelines are documented here.

## [v1.1] — Batch 1 Post-Annotation Calibration
### Added
- **Zero-Margin Tie Protocol (Section 3.3):** Defined explicit handling for saturated prompts where both models achieve `20/20` (observed on `CHEM-ANA-001`), preventing artificial score inflation/deflation and formalizing when to use synthetic hard-negatives or prompt hardening.
- **Guard-Digit Policy (Section 2):** Clarified that carrying one intermediate guard digit in analytical back-titrations or thermodynamics does not trigger `unit_or_sigfig_error` if the final rounded answer matches prompt precision.

### Clarified
- **CIP Priority Swap Tagging (Section 2):** Confirmed that $S_N2$ responses recognizing physical inversion but failing CIP priority re-evaluation (e.g., `CHEM-ORG-003`) map to both `stereochem_inversion_missed` and `iupac_nomenclature_error`.

### Backward Compatibility
- All 8 `failure_modes` enum keys, 4 scoring dimensions, and `scripts/validate_dataset.py` QA gates remain 100% compatible with `v1.0` records.

## [v1.0] — Initial Baseline
- Established 4 chemistry subdomains, 1–5 scoring anchors, 8-category controlled failure taxonomy, hard `scientific_accuracy >= 4` floor, and `confidence_score < 0.85` HITL escalation gate.