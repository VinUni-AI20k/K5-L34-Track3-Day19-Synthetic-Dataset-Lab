"""Deterministic arithmetic-with-parentheses task generator for LAB 19 (Person A).

Each task is generated from an integer seed so prompts and ground-truth answers
are 100% reproducible without calling external services or using eval() on raw text.
"""

from __future__ import annotations

import dataclasses
import random
from typing import Literal

Difficulty = Literal["easy", "medium", "hard"]

PROMPT_TEMPLATE = (
    "Compute the exact integer value of the following arithmetic expression.\n"
    "Expression: {expression}\n\n"
    "You may show brief steps if needed, but your final line MUST use this exact format:\n"
    "FINAL_ANSWER: <integer>"
)


@dataclasses.dataclass(frozen=True)
class ExprNode:
    """AST node for an integer arithmetic expression."""

    op: str | None  # '+', '-', '*', or None for leaf
    value: int | None = None
    left: ExprNode | None = None
    right: ExprNode | None = None

    def evaluate(self) -> int:
        if self.op is None:
            assert self.value is not None
            return self.value
        assert self.left is not None and self.right is not None
        lv = self.left.evaluate()
        rv = self.right.evaluate()
        if self.op == "+":
            return lv + rv
        if self.op == "-":
            return lv - rv
        if self.op == "*":
            return lv * rv
        raise ValueError(f"Unsupported operator: {self.op}")

    def format(self, is_root: bool = True) -> str:
        if self.op is None:
            assert self.value is not None
            if self.value < 0 and not is_root:
                return f"({self.value})"
            return str(self.value)
        assert self.left is not None and self.right is not None
        left_str = self.left.format(is_root=False)
        right_str = self.right.format(is_root=False)
        expr = f"{left_str} {self.op} {right_str}"
        return expr if is_root else f"({expr})"


@dataclasses.dataclass(frozen=True)
class ArithmeticTask:
    task_id: str
    seed: int
    difficulty: Difficulty
    expression: str
    ground_truth: int
    prompt: str

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


def _difficulty_params(difficulty: Difficulty) -> tuple[int, int, int, int]:
    """Return (min_ops, max_ops, min_val, max_val) for a difficulty tier."""
    if difficulty == "easy":
        return (2, 3, 1, 15)
    if difficulty == "medium":
        return (4, 6, -15, 25)
    if difficulty == "hard":
        return (6, 8, -25, 35)
    raise ValueError(f"Unknown difficulty: {difficulty}")


def _build_random_tree(
    rng: random.Random,
    num_ops: int,
    min_val: int,
    max_val: int,
) -> ExprNode:
    if num_ops == 0:
        val = rng.randint(min_val, max_val)
        while val == 0:
            val = rng.randint(min_val, max_val)
        return ExprNode(op=None, value=val)

    left_ops = rng.randint(0, num_ops - 1)
    right_ops = (num_ops - 1) - left_ops
    op = rng.choice(["+", "-", "*"])
    left = _build_random_tree(rng, left_ops, min_val, max_val)
    right = _build_random_tree(rng, right_ops, min_val, max_val)
    return ExprNode(op=op, left=left, right=right)


def generate_task(seed: int, difficulty: Difficulty = "medium", index: int = 0) -> ArithmeticTask:
    """Generate a single reproducible arithmetic task from `seed`."""
    rng = random.Random(seed)
    min_ops, max_ops, min_val, max_val = _difficulty_params(difficulty)

    # Retry a few times inside the same RNG stream to avoid degenerate 0 or huge products.
    for _ in range(25):
        num_ops = rng.randint(min_ops, max_ops)
        tree = _build_random_tree(rng, num_ops, min_val, max_val)
        expr = tree.format(is_root=True)
        ground_truth = tree.evaluate()
        if "(" in expr and -100_000 <= ground_truth <= 100_000:
            break
    else:
        num_ops = min_ops
        tree = _build_random_tree(rng, num_ops, min_val, max_val)
        expr = tree.format(is_root=True)
        ground_truth = tree.evaluate()

    task_id = f"arith_{difficulty}_{index:03d}_s{seed}"
    prompt = PROMPT_TEMPLATE.format(expression=expr)
    return ArithmeticTask(
        task_id=task_id,
        seed=seed,
        difficulty=difficulty,
        expression=expr,
        ground_truth=ground_truth,
        prompt=prompt,
    )


def generate_batch(
    count: int = 20,
    base_seed: int = 1900,
    difficulty: Difficulty = "medium",
) -> list[ArithmeticTask]:
    """Generate `count` deterministic tasks starting from `base_seed`."""
    return [
        generate_task(seed=base_seed + i, difficulty=difficulty, index=i)
        for i in range(count)
    ]
