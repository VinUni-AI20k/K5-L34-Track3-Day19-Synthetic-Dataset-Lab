"""Deterministic delivery maps and a verifier for minimum-cost routes."""

import json
import random
from typing import TypedDict


Edge = TypedDict("Edge", {"from": str, "to": str, "cost": int, "closed": bool})


class Task(TypedDict):
    task_id: str
    seed: int
    start: str
    goal: str
    edges: list[Edge]


def make_task(seed: int) -> Task:
    """Generate a directed map with an open route between its endpoints."""
    rng = random.Random(seed)
    locations = list("ABCDEFG"[:rng.randint(5, 7)])
    backbone = rng.sample(locations, len(locations))
    start, goal = backbone[0], backbone[-1]

    # Keep every road on the backbone open, and keep its first road one-way.
    closures = dict.fromkeys(zip(backbone, backbone[1:]), False)
    reverse_first_road = (backbone[1], start)
    candidates = [
        (source, target)
        for source in locations
        for target in locations
        if source != target
        and (source, target) not in closures
        and (source, target) != reverse_first_road
    ]
    closures[rng.choice(candidates)] = True
    for pair in candidates:
        if pair not in closures and rng.random() < 0.35:
            closures[pair] = rng.random() < 0.25

    edges: list[Edge] = [
        {"from": source, "to": target, "cost": rng.randint(1, 9), "closed": closed}
        for (source, target), closed in sorted(closures.items())
    ]
    return {
        "task_id": f"delivery-{seed}",
        "seed": seed,
        "start": start,
        "goal": goal,
        "edges": edges,
    }


def solve(task: Task) -> tuple[list[str], int] | None:
    """Return an optimal open route and its cost, or None if unreachable."""
    open_roads: dict[str, list[tuple[str, int]]] = {}
    for edge in task["edges"]:
        if not edge["closed"]:
            open_roads.setdefault(edge["from"], []).append((edge["to"], edge["cost"]))

    best: tuple[list[str], int] | None = None

    def search(route: list[str], cost: int) -> None:
        nonlocal best
        if best is not None and cost >= best[1]:
            return  # All further roads have positive cost.

        current = route[-1]
        if current == task["goal"]:
            best = route, cost
            return

        for target, road_cost in open_roads.get(current, []):
            if target not in route:
                search([*route, target], cost + road_cost)

    search([task["start"]], 0)
    return best


def verify(task: Task, raw_output: str) -> tuple[str, str]:
    """Grade the entire raw response as one JSON array of location names."""
    if not isinstance(raw_output, str):
        return "FAIL", "Response must be text."
    try:
        route = json.loads(raw_output)
    except (ValueError, RecursionError):
        return "FAIL", "Response could not be parsed as one JSON array."

    if (
        not isinstance(route, list)
        or not route
        or not all(isinstance(stop, str) for stop in route)
    ):
        return "FAIL", "Expected a non-empty JSON array of location names."
    if route[0] != task["start"]:
        return "FAIL", f"Route must start at {task['start']}."
    if route[-1] != task["goal"]:
        return "FAIL", f"Route must end at {task['goal']}."
    if len(set(route)) != len(route):
        return "FAIL", "Route repeats a location."

    roads = {(edge["from"], edge["to"]): edge for edge in task["edges"]}
    cost = 0
    for source, target in zip(route, route[1:]):
        road = roads.get((source, target))
        if road is None:
            return "FAIL", f"No directed road from {source!r} to {target!r}."
        if road["closed"]:
            return "FAIL", f"Road from {source!r} to {target!r} is closed."
        cost += road["cost"]

    solution = solve(task)
    if solution is None:
        return "FAIL", "Task has no open route from start to goal."
    _, minimum = solution
    if cost != minimum:
        return "FAIL", f"Route costs {cost}; minimum is {minimum}."
    return "PASS", f"Route has minimum cost {minimum}."
