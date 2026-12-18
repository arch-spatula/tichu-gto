import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from math import sqrt
from pathlib import Path
from statistics import mean, stdev

from run import exchange_view
from src.game import Play
from src.grand_eval import GrandBot
from src.runner import run_match
from src.targeting import TargetingBot


class RightBot(TargetingBot):
    def exchange(self, view):
        action = super().exchange(view)
        if action.left == "dog" and not any(view.declarations):
            return replace(action, left=action.right, right="dog")
        return action


def sample(seed):
    seat = seed % 4
    view = exchange_view(seed, seat)
    if any(view.declarations) or "dog" not in view.hand:
        return
    row = dict(seed=seed, bird="mahjong" in view.hand)
    for key, bot in (("left", TargetingBot), ("right", RightBot)):
        state = run_match(seed, seat=seat, candidate=bot, baseline=GrandBot,
                          single_round=True).state
        sent = state.players[seat].sent
        assert sent == bot(0).exchange(view) and getattr(sent, key) == "dog"
        wish = any(i == seat and isinstance(p, Play) and p.wish is not None
                   for _, i, p in state.public_history)
        row[key] = dict(scores=state.scores, wish=wish)
    return row


def report(rows):
    delta = []
    for row in rows:
        a, b = row["left"]["scores"]
        c, d = row["right"]["scores"]
        delta.append((c - d - a + b) * (-1)**row["seed"])
    m = mean(delta)
    h = 1.96 * stdev(delta) / sqrt(len(delta))
    return dict(n=len(rows), mean=m, ci95=[m-h, m+h],
                wishes=[sum(r[k]["wish"] for r in rows) for k in ("left", "right")])


if __name__ == "__main__":
    rows = []
    with ProcessPoolExecutor(max_workers=8) as pool:
        for start in range(3300000, 3400000, 500):
            rows.extend(filter(None, pool.map(sample, range(start, start+500), chunksize=8)))
            if len(rows) >= 1600:
                break
    rows = rows[:1600]
    assert len(rows) == 1600
    stats = [report(rows)] + [report([r for r in rows if r["bird"] == b]) for b in (True, False)]
    with Path(__file__).with_name("results.json").open("x") as f:
        json.dump(dict(stats=stats, rows=rows), f)
        f.write("\n")
    print(stats)
