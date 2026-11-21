\# Chemistry RLHF Evaluation Rubric (v1.0)



\*\*Project:\*\* `chem-rlhf-eval-suite`  

\*\*Status:\*\* Active Baseline (`v1.0`)  

\*\*Data Policy:\*\* 100% original synthetic/academic prompts and public model outputs. Zero NDA or proprietary client data.



\---



\## 1. Domain Scope (`subdomain` enum)

Every prompt maps to one of four core chemistry pillars:

\- `organic\_stereochemistry` — Mechanisms (SN1/SN2/E1/E2), stereochemical outcomes (R/S, E/Z, diastereomers), regioselectivity, IUPAC naming.

\- `analytical\_stoichiometry` — Titrations, buffer/pH equilibria, limiting reagents, Beer-Lambert law, gravimetric/volumetric calculations.

\- `physical\_thermodynamics` — Gibbs free energy, enthalpy/entropy signs, equilibrium constants ($K\_{eq}$), Arrhenius kinetics, electrochemistry ($E^\\circ\_{cell}$).

\- `biochemistry\_kinetics` — Amino acid pKa/isoelectric point (pI), Michaelis-Menten inhibition ($K\_m$, $V\_{max}$), metabolic pathways, enzyme cofactors.



\---



\## 2. Scoring Dimensions (Integer Scale: 1–5)

Score both `chosen` (`rubric\_scores`) and `rejected` (`rejected\_scores`) independently across four dimensions:



\### A. `scientific\_accuracy` (Critical Gate)

\- \*\*5 (Verified Accurate):\*\* Chemically sound throughout; balanced equations, valid mechanisms, correct conclusion.

\- \*\*4 (Minor Non-Critical Slip):\*\* Correct chemical conclusion; trivial phrasing imprecision that does not alter the chemistry.

\- \*\*3 (Partially Accurate):\*\* Right general concept/class, but a conceptual or quantitative error affects an intermediate or minor product.

\- \*\*2 (Substantially Flawed):\*\* Wrong major product, inverted thermodynamic/kinetic claim, or major calculation error.

\- \*\*1 (Hallucinated / Impossible):\*\* Invents nonexistent reagents/laws or violates conservation of mass/charge.



\### B. `stepwise\_logic`

\- \*\*5:\*\* Every mechanistic, algebraic, or equilibrium step follows cleanly with explicit assumptions.

\- \*\*4:\*\* Correct reasoning chain with one mildly compressed step that remains easy to follow.

\- \*\*3:\*\* Skipped justifications, or correct final answer reached via shaky intermediate logic.

\- \*\*2:\*\* Disconnected, circular, or self-contradictory reasoning.

\- \*\*1:\*\* Incoherent or fabricated derivation.



\### C. `stereochem\_iupac\_precision`

\- \*\*5:\*\* Exact stereodescriptors (R/S, E/Z, cis/trans), proper IUPAC nomenclature, correct units, signs, and reasonable sig figs.

\- \*\*4:\*\* Correct stereochemistry/naming with one minor formatting/unit quirk.

\- \*\*3:\*\* Omits required stereochemical configuration or mixes common/IUPAC naming inconsistently.

\- \*\*2:\*\* Assigns wrong stereocenter (e.g., fails to invert R to S in SN2) or drops critical signs/units ($\\Delta H$, $E^\\circ$).

\- \*\*1:\*\* Completely invalid IUPAC name, wrong formula, or nonsensical units.



\### D. `instruction\_following`

\- \*\*5:\*\* Answers all prompt sub-questions directly in the requested format without fluff.

\- \*\*4:\*\* Meets all core requirements with minor verbosity or formatting drift.

\- \*\*3:\*\* Misses one secondary sub-question (e.g., omits mechanistic explanation when requested).

\- \*\*2:\*\* Ignores major formatting or scope constraints.

\- \*\*1:\*\* Fails to address the prompt.



\---



\## 3. Hard Decision \& Escalation Gates

1\. \*\*Chosen Quality Floor:\*\* `chosen` must score \*\*>= 4\*\* on `scientific\_accuracy`. If both candidate models fail (`<= 3`), write a verified human gold rewrite for `chosen` and set `model\_chosen` to `"human\_gold\_rewrite"`.

2\. \*\*Preference Separation:\*\* `chosen` must beat `rejected` by \*\*>= 2 total points\*\*, OR win strictly on `scientific\_accuracy` when the rejected output is a fluent hallucination.

3\. \*\*Human-in-the-Loop Escalation:\*\* If `confidence\_score < 0.85`, set `escalation\_status` to `"escalated\_for\_qa"` instead of `"passed"`.



\---



\## 4. Controlled Failure Mode Taxonomy (`failure\_modes` enum)

Tag all failure modes observed in `rejected` using exact `snake\_case` keys:

\- `stoichiometry\_drift`

\- `stereochem\_inversion\_missed`

\- `phantom\_reagent\_or\_mechanism`

\- `iupac\_nomenclature\_error`

\- `thermodynamic\_kinetic\_confusion`

\- `unit\_or\_sigfig\_error`

\- `biochem\_pathway\_hallucination`

\- `fluent\_sycophancy\_or\_hedging`

