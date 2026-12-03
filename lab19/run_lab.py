"""Collect, grade, and replay delivery-route model responses."""

import argparse
from collections.abc import Iterable, Iterator
import http.client
import json
import math
from pathlib import Path
from typing import TypedDict
from urllib.request import Request, urlopen

from .environment import Task, make_task, verify


class RunRecord(TypedDict):
    task: Task
    attempt: int
    prompt: str
    model: str
    generation_config: dict[str, int | float]
    raw_output: str | None
    status: str
    reason: str


def make_prompt(task: Task) -> str:
    roads = "\n".join(
        f"{edge['from']} -> {edge['to']}: cost {edge['cost']}, "
        f"{'closed' if edge['closed'] else 'open'}"
        for edge in task["edges"]
    )
    return (
        f"Find the minimum-cost delivery route from {task['start']} to {task['goal']}. "
        "Use only open roads in the listed direction. Each location may appear at most once. "
        'Return only a JSON array of location names, such as ["X","Y","Z"].\n\n'
        f"Roads:\n{roads}"
    )


def request_completion(
    endpoint: str,
    model: str,
    prompt: str,
    config: dict[str, int | float],
    timeout: float,
) -> str:
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        **config,
    }
    request = Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=timeout) as response:
        body = json.load(response)
    try:
        raw_output = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError("Model reply has no message content.") from exc
    if not isinstance(raw_output, str):
        raise ValueError("Model reply content is not text.")
    return raw_output


def run_model(args: argparse.Namespace) -> Iterator[RunRecord]:
    endpoint = f"{args.base_url.rstrip('/')}/chat/completions"
    for seed in args.seeds:
        task = make_task(seed)
        prompt = make_prompt(task)
        for attempt in range(1, args.attempts + 1):
            config = {
                "temperature": args.temperature,
                "max_tokens": args.max_tokens,
                "seed": attempt,
            }
            raw_output = None
            try:
                raw_output = request_completion(endpoint, args.model, prompt, config, args.timeout)
            except (OSError, http.client.HTTPException, ValueError) as exc:
                status, reason = "ERROR", f"{type(exc).__name__}: {exc}"
            else:
                status, reason = verify(task, raw_output)
            yield {
                "task": task,
                "attempt": attempt,
                "prompt": prompt,
                "model": args.model,
                "generation_config": config,
                "raw_output": raw_output,
                "status": status,
                "reason": reason,
            }


def replay(source: Path) -> Iterator[RunRecord]:
    with source.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            try:
                record = json.loads(line)
                task_id = record["task"]["task_id"]
                if not isinstance(task_id, str):
                    raise ValueError("Expected a text task_id.")
                raw_output = record["raw_output"]
                if isinstance(raw_output, str):
                    record["status"], record["reason"] = verify(record["task"], raw_output)
                elif raw_output is not None or record["status"] != "ERROR" or not record["reason"]:
                    raise ValueError("Expected text, or null with an ERROR reason.")
            except (ValueError, KeyError, TypeError) as exc:
                raise ValueError(f"{source}, line {line_number}: {exc}") from exc
            yield record


def write_results(records: Iterable[RunRecord], output_dir: Path) -> dict[str, int | float | None]:
    """Save each attempt as it arrives and summarize the three outcome counts."""
    output_dir.mkdir(parents=True)
    counts = {"PASS": 0, "FAIL": 0, "ERROR": 0}
    task_statuses: dict[str, set[str]] = {}
    with (
        (output_dir / "runs.jsonl").open("x", encoding="utf-8") as runs,
        (output_dir / "accepted.jsonl").open("x", encoding="utf-8") as accepted,
        (output_dir / "rejected.jsonl").open("x", encoding="utf-8") as rejected,
    ):
        filtered = {"PASS": accepted, "FAIL": rejected}
        for record in records:
            status = record["status"]
            line = json.dumps(record, ensure_ascii=False) + "\n"
            runs.write(line)
            runs.flush()
            counts[status] += 1
            if status in filtered:
                filtered[status].write(line)
                filtered[status].flush()
                task_statuses.setdefault(record["task"]["task_id"], set()).add(status)

    graded = counts["PASS"] + counts["FAIL"]
    return {
        "total": sum(counts.values()),
        **counts,
        "pass_rate": counts["PASS"] / graded if graded else None,
        "accepted": counts["PASS"],
        "mixed_tasks": sum(len(statuses) == 2 for statuses in task_statuses.values()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    run = modes.add_parser("run", help="Generate and grade model responses.")
    run.add_argument("--model", required=True)
    run.add_argument("--base-url", default="http://127.0.0.1:11434/v1")
    run.add_argument("--seeds", type=int, nargs="+", required=True)
    run.add_argument("--attempts", type=int, default=1)
    run.add_argument("--temperature", type=float, default=0.7)
    run.add_argument("--max-tokens", type=int, default=128)
    run.add_argument("--timeout", type=float, default=60)
    run.add_argument("--output-dir", type=Path, required=True)
    regrade = modes.add_parser("replay", help="Grade a recorded runs.jsonl again offline.")
    regrade.add_argument("source", type=Path)
    regrade.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    if args.mode == "run":
        if len(set(args.seeds)) != len(args.seeds):
            run.error("Each task seed must be listed once.")
        if args.attempts < 1 or args.max_tokens < 1 or not (0 < args.timeout < math.inf):
            run.error("--attempts, --max-tokens and --timeout must be positive and finite.")
        if not (0 <= args.temperature <= 2):
            run.error("--temperature must be between 0 and 2.")
        records = run_model(args)
    else:
        if not args.source.is_file():
            regrade.error(f"Log file not found: {args.source}")
        records = replay(args.source)

    try:
        summary = write_results(records, args.output_dir)
    except FileExistsError:
        parser.exit(1, f"Output directory already exists: {args.output_dir}\n")
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
