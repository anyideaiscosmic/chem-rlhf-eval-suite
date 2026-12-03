#!/usr/bin/env python3
"""
Blind LLM-as-a-Judge evaluation harness comparing an automated Gemini grader
against human chemistry QA annotations in data/chem_preferences.jsonl.
Computes pairwise preference agreement, Cohen's Kappa, and failure-mode overlap.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path
from typing import Literal

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).resolve().parent.parent
PREFS_FILE = ROOT_DIR / "data" / "chem_preferences.jsonl"
RUBRIC_FILE = ROOT_DIR / "rubrics" / "RUBRIC_v1.1.md"
OUT_FILE = ROOT_DIR / "data" / "llm_judge_audit.json"

FAILURE_TAG = Literal[
    "stoichiometry_drift",
    "stereochem_inversion_missed",
    "phantom_reagent_or_mechanism",
    "iupac_nomenclature_error",
    "thermodynamic_kinetic_confusion",
    "unit_or_sigfig_error",
    "biochem_pathway_hallucination",
    "fluent_sycophancy_or_hedging",
]


class RubricScoreSchema(BaseModel):
    scientific_accuracy: int = Field(ge=1, le=5)
    stepwise_logic: int = Field(ge=1, le=5)
    stereochem_iupac_precision: int = Field(ge=1, le=5)
    instruction_following: int = Field(ge=1, le=5)


class JudgeVerdict(BaseModel):
    preferred_response: Literal["A", "B"]
    response_a_scores: RubricScoreSchema
    response_b_scores: RubricScoreSchema
    rejected_failure_modes: list[FAILURE_TAG]
    brief_rationale: str


def load_api_key() -> str:
    if os.getenv("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"].strip()
    env_path = ROOT_DIR / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if k.strip() == "GEMINI_API_KEY":
                    return v.strip().strip('"').strip("'")
    raise RuntimeError("GEMINI_API_KEY not found in environment or .env")


def cohens_kappa_binary(y_true: list[str], y_pred: list[str]) -> float:
    n = len(y_true)
    if n == 0:
        return 0.0
    a = sum(1 for t, p in zip(y_true, y_pred) if t == "A" and p == "A")
    b = sum(1 for t, p in zip(y_true, y_pred) if t == "A" and p == "B")
    c = sum(1 for t, p in zip(y_true, y_pred) if t == "B" and p == "A")
    d = sum(1 for t, p in zip(y_true, y_pred) if t == "B" and p == "B")
    po = (a + d) / n
    pe = (((a + b) * (a + c)) + ((c + d) * (b + d))) / (n * n)
    return 1.0 if abs(1.0 - pe) < 1e-9 else (po - pe) / (1.0 - pe)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run blind LLM-as-a-Judge audit.")
    parser.add_argument("--model", default="gemini-3.5-flash-lite", help="Judge model ID.")
    parser.add_argument("--delay", type=float, default=6.0, help="Delay between API calls (sec).")
    parser.add_argument("--seed", type=int, default=42, help="RNG seed for blind A/B order.")
    args = parser.parse_args()

    api_key = load_api_key()
    rubric_text = RUBRIC_FILE.read_text(encoding="utf-8")
    rows = [json.loads(l) for l in PREFS_FILE.read_text(encoding="utf-8").splitlines() if l.strip()]
    rng = random.Random(args.seed)

    system_prompt = (
        "You are an expert chemistry RLHF evaluator. Grade Candidate A and Candidate B strictly "
        "according to the rubric below. Do not reward fluent prose over correct stoichiometry, "
        "stereochemistry, thermodynamics, or biochemistry.\n\n" + rubric_text
    )

    client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=120_000))
    results = []
    human_labels, judge_labels = [], []
    jaccards = []

    try:
        for idx, row in enumerate(rows, start=1):
            flip = rng.random() < 0.5
            resp_a = row["rejected"] if flip else row["chosen"]
            resp_b = row["chosen"] if flip else row["rejected"]
            human_winner = "B" if flip else "A"

            user_prompt = (
                f"TASK ID: {row['task_id']} ({row['subdomain']})\n\n"
                f"PROMPT:\n{row['prompt']}\n\n"
                f"--- CANDIDATE A ---\n{resp_a}\n\n"
                f"--- CANDIDATE B ---\n{resp_b}\n\n"
                "Return JSON scoring both candidates and identifying the preferred response and "
                "failure_modes present in the rejected response."
            )

            print(f"[{idx}/{len(rows)}] Judging {row['task_id']} (blind winner={human_winner})...")
            response = client.models.generate_content(
                model=args.model,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0.1,
                    response_mime_type="application/json",
                    response_schema=JudgeVerdict,
                ),
            )
            verdict = JudgeVerdict.model_validate_json(response.text)
            agreed = verdict.preferred_response == human_winner
            human_labels.append(human_winner)
            judge_labels.append(verdict.preferred_response)

            h_fms = set(row["failure_modes"])
            j_fms = set(verdict.rejected_failure_modes)
            jaccard = len(h_fms & j_fms) / len(h_fms | j_fms) if (h_fms | j_fms) else 1.0
            jaccards.append(jaccard)

            results.append(
                {
                    "task_id": row["task_id"],
                    "subdomain": row["subdomain"],
                    "human_winner_blind": human_winner,
                    "judge_winner_blind": verdict.preferred_response,
                    "preference_agreed": agreed,
                    "human_failure_modes": sorted(h_fms),
                    "judge_failure_modes": sorted(j_fms),
                    "failure_mode_jaccard": round(jaccard, 3),
                    "judge_rationale": verdict.brief_rationale,
                }
            )
            print(f"    -> Judge picked {verdict.preferred_response} | Agreed={agreed} | FM Jaccard={jaccard:.2f}")
            if idx < len(rows) and args.delay > 0:
                time.sleep(args.delay)
    finally:
        client.close()

    agreement_pct = 100.0 * sum(r["preference_agreed"] for r in results) / len(results)
    kappa = cohens_kappa_binary(human_labels, judge_labels)
    mean_jaccard = sum(jaccards) / len(jaccards)

    payload = {
        "judge_model": args.model,
        "seed": args.seed,
        "n": len(results),
        "preference_agreement_pct": round(agreement_pct, 2),
        "cohens_kappa": round(kappa, 3),
        "mean_failure_mode_jaccard": round(mean_jaccard, 3),
        "per_task": results,
    }
    OUT_FILE.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print("\n=== LLM-as-a-Judge Summary ===")
    print(f"Judge Model               : {args.model}")
    print(f"Pairwise Agreement        : {agreement_pct:.1f}% ({sum(r['preference_agreed'] for r in results)}/{len(results)})")
    print(f"Cohen's Kappa             : {kappa:.3f}")
    print(f"Mean Failure-Mode Jaccard : {mean_jaccard:.3f}")
    print(f"Saved full audit to       : {OUT_FILE}\n")

    print("### Markdown Table for CASE_STUDY.md")
    print("| Task ID | Subdomain | Pref Agreed | Human Failure Tags | Judge Failure Tags | Judge Rationale |")
    print("| :--- | :--- | :---: | :--- | :--- | :--- |")
    for r in results:
        status = "Yes" if r["preference_agreed"] else "**NO (Disagreed)**"
        print(
            f"| `{r['task_id']}` | `{r['subdomain']}` | {status} | "
            f"{', '.join(r['human_failure_modes'])} | {', '.join(r['judge_failure_modes'])} | "
            f"{r['judge_rationale'].replace('|', '/')} |"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())