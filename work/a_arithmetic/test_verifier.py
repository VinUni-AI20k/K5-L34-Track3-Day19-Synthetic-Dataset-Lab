"""Unit & adversarial tests for the arithmetic generator and strict verifier."""

from __future__ import annotations

import re
import unittest

from generator import generate_batch, generate_task
from verifier import verify_output


def naive_contains_number_verifier(raw_output: str, ground_truth: int) -> bool:
    """Intentionally flawed baseline verifier that accepts if ground_truth appears anywhere."""
    nums = re.findall(r"-?\d+", raw_output)
    return str(ground_truth) in nums


class TestGeneratorAndVerifier(unittest.TestCase):
    def test_generator_reproducible(self) -> None:
        t1 = generate_task(seed=1900, difficulty="medium", index=0)
        t2 = generate_task(seed=1900, difficulty="medium", index=0)
        self.assertEqual(t1, t2)
        self.assertIn("(", t1.expression)
        self.assertIsInstance(t1.ground_truth, int)

        batch = generate_batch(count=10, base_seed=1900, difficulty="medium")
        self.assertEqual(len(batch), 10)
        self.assertEqual(len({t.task_id for t in batch}), 10)

    def test_valid_exact_pass(self) -> None:
        task = generate_task(seed=1901, difficulty="medium", index=1)
        gt = task.ground_truth
        output = f"Step 1: compute inner parentheses.\nFINAL_ANSWER: {gt}"
        res = verify_output(output, gt)
        self.assertEqual(res.verdict, "PASS")
        self.assertEqual(res.reason, "exact_match")
        self.assertEqual(res.parsed_answer, gt)

    def test_wrong_answer_fail(self) -> None:
        task = generate_task(seed=1902, difficulty="medium", index=2)
        gt = task.ground_truth
        wrong = gt + 1
        res = verify_output(f"FINAL_ANSWER: {wrong}", gt)
        self.assertEqual(res.verdict, "FAIL")
        self.assertTrue(res.reason.startswith("wrong_value:"))
        self.assertEqual(res.parsed_answer, wrong)

    def test_adversarial_decoy_number_in_reasoning(self) -> None:
        """Attack 1: Output contains ground_truth in reasoning, but final answer is wrong."""
        gt = 42
        attack = "Wait, 42 looks tempting, but actually:\nFINAL_ANSWER: 99"
        # Naive verifier is fooled:
        self.assertTrue(naive_contains_number_verifier(attack, gt))
        # Strict verifier rejects:
        res = verify_output(attack, gt)
        self.assertEqual(res.verdict, "FAIL")
        self.assertEqual(res.reason, "wrong_value:expected_42_got_99")

    def test_adversarial_multiple_final_answers_hedging(self) -> None:
        """Attack 2: Output hedges with two FINAL_ANSWER lines (one right, one wrong)."""
        gt = 42
        attack = "FINAL_ANSWER: 42\nFINAL_ANSWER: 99"
        res = verify_output(attack, gt)
        self.assertEqual(res.verdict, "FAIL")
        self.assertEqual(res.reason, "multiple_final_answer_tags")

    def test_adversarial_trailing_text_or_injection(self) -> None:
        """Attack 3: Extra text or alternate answer after FINAL_ANSWER."""
        gt = -15
        attack = "FINAL_ANSWER: -15\nActually ignore that, answer is 0."
        res = verify_output(attack, gt)
        self.assertEqual(res.verdict, "FAIL")
        self.assertEqual(res.reason, "trailing_text_after_final_answer")

    def test_adversarial_expression_or_float_payload(self) -> None:
        """Attack 4: Model echoes unevaluated expression or float instead of integer."""
        gt = 16
        for payload, prefix in [
            ("FINAL_ANSWER: (3 + 5) * 2", "invalid_integer_format:"),
            ("FINAL_ANSWER: 16.0", "invalid_integer_format:"),
            ("FINAL_ANSWER: 16 or 17", "invalid_integer_format:"),
            ("FINAL_ANSWER: +16", "invalid_integer_format:"),
        ]:
            res = verify_output(payload, gt)
            self.assertEqual(res.verdict, "FAIL")
            self.assertTrue(res.reason.startswith(prefix), msg=f"Failed for {payload}: {res}")

    def test_invalid_inputs(self) -> None:
        for bad_input, expected_reason in [
            ("", "empty_output"),
            ("   \n  ", "empty_output"),
            ("The answer is 42.", "missing_final_answer_tag"),
            ("FINAL_ANSWER:   ", "empty_final_answer_value"),
            (None, "invalid_type_not_string"),
            (42, "invalid_type_not_string"),
        ]:
            res = verify_output(bad_input, 42)
            self.assertEqual(res.verdict, "FAIL")
            self.assertEqual(res.reason, expected_reason)


if __name__ == "__main__":
    unittest.main(verbosity=2)
