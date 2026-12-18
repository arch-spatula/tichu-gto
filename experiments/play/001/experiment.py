import json
import sys
from concurrent.futures import ProcessPoolExecutor
from math import sqrt
from pathlib import Path
from statistics import mean, stdev

from run import exchange_view
from src.baseline import _value
from src.game import GameState, Play
from src.grand_eval import GrandBot
from src.runner import deal_rng, run_match
from src.targeting import TargetingBot


class WishBot(TargetingBot):
    def play(self, view, actions):
        choice = super().play(view, actions)
        if (isinstance(choice, Play) and "mahjong" in choice.cards
                and view.sent and view.sent.right == "dog"):
            rank = _value(view.sent.left)
            for a in actions:
                if (isinstance(a, Play) and a.cards == choice.cards
                        and a.combination == choice.combination and a.wish == rank):
                    return a
        return choice


def sample(seed):
    seat = seed % 4
    deal = GameState.deal(deal_rng(seed).getrandbits(64))
    hand = deal.players[seat].hand + deal.undealt[seat::4]
    if "dog" not in hand or "mahjong" not in hand:
        return
    view = exchange_view(seed, seat)
    sent = TargetingBot(0).exchange(view)
    if sent.right != "dog":
        return
    row = dict(seed=seed, rank=_value(sent.left))
    for key, bot in (("old", TargetingBot), ("new", WishBot)):
        state = run_match(seed, seat=seat, candidate=bot, baseline=GrandBot,
                          single_round=True).state
        assert state.players[seat].sent == sent
        wish = next((p.wish for _, i, p in state.public_history if i == seat
                     and isinstance(p, Play) and "mahjong" in p.cards), None)
        assert wish is None or (key == "new" and wish == row["rank"])
        row[key] = dict(scores=state.scores, wish=wish)
    a, b = row["old"]["scores"]
    c, d = row["new"]["scores"]
    row["delta"] = (c - d - a + b) * (-1)**seat
    assert row["new"]["wish"] or not row["delta"]
    return row


if __name__ == "__main__":
    phase = sys.argv[1]
    start, end, n = {"dev": (3400000, 3600000, 400),
                     "holdout": (3600000, 4000000, 1000)}[phase]
    rows = []
    with ProcessPoolExecutor(max_workers=8) as pool:
        for first in range(start, end, 5000):
            rows.extend(filter(None, pool.map(sample, range(first, first+5000), chunksize=60)))
            if len(rows) >= n:
                break
    rows = rows[:n]
    assert len(rows) == n
    ds = [r["delta"] for r in rows]
    m = mean(ds)
    h = 1.96 * stdev(ds) / sqrt(n)
    stats = dict(n=n, mean=m, ci95=[m-h, m+h], last=rows[-1]["seed"],
                 wishes=sum(r["new"]["wish"] is not None for r in rows))
    with Path(__file__).with_name(phase+".json").open("x") as f:
        json.dump(dict(stats=stats, rows=rows), f)
        f.write("\n")
    print(stats)
