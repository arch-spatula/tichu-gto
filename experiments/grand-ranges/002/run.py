"""Compare the frozen 001 policy with always declining Grand."""

import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from random import Random
from statistics import quantiles

from src.grand_candidate import call_grand
from src.oracle import minimum_plays
from src.range_data import Bucket, compare
from src.range_summary import REPEATS, SEED, _cell

ROOT = Path(__file__).parent
PLAN = {2: range(90000, 94000), 3: range(94000, 95000), 4: range(95000, 95500)}


def sample(seed, aces):
    pair = compare(seed, Bucket(True, True, aces))
    hand = pair["hand"]
    plays = minimum_plays(hand)
    call = call_grand(tuple(hand))
    if call != (plays <= 4):
        raise ValueError(f"Decision mismatch at {seed}")
    return {"seed": seed, "plays": plays, "call": call, "seat": pair["seat"],
            "grand": pair["call"], "skip": pair["skip"], "delta": pair["delta"]}


def estimate(strata):
    gain = frequency = 0.0
    for aces, rows in strata.items():
        weight = Bucket(True, True, aces).probability / len(rows)
        selected = [row["delta"] for row in rows if row["call"]]
        gain += weight * sum(selected)
        frequency += weight * len(selected)
    return gain, frequency, gain / frequency


def analyze(strata):
    rng = Random(SEED)
    draws = [estimate({a: rng.choices(rows, k=len(rows)) for a, rows in strata.items()})
             for _ in range(REPEATS)]
    result = {}
    for name, value, samples in zip(("gain", "frequency", "conditional_gain"),
                                    estimate(strata), zip(*draws)):
        cuts = quantiles(samples, n=40, method="inclusive")
        result[name] = {"mean": value, "ci95": [cuts[0], cuts[-1]]}
    low, high = result["gain"]["ci95"]
    result["verdict"] = "후보 우세" if low > 0 else "항상 포기 우세" if high < 0 else "판단 보류"
    result["exploratory"] = {
        a: {m: _cell([(r["delta"], r["grand"]["rank"] == 1)
                      for r in rows if r["plays"] == m])
            for m in sorted({r["plays"] for r in rows})}
        for a, rows in strata.items()}
    return result


if __name__ == "__main__":
    policy = (ROOT / "candidate.py").read_bytes()
    if policy != Path("src/grand_candidate.py").read_bytes():
        raise ValueError("Candidate changed")
    output = ROOT / "results.json"
    if output.exists():
        raise ValueError("Existing validation results")
    with ProcessPoolExecutor(max_workers=8) as pool:
        strata = {}
        for a, seeds in PLAN.items():
            strata[a] = list(pool.map(sample, seeds, [a] * len(seeds)))
            print(a, len(strata[a]), flush=True)
    summary = analyze(strata)
    with output.open("x") as file:
        json.dump({"candidate_sha256": sha256(policy).hexdigest(), "bootstrap_seed": SEED,
                   "repeats": REPEATS, "summary": summary, "strata": strata},
                  file, ensure_ascii=False)
        file.write("\n")
    print(summary)
