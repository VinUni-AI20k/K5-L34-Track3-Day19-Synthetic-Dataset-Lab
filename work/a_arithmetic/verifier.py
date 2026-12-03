"""Strict verifier for arithmetic-with-parentheses tasks (LAB 19 - Person A).

Accepted output contract:
- Non-empty string.
- Contains exactly one line matching `FINAL_ANSWER: <integer>` (case-sensitive).
- That line must be the last non-empty line of the response.
- `<integer>` must match `^-?\\d+$` (no floats, expressions, commas, or extra text).
"""

from __future__ import annotations

import dataclasses
import re
from typing import Literal

Verdict = Literal["PASS", "FAIL"]

_FINAL_TAG_LINE_RE = re.compile(r"^\s*FINAL_ANSWER\s*:(.*)$")
_STRICT_INT_RE = re.compile(r"^-?\d+$")


@dataclasses.dataclass(frozen=True)
class VerifyResult:
    verdict: Verdict
    reason: str
    parsed_answer: int | None = None

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


def verify_output(raw_output: object, ground_truth: int) -> VerifyResult:
    """Strictly verify `raw_output` against `ground_truth`."""
    if not isinstance(raw_output, str):
        return VerifyResult(verdict="FAIL", reason="invalid_type_not_string")

    if not raw_output.strip():
        return VerifyResult(verdict="FAIL", reason="empty_output")

    lines = [line for line in raw_output.splitlines() if line.strip()]
    tag_indices: list[tuple[int, str]] = []
    for idx, line in enumerate(lines):
        m = _FINAL_TAG_LINE_RE.match(line)
        if m:
            tag_indices.append((idx, m.group(1)))

    if len(tag_indices) == 0:
        return VerifyResult(verdict="FAIL", reason="missing_final_answer_tag")

    if len(tag_indices) > 1:
        return VerifyResult(verdict="FAIL", reason="multiple_final_answer_tags")

    tag_idx, payload = tag_indices[0]
    if tag_idx != len(lines) - 1:
        return VerifyResult(verdict="FAIL", reason="trailing_text_after_final_answer")

    cleaned = payload.strip()
    if not cleaned:
        return VerifyResult(verdict="FAIL", reason="empty_final_answer_value")

    if not _STRICT_INT_RE.match(cleaned):
        return VerifyResult(verdict="FAIL", reason=f"invalid_integer_format:{cleaned[:40]}")

    parsed = int(cleaned)
    if parsed != ground_truth:
        return VerifyResult(
            verdict="FAIL",
            reason=f"wrong_value:expected_{ground_truth}_got_{parsed}",
            parsed_answer=parsed,
        )

    return VerifyResult(verdict="PASS", reason="exact_match", parsed_answer=parsed)
