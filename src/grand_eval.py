"""Paired, single-round research on the first eight cards only."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from math import sqrt
from pathlib import Path
from statistics import mean, stdev

from src.baseline import BaselineBot
from src.game import Declare, Decline, GameState, Phase
from src.grand_candidate import call_grand
from src.observation import observe
from src.runner import deal_rng, run_match

SEEDS = {"dev": range(20000, 20256), "holdout": range(30000, 31024)}


class GrandBot(BaselineBot):
    def declare(self, view):
        if view.phase != Phase.GRAND:
            return super().declare(view)
        choice = call_grand(view.hand)
        if type(choice) is not bool:
            raise ValueError("call_grand must return a bool")
        return Declare(True) if choice else Decline()


def sample(seed):
    initial = GameState.deal(deal_rng(seed).getrandbits(64))
    base, candidate = BaselineBot(0), GrandBot(0)
    baseline = None
    changes = []
    for seat in range(4):
        view = observe(initial, seat)
        old, new = base.declare(view), candidate.declare(view)
        # All bots are deterministic. Identical first actions imply identical rounds.
        if old == new:
            continue
        if baseline is None:
            baseline = run_match(seed, single_round=True, baseline=BaselineBot).state
        result = run_match(seed, single_round=True, baseline=BaselineBot,
                           candidate=GrandBot, seat=seat).state
        team = seat % 2
        delta = (result.scores[team] - result.scores[1 - team]
                 - baseline.scores[team] + baseline.scores[1 - team])
        caller = result if isinstance(new, Declare) else baseline
        changes.append((seat, isinstance(new, Declare), caller.finish_order[0] == seat, delta))
    return changes


def summarize(samples):
    deltas = [sum(row[3] for row in changes) / 4 for changes in samples]
    average = mean(deltas)
    radius = 1.96 * stdev(deltas) / sqrt(len(deltas))
    changed = sum(bool(changes) for changes in samples)
    rows = [row for changes in samples for row in changes]
    return {
        "seeds": len(samples), "pairs": len(samples) * 4,
        "changed_seeds": changed, "changed_decisions": len(rows),
        "added_calls": sum(row[1] for row in rows),
        "removed_calls": sum(not row[1] for row in rows),
        "successful_calls_among_changes": sum(row[2] for row in rows),
        "mean_margin_delta": average, "ci95": [average - radius, average + radius],
    }


def _load_result(folder, split):
    data = json.loads((folder / f"{split}.json").read_text())
    seeds = SEEDS[split]
    digest = sha256((folder / "candidate.py").read_bytes()).hexdigest()
    if (data["candidate_sha256"] != digest or data["split"] != split
            or data["first_seed"] != seeds.start):
        raise ValueError(f"Wrong candidate or seed range: {folder}/{split}")
    samples = [data["changes"].get(str(seed), []) for seed in seeds]
    summary = summarize(samples)
    if any(data[key] != value for key, value in summary.items()):
        raise ValueError(f"Inconsistent metrics: {folder}/{split}")
    return summary


def verdict(root):
    trials = sorted(path.parent for path in root.glob("*/dev.json"))
    development = {folder: _load_result(folder, "dev") for folder in trials}
    best = max(trials, key=lambda folder: development[folder]["mean_margin_delta"])
    final = _load_result(best, "holdout")
    accepted = (development[best]["mean_margin_delta"] > 0
                and final["changed_seeds"] >= 30 and final["ci95"][0] > 0)
    return {"selected": best.name, "accepted": accepted, "holdout": final}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=(*SEEDS, "verdict"))
    args = parser.parse_args()
    if args.split == "verdict":
        print(json.dumps(verdict(Path("experiments/grand"))))
        raise SystemExit(0)
    seeds = SEEDS[args.split]
    with ProcessPoolExecutor(max_workers=8) as pool:
        samples = list(pool.map(sample, seeds))
    result = summarize(samples)
    result.update(split=args.split, first_seed=seeds.start,
                  candidate_sha256=sha256(Path("src/grand_candidate.py").read_bytes()).hexdigest(),
                  changes={s: rows for s, rows in zip(seeds, samples) if rows})
    print(json.dumps(result))
