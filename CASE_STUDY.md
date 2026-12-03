# Case Study: Auditing Multi-Step Chemistry Reasoning in LLMs with Hard-Gate RLHF Rubrics

**Repository:** `chem-rlhf-eval-suite`  
**Dataset:** Batch 1 (`12` validated DPO preference pairs across 4 chemistry subdomains)  
**Data Policy:** 100% original synthetic/academic trap prompts and public model outputs. Zero NDA or proprietary client data.

---

## 1. Executive Summary
Standard fluency-based preference labeling frequently rewards LLMs that write polished, textbook-sounding chemistry while silently dropping a stoichiometric factor, inverting a stereocenter, or fabricating a Cahn-Ingold-Prelog (CIP) priority rule.

To isolate these "fluent hallucinations," I built **`chem-rlhf-eval-suite`**—a 12-prompt adversarial chemistry benchmark, versioned scoring rubric (`RUBRIC_v1.0` → `v1.1`), reproducible Gemini API evaluation runner, and zero-dependency local annotation workbench. Across Batch 1, pairing a fast low-thinking model (`gemini-3.5-flash-lite`, thinking=minimal) against a deeper reasoning model (`gemini-3.8-flash`, thinking=high) produced a **+7.50-point average margin** (`20.00/20` Chosen vs. `12.50/20` Rejected) and surfaced **all 8 controlled failure modes**.

---

## 2. Experimental Setup
* **Prompt Bank (`data/prompts_raw.jsonl`):** 12 multi-step prompts balanced evenly across `organic_stereochemistry` (3), `analytical_stoichiometry` (3), `physical_thermodynamics` (3), and `biochemistry_kinetics` (3).
* **Locked Inference Controls (`scripts/fetch_candidates.py`):** Google Search Grounding and Code Execution disabled to test pure parametric reasoning; internal thinking traces (`include_thoughts=True`) captured for logic auditing.
* **Hard QA Gates (`scripts/validate_dataset.py`):**
  * `chosen` must score **>= 4/5** on `scientific_accuracy` (triggering `human_gold_rewrite` when neither model meets the floor).
  * Every `rejected` output must be tagged with at least one controlled failure mode and a concise chemistry audit justification.

---

## 3. Batch 1 Quantitative Findings

| Metric | Batch 1 Result |
| :--- | :--- |
| **Total Validated Pairs** | 12 / 12 (`[PASS]` under `RUBRIC v1.0`) |
| **Chosen Source Breakdown** | `gemini-3.8-flash (thinking=high)`: **9 (75%)** · `human_gold_rewrite`: **3 (25%)** |
| **Average Rubric Score (Chosen vs. Rejected)** | **20.00 / 20** vs. **12.50 / 20** (Mean Margin: **+7.50**) |
| **QA Escalations (`confidence < 0.85`)** | 0 / 12 (`100%` high-confidence resolution) |

### Failure Mode Distribution (19 Tags Across 12 Rejected Outputs)

| Failure Mode Tag | Count | Primary Trigger Observed |
| :--- | :---: | :--- |
| `stoichiometry_drift` | **5** | Missed $1:2$ molar ratios, buffer-capacity overflow, and anaerobic glycolysis ATP/NADH accounting |
| `stereochem_inversion_missed` | **3** | Omitted Walden inversion or failed CIP priority re-ranking after $S_N2$ attack |
| `iupac_nomenclature_error` | **3** | Non-IUPAC prefix naming (`2-cyanobutane` vs. `2-methylbutanenitrile`) and wrong stereodescriptors |
| `thermodynamic_kinetic_confusion` | **2** | Conflating equilibrium constants ($K_{eq}$) with activation energy ($E_a$) or misinterpreting $\Delta G^\circ$ |
| `unit_or_sigfig_error` | **2** | $\Delta H^\circ$ (kJ) vs. $\Delta S^\circ$ (J) unit mismatch and rounding/sign slips |
| `biochem_pathway_hallucination` | **2** | Incorrect enzyme inhibition binding site / Lineweaver-Burk shift or triprotic $\text{pI}$ pairing |
| `fluent_sycophancy_or_hedging` | **1** | Validating a false user premise before self-contradicting |
| `phantom_reagent_or_mechanism` | **1** | Fabricated mechanistic justification or invalid steric-bulk claim |

---

## 4. Key Qualitative Takeaways
1. **Deep Reasoning Fixes Multi-Step Traps, Not Just Math:** On `CHEM-ORG-003`, the minimal-thinking model recognized physical $S_N2$ inversion but fabricated an "effective atomic number" rule to rank $-\text{CN}$ above $-\text{COOCH}_3$, predicting the wrong enantiomer (`(2S)` instead of `(2R)`). High-thinking traces caught the atom-by-atom CIP tie-breaker (`(O,O,O)` > `(N,N,N)`).
2. **Saturated `undergrad_core` Prompts Require Explicit Tie Rules:** On `CHEM-ANA-001` (classic $\text{CaCO}_3$ back-titration), both models scored `20/20`. Rather than forcing a noisy preference label, this edge case drove the **`RUBRIC v1.0 → v1.1`** update formalizing a Zero-Margin Tie Protocol and synthetic hard-negative pairing.
3. **Trace Inspection Prevents "Right Answer, Wrong Logic" Leaks:** Reviewing captured thought summaries alongside final answers made it straightforward to distinguish genuine mechanistic understanding from lucky guessing.

---

## 5. Next Steps
* Expand Batch 2 with harder `graduate_trap` prompts (e.g., pericyclic Woodward-Hoffmann stereochemistry, aliquot-diluted analytical titrations, and coupled biochemical equilibria) to reduce prompt saturation.
* Mirror `data/chem_preferences.jsonl` to Hugging Face Hub with a TRL-ready Dataset Card.