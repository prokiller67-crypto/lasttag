"""Fit and evaluate LastTag's policy with seeded, single-process rollouts.

Run from the repository root with `python -m scripts.train`.
"""

import argparse
import json
from pathlib import Path
from random import Random
from statistics import mean, pstdev
from typing import NamedTuple

from lasttag.engine import Environment
from lasttag.learned import FEATURE_NAMES, INITIAL_WEIGHTS, LearnedAgent

ROOT = Path(__file__).resolve().parents[1]
DIFFICULTIES = ("easy", "medium", "hard")
TRAIN = {difficulty: range(start, start + 384) for difficulty, start in zip(DIFFICULTIES, (1000, 2000, 3000))}
VALIDATION = {difficulty: range(start, start + 192) for difficulty, start in zip(DIFFICULTIES, (8000, 8300, 8600))}
TEST = {difficulty: range(21000, 21100) for difficulty in DIFFICULTIES}
SEARCH_SEED = 20261230
GENERATIONS = 32
POPULATION = 30
ELITES = 6
BATCH_PER_DIFFICULTY = 32
SMOOTHING = 0.55
INITIAL_DEVIATION = 0.8
MIN_DEVIATION = 0.08
PASS_BONUS = 0.25

Weights = tuple[float, ...]
Scenarios = dict[str, range | list[int]]


class Outcome(NamedTuple):
    score_basis_points: int
    passed: bool
    violations: int

    @property
    def return_basis_points(self) -> int:
        return self.score_basis_points + round(10_000 * PASS_BONUS) * self.passed


def rollout(weights: Weights, difficulty: str, seed: int) -> Outcome:
    agent = LearnedAgent(weights)
    env = Environment(difficulty, seed)
    obs = env.observe()
    while not obs["done"]:
        obs = env.step(agent.act(obs))
    return Outcome(round(obs["score"] * 100), obs["passed"], obs["violations"])


def objective(weights: Weights, scenarios: Scenarios) -> int:
    return sum(
        rollout(weights, difficulty, seed).return_basis_points
        for difficulty, seeds in scenarios.items()
        for seed in seeds
    )


def fit() -> tuple[Weights, list[float]]:
    rng = Random(SEARCH_SEED)
    center = INITIAL_WEIGHTS
    deviation = (INITIAL_DEVIATION,) * len(center)
    selected = center
    best_validation = objective(center, VALIDATION)
    validation_denominator = 10_000 * sum(map(len, VALIDATION.values()))
    history = [round(best_validation / validation_denominator, 8)]

    for _ in range(GENERATIONS):
        batch = {
            difficulty: rng.sample(seeds, BATCH_PER_DIFFICULTY)
            for difficulty, seeds in TRAIN.items()
        }
        candidates = [center, selected]
        candidates.extend(
            tuple(rng.gauss(location, spread) for location, spread in zip(center, deviation))
            for _ in range(POPULATION - len(candidates))
        )
        candidates.sort(key=lambda weights: objective(weights, batch), reverse=True)
        columns = list(zip(*candidates[:ELITES]))
        center = tuple(
            (1 - SMOOTHING) * location + SMOOTHING * mean(column)
            for location, column in zip(center, columns)
        )
        deviation = tuple(
            max(MIN_DEVIATION, (1 - SMOOTHING) * spread + SMOOTHING * pstdev(column))
            for spread, column in zip(deviation, columns)
        )

        for candidate in (candidates[0], center):
            candidate = tuple(round(weight, 8) for weight in candidate)
            value = objective(candidate, VALIDATION)
            if value > best_validation:
                selected, best_validation = candidate, value
        history.append(round(best_validation / validation_denominator, 8))

    return selected, history


def summarize(outcomes: list[Outcome]) -> dict[str, int | float]:
    count = len(outcomes)
    return {
        "episodes": count,
        "mean_score": round(sum(outcome.score_basis_points for outcome in outcomes) / (100 * count), 6),
        "mean_objective": round(sum(outcome.return_basis_points for outcome in outcomes) / (10_000 * count), 8),
        "passed": sum(outcome.passed for outcome in outcomes),
        "pass_rate": round(sum(outcome.passed for outcome in outcomes) / count, 6),
        "violations": sum(outcome.violations for outcome in outcomes),
    }


def evaluate(weights: Weights, scenarios: Scenarios) -> dict[str, dict[str, int | float]]:
    results = {
        difficulty: [rollout(weights, difficulty, seed) for seed in seeds]
        for difficulty, seeds in scenarios.items()
    }
    combined = [outcome for group in results.values() for outcome in group]
    return {
        **{difficulty: summarize(outcomes) for difficulty, outcomes in results.items()},
        "all": summarize(combined),
    }


def seed_bounds(scenarios: dict[str, range]) -> dict[str, list[int]]:
    return {difficulty: [seeds.start, seeds.stop - 1] for difficulty, seeds in scenarios.items()}


def collect_evidence(weights: Weights, history: list[float], include_test: bool) -> dict:
    policies = {
        "zero_weights": (0.0,) * len(FEATURE_NAMES),
        "initial_weights": INITIAL_WEIGHTS,
        "trained": weights,
    }
    evidence = {
        "schema": 1,
        "algorithm": "episodic cross-entropy method",
        "objective": "terminal score / 100 + 0.25 * passed",
        "search_seed": SEARCH_SEED,
        "generations": GENERATIONS,
        "population": POPULATION,
        "elites": ELITES,
        "batch_per_difficulty": BATCH_PER_DIFFICULTY,
        "coefficient_smoothing": SMOOTHING,
        "initial_standard_deviation": INITIAL_DEVIATION,
        "minimum_standard_deviation": MIN_DEVIATION,
        "seed_ranges_inclusive": {
            "train": seed_bounds(TRAIN),
            "validation": seed_bounds(VALIDATION),
            "test": seed_bounds(TEST),
        },
        "feature_names": FEATURE_NAMES,
        "weights": policies,
        "best_validation_objective_by_generation": history,
        "validation": {name: evaluate(vector, VALIDATION) for name, vector in policies.items()},
    }
    if include_test:
        evidence["test"] = {name: evaluate(vector, TEST) for name, vector in policies.items()}
    return evidence


def write_artifacts(weights: Weights, report: str) -> None:
    lines = [
        '"""Policy coefficients generated by `python -m scripts.train --write`."""',
        "",
        "TRAINED_WEIGHTS = (",
        *(f"    {weight!r},  # {feature}" for feature, weight in zip(FEATURE_NAMES, weights)),
        ")",
        "",
    ]
    (ROOT / "lasttag" / "weights.py").write_text("\n".join(lines), encoding="utf-8")
    (ROOT / "evidence" / "training.json").write_text(report + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-test", action="store_true", help="Fit using training and validation seeds only.")
    parser.add_argument("--write", action="store_true", help="Save the fitted coefficients and evaluation report.")
    args = parser.parse_args()
    if args.write and args.skip_test:
        parser.error("--write requires the full evaluation")

    weights, history = fit()
    evidence = collect_evidence(weights, history, include_test=not args.skip_test)
    report = json.dumps(evidence, indent=2)
    if args.write:
        write_artifacts(weights, report)
    print(report)


if __name__ == "__main__":
    main()
