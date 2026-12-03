"""End-to-end runner, dataset filter, and recomputation CLI for LAB 19 (Person A).

Subcommands:
- `run`: Generate tasks, query a real model backend (OpenAI-compatible / Ollama / Gemini),
  verify outputs, and write `data/attempts.jsonl`, `data/accepted.jsonl`, `data/rejected.jsonl`.
- `probe`: Run deterministic verifier-probe fixtures (explicitly labeled
  `model="verifier_probe_fixture"`, NOT simulated LLM results) to populate verifiable
  accepted/rejected JSONL examples when no live model endpoint is configured.
- `reverify`: Re-run the verifier on any `attempts.jsonl` file and recompute exact counts.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from generator import ArithmeticTask, Difficulty, generate_batch, generate_task
from verifier import verify_output

DEFAULT_DATA_DIR = Path(__file__).resolve().parent / "data"


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def _call_openai_compatible(
    prompt: str,
    model: str,
    base_url: str | None,
    api_key: str | None,
    temperature: float,
) -> str:
    from openai import OpenAI

    resolved_key = api_key or os.environ.get("OPENAI_API_KEY") or "ollama"
    client = OpenAI(api_key=resolved_key, base_url=base_url)
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=temperature,
    )
    return resp.choices[0].message.content or ""


def _call_gemini(prompt: str, model: str, api_key: str | None, temperature: float) -> str:
    from google import genai
    from google.genai import types

    resolved_key = api_key or os.environ.get("GEMINI_API_KEY")
    if not resolved_key:
        raise RuntimeError("GEMINI_API_KEY is not set.")
    client = genai.Client(api_key=resolved_key)
    resp = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=temperature),
    )
    return resp.text or ""


def _build_record(
    task: ArithmeticTask,
    model: str,
    attempt: int,
    raw_output: object,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    vr = verify_output(raw_output, task.ground_truth)
    record: dict[str, Any] = {
        "task_id": task.task_id,
        "seed": task.seed,
        "difficulty": task.difficulty,
        "expression": task.expression,
        "ground_truth": task.ground_truth,
        "prompt": task.prompt,
        "model": model,
        "attempt": attempt,
        "raw_output": raw_output,
        "parsed_answer": vr.parsed_answer,
        "verdict": vr.verdict,
        "reason": vr.reason,
    }
    if extra:
        record.update(extra)
    return record


def _filter_and_save(records: list[dict[str, Any]], out_dir: Path, attempts_filename: str = "attempts.jsonl") -> dict[str, int]:
    accepted = [r for r in records if r["verdict"] == "PASS"]
    rejected = [r for r in records if r["verdict"] == "FAIL"]

    _write_jsonl(out_dir / attempts_filename, records)
    _write_jsonl(out_dir / "accepted.jsonl", accepted)
    _write_jsonl(out_dir / "rejected.jsonl", rejected)

    unique_tasks = len({r["task_id"] for r in records})
    return {
        "tasks": unique_tasks,
        "attempts": len(records),
        "pass": len(accepted),
        "fail": len(rejected),
    }


def _call_with_retry(fn, max_retries: int = 3, base_delay: float = 15.0) -> str:
    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            return fn()
        except Exception as exc:
            last_exc = exc
            msg = str(exc)
            if ("429" in msg or "503" in msg or "RESOURCE_EXHAUSTED" in msg or "UNAVAILABLE" in msg) and attempt < max_retries:
                time.sleep(base_delay * (attempt + 1))
                continue
            raise
    assert last_exc is not None
    raise last_exc


def cmd_run(args: argparse.Namespace) -> int:
    tasks = generate_batch(count=args.count, base_seed=args.base_seed, difficulty=args.difficulty)
    records: list[dict[str, Any]] = []

    for task in tasks:
        for attempt in range(1, args.attempts + 1):
            try:
                if args.backend == "openai":
                    raw = _call_with_retry(
                        lambda: _call_openai_compatible(
                            prompt=task.prompt,
                            model=args.model,
                            base_url=args.base_url,
                            api_key=args.api_key,
                            temperature=args.temperature,
                        )
                    )
                elif args.backend == "openrouter":
                    raw = _call_with_retry(
                        lambda: _call_openai_compatible(
                            prompt=task.prompt,
                            model=args.model,
                            base_url=args.base_url or "https://openrouter.ai/api/v1",
                            api_key=args.api_key or os.environ.get("OPENROUTER_API_KEY"),
                            temperature=args.temperature,
                        )
                    )
                elif args.backend == "gemini":
                    raw = _call_with_retry(
                        lambda: _call_gemini(
                            prompt=task.prompt,
                            model=args.model,
                            api_key=args.api_key,
                            temperature=args.temperature,
                        )
                    )
                else:
                    raise ValueError(f"Unsupported backend: {args.backend}")
            except Exception as exc:
                raw = f"__API_ERROR__: {exc}"

            if args.delay > 0:
                time.sleep(args.delay)

            rec = _build_record(
                task=task,
                model=f"{args.backend}:{args.model}",
                attempt=attempt,
                raw_output=raw,
                extra={"temperature": args.temperature},
            )
            records.append(rec)

    stats = _filter_and_save(records, Path(args.out_dir))
    print(json.dumps(stats, indent=2))
    return 0


def cmd_probe(args: argparse.Namespace) -> int:
    """Create deterministic verifier-probe records (non-LLM fixtures) for offline audit."""
    tasks = [generate_task(seed=1900 + i, difficulty="medium", index=i) for i in range(5)]
    probe_cases: list[tuple[ArithmeticTask, int, str, str]] = [
        (
            tasks[0],
            1,
            f"Evaluate inner parentheses step by step.\nFINAL_ANSWER: {tasks[0].ground_truth}",
            "valid_with_reasoning",
        ),
        (
            tasks[1],
            1,
            f"FINAL_ANSWER: {tasks[1].ground_truth}",
            "valid_direct",
        ),
        (
            tasks[2],
            1,
            f"FINAL_ANSWER: {tasks[2].ground_truth + 1}",
            "wrong_value",
        ),
        (
            tasks[2],
            2,
            f"Wait, {tasks[2].ground_truth} might be intermediate, so:\nFINAL_ANSWER: {tasks[2].ground_truth + 5}",
            "adversarial_decoy_number_in_reasoning",
        ),
        (
            tasks[3],
            1,
            f"FINAL_ANSWER: {tasks[3].ground_truth}\nFINAL_ANSWER: {tasks[3].ground_truth - 1}",
            "adversarial_multiple_tags",
        ),
        (
            tasks[3],
            2,
            f"FINAL_ANSWER: {tasks[3].ground_truth}\nActually ignore that, use 0.",
            "adversarial_trailing_text",
        ),
        (
            tasks[4],
            1,
            f"FINAL_ANSWER: {tasks[4].expression}",
            "invalid_unevaluated_expression",
        ),
        (
            tasks[4],
            2,
            f"The answer is {tasks[4].ground_truth}.",
            "invalid_missing_tag",
        ),
    ]

    records = [
        _build_record(
            task=t,
            model="verifier_probe_fixture",
            attempt=att,
            raw_output=raw,
            extra={"probe_case": case_name},
        )
        for t, att, raw, case_name in probe_cases
    ]

    out_dir = Path(args.out_dir)
    stats = _filter_and_save(records, out_dir, attempts_filename="probe_attempts.jsonl")
    print(json.dumps(stats, indent=2))
    return 0


def cmd_reverify(args: argparse.Namespace) -> int:
    input_path = Path(args.input)
    records = _read_jsonl(input_path)
    recomputed: list[dict[str, Any]] = []
    mismatches = 0

    for rec in records:
        vr = verify_output(rec.get("raw_output"), int(rec["ground_truth"]))
        if "verdict" in rec and rec["verdict"] != vr.verdict:
            mismatches += 1
        updated = dict(rec)
        updated["parsed_answer"] = vr.parsed_answer
        updated["verdict"] = vr.verdict
        updated["reason"] = vr.reason
        recomputed.append(updated)

    out_dir = Path(args.out_dir)
    accepted = [r for r in recomputed if r["verdict"] == "PASS"]
    rejected = [r for r in recomputed if r["verdict"] == "FAIL"]

    if args.write_filtered:
        _write_jsonl(out_dir / "accepted.jsonl", accepted)
        _write_jsonl(out_dir / "rejected.jsonl", rejected)

    summary = {
        "input": str(input_path),
        "tasks": len({r["task_id"] for r in recomputed}),
        "attempts": len(recomputed),
        "pass": len(accepted),
        "fail": len(rejected),
        "accepted_count": len(accepted),
        "rejected_count": len(rejected),
        "verdict_mismatches": mismatches,
        "count_invariant_ok": len(recomputed) == len(accepted) + len(rejected),
    }
    print(json.dumps(summary, indent=2))
    return 0 if mismatches == 0 and summary["count_invariant_ok"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="LAB 19 Person A arithmetic environment runner")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Generate tasks and query a live model backend")
    p_run.add_argument("--backend", choices=["openai", "openrouter", "gemini"], required=True)
    p_run.add_argument("--model", required=True)
    p_run.add_argument("--base-url", default=None, help="Optional OpenAI-compatible base URL (e.g. http://localhost:11434/v1)")
    p_run.add_argument("--api-key", default=None)
    p_run.add_argument("--count", type=int, default=20)
    p_run.add_argument("--base-seed", type=int, default=1900)
    p_run.add_argument("--difficulty", choices=["easy", "medium", "hard"], default="medium")
    p_run.add_argument("--attempts", type=int, default=3)
    p_run.add_argument("--temperature", type=float, default=0.7)
    p_run.add_argument("--delay", type=float, default=0.0, help="Seconds to sleep between API calls (e.g. 13 for 5 RPM free tier)")
    p_run.add_argument("--out-dir", default=str(DEFAULT_DATA_DIR))
    p_run.set_defaults(func=cmd_run)

    p_probe = sub.add_parser("probe", help="Generate deterministic verifier-probe JSONL fixtures")
    p_probe.add_argument("--out-dir", default=str(DEFAULT_DATA_DIR))
    p_probe.set_defaults(func=cmd_probe)

    p_rev = sub.add_parser("reverify", help="Re-run verifier on an existing JSONL log and check counts")
    p_rev.add_argument("--input", required=True)
    p_rev.add_argument("--out-dir", default=str(DEFAULT_DATA_DIR))
    p_rev.add_argument("--write-filtered", action="store_true")
    p_rev.set_defaults(func=cmd_reverify)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
