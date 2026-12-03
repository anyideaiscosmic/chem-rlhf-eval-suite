# Chemistry RLHF Evaluation Rubric (v1.1)

**Project:** `chem-rlhf-eval-suite`  
**Status:** Active Revision (`v1.1`, updated after Batch 1 calibration)  
**Data Policy:** 100% original synthetic/academic prompts and public model outputs. Zero NDA or proprietary client data.

---

## 1. Domain Scope (`subdomain` enum)
Unchanged from `v1.0`:
- `organic_stereochemistry`
- `analytical_stoichiometry`
- `physical_thermodynamics`
- `biochemistry_kinetics`

---

## 2. Scoring Dimensions (Integer Scale: 1–5)
Same four dimensions as `v1.0` (`scientific_accuracy`, `stepwise_logic`, `stereochem_iupac_precision`, `instruction_following`), with two Batch 1 calibration clarifications:

* **Guard Digits & Significant Figures (`stereochem_iupac_precision`):** Carrying 1 extra guard digit during intermediate stoichiometric or thermodynamic calculations is **not penalized** provided the final reported value is rounded to the correct significant figures.
* **CIP Priority Swap vs. Walden Inversion (`stereochem_iupac_precision`):** On $S_N2$ prompts where an incoming nucleophile changes Cahn-Ingold-Prelog (CIP) priority ordering (e.g., `CHEM-ORG-003`), a response that correctly states physical backside inversion but assigns the wrong final $(R)/(S)$ label due to misranked CIP priorities must still be tagged with `stereochem_inversion_missed` (general stereochemical outcome error) and `iupac_nomenclature_error`.

---

## 3. Hard Decision, Tie-Handling & Escalation Gates
1. **Chosen Quality Floor:** `chosen` must score **>= 4** on `scientific_accuracy`. If both candidate models fail (`<= 3`), author a verified `human_gold_rewrite`.
2. **Preference Separation:** `chosen` must beat `rejected` by **>= 2 total points**, OR win strictly on `scientific_accuracy` over a fluent hallucination.
3. **Zero-Margin Tie Protocol (New in `v1.1`):** When both candidate models score `20/20` on an `undergrad_core` prompt (observed on `CHEM-ANA-001`), annotators must **not** fabricate a minor penalty to force a preference pair. Instead, either:
   * Exclude the saturated tie from DPO training, **or**
   * Harden the prompt (e.g., add an aliquot dilution step) / pair the gold solution against a documented synthetic hard-negative (`synthetic_stoichiometry_drift`) to preserve signal for reward modeling.
4. **Human-in-the-Loop Escalation:** If `confidence_score < 0.85`, set `escalation_status` to `"escalated_for_qa"`.

---

## 4. Controlled Failure Mode Taxonomy (`failure_modes` enum)
Retains the exact 8 `snake_case` keys from `v1.0` for backward compatibility with `scripts/validate_dataset.py`:
- `stoichiometry_drift`
- `stereochem_inversion_missed`
- `phantom_reagent_or_mechanism`
- `iupac_nomenclature_error`
- `thermodynamic_kinetic_confusion`
- `unit_or_sigfig_error`
- `biochem_pathway_hallucination`
- `fluent_sycophancy_or_hedging`