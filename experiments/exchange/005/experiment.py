"""Conditional validation on naturally declared Grand hands."""

import json
from concurrent.futures import ProcessPoolExecutor
from math import comb
from pathlib import Path
from random import Random

from src.exchange_candidate import ExchangeBot
from src.game import Declare, Play
from src.grand_candidate import call_grand
from src.grand_eval import GrandBot
from src.range_data import Bucket, outcome, sample_deck
from src.range_summary import _cell
from src.runner import run_match
from src.targeting import TargetingBot


def select():
    weights = [comb(4, n) * comb(50, 6 - n) for n in (2, 3, 4)]
    jobs = []
    for seed in range(3200000, 3300000):
        aces = Random(f"aces:{seed}").choices((2, 3, 4), weights)[0]
        opponent, deck = sample_deck(seed, Bucket(True, True, aces))
        seat = (opponent + Random(f"side:{seed}").choice((-1, 1))) % 4
        if "dog" not in deck[seat::4] or not call_grand(tuple(deck[opponent:32:4])):
            continue
        jobs.append((seed, seat, opponent, deck))
        if len(jobs) == 1200:
            return jobs
    raise ValueError("Insufficient eligible deals")


def sample(job):
    seed, seat, opponent, deck = job
    results = []
    for bot in (ExchangeBot, TargetingBot):
        state = run_match(seed, seat=seat, candidate=bot, baseline=GrandBot,
                          single_round=True, deck=deck).state
        if state.players[opponent].declaration != Declare(True):
            raise ValueError(f"Missing Grand at {seed}")
        sent = state.players[seat].sent
        right = opponent == (seat + 1) % 4
        direct = (sent.right if right else sent.left) == "dog"
        if bot is TargetingBot and not direct:
            raise ValueError(f"Wrong recipient at {seed}")
        wish = any(i == seat and isinstance(p, Play) and p.wish is not None
                   for _, i, p in state.public_history)
        results.append(dict(scores=state.scores, direct=direct, wish=wish,
                            rank=outcome(state, opponent)["rank"],
                            double=len(state.finish_order) == 2 and state.finish_order[0] % 2 == seat % 2))
    old, new = results
    if old["direct"] and old != new:
        raise ValueError("Unchanged decision produced a different outcome")
    a, b = old["scores"]
    c, d = new["scores"]
    return dict(seed=seed, seat=seat, right=right, old=old, new=new,
                delta=(c - d - a + b) * (-1)**seat)


if __name__ == "__main__":
    path = Path(__file__).with_name("results.json")
    if path.exists():
        raise ValueError("Existing results")
    with ProcessPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(sample, select(), chunksize=4))
    summary = _cell([(r["delta"], r["new"]["rank"] == 1) for r in rows])
    stats = {"n": len(rows), "last": rows[-1]["seed"], "mean": summary["delta_ev"],
             "ci95": summary["ci95"]}
    changed = [r for r in rows if not r["old"]["direct"]]
    stats["changed"] = len(changed)
    stats["right"] = sum(r["right"] for r in changed)
    for k in ("old", "new"):
        ranks = [r[k]["rank"] for r in changed if r[k]["rank"] is not None]
        stats[k] = dict(first=ranks.count(1), mean_rank=sum(ranks) / len(ranks),
                        unranked=len(changed) - len(ranks),
                        double=sum(r[k]["double"] for r in changed),
                        wishes=sum(r[k]["wish"] for r in changed))
    with path.open("x") as f:
        json.dump(dict(stats=stats, rows=rows), f)
        f.write("\n")
    print(stats)
