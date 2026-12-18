"""Paired exchange evaluation; reuse identical choices only within a deal."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import astuple
from functools import partial
from hashlib import sha256
from math import sqrt
from pathlib import Path
from statistics import mean, stdev

from policies import PreserveBomb, PreservePair, PreserveRun, PreserveTriple
from src.game import GameState, Phase
from src.grand_eval import GrandBot
from src.observation import observe
from src.runner import deal_rng, run_match

ROOT = Path(__file__).parent
POLICIES = (PreserveBomb, PreserveTriple, PreservePair, PreserveRun)
SEEDS = {"dev": range(3100000, 3102000), "holdout": range(3110000, 3118000)}


def exchange_view(seed, seat):
    state = GameState.deal(deal_rng(seed).getrandbits(64))
    while state.phase in (Phase.GRAND, Phase.SMALL):
        for i in range(4):
            if state.players[i].can_declare:
                state = state.submit(i, GrandBot(0).declare(observe(state, i)))
        state = state.resolve_declarations()
    if state.phase != Phase.EXCHANGE:
        raise ValueError("Expected exchange")
    return observe(state, seat)


def sample(seed, candidates):
    seat = seed % 4
    view = exchange_view(seed, seat)
    actions = {bot: bot(0).exchange(view) for bot in (GrandBot, *candidates)}
    if len(set(actions.values())) == 1:
        return None
    scores = {}
    for bot, action in actions.items():
        if action in scores:
            continue
        state = run_match(seed, single_round=True, baseline=GrandBot,
                          candidate=bot, seat=seat).state
        if state.players[seat].sent != action:
            raise ValueError(f"Exchange mismatch at seed {seed}")
        scores[action] = state.scores
    return {bot.__name__: [astuple(action), scores[action]] for bot, action in actions.items()}


def summarize(rows, name, size):
    changes = []
    for seed, row in rows.items():
        old, (ac, bd) = row["GrandBot"]
        new, (x, y) = row[name]
        if old != new:
            changes.append((x - y - ac + bd) * (-1)**(int(seed) % 2))
    deltas = changes + [0] * (size - len(changes))
    avg = mean(deltas)
    radius = 1.96 * stdev(deltas) / sqrt(size)
    return {"changed": len(changes), "mean": avg, "ci95": [avg - radius, avg + radius]}


def evaluate(split, seeds, policies, source):
    path = source.with_name(split + ".json")
    if path.exists():
        raise ValueError("Existing results")
    digest = sha256(source.read_bytes()).hexdigest()
    candidates = policies
    if split == "holdout":
        dev = json.loads(source.with_name("dev.json").read_text())
        winner = max(policies, key=lambda c: dev["stats"][c.__name__]["mean"])
        if dev["policy_hash"] != digest or dev["stats"][winner.__name__]["mean"] <= 0:
            raise ValueError("No qualifying candidate")
        candidates = (winner,)
    with ProcessPoolExecutor(max_workers=8) as pool:
        results = pool.map(partial(sample, candidates=candidates), seeds, chunksize=4)
        rows = {seed: row for seed, row in zip(seeds, results) if row}
    stats = {c.__name__: summarize(rows, c.__name__, len(seeds)) for c in candidates}
    result = dict(policy_hash=digest, first_seed=seeds.start, size=len(seeds), stats=stats)
    if split == "holdout":
        selected = stats[winner.__name__]
        result["adopt"] = selected["changed"] >= 100 and selected["ci95"][0] > 0
    print(result)
    with path.open("x") as file:
        json.dump(dict(result, rows=rows), file)
        file.write("\n")


if __name__ == "__main__":
    split = sys.argv[1]
    evaluate(split, SEEDS[split], POLICIES, ROOT / "policies.py")
