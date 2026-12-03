"""Dataset generation runner, strict JSON parser, and raw logger for LAB 19."""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from model import DEFAULT_MODEL, ModelError, generate

_SOLUTION_DIR = Path(__file__).resolve().parent
_DEFAULT_PROMPT_PATH = _SOLUTION_DIR / "prompt.md"
_DEFAULT_OUTPUT_PATH = _SOLUTION_DIR / "data" / "raw.jsonl"
_DEFAULT_CONFIG_PATH = _SOLUTION_DIR / "reports" / "run-config.json"
_TZ_VN = timezone(timedelta(hours=7))
_TARGET_CYCLE = ("hai_nghiem", "nghiem_kep", "vo_nghiem")
_ROOT_TOLERANCE = 1e-6


class DuplicateKeyError(ValueError):
    """Raised when a JSON object contains duplicate keys."""


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise DuplicateKeyError(f"Duplicate JSON key: {key}")
        obj[key] = value
    return obj


def _reject_non_standard_constant(value: str) -> Any:
    raise ValueError(f"Non-standard JSON constant not allowed: {value}")


def parse_strict_json(raw_text: str) -> tuple[dict[str, Any] | None, str | None]:
    """Parse raw LLM output strictly without stripping Markdown or fixing text.

    Returns `(sample_dict, None)` on success or `(None, failure_reason)` on failure.
    """
    if not isinstance(raw_text, str):
        return None, "invalid_json"

    stripped = raw_text.strip()
    if not stripped or not (stripped.startswith("{") and stripped.endswith("}")):
        return None, "invalid_json"

    try:
        parsed = json.loads(
            stripped,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_standard_constant,
        )
    except DuplicateKeyError:
        return None, "duplicate_key"
    except (ValueError, TypeError):
        return None, "invalid_json"

    if not isinstance(parsed, dict):
        return None, "invalid_schema"
    return parsed, None


def format_equation(a: int, b: int, c: int) -> str:
    """Format integer coefficients (a, b, c) into a readable quadratic equation."""
    parts: list[str] = []
    if a == 1:
        parts.append("x^2")
    elif a == -1:
        parts.append("-x^2")
    else:
        parts.append(f"{a}x^2")

    if b != 0:
        if b == 1:
            parts.append("+ x")
        elif b == -1:
            parts.append("- x")
        elif b > 0:
            parts.append(f"+ {b}x")
        else:
            parts.append(f"- {-b}x")

    if c != 0:
        if c > 0:
            parts.append(f"+ {c}")
        else:
            parts.append(f"- {-c}")

    return " ".join(parts) + " = 0"


def _candidate_coefficients(
    target_type: str,
    rng: random.Random,
    difficulty: str = "normal",
) -> tuple[int, int, int] | None:
    """Sample candidate integer coefficients in [-100, 100] with a != 0."""
    if difficulty == "hard":
        if target_type == "hai_nghiem":
            a = rng.choice([i for i in range(-99, 100) if abs(i) >= 11])
            b = rng.choice([i for i in range(-99, 100) if abs(i) >= 15])
            c = rng.choice([i for i in range(-99, 100) if abs(i) >= 10])
            delta = b * b - 4 * a * c
            if delta <= 0 or math.isqrt(delta) ** 2 == delta:
                return None
            return a, b, c

        if target_type == "nghiem_kep":
            p = rng.randint(3, 9)
            q = rng.choice([i for i in range(-10, 11) if i != 0 and math.gcd(p, abs(i)) == 1])
            k = rng.choice([i for i in range(-10, 11) if i != 0])
            a = k * p * p
            b = -2 * k * p * q
            c = k * q * q
            if not (-100 <= a <= 100 and -100 <= b <= 100 and -100 <= c <= 100) or a == 0:
                return None
            if b * b - 4 * a * c != 0:
                return None
            return a, b, c

        if target_type == "vo_nghiem":
            a = rng.choice([i for i in range(-99, 100) if abs(i) >= 15])
            b = rng.choice([i for i in range(-99, 100) if abs(i) >= 20])
            c = rng.randint(-100, 100)
            delta = b * b - 4 * a * c
            if not (-50 <= delta < 0):
                return None
            return a, b, c

        raise ValueError(f"Unsupported target_type: {target_type!r}")

    if target_type == "hai_nghiem":
        if rng.random() < 0.65:
            a = rng.choice([i for i in range(-10, 11) if i != 0])
            r1 = rng.randint(-10, 10)
            r2 = rng.randint(-10, 10)
            if r1 == r2:
                return None
            b = -a * (r1 + r2)
            c = a * r1 * r2
        else:
            a = rng.choice([i for i in range(-100, 101) if i != 0])
            b = rng.randint(-100, 100)
            c = rng.randint(-100, 100)
        if not (-100 <= b <= 100 and -100 <= c <= 100):
            return None
        if b * b - 4 * a * c <= 0:
            return None
        return a, b, c

    if target_type == "nghiem_kep":
        p = rng.randint(1, 10)
        q = rng.randint(-10, 10)
        k = rng.choice([i for i in range(-10, 11) if i != 0])
        a = k * p * p
        b = -2 * k * p * q
        c = k * q * q
        if not (-100 <= a <= 100 and -100 <= b <= 100 and -100 <= c <= 100) or a == 0:
            return None
        if b * b - 4 * a * c != 0:
            return None
        return a, b, c

    if target_type == "vo_nghiem":
        a = rng.choice([i for i in range(-100, 101) if i != 0])
        b = rng.randint(-100, 100)
        c = rng.randint(-100, 100)
        if b * b - 4 * a * c >= 0:
            return None
        return a, b, c

    raise ValueError(f"Unsupported target_type: {target_type!r}")


