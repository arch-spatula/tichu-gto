"""Independent comparison of the frozen policy with always skipping."""

import json
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from math import comb, sqrt
from pathlib import Path
from statistics import variance

from candidate import call_grand
from src.range_data import ACES, OTHER, Bucket, compare, sample_deck
from src.range_summary import _cell

PLAN = {2: (2900000, 2950000, 4500), 3: (2950000, 2960000, 900),
        4: (2960000, 2970000, 100)}


def count(aces):
    fixed = ("dragon", "phoenix", *ACES[:aces])
    return comb(4, aces) * sum(call_grand(fixed + tail)
                                for tail in combinations(OTHER, 6 - aces))


def select(aces, start, stop, size):
    bucket = Bucket(True, True, aces)
    jobs = []
    for seed in range(start, stop):
        seat, deck = sample_deck(seed, bucket)
        hand = tuple(deck[seat:32:4])
        if call_grand(hand):
            jobs.append((seed, bucket, seat, hand))
            if len(jobs) == size:
                return jobs
    raise ValueError("Insufficient samples")


def sample(job):
    seed, bucket, seat, hand = job
    pair = compare(seed, bucket)
    if pair["seat"] != seat or tuple(pair["hand"]) != hand:
        raise ValueError(seed)
    return {k: pair[k] for k in ("seed", "seat", "delta", "call", "skip")}


if __name__ == "__main__":
    path = Path(__file__).with_name("results.json")
    if path.exists():
        raise ValueError("Existing results")
    counts = {a: count(a) for a in PLAN}
    print(counts, flush=True)
    groups, cells = {}, {}
    gain = var = 0
    with ProcessPoolExecutor(max_workers=8) as pool:
        for a, bounds in PLAN.items():
            jobs = select(a, *bounds)
            rows = list(pool.map(sample, jobs, chunksize=4))
            groups[a] = rows
            cells[a] = _cell([(r["delta"], r["call"]["rank"] == 1) for r in rows])
            p = counts[a] / comb(56, 8)
            gain += p * cells[a]["delta_ev"]
            var += p ** 2 * variance(r["delta"] for r in rows) / len(rows)
            print(a, len(rows), rows[-1]["seed"], flush=True)
    mass = sum(counts.values()) / comb(56, 8)
    half = 1.96 * sqrt(var)
    ci = [gain - half, gain + half]
    result = {"counts": counts, "cells": cells, "gain": gain, "ci95": ci,
              "frequency": mass, "conditional": gain / mass,
              "conditional_ci95": [x / mass for x in ci]}
    with path.open("x") as file:
        json.dump(dict(result, groups=groups), file, ensure_ascii=False)
        file.write("\n")
    print(result)
