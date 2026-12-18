"""Sequential development on disjoint seeds, followed by a single holdout."""

import json
from concurrent.futures import ProcessPoolExecutor
from math import sqrt
from pathlib import Path
from statistics import mean, stdev

from before import call_grand
from src.range_data import Bucket, compare, sample_deck
from src.strategy import candidate as partition

ROOT = Path(__file__).resolve().parent
BUCKET = Bucket(True, True, 2)


def flags(hand):
    ranks = [c.split("-")[0] for c in hand if "-" in c and not c.startswith("A-")]
    return {"mahjong": "mahjong" in hand, "king": "K" in ranks, "queen": "Q" in ranks,
            "jack": "J" in ranks, "low": sum(r in ("2", "3", "4", "5") for r in ranks) >= 2,
            "repeat": len(set(ranks)) < len(ranks), "short": len(partition(list(hand))) <= 3}


def matches(features, rules):
    return any(features[key] == value for key, value in rules)


def propose(rows, tried, accepted):
    remaining = [(f, d) for f, d in rows if not matches(f, accepted)]
    best = None
    for key in rows[0][0]:
        for value in (False, True):
            if (key, value) in tried:
                continue
            gains = [d for f, d in remaining if f[key] == value]
            if len(gains) < 150 or mean(gains) <= stdev(gains) / sqrt(len(gains)):
                continue
            if best is None or sum(gains) > best[0]:
                best = (sum(gains), (key, value))
    return best and best[1]


def select(start, stop, size, include, exclude):
    jobs = []
    for seed in range(start, stop):
        seat, deck = sample_deck(seed, BUCKET)
        hand = tuple(deck[seat:32:4])
        if not call_grand(hand):
            continue
        features = flags(hand)
        if matches(features, include) and not matches(features, exclude):
            jobs.append((seed, seat, hand))
            if len(jobs) == size:
                return jobs
    raise ValueError("Insufficient samples")


def sample(job):
    seed, seat, hand = job
    pair = compare(seed, BUCKET)
    if seat != pair["seat"] or hand != tuple(pair["hand"]):
        raise ValueError(f"Selection mismatch at {seed}")
    return {k: pair[k] for k in ("seed", "seat", "call", "skip", "delta")}


def evaluate(pool, name, start, stop, size, include, exclude):
    path = ROOT / (name + ".json")
    plan = json.loads(json.dumps([start, stop, size, include, exclude]))
    if path.exists():
        saved = json.loads(path.read_text())
        if saved["plan"] != plan or len(saved["rows"]) != size:
            raise ValueError("Saved experiment differs from plan")
        rows = saved["rows"]
    else:
        jobs = select(start, stop, size, include, exclude)
        rows = list(pool.map(sample, jobs, chunksize=4))
    gains = [-r["delta"] for r in rows]
    avg = mean(gains)
    half = 1.96 * stdev(gains) / sqrt(size)
    stats = {"mean": avg, "ci95": [avg - half, avg + half], "passed": avg > half}
    if not path.exists():
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"plan": plan, "stats": stats, "rows": rows}) + "\n")
        tmp.replace(path)
    elif saved["stats"] != stats:
        raise ValueError("Saved statistics inconsistent")
    print(name, include, stats, flush=True)
    return stats["passed"]


def main():
    source = json.loads((ROOT.parent / "009/results.json").read_text())["groups"]["2"]
    rows = []
    for row in source:
        seat, deck = sample_deck(row["seed"], BUCKET)
        hand = tuple(deck[seat:32:4])
        if seat != row["seat"] or not call_grand(hand):
            raise ValueError("Incompatible exploration sample")
        rows.append((flags(hand), -row["delta"]))
    tried, accepted = [], []
    with ProcessPoolExecutor(max_workers=8) as pool:
        while rule := propose(rows, tried, accepted):
            start = 900000 + len(tried) * 100000
            tried.append(rule)
            print("Testing", rule, flush=True)
            if evaluate(pool, f"dev{len(tried):02}", start, start + 100000, 600, [rule], accepted):
                accepted.append(rule)
        if accepted:
            evaluate(pool, "holdout", 2300000, 2800000, 2000, accepted, [])
        else:
            print("No qualifying rule")


if __name__ == "__main__":
    main()
