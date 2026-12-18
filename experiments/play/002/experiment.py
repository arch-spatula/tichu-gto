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
from src.strategy import candidate
from src.targeting import TargetingBot


class LowBot(TargetingBot):
    def play(self, view, actions):
        choice = super().play(view, actions)
        if (view.trick or view.phase == Phase.INTERRUPT or "mahjong" in view.hand
                or not isinstance(choice, Play) or len(choice.cards) <= 1
                or choice.combination.kind == "bomb" or len(choice.cards) == len(view.hand)):
            return choice
        singles = {g[0] for g in candidate(list(view.hand))
                   if len(g) == 1 and 2 <= _value(g[0]) <= 6}
        return min((a for a in actions if isinstance(a, Play) and len(a.cards) == 1
                    and a.cards[0] in singles), key=lambda a: _value(a.cards[0]), default=choice)


def sample(seed):
    seat = seed % 4
    old, new = [run_match(seed, seat=seat, baseline=GrandBot, candidate=bot,
                          single_round=True).state for bot in (TargetingBot, LowBot)]
    changed = old.public_history != new.public_history
    if changed:
        a, b = next((a, b) for a, b in zip(old.public_history, new.public_history) if a != b)
        assert a[1] == b[1] == seat and len(a[2].cards) > 1 and len(b[2].cards) == 1
        assert 2 <= _value(b[2].cards[0]) <= 6
    a, b = old.scores
    c, d = new.scores
    return dict(seed=seed, old=old.scores, new=new.scores, changed=changed,
                delta=(c - d - a + b) * (-1)**seat)


if __name__ == "__main__":
    phase = sys.argv[1]
    start, n = {"dev": (4000000, 1200), "holdout": (4100000, 4000)}[phase]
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
