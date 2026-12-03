#!/usr/bin/env python3
"""
Batch candidate generator for chem-rlhf-eval-suite via the Google GenAI API.
Reads data/prompts_raw.jsonl, queries two models with locked settings,
captures optional thinking traces, and saves pairs to data/candidates_raw.jsonl.
"""

import argparse
import json
import os
import sys
import time 
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from google import genai
from google.genai import errors, types

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
DEFAULT_PROMPTS_FILE = ROOT_DIR / "data" / "prompts_raw.jsonl"
DEFAULT_OUTPUT_FILE = ROOT_DIR / "data" / "candidates_raw.jsonl"
ENV_FILE = ROOT_DIR / ".env"

# Default free-tier RLHF contrast pair: fast low-thinking vs. deep reasoning
DEFAULT_MODELS = [
    {
        "slot": "model_a",
        "model_id": "gemini-3.5-flash-lite",
        "thinking_level": "minimal",
        "temperature": 0.2,
        "max_retries": 4,  # 500 RPD budget: safe to retry 503 spikes
    },
    {
        "slot": "model_b",
        "model_id": "gemini-3.8-flash",
        "thinking_level": "high",
        "temperature": None,
        "max_retries": 1,  # Protects remaining 20 RPD quota
    },
]


def load_api_key() -> str:
    """Read GEMINI_API_KEY from environment or local .env file."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key

    if ENV_FILE.exists():
        for raw_line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == "GEMINI_API_KEY":
                cleaned = v.strip().strip('"').strip("'")
                if cleaned and cleaned != "PASTE_YOUR_KEY_HERE":
                    return cleaned

    raise RuntimeError(
        "GEMINI_API_KEY not found. Add GEMINI_API_KEY=... to .env or set it in your shell."
    )


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def save_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    content = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n"
    path.write_text(content, encoding="utf-8")


def build_config(
    model_id: str, thinking_level: str | None, temperature: float | None
) -> types.GenerateContentConfig:
    cfg: dict[str, Any] = {}

    if thinking_level:
        level_val = getattr(types.ThinkingLevel, thinking_level.upper(), thinking_level)
        cfg["thinking_config"] = types.ThinkingConfig(
            thinking_level=level_val,
            include_thoughts=True,
        )

    if temperature is not None and not model_id.startswith("gemini-4"):
        cfg["temperature"] = temperature

    return types.GenerateContentConfig(**cfg)


def extract_parts(response: Any) -> tuple[str, str]:
    """Separate thought summaries from final visible response text."""
    thoughts: list[str] = []
    answers: list[str] = []

    candidates = getattr(response, "candidates", None) or []
    if candidates and candidates[0].content and candidates[0].content.parts:
        for part in candidates[0].content.parts:
            text = getattr(part, "text", None)
            if not text:
                continue
            if getattr(part, "thought", False):
                thoughts.append(text)
            else:
                answers.append(text)

    answer_text = "".join(answers).strip()
    if not answer_text:
        answer_text = (getattr(response, "text", None) or "").strip()

    return answer_text, "".join(thoughts).strip()


def call_with_retry(
    client: genai.Client,
    prompt: str,
    model_spec: dict[str, Any],
) -> dict[str, Any]:
    model_id = model_spec["model_id"]
    thinking_level = model_spec["thinking_level"]
    temperature = model_spec["temperature"]
    max_retries = model_spec.get("max_retries", 1)
    config = build_config(model_id, thinking_level, temperature)

    for attempt in range(1, max_retries + 1):
        started = time.perf_counter()
        try:
            response = client.models.generate_content(
                model=model_id,
                contents=prompt,
                config=config,
            )
            elapsed = round(time.perf_counter() - started, 2)
            answer_text, thought_text = extract_parts(response)
            usage = getattr(response, "usage_metadata", None)

            return {
                "model_id": model_id,
                "label": f"{model_id} (thinking={thinking_level or 'default'})",
                "thinking_level": thinking_level,
                "temperature": temperature if not model_id.startswith("gemini-4") else None,
                "response_text": answer_text,
                "thought_summary": thought_text,
                "latency_sec": elapsed,
                "output_tokens": getattr(usage, "candidates_token_count", None),
                "thinking_tokens": getattr(usage, "thoughts_token_count", None),
                "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
            }
        except errors.APIError as exc:
          is_transient = exc.code in (500, 503, 504)
          if is_transient and attempt < max_retries:
              wait_sec = 20 * attempt
              print(
                  f"    [WARN] {model_id} returned {exc.code}; retrying in {wait_sec}s "
                  f"(attempt {attempt}/{max_retries})..."
              )
              time.sleep(wait_sec)
              continue
          raise

    raise RuntimeError(f"Unreachable retry state for {model_id}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch side-by-side Gemini candidate responses for chem-rlhf-eval-suite."
    )
    parser.add_argument("--prompts", type=Path, default=DEFAULT_PROMPTS_FILE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_FILE)
    parser.add_argument(
        "--task-id",
        type=str,
        default=None,
        help="Run only one specific task_id (e.g., CHEM-ORG-002) for a quick test.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=7.0,
        help="Seconds to pause between API calls to stay comfortably under free-tier RPM.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Re-fetch prompts that already exist in the output file.",
    )
    args = parser.parse_args()

    try:
        api_key = load_api_key()
    except RuntimeError as exc:
        print(f"[ERROR] {exc}")
        return 1

    prompts = load_jsonl(args.prompts)
    if not prompts:
        print(f"[ERROR] No prompts found in {args.prompts}")
        return 1

    if args.task_id:
        prompts = [p for p in prompts if p["task_id"] == args.task_id]
        if not prompts:
            print(f"[ERROR] task_id '{args.task_id}' not found in {args.prompts}")
            return 1

    existing_rows = load_jsonl(args.output)
    # Only treat rows with BOTH model_a and model_b as completed
    by_id: dict[str, dict[str, Any]] = {
        r["task_id"]: r
        for r in existing_rows
        if "model_a" in r.get("candidates", {}) and "model_b" in r.get("candidates", {})
    }

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=240_000),
    )
    try:
        for idx, item in enumerate(prompts, start=1):
            task_id = item["task_id"]
            if task_id in by_id and not args.overwrite:
                print(f"[{idx}/{len(prompts)}] Skipping {task_id} (already fetched).")
                continue

            print(f"[{idx}/{len(prompts)}] Fetching candidates for {task_id}...")
            record: dict[str, Any] = {
                "task_id": task_id,
                "subdomain": item["subdomain"],
                "difficulty": item["difficulty"],
                "prompt": item["prompt"],
                "candidates": {},
            }

            failed_task = False
            for m_idx, spec in enumerate(DEFAULT_MODELS):
                print(f"  -> Calling {spec['model_id']} (thinking={spec['thinking_level']})...")
                try:
                    result = call_with_retry(client, item["prompt"], spec)
                except Exception as exc:
                    print(
                        f"  [SKIP] {task_id} failed on {spec['model_id']} "
                        f"({type(exc).__name__}: {exc}); continuing batch..."
                    )
                    failed_task = True
                    break
                record["candidates"][spec["slot"]] = result
                print(
                    f"     Done in {result['latency_sec']}s "
                    f"({len(result['response_text'])} chars)."
                )
                if m_idx < len(DEFAULT_MODELS) - 1 and args.delay > 0:
                    time.sleep(args.delay)

            if not failed_task:
                by_id[task_id] = record
                ordered_rows = [
                    by_id[p["task_id"]] for p in load_jsonl(args.prompts) if p["task_id"] in by_id
                ]
                save_jsonl(args.output, ordered_rows)

            if idx < len(prompts) and args.delay > 0:
                time.sleep(args.delay)
    finally:
        client.close()

    print(f"\n[PASS] Saved {len(by_id)} candidate pair(s) to {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())