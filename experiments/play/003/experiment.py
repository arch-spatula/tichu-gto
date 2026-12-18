import json
import sys
from concurrent.futures import ProcessPoolExecutor
from math import sqrt
from pathlib import Path
from statistics import mean, stdev

from src.baseline import _value
from src.game import Phase, Play
from src.grand_eval import GrandBot
from src.runner import run_match
from src.targeting import TargetingBot


class BlockBot(TargetingBot):
    def play(self, view, actions):
        choice = super().play(view, actions)
        if (view.trick or view.phase == Phase.INTERRUPT or "mahjong" in view.hand
                or not isinstance(choice, Play) or len(choice.cards) != 1
                or len(view.hand) == 1 or not 2 <= _value(choice.cards[0]) <= 14
                or 1 not in (view.hand_sizes[view.seat-1], view.hand_sizes[(view.seat+1) % 4])):
            return choice
        return min((a for a in actions if isinstance(a, Play) and len(a.cards) > 1
                    and a.combination.kind != "bomb"),
                   key=lambda a: (-len(a.cards), a.combination.value), default=choice)


def sample(seed):
    seat = seed % 4
    old, new = [run_match(seed, seat=seat, baseline=GrandBot, candidate=bot,
                          single_round=True).state for bot in (TargetingBot, BlockBot)]
    changed = old.public_history != new.public_history
    if changed:
        a, b = next((a, b) for a, b in zip(old.public_history, new.public_history) if a != b)
        assert a[1] == b[1] == seat
        assert len(a[2].cards) == 1 and len(b[2].cards) > 1
    a, b = old.scores
    c, d = new.scores
    return dict(seed=seed, old=old.scores, new=new.scores, changed=changed,
                delta=(c - d - a + b) * (-1)**seat)


if __name__ == "__main__":
    phase = sys.argv[1]
    start, n = {"dev": (4200000, 1200), "holdout": (4300000, 4000)}[phase]
    with ProcessPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(sample, range(start, start+n), chunksize=4))
    ds = [r["delta"] for r in rows]
    m = mean(ds)
    h = 1.96 * stdev(ds) / sqrt(n)
    stats = dict(n=n, mean=m, ci95=[m-h, m+h], changed=sum(r["changed"] for r in rows))
    with Path(__file__).with_name(phase+".json").open("x") as f:
        json.dump(dict(stats=stats, rows=rows), f)
        f.write("\n")
    print(stats)
