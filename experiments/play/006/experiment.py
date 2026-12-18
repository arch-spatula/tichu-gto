import json
import sys
from concurrent.futures import ProcessPoolExecutor
from math import sqrt
from pathlib import Path
from statistics import mean, stdev

from src.baseline import _value
from src.block import BlockBot
from src.grand_eval import GrandBot
from src.runner import run_match
from run import exchange_view
from support import SupportBot


def sample(seed):
    seat = seed % 4
    partner = (seat + 2) % 4
    if not exchange_view(seed, seat).declarations[partner]:
        return
    old, new = [run_match(seed, seat=seat, baseline=GrandBot, candidate=bot,
                          single_round=True).state for bot in (BlockBot, SupportBot)]
    assert old.players[partner].declaration and new.players[partner].declaration
    changed = old.public_history != new.public_history
    if changed:
        a, b = next((a, b) for a, b in zip(old.public_history, new.public_history) if a != b)
        assert a[1] == b[1] == seat
        assert len(a[2].cards) > 1 and len(b[2].cards) == 1 and 2 <= _value(b[2].cards[0]) <= 6
    a, b = old.scores
    c, d = new.scores
    return dict(seed=seed, old=old.scores, new=new.scores, changed=changed,
                first=[s.finish_order[0] == partner for s in (old, new)],
                delta=(c - d - a + b) * (-1)**seat)


if __name__ == "__main__":
    phase = sys.argv[1]
    start, n = {"dev": (4800000, 400), "holdout": (4900000, 1200)}[phase]
    with ProcessPoolExecutor(max_workers=8) as pool:
        rows = []
        for k in range(start, start + 100000, 500):
            rows.extend(filter(None, pool.map(sample, range(k, k + 500), chunksize=8)))
            if len(rows) >= n:
                break
    rows = rows[:n]
    assert len(rows) == n
    ds = [r["delta"] for r in rows]
    m = mean(ds)
    h = 1.96 * stdev(ds) / sqrt(n)
    stats = dict(n=n, mean=m, ci95=[m-h, m+h], changed=sum(r["changed"] for r in rows))
    with Path(__file__).with_name(phase+".json").open("x") as f:
        json.dump(dict(stats=stats, rows=rows), f)
        f.write("\n")
    print(stats)
