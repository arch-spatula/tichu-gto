"""Dog exception inside the two-Ace Grand range."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from math import sqrt
from pathlib import Path
from statistics import variance

from before import call_grand as original
from src.oracle import minimum_plays
from src.range_data import Bucket, compare, sample_deck
from src.range_summary import _cell

ROOT = Path(__file__).resolve().parent
BUCKET = Bucket(True, True, 2)


def select(validation):
    seeds = range(450000, 650000) if validation else range(350000, 450000)
    size = 1600 if validation else 800
    groups = {"dog": []}
    if not validation:
        groups["other"] = []
    for seed in seeds:
        seat, deck = sample_deck(seed, BUCKET)
        hand = tuple(deck[seat:32:4])
        key = "dog" if "dog" in hand else "other"
        if key not in groups or len(groups[key]) == size or not original(hand):
            continue
        groups[key].append((seed, seat, hand))
        if all(len(group) == size for group in groups.values()):
            return groups
    raise ValueError("Insufficient eligible hands")


def sample(job):
    seed, seat, hand = job
    row = compare(seed, BUCKET)
    if seat != row["seat"] or hand != tuple(row["hand"]) or minimum_plays(list(hand)) > 4:
        raise ValueError(f"Selection mismatch for seed {seed}")
    return {key: row[key] for key in ("seed", "seat", "delta", "call", "skip")}


def analyze(groups):
    stats = {key: _cell([(r["delta"], r["call"]["rank"] == 1) for r in rows])
             for key, rows in groups.items()}
    if "other" in groups:
        gap = stats["dog"]["delta_ev"] - stats["other"]["delta_ev"]
        radius = 1.96 * sqrt(sum(variance(r["delta"] for r in rows) / len(rows)
                                 for rows in groups.values()))
        stats["gap"] = {"mean": gap, "ci95": [gap - radius, gap + radius]}
    else:
        stats["improvement"] = -stats["dog"]["delta_ev"]
        stats["ci95"] = [-v for v in reversed(stats["dog"]["ci95"])]
        stats["adopt"] = stats["ci95"][0] > 0
    return stats


if __name__ == "__main__":
    stage = sys.argv[1]
    if stage not in ("007", "008"):
        raise ValueError("Unknown stage")
    path = ROOT.parent / stage / "results.json"
    if path.exists():
        raise ValueError("Existing results")
    validation = stage == "008"
    if validation:
        dev = json.loads((ROOT / "results.json").read_text())
        if dev["summary"]["dog"]["delta_ev"] >= 0:
            raise ValueError("Development stop criterion reached")
        from runpy import run_path
        candidate = run_path(str(path.with_name("candidate.py")))["call_grand"]
    jobs = select(validation)
    if validation and any(candidate(hand) for _, _, hand in jobs["dog"]):
        raise ValueError("Candidate did not decline")
    print("Last seed", max(group[-1][0] for group in jobs.values()), flush=True)
    with ProcessPoolExecutor(max_workers=8) as pool:
        groups = {key: list(pool.map(sample, group)) for key, group in jobs.items()}
    stats = analyze(groups)
    with path.open("x") as file:
        json.dump({"summary": stats, "groups": groups}, file, ensure_ascii=False)
        file.write("\n")
    print(stats)
