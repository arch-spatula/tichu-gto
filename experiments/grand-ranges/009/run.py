"""Stratified comparison against always skipping, then one independent refinement."""

import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations_with_replacement
from math import comb, prod, sqrt
from pathlib import Path
from runpy import run_path
from statistics import variance

from before import call_grand
from src.generator import RANKS, SUITS
from src.oracle import minimum_plays
from src.range_data import Bucket, compare, sample_deck
from src.range_summary import _cell

ROOT = Path(__file__).resolve().parent
PLAN = {"2": (650000, 700000, 5000), "3": (700000, 710000, 700),
        "3dog": (710000, 730000, 300), "4": (730000, 740000, 100),
        "4dog": (740000, 770000, 300)}


def counts(candidate=None, selected=None):
    # Two Aces, Dragon and Phoenix are required. Enumerate the other four ranks.
    result = Counter()
    for rest in combinations_with_replacement((*RANKS, "dog", "mahjong"), 4):
        ranks = Counter(("A", "A", *rest))
        if ranks["A"] > 4 or ranks["dog"] > 1 or ranks["mahjong"] > 1:
            continue
        hand = ["dragon", "phoenix"]
        for rank, n in ranks.items():
            if rank in RANKS:
                hand.extend(f"{rank}-{s}" for s in SUITS[:n])
            else:
                hand.append(rank)
        key = str(ranks["A"]) + ("dog" if ranks["dog"] else "")
        old = call_grand(tuple(hand))
        if candidate and candidate(tuple(hand)) != (old and key != selected):
            raise ValueError(f"Unexpected change at {hand}")
        if old:
            result[key] += prod(comb(4, n) for r, n in ranks.items() if r in RANKS)
    if set(result) != set(PLAN):
        raise ValueError("Unexpected policy strata")
    return result


def select(key, bounds):
    start, stop, n = bounds
    bucket = Bucket(True, True, int(key[0]))
    jobs = []
    for seed in range(start, stop):
        seat, deck = sample_deck(seed, bucket)
        hand = tuple(deck[seat:32:4])
        if ("dog" in hand) == key.endswith("dog") and call_grand(hand):
            jobs.append((seed, bucket, seat, hand))
            if len(jobs) == n:
                return jobs
    raise ValueError("Insufficient samples")


def sample(job):
    seed, bucket, seat, hand = job
    pair = compare(seed, bucket)
    if pair["seat"] != seat or tuple(pair["hand"]) != hand or minimum_plays(list(hand)) > 4:
        raise ValueError(f"Inconsistent hand at {seed}")
    return {k: pair[k] for k in ("seed", "seat", "delta", "call", "skip")}


def analyze(groups, weights):
    cells = {k: _cell([(r["delta"], r["call"]["rank"] == 1) for r in rows])
             for k, rows in groups.items()}
    if len(groups) == 1:
        cell = next(iter(cells.values()))
        ci = [-x for x in reversed(cell["ci95"])]
        return {"cells": cells, "improvement": -cell["delta_ev"], "ci95": ci, "adopt": ci[0] > 0}
    mass = sum(weights.values())
    effect = {k: weights[k] * s["delta_ev"] for k, s in cells.items()}
    gain = sum(effect.values())
    half = 1.96 * sqrt(sum(weights[k] ** 2 * variance(r["delta"] for r in rows) / len(rows)
                           for k, rows in groups.items()))
    ci = [gain - half, gain + half]
    eligible = [k for k in ("3dog", "4dog") if effect[k] < 0]
    return {"cells": cells, "frequency": mass, "gain": gain, "ci95": ci,
            "conditional": gain / mass, "conditional_ci95": [v / mass for v in ci],
            "selected": min(eligible, key=effect.get, default=None)}


if __name__ == "__main__":
    stage = sys.argv[1]
    if stage not in ("009", "010"):
        raise ValueError("Unknown stage")
    output = ROOT.parent / stage / "results.json"
    if output.exists():
        raise ValueError("Existing results")
    plan = PLAN
    selected = candidate = None
    if stage == "010":
        selected = json.loads((ROOT / "results.json").read_text())["summary"]["selected"]
        if not selected:
            raise ValueError("No candidate qualified")
        candidate = run_path(str(output.with_name("candidate.py")))["call_grand"]
        plan = {selected: (770000, 870000, 1600)}
    sizes = counts(candidate, selected)
    print(sizes, flush=True)
    groups = {}
    with ProcessPoolExecutor(max_workers=8) as pool:
        for key, bounds in plan.items():
            jobs = select(key, bounds)
            groups[key] = list(pool.map(sample, jobs, chunksize=4))
            print(key, len(jobs), jobs[-1][0], flush=True)
    stats = analyze(groups, {k: n / comb(56, 8) for k, n in sizes.items()})
    with output.open("x") as file:
        json.dump({"counts": sizes, "summary": stats, "groups": groups}, file, ensure_ascii=False)
        file.write("\n")
    print(stats)
