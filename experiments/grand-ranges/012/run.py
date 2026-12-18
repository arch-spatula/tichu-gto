"""Validate the remaining Dog exception on fresh deals."""

import json
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path

from before import call_grand as old
from candidate import call_grand as new
from src.range_data import ACES, OTHER, Bucket, compare, sample_deck
from src.range_summary import _cell

BUCKET = Bucket(True, True, 4)
ROOT = Path(__file__).parent


def sample(seed):
    pair = compare(seed, BUCKET)
    hand = tuple(pair["hand"])
    if "dog" not in hand or not old(hand) or new(hand):
        raise ValueError(seed)
    return {key: pair[key] for key in ("seed", "seat", "delta", "call", "skip")}


if __name__ == "__main__":
    path = ROOT / "results.json"
    if path.exists():
        raise ValueError("Existing validation results")
    changed = 0
    for rest in combinations(OTHER, 2):
        hand = ("dragon", "phoenix", *ACES, *rest)
        if new(hand) != (old(hand) and "dog" not in hand):
            raise ValueError(hand)
        changed += old(hand) != new(hand)
    seeds = []
    for seed in range(2800000, 2900000):
        seat, deck = sample_deck(seed, BUCKET)
        hand = tuple(deck[seat:32:4])
        if "dog" in hand and old(hand):
            seeds.append(seed)
            if len(seeds) == 1200:
                break
    if len(seeds) != 1200:
        raise ValueError("Insufficient samples")
    with ProcessPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(sample, seeds))
    stats = _cell([(r["delta"], r["call"]["rank"] == 1) for r in rows])
    result = {"changed": changed, "last": seeds[-1], "call": stats,
              "improvement": -stats["delta_ev"],
              "ci95": [-x for x in reversed(stats["ci95"])], "adopt": stats["ci95"][1] < 0}
    print(result)
    with path.open("x") as file:
        json.dump(dict(result, rows=rows), file, ensure_ascii=False)
        file.write("\n")