def generate_equation(
    target_type: str | None,
    rng: random.Random,
    used_coeffs: set[tuple[int, int, int]],
    difficulty: str = "normal",
) -> tuple[int, int, int, str]:
    """Generate a unique quadratic equation and its user-facing question prompt."""
    effective_type = target_type or rng.choice(_TARGET_CYCLE)
    for _ in range(15000):
        cand = _candidate_coefficients(effective_type, rng, difficulty=difficulty)
        if cand is not None and cand not in used_coeffs:
            used_coeffs.add(cand)
            a, b, c = cand
            question = f"Giải phương trình bậc hai trên tập số thực: {format_equation(a, b, c)}"
            return a, b, c, question

    # Fallback: scan valid coefficients if random sampling hit dense collisions (e.g. nghiem_kep).
    if effective_type == "nghiem_kep":
        candidates: list[tuple[int, int, int]] = []
        p_range = range(3, 10) if difficulty == "hard" else range(1, 11)
        q_range = [i for i in range(-10, 11) if i != 0] if difficulty == "hard" else list(range(-10, 11))
        for k in range(-100, 101):
            if k == 0:
                continue
            for p in p_range:
                a = k * p * p
                if not (-100 <= a <= 100):
                    continue
                for q in q_range:
                    if difficulty == "hard" and math.gcd(p, abs(q)) != 1:
                        continue
                    b = -2 * k * p * q
                    c = k * q * q
                    if -100 <= b <= 100 and -100 <= c <= 100 and (a, b, c) not in used_coeffs:
                        candidates.append((a, b, c))
        if candidates:
            a, b, c = rng.choice(candidates)
            used_coeffs.add((a, b, c))
            question = f"Giải phương trình bậc hai trên tập số thực: {format_equation(a, b, c)}"
            return a, b, c, question

    raise RuntimeError(
        f"Unable to sample unique equation for target_type={effective_type!r}, difficulty={difficulty!r}"
    )


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _fallback_verify(sample: Any) -> dict[str, Any]:
    """Strict DATA-CONTRACT.md fallback verifier used until verifier.py is added."""
    if not isinstance(sample, dict) or set(sample.keys()) != {"a", "b", "c", "answer"}:
        return {"passed": False, "reason": "invalid_schema", "solution_type": None}

    a, b, c = sample["a"], sample["b"], sample["c"]
    if not (_is_strict_int(a) and _is_strict_int(b) and _is_strict_int(c)):
        return {"passed": False, "reason": "invalid_coefficients", "solution_type": None}
    if not (-100 <= a <= 100 and -100 <= b <= 100 and -100 <= c <= 100) or a == 0:
        return {"passed": False, "reason": "invalid_coefficients", "solution_type": None}

    delta = b * b - 4 * a * c
    if delta > 0:
        sol_type = "hai_nghiem"
    elif delta == 0:
        sol_type = "nghiem_kep"
    else:
        sol_type = "vo_nghiem"

    ans = sample["answer"]
    if not isinstance(ans, dict) or set(ans.keys()) != {"status", "x1", "x2"}:
        return {"passed": False, "reason": "invalid_schema", "solution_type": sol_type}

    if ans["status"] != sol_type:
        return {"passed": False, "reason": "wrong_status", "solution_type": sol_type}

    x1, x2 = ans["x1"], ans["x2"]
    if sol_type == "vo_nghiem":
        if x1 is not None or x2 is not None:
            return {"passed": False, "reason": "invalid_roots", "solution_type": sol_type}
        return {"passed": True, "reason": "ok", "solution_type": sol_type}

    if not (_is_finite_number(x1) and _is_finite_number(x2)):
        return {"passed": False, "reason": "invalid_roots", "solution_type": sol_type}

    fx1, fx2 = float(x1), float(x2)
    if sol_type == "nghiem_kep":
        ref = -b / (2.0 * a)
        if fx1 != fx2 or abs(fx1 - ref) > _ROOT_TOLERANCE:
            return {"passed": False, "reason": "wrong_roots", "solution_type": sol_type}
        return {"passed": True, "reason": "ok", "solution_type": sol_type}

    sqrt_d = math.sqrt(delta)
    r1 = (-b - sqrt_d) / (2.0 * a)
    r2 = (-b + sqrt_d) / (2.0 * a)
    ref_x1, ref_x2 = (r1, r2) if r1 < r2 else (r2, r1)
    if not (fx1 < fx2):
        return {"passed": False, "reason": "wrong_roots", "solution_type": sol_type}
    if abs(fx1 - ref_x1) > _ROOT_TOLERANCE or abs(fx2 - ref_x2) > _ROOT_TOLERANCE:
        return {"passed": False, "reason": "wrong_roots", "solution_type": sol_type}

    return {"passed": True, "reason": "ok", "solution_type": sol_type}


