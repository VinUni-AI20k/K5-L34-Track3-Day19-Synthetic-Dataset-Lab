import json
import unittest

from lab19.environment import Task, make_task, solve, verify


EXAMPLE_TASK: Task = {
    "task_id": "example",
    "seed": 0,
    "start": "A",
    "goal": "D",
    "edges": [
        {"from": "A", "to": "B", "cost": 2, "closed": False},
        {"from": "B", "to": "D", "cost": 3, "closed": False},
        {"from": "A", "to": "C", "cost": 1, "closed": False},
        {"from": "C", "to": "B", "cost": 1, "closed": False},
        {"from": "A", "to": "D", "cost": 8, "closed": False},
        {"from": "C", "to": "D", "cost": 1, "closed": True},
    ],
}

VERIFIER_CASES = (
    ('["A","B","D"]', "PASS", "minimum cost 5"),
    ('["A","C","B","D"]', "PASS", "minimum cost 5"),
    ('["A","C","D"]', "FAIL", "is closed"),
    ('["A","B","C","D"]', "FAIL", "No directed road from 'B' to 'C'"),
    ('["A","D"]', "FAIL", "costs 8; minimum is 5"),
    ('["C","B","D"]', "FAIL", "must start at A"),
    ('["A","C","B"]', "FAIL", "must end at D"),
    ("", "FAIL", "could not be parsed"),
    ('["A","B","D"] ["A","C","B","D"]', "FAIL", "could not be parsed"),
    ('["A","C","B","C","D"]', "FAIL", "repeats a location"),
    ('["A","X","D"]', "FAIL", "No directed road from 'A' to 'X'"),
    ('{"route":["A","B","D"],"cost":5}', "FAIL", "array of location names"),
    ('["A",2,"D"]', "FAIL", "array of location names"),
    ("[]", "FAIL", "array of location names"),
    ('```json\n["A","B","D"]\n```', "FAIL", "could not be parsed"),
    ('  ["A","B","D"]\n', "PASS", "minimum cost 5"),
)


class EnvironmentTests(unittest.TestCase):
    def test_generated_tasks(self):
        # The planned main run uses 15 tasks. Also check 5 extra seeds for the pilot.
        for seed in range(20):
            with self.subTest(seed=seed):
                task = make_task(seed)
                self.assertEqual(task, make_task(seed))
                self.assertEqual(task["seed"], seed)
                self.assertEqual(task["task_id"], f"delivery-{seed}")
                self.assertEqual(task, json.loads(json.dumps(task)))
                self.assertNotEqual(task["start"], task["goal"])

                edges = task["edges"]
                pairs = {(edge["from"], edge["to"]) for edge in edges}
                locations = {location for pair in pairs for location in pair}
                self.assertEqual(len(pairs), len(edges))
                self.assertIn(len(locations), range(5, 8))
                self.assertTrue({task["start"], task["goal"]} <= locations)
                self.assertTrue(any(edge["closed"] for edge in edges))
                self.assertTrue(any(
                    not edge["closed"] and (edge["to"], edge["from"]) not in pairs
                    for edge in edges
                ))
                for edge in edges:
                    self.assertNotEqual(edge["from"], edge["to"])
                    self.assertIs(type(edge["closed"]), bool)
                    self.assertIs(type(edge["cost"]), int)
                    self.assertGreater(edge["cost"], 0)

                route, cost = solve(task)
                # Relax distances independently of the reference DFS.
                distances = dict.fromkeys(locations, float("inf"))
                distances[task["start"]] = 0
                for _ in range(len(locations) - 1):
                    for edge in edges:
                        if not edge["closed"]:
                            source, target = edge["from"], edge["to"]
                            distances[target] = min(distances[target], distances[source] + edge["cost"])
                self.assertEqual(cost, distances[task["goal"]])
                self.assertEqual(verify(task, json.dumps(route))[0], "PASS")

    def test_reference_solution_on_example(self):
        route, cost = solve(EXAMPLE_TASK)
        self.assertIn(route, (["A", "B", "D"], ["A", "C", "B", "D"]))
        self.assertEqual(cost, 5)

    def test_no_open_route(self):
        task = make_task(0)
        for edge in task["edges"]:
            edge["closed"] = True
        self.assertIsNone(solve(task))

    def test_verifier_cases(self):
        for raw_output, expected_status, expected_reason in VERIFIER_CASES:
            with self.subTest(raw_output=raw_output):
                status, reason = verify(EXAMPLE_TASK, raw_output)
                self.assertEqual(status, expected_status)
                self.assertIn(expected_reason, reason)

    def test_verifier_rejects_excessive_nesting(self):
        self.assertEqual(verify(EXAMPLE_TASK, "[" * 2000 + "]" * 2000)[0], "FAIL")
