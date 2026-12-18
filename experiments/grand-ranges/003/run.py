"""Independent conditional replication of the three-play Grand hypothesis."""

import json
from concurrent.futures import ProcessPoolExecutor
from math import sqrt
from pathlib import Path
from statistics import variance

from src.oracle import minimum_plays
from src.range_data import Bucket, compare, sample_deck
from src.range_summary import _cell

BUCKET = Bucket(True, True, 3)
SEEDS = range(100000, 120000)
SIZE = 1500


def select():
    groups = {3: [], 4: []}
    for seed in SEEDS:
        seat, deck = sample_deck(seed, BUCKET)
        hand = deck[seat:32:4]
        group = groups[minimum_plays(hand)]
        if len(group) < SIZE:
            group.append((seed, seat, hand))
            if all(len(g) == SIZE for g in groups.values()):
                return groups
    raise ValueError("Insufficient eligible hands")


def sample(job):
    seed, seat, hand = job
    pair = compare(seed, BUCKET)
    if pair["seat"] != seat or pair["hand"] != hand:
        raise ValueError(f"Selection mismatch for seed {seed}")
    return {key: pair[key] for key in ("seed", "seat", "call", "skip", "delta")}


def analyze(groups):
    stats = {m: _cell([(r["delta"], r["call"]["rank"] == 1) for r in rows])
             for m, rows in groups.items()}
    gap = stats[3]["delta_ev"] - stats[4]["delta_ev"]
    radius = 1.96 * sqrt(sum(variance(r["delta"] for r in rows) / len(rows)
                             for rows in groups.values()))
    return {"primary": stats[3], "four": stats[4],
            "gap": {"mean": gap, "ci95": [gap - radius, gap + radius]}}


if __name__ == "__main__":
    path = Path(__file__).with_name("results.json")
    if path.exists():
        raise ValueError("Existing validation results")
    jobs = select()
    print("Last screened seed", max(group[-1][0] for group in jobs.values()), flush=True)
    with ProcessPoolExecutor(max_workers=8) as pool:
        groups = {m: list(pool.map(sample, group)) for m, group in jobs.items()}
    summary = analyze(groups)
    with path.open("x") as file:
        json.dump({"summary": summary, "groups": groups}, file, ensure_ascii=False)
        file.write("\n")
    print(summary)
