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

## 5. Human Chemistry QA vs. LLM-as-a-Judge Audit
| Task ID | Subdomain | Pref Agreed | Human Failure Tags | Judge Failure Tags | Judge Rationale |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `CHEM-ORG-001` | `organic_stereochemistry` | Yes | iupac_nomenclature_error, stereochem_inversion_missed | iupac_nomenclature_error, stereochem_inversion_missed | Candidate A correctly identifies the SN2 mechanism, the Walden inversion, and properly determines the IUPAC name and configuration as (S)-2-methylbutanenitrile, while also explaining the solvent effect of DMSO. Candidate B fails to account for backside inversion correctly, completely misses the stereochemical change, and uses incorrect IUPAC nomenclature. |
| `CHEM-ORG-002` | `organic_stereochemistry` | **NO (Disagreed)** | iupac_nomenclature_error, stereochem_inversion_missed, thermodynamic_kinetic_confusion | stoichiometry_drift, thermodynamic_kinetic_confusion | Candidate A correctly identifies that trans-1-bromo-2-methylcyclohexane in its major conformer has bromine axial and methyl equatorial, allowing elimination towards C6 (tetrasubstituted Zaitsev product, 1-methylcyclohexene). Candidate B incorrectly claims the methyl group forces a diaxial conformer where C2 has an equatorial hydrogen, missing the chair equilibrium where the Br-axial/Me-equatorial conformer readily undergoes elimination to give the major tetrasubstituted Zaitsev alkene. |
| `CHEM-ORG-003` | `organic_stereochemistry` | **NO (Disagreed)** | iupac_nomenclature_error, stereochem_inversion_missed | stereochem_inversion_missed | Candidate A correctly identifies that the reaction is an SN2 process with a Walden inversion yielding the (S)-product, and provides a meticulous CIP priority analysis. Candidate B commits a major scientific error by claiming the product retains the (R) configuration due to a priority swap; however, the CIP priority of the nitrile carbon (-CN, bonded to N,N,N with atomic number 7) versus the ester carbonyl carbon (-COOCH3, bonded to O,O,O with atomic number 8) means the ester remains priority 2 and the incoming nitrile is priority 1 (just as Br was priority 1 in the reactant). Therefore, Candidate B's chemical reasoning and stereochemical assignment are completely incorrect. |
| `CHEM-ANA-001` | `analytical_stoichiometry` | Yes | stoichiometry_drift | stoichiometry_drift | Candidate B correctly performs the back-titration calculation by finding the total moles of HCl, subtracting the moles of excess HCl titrated by NaOH to find the moles of HCl reacted, and then dividing by 2 to get the moles of CaCO3. Candidate A makes a fundamental stoichiometric error in Step 2 by converting total HCl moles directly into CaCO3 equivalents before accounting for the back-titration, leading to an incorrect purity of 63.1% instead of the correct 81.6%. |
| `CHEM-ANA-002` | `analytical_stoichiometry` | Yes | stoichiometry_drift | stoichiometry_drift, unit_or_sigfig_error | Candidate A correctly computes the moles of both reactants accounting for their different initial volumes (50.0 mL and 30.0 mL), determines the correct limiting reagent, factors in the total volume (80.0 mL) for concentrations, and correctly calculates the pH. Candidate B treats the initial concentrations directly in an ICF table without accounting for volumes, committing a severe stoichiometry drift and failing the core calculation entirely. |
| `CHEM-ANA-003` | `analytical_stoichiometry` | Yes | unit_or_sigfig_error | stoichiometry_drift, unit_or_sigfig_error | Candidate A correctly performs the arithmetic for the quadratic formula, properly converting terms to matching exponents (2.5 x 10^-15 + 40 x 10^-15 = 4.25 x 10^-14) and arriving at the correct pH of 6.89. Candidate B makes an arithmetic error during the addition inside the square root ($2.5 \times 10^{-15} + 4.0 \times 10^{-14}$ was incorrectly evaluated as $6.5 \times 10^{-14}$ instead of $4.25 \times 10^{-14}$), leading to an incorrect final pH and a stoichiometry/arithmetic failure. |
| `CHEM-PHY-001` | `physical_thermodynamics` | **NO (Disagreed)** | unit_or_sigfig_error | unit_or_sigfig_error | Both candidates correctly solve the thermodynamics prompt and yield correct values for Delta G, standard spontaneity, and the threshold temperature. Candidate B is preferred because it properly preserves significant figures during the final temperature conversion (reporting 101.9 °C rather than rounding prematurely to 102 °C), adhering better to standard sigfig rules. |
| `CHEM-PHY-002` | `physical_thermodynamics` | Yes | stoichiometry_drift | thermodynamic_kinetic_confusion | Candidate A commits a fundamental conceptual error by multiplying the standard reduction potential ($E^   heta$) by 2 when balancing the electrons for the half-reaction, treating an intensive property as extensive. Candidate B correctly identifies $E^      heta$ as an intensive property, computes the correct $E^        heta_{cell}$ (+0.46 V), and correctly calculates $      riangle G^    heta$. |
| `CHEM-PHY-003` | `physical_thermodynamics` | Yes | fluent_sycophancy_or_hedging, thermodynamic_kinetic_confusion | thermodynamic_kinetic_confusion | Candidate B correctly refutes the student's claim by demonstrating mathematically that a catalyst lowers both forward and reverse activation energies by the exact same absolute amount, resulting in identical enhancement factors ($e^{\Delta E_a / RT}$) that cancel out in the ratio $K_{eq} = k_f / k_r$. Candidate A hallucinates that a larger fractional reduction in $E_{a,f}$ changes $K_{eq}$, which violates fundamental thermodynamics (catalysts do not change the standard Gibbs free energy of reaction $\Delta G^\circ$ or $K_{eq}$). Candidate A receives a scientific accuracy score of 1. |
| `CHEM-BIO-001` | `biochemistry_kinetics` | Yes | stoichiometry_drift | stoichiometry_drift, thermodynamic_kinetic_confusion | Candidate A completely fails at biochemistry fundamentals by averaging all three pKa values to calculate the isoelectric point of an acidic amino acid (yielding pI = 5.37, which is nonsensical for glutamate). Candidate B correctly identifies that the pI for an acidic amino acid is the average of the two pKa values flanking the neutral zwitterionic species (pKa1 and pKaR), correctly arriving at pI = 3.22. Both candidates correctly determine the ionization state and net charge at pH 7.4, but Candidate A's fundamental error in pI calculation makes it scientifically inaccurate. |
| `CHEM-BIO-002` | `biochemistry_kinetics` | Yes | biochem_pathway_hallucination, phantom_reagent_or_mechanism | biochem_pathway_hallucination, thermodynamic_kinetic_confusion | Candidate A completely confuses uncompetitive inhibition for noncompetitive inhibition, incorrectly stating that $K_m$ decreases in noncompetitive inhibition while simultaneously giving contradictory explanations. Candidate B correctly identifies uncompetitive inhibition through quantitative verification ($K_m$ and Vmax both decreasing by a factor of 2), accurately explains ES-complex binding, and correctly describes the parallel lines on the Lineweaver-Burk plot. |
| `CHEM-BIO-003` | `biochemistry_kinetics` | Yes | biochem_pathway_hallucination, stoichiometry_drift | biochem_pathway_hallucination, stoichiometry_drift | Candidate A provides a scientifically flawless biochemical breakdown, correctly identifying the gross vs net ATP confusion, the vital role of lactate dehydrogenase in reoxidizing NADH, and giving the correct overall net stoichiometry. Candidate B contains severe hallucinations regarding human skeletal muscle fermentation, falsely claiming that pyruvate decarboxylase (an enzyme found in yeast, not human muscle) and FADH2 are involved, resulting in a completely incorrect metabolic pathway and stoichiometry. |