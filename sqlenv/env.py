"""Environment: reset(seed) -> quan sát; step(action) -> (quan sát, reward, done, info)."""
from __future__ import annotations

from typing import List, Optional

from .db import SCHEMA, gen_data
from .tasks import Task, make_task
from .verifier import Verdict, extract_sql, run_guarded, verify

SYSTEM_PROMPT = "You are an expert data analyst who writes correct SQLite queries."


def render_prompt(task: Task) -> str:
    data = gen_data(task.db_seed)
    samples = "\n".join(f"{t}: " + ", ".join(repr(r) for r in rows[:3]) for t, rows in data.items())
    return (
        f"Database schema (SQLite):\n{SCHEMA}\n\n"
        f"Example rows (first 3 rows of each table):\n{samples}\n\n"
        f"Question: {task.question}\n"
        f"Return exactly these columns, in this order: {', '.join(task.columns)}.\n\n"
        "Answer with one SQLite SELECT query inside a single ```sql code block. "
        "Do not write anything else."
    )


class SQLEnv:
    """Actions:
      {"type": "run", "sql": "..."}     chạy thử một câu SELECT trên DB hiện ra, xem tối đa 20 dòng
                                        (tối đa MAX_RUNS lần, reward 0)
      {"type": "submit", "text": "..."} nộp output của model; verifier chấm, kết thúc episode
    generate.py chỉ dùng "submit" (một lượt, không chạy thử)."""

    MAX_RUNS = 5

    def __init__(self):
        self.task: Optional[Task] = None
        self.trajectory: List[dict] = []
        self.done = True
        self.runs = 0

    def reset(self, seed: int) -> dict:
        self.task = make_task(seed)
        self.trajectory, self.done, self.runs = [], False, 0
        return {"seed": seed, "template": self.task.template, "question": self.task.question,
                "columns": self.task.columns, "system": SYSTEM_PROMPT,
                "prompt": render_prompt(self.task)}

    def step(self, action: dict):
        if self.done or self.task is None:
            raise RuntimeError("call reset() first")
        kind = action.get("type")
        if kind == "run":
            self.runs += 1
            if self.runs > self.MAX_RUNS:
                obs = {"error": "run budget exhausted"}
            else:
                sql, code, reason = extract_sql(action.get("sql", ""))
                if code:
                    obs = {"error": reason}
                else:
                    ncols, rows, code, reason = run_guarded(self.task.db_seed, sql)
                    obs = {"error": reason} if code else {"columns": ncols, "rows": rows[:20],
                                                           "n_rows": len(rows)}
            self.trajectory.append({"action": action, "obs": obs})
            return obs, 0.0, False, {}
        if kind == "submit":
            v: Verdict = verify(self.task, action.get("text", ""))
            self.done = True
            self.trajectory.append({"action": action, "verdict": v.to_dict()})
            return {"verdict": v.to_dict()}, (1.0 if v.passed else 0.0), True, {"verdict": v}
        raise ValueError(f"unknown action type: {kind!r}")