def _load_verifier():
    """Import Toan's verifier.py if present; otherwise use the contract fallback."""
    try:
        import verifier  # type: ignore

        verify_fn = getattr(verifier, "verify")
        version = getattr(verifier, "VERIFIER_VERSION", "v1")
        return verify_fn, str(version)
    except ImportError:
        return _fallback_verify, "v0-fallback"


def _load_prompt(prompt_path: Path) -> tuple[str, str]:
    text = prompt_path.read_text(encoding="utf-8")
    match = re.search(r"prompt_version:\s*([A-Za-z0-9._-]+)", text)
    version = match.group(1) if match else "v2"
    return text.strip(), version


def _score_response(
    raw_text: str,
    verify_fn,
    expected_coeffs: tuple[int, int, int] | None = None,
) -> tuple[dict[str, Any] | None, str, str, str | None]:
    sample, parse_err = parse_strict_json(raw_text)
    if parse_err is not None or sample is None:
        return None, "FAIL", parse_err or "invalid_json", None

    try:
        res = verify_fn(sample)
        passed = bool(res["passed"])
        reason = str(res["reason"])
        sol_type = res.get("solution_type")
    except Exception as exc:
        return sample, "ERROR", f"verifier_error:{type(exc).__name__}", None

    if passed and expected_coeffs is not None:
        if (sample.get("a"), sample.get("b"), sample.get("c")) != expected_coeffs:
            return sample, "FAIL", "wrong_equation_coefficients", sol_type

    return sample, ("PASS" if passed else "FAIL"), reason, sol_type


def _now_iso() -> str:
    return datetime.now(_TZ_VN).isoformat(timespec="seconds")


def _select_target(mode: str, index: int) -> str | None:
    if mode == "free":
        return None
    if mode == "balanced":
        return _TARGET_CYCLE[index % len(_TARGET_CYCLE)]
    return mode


def _load_existing_state(output_path: Path, run_id: str) -> tuple[int, dict[str, int], set[tuple[int, int, int]]]:
    counts = {"PASS": 0, "FAIL": 0, "ERROR": 0}
    used_coeffs: set[tuple[int, int, int]] = set()
    existing_for_run = 0
    if not output_path.exists():
        return existing_for_run, counts, used_coeffs

    with output_path.open("r", encoding="utf-8") as fin:
        for line in fin:
            if not line.strip():
                continue
            rec = json.loads(line)
            if rec.get("run_id") == run_id:
                existing_for_run += 1
                st = rec.get("check_status")
                if st in counts:
                    counts[st] += 1
            sample = rec.get("sample")
            if isinstance(sample, dict) and all(k in sample for k in ("a", "b", "c")):
                a, b, c = sample["a"], sample["b"], sample["c"]
                if _is_strict_int(a) and _is_strict_int(b) and _is_strict_int(c):
                    used_coeffs.add((a, b, c))
    return existing_for_run, counts, used_coeffs


