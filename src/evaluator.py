import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from src.generator import generate_hand
from src.oracle import minimum_plays
from src.validator import is_valid_partition

DATASETS = {
    "smoke": range(100),
    "evaluate": range(100, 1100),
    "holdout": range(1100, 11100),
}


def run_strategy(strategy, hands):
    # Give the worker the strategy and card rules, without the oracle.
    with TemporaryDirectory() as directory:
        source = Path(directory) / "src"
        source.mkdir()
        for name in ("generator.py", "validator.py", "patterns.py", "strategy.py"):
            shutil.copyfile(Path(__file__).with_name(name), source / name)
        start = perf_counter()
        result = subprocess.run(
            [sys.executable, "-E", "-s", "-B", "-m", "src.strategy", strategy],
            cwd=directory, input=json.dumps(hands), text=True, capture_output=True,
        )
        elapsed = perf_counter() - start
        if result.returncode:
            raise ValueError(result.stderr.strip() or "Strategy process failed")
        return json.loads(result.stdout), elapsed


def evaluate(seeds, strategy):
    hands = [generate_hand(seed) for seed in seeds]
    results, elapsed = run_strategy(strategy, hands)
    count = len(hands)
    if not isinstance(results, list) or len(results) != count:
        raise ValueError(f"Expected one partition for each of {count} hands")

    for seed, hand, plays in zip(seeds, hands, results):
        if not (
            isinstance(plays, list)
            and all(isinstance(p, list) and all(isinstance(c, str) for c in p) for p in plays)
            and is_valid_partition(hand, plays)
        ):
            raise ValueError(f"Invalid partition at seed {seed}")

    optimal = [minimum_plays(hand) for hand in hands]
    gaps = [len(plays) - best for plays, best in zip(results, optimal)]
    return {
        "strategy": strategy,
        "hands": count,
        "first_seed": seeds[0],
        "last_seed": seeds[-1],
        "valid_rate": 1.0,
        "mean_plays": sum(map(len, results)) / count,
        "mean_optimal": sum(optimal) / count,
        "optimal_rate": gaps.count(0) / count,
        "mean_gap": sum(gaps) / count,
        "ms_per_hand": elapsed * 1000 / count,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", choices=DATASETS)
    parser.add_argument("strategy", choices=("single", "greedy", "candidate"), default="greedy", nargs="?")
    args = parser.parse_args()
    try:
        metrics = evaluate(DATASETS[args.dataset], args.strategy)
    except ValueError as error:
        print(json.dumps({"error": str(error)}))
        sys.exit(1)
    print(json.dumps({"dataset": args.dataset, **metrics}))
