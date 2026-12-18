"""One seat changes its exchange. Identical exchanges share the same outcome."""

import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import astuple
from functools import partial
from hashlib import sha256
from pathlib import Path

from targeting import Direct, GrandOnly, Indirect, OwnClear, target
from run import exchange_view, summarize
from src.exchange_candidate import ExchangeBot
from src.game import Play
from src.grand_eval import GrandBot
from src.runner import run_match

ROOT = Path(__file__).parent
BOTS = {"B": Direct, "C": OwnClear, "D": GrandOnly, "E": Indirect}
SEEDS = {"dev": range(3170000, 3176000), "holdout": range(3180000, 3196000)}


def play(seed, bot, action, opponent):
    seat = seed % 4
    state = run_match(seed, single_round=True, baseline=GrandBot, candidate=bot, seat=seat).state
    if action != state.players[seat].sent:
        raise ValueError(f"Exchange mismatch at {seed}")
    order = state.finish_order
    rank = order.index(opponent) + 1 if opponent in order else (4 if len(order) == 3 else None)
    wish = next((p.wish for _, i, p in state.public_history
                 if i == seat and isinstance(p, Play) and "mahjong" in p.cards), None)
    return dict(scores=state.scores, rank=rank, double=len(order) == 2 and order[0] % 2 == seat % 2,
                wish=wish)


def sample(seed, names):
    seat = seed % 4
    view = exchange_view(seed, seat)
    opponent = target(view)
    if opponent is None or "dog" not in view.hand:
        return None
    bots = {"A": ExchangeBot, **{name: BOTS[name] for name in names}}
    actions = {name: bot(0).exchange(view) for name, bot in bots.items()}
    side = "right" if opponent == (seat + 1) % 4 else "left"
    result = dict(kind="grand" if view.declarations[opponent].grand else "small", side=side,
                  already=getattr(actions["A"], side) == "dog", mahjong="mahjong" in view.hand)
    if len(set(actions.values())) == 1:
        return result
    outcomes = {}
    for name, action in actions.items():
        if action not in outcomes:
            outcomes[action] = play(seed, bots[name], action, opponent)
        result[name] = dict(cards=astuple(action), **outcomes[action])
    return result


def metrics(rows, name, size):
    changed = {s: r for s, r in rows.items() if "A" in r and r[name]["cards"] != r["A"]["cards"]}
    # The shared evaluator uses GrandBot as the reference key. Supply A's actual outcome.
    pairs = {s: {key: [r[k]["cards"], r[k]["scores"]] for key, k in (("GrandBot", "A"), (name, name))}
             for s, r in changed.items()}
    stats = summarize(pairs, name, size)
    stats["direction"] = dict(Counter("right" if r[name]["cards"][0] == "dog" else "left"
                                      for r in changed.values()))
    for kind in ("grand", "small"):
        subset = [r for r in changed.values() if r["kind"] == kind]
        stats[kind] = {"n": len(subset)}
        for key in ("A", name):
            ranks = [r[key]["rank"] for r in subset if r[key]["rank"] is not None]
            stats[kind][key] = dict(first=ranks.count(1), unranked=len(subset) - len(ranks),
                                    mean_rank=sum(ranks) / len(ranks) if ranks else None,
                                    double=sum(r[key]["double"] for r in subset),
                                    wishes=sum(r[key]["wish"] is not None for r in subset))
    return stats


if __name__ == "__main__":
    split = sys.argv[1]
    seeds = SEEDS[split]
    path = ROOT / (split + ".json")
    if path.exists():
        raise ValueError("Existing results")
    digest = sha256((ROOT / "targeting.py").read_bytes()).hexdigest()
    names = list(BOTS)
    if split == "holdout":
        dev = json.loads((ROOT / "dev.json").read_text())
        best = max(names, key=lambda k: dev["stats"][k]["mean"])
        if dev["policy_hash"] != digest or dev["stats"][best]["mean"] <= 0:
            raise ValueError("No qualifying candidate")
        names = [best]
    with ProcessPoolExecutor(max_workers=8) as pool:
        results = pool.map(partial(sample, names=names), seeds, chunksize=8)
        rows = {seed: row for seed, row in zip(seeds, results) if row}
    stats = {name: metrics(rows, name, len(seeds)) for name in names}
    result = dict(first_seed=seeds.start, size=len(seeds), policy_hash=digest, stats=stats,
                  eligible=len(rows), already=sum(r["already"] for r in rows.values()))
    if split == "holdout":
        result["adopt"] = stats[best]["changed"] >= 100 and stats[best]["ci95"][0] > 0
    with path.open("x") as f:
        json.dump(dict(result, rows=rows), f)
        f.write("\n")
    print(result)