def _write_run_config(
    config_path: Path,
    args: argparse.Namespace,
    model_name: str,
    prompt_version: str,
    verifier_version: str,
    output_path: Path,
    counts: dict[str, int],
    attempts_executed: int,
) -> None:
    run_config = {
        "run_id": args.run_id,
        "timestamp": _now_iso(),
        "model": model_name,
        "prompt_version": prompt_version,
        "verifier_version": verifier_version,
        "requested_attempts": args.count,
        "min_scored": args.min_scored,
        "max_attempts": args.max_attempts,
        "seed": args.seed,
        "difficulty": args.difficulty,
        "target_type_mode": args.target_type,
        "temperature": args.temperature,
        "max_tokens": args.max_tokens,
        "reasoning_effort": args.reasoning_effort,
        "delay_seconds": args.delay,
        "output_path": str(output_path),
        "attempts_executed": attempts_executed,
        "summary": {
            "total": counts["PASS"] + counts["FAIL"] + counts["ERROR"],
            "pass": counts["PASS"],
            "fail": counts["FAIL"],
            "error": counts["ERROR"],
            "scored": counts["PASS"] + counts["FAIL"],
        },
    }
    config_path.write_text(json.dumps(run_config, ensure_ascii=False, indent=2), encoding="utf-8")


