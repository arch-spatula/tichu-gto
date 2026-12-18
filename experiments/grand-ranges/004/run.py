"""Sequential tests inside the frozen two-Ace Grand range."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from src.oracle import minimum_plays
from src.range_data import Bucket, compare, sample_deck
from src.range_summary import _cell
from src.strategy import candidate as partition

ROOT = Path(__file__).resolve().parents[1]
PLAN = {"004": (120000, 140000, 3000), "005": (140000, 220000, 1500),
        "006": (220000, 350000, 2500)}
BUCKET = Bucket(True, True, 2)
KEYS = ("king", "queen", "mahjong", "dog", "four")


def features(hand):
    plays = len(partition(hand))
    if plays > 4:
        return None
    return dict(zip(KEYS, (any(c.startswith("K-") for c in hand),
                           any(c.startswith("Q-") for c in hand),
                           "mahjong" in hand, "dog" in hand, plays == 4)))


def jobs(stage, condition):
    start, stop, size = PLAN[stage]
    selected = []
    for seed in range(start, stop):
        seat, deck = sample_deck(seed, BUCKET)
        hand = deck[seat:32:4]
        flags = features(hand)
        if flags is None or (condition and flags[condition[0]] != condition[1]):
            continue
        selected.append((seed, seat, hand, flags))
        if len(selected) == size:
            return selected
    raise ValueError("Insufficient eligible samples")


def sample(job):
    seed, seat, hand, flags = job
    pair = compare(seed, BUCKET)
    if pair["seat"] != seat or pair["hand"] != hand or minimum_plays(hand) > 4:
        raise ValueError(f"Invalid selection at {seed}")
    return {"seed": seed, "seat": seat, "flags": flags, "delta": pair["delta"],
            "call": pair["call"], "skip": pair["skip"]}


def explore(rows):
    options = []
    for key in KEYS:
        for value in (False, True):
            part = [r for r in rows if r["flags"][key] == value]
            stats = _cell([(r["delta"], r["call"]["rank"] == 1) for r in part])
            improvement = -sum(r["delta"] for r in part) / len(rows)
            options.append(dict(condition=[key, value], improvement=improvement, **stats))
    eligible = [o for o in options if o["n"] >= 150 and o["improvement"] > 0]
    best = max(eligible, key=lambda o: o["improvement"]) if eligible else None
    return options, best and best["condition"]


if __name__ == "__main__":
    stage = sys.argv[1]
    path = ROOT / stage / "results.json"
    if path.exists():
        raise ValueError("Existing results")
    condition = None
    if stage != "004":
        previous = "004" if stage == "005" else "005"
        data = json.loads((ROOT / previous / "results.json").read_text())
        condition = data["condition"]
        if not condition or (stage == "006" and data["summary"]["delta_ev"] >= 0):
            raise ValueError("Stop criterion reached")
    selected = jobs(stage, condition)
    print("Last seed", selected[-1][0], flush=True)
    with ProcessPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(sample, selected))
    summary = _cell([(r["delta"], r["call"]["rank"] == 1) for r in rows])
    result = {"stage": stage, "summary": summary, "condition": condition}
    if stage == "004":
        result["exploration"], result["condition"] = explore(rows)
    if stage == "006":
        result["improvement"] = -summary["delta_ev"]
        result["ci95"] = [-x for x in reversed(summary["ci95"])]
        result["adopt"] = result["ci95"][0] > 0
    print(summary, result["condition"])
    with path.open("x") as file:
        json.dump(dict(result, rows=rows), file, ensure_ascii=False)
        file.write("\n")