def run_generation(args: argparse.Namespace) -> None:
    prompt_path = Path(args.prompt)
    output_path = Path(args.output)
    config_path = Path(args.config_output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.parent.mkdir(parents=True, exist_ok=True)

    instructions, prompt_version = _load_prompt(prompt_path)
    verify_fn, verifier_version = _load_verifier()
    model_name = (args.model or DEFAULT_MODEL).strip()
    rng = random.Random(args.seed)

    if args.resume:
        start_idx, counts, used_coeffs = _load_existing_state(output_path, args.run_id)
    else:
        start_idx, counts, used_coeffs = 0, {"PASS": 0, "FAIL": 0, "ERROR": 0}, set()

    max_attempts = args.max_attempts if args.min_scored > 0 else args.count
    attempts_this_run = 0
    consecutive_errors = 0

    _write_run_config(
        config_path,
        args,
        model_name,
        prompt_version,
        verifier_version,
        output_path,
        counts,
        attempts_this_run,
    )

    with output_path.open("a", encoding="utf-8") as fout:
        while attempts_this_run < max_attempts:
            scored = counts["PASS"] + counts["FAIL"]
            if args.min_scored > 0 and scored >= args.min_scored:
                break

            idx = start_idx + attempts_this_run
            attempt_id = f"{args.run_id}-{idx + 1:04d}"
            target_type = _select_target(args.target_type, idx)
            a, b, c, question = generate_equation(
                target_type,
                rng,
                used_coeffs,
                difficulty=args.difficulty,
            )
            eq_str = format_equation(a, b, c)

            raw_response: str | None = None
            sample: dict[str, Any] | None = None
            sol_type: str | None = None

            try:
                raw_response = generate(
                    instructions,
                    target_type=target_type,
                    question=question,
                    model=model_name,
                    temperature=args.temperature,
                    max_tokens=args.max_tokens,
                    reasoning_effort=(None if args.reasoning_effort == "default" else args.reasoning_effort),
                )
            except ModelError as exc:
                check_status = "ERROR"
                reason = f"model_error:{exc}"
                consecutive_errors += 1
            else:
                sample, check_status, reason, sol_type = _score_response(
                    raw_response,
                    verify_fn,
                    expected_coeffs=(a, b, c),
                )
                consecutive_errors = 0

            counts[check_status] += 1
            attempts_this_run += 1

            record = {
                "run_id": args.run_id,
                "attempt_id": attempt_id,
                "timestamp": _now_iso(),
                "model": model_name,
                "target_type": target_type,
                "question": question,
                "response": raw_response,
                "sample": sample,
                "check_status": check_status,
                "reason": reason,
                "solution_type": sol_type,
                "verifier_version": verifier_version,
            }
            fout.write(json.dumps(record, ensure_ascii=False) + "\n")
            fout.flush()
            print(
                f"[{attempt_id}] Q: {eq_str} | target={target_type} "
                f"status={check_status} reason={reason} type={sol_type} "
                f"(scored={counts['PASS'] + counts['FAIL']})"
            )

            if consecutive_errors > 10:
                print(f"Stopping early after {consecutive_errors} consecutive provider errors.")
                break

            should_continue = attempts_this_run < max_attempts and (
                args.min_scored <= 0 or (counts["PASS"] + counts["FAIL"]) < args.min_scored
            )
            if should_continue:
                if check_status == "ERROR":
                    cooldown = min(15.0, 4.0 * consecutive_errors)
                    time.sleep(cooldown)
                elif args.delay > 0:
                    time.sleep(args.delay)

    _write_run_config(
        config_path,
        args,
        model_name,
        prompt_version,
        verifier_version,
        output_path,
        counts,
        attempts_this_run,
    )
    total = counts["PASS"] + counts["FAIL"] + counts["ERROR"]
    print(
        f"Done run_id={args.run_id}: total={total}, scored={counts['PASS'] + counts['FAIL']}, "
        f"PASS={counts['PASS']}, FAIL={counts['FAIL']}, ERROR={counts['ERROR']}"
    )


def reverify_file(src_path: Path, dst_path: Path) -> None:
    """Re-score an existing raw JSONL log using the current verifier without calling the LLM."""
    verify_fn, verifier_version = _load_verifier()
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    counts = {"PASS": 0, "FAIL": 0, "ERROR": 0}

    with src_path.open("r", encoding="utf-8") as fin, dst_path.open("w", encoding="utf-8") as fout:
        for line in fin:
            if not line.strip():
                continue
            record = json.loads(line)
            raw_response = record.get("response")
            if raw_response is None:
                check_status = "ERROR"
                reason = record.get("reason", "model_error")
                sample = None
                sol_type = None
            else:
                sample, check_status, reason, sol_type = _score_response(raw_response, verify_fn)

            counts[check_status] += 1
            updated = {
                **record,
                "sample": sample,
                "check_status": check_status,
                "reason": reason,
                "solution_type": sol_type,
                "verifier_version": verifier_version,
            }
            fout.write(json.dumps(updated, ensure_ascii=False) + "\n")

    print(
        f"Reverified {src_path} -> {dst_path} ({verifier_version}): "
        f"PASS={counts['PASS']}, FAIL={counts['FAIL']}, ERROR={counts['ERROR']}"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run LAB 19 quadratic dataset generation.")
    parser.add_argument("--run-id", default="run-001", help="Unique identifier for this run.")
    parser.add_argument("--count", type=int, default=15, help="Number of generation attempts when --min-scored is 0.")
    parser.add_argument("--min-scored", type=int, default=0, help="Stop after at least this many PASS+FAIL records.")
    parser.add_argument("--max-attempts", type=int, default=180, help="Hard attempt cap when --min-scored > 0.")
    parser.add_argument("--seed", type=int, default=42, help="RNG seed for equation generation.")
    parser.add_argument(
        "--difficulty",
        default="normal",
        choices=("normal", "hard"),
        help="Equation difficulty: normal (mixed) or hard (irrational / repeating / near-zero delta).",
    )
    parser.add_argument("--resume", action="store_true", help="Resume appending to existing output JSONL.")
    parser.add_argument(
        "--target-type",
        default="balanced",
        choices=("free", "hai_nghiem", "nghiem_kep", "vo_nghiem", "balanced"),
        help="Target root category or balanced rotation.",
    )
    parser.add_argument("--temperature", type=float, default=0.7, help="Sampling temperature.")
    parser.add_argument("--max-tokens", type=int, default=2048, help="Max completion tokens.")
    parser.add_argument(
        "--reasoning-effort",
        default="default",
        choices=("default", "none", "minimal", "low", "medium", "high"),
        help="Optional OpenRouter reasoning effort setting.",
    )
    parser.add_argument("--delay", type=float, default=2.0, help="Seconds to wait between attempts.")
    parser.add_argument("--model", default=None, help="Override OpenRouter model slug.")
    parser.add_argument("--prompt", default=str(_DEFAULT_PROMPT_PATH), help="Path to prompt.md.")
    parser.add_argument("--output", default=str(_DEFAULT_OUTPUT_PATH), help="Output raw JSONL path.")
    parser.add_argument("--config-output", default=str(_DEFAULT_CONFIG_PATH), help="Run config JSON path.")
    parser.add_argument("--reverify", default=None, help="Re-score an existing raw JSONL path instead of calling LLM.")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.reverify:
        reverify_file(Path(args.reverify), Path(args.output))
    else:
        run_generation(args)


if __name__ == "__main__":
    main()
