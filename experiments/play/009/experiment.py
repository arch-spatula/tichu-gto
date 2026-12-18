import json
import sys
from concurrent.futures import ProcessPoolExecutor
from math import sqrt
from pathlib import Path
from statistics import mean, stdev

from src.game import GameState, Phase, Play
from src.block import BlockBot
from src.grand_eval import GrandBot
from src.runner import deal_rng, run_match
from src.observation import _bombs, observe
from early import EarlyBot


def sample(seed):
    seat = seed % 4
    state = GameState.deal(deal_rng(seed).getrandbits(64))
    while state.phase in (Phase.GRAND, Phase.SMALL):
        for i in range(4):
            if state.players[i].can_declare:
                state = state.submit(i, GrandBot(0).declare(observe(state, i)))
        state = state.resolve_declarations()
    for i in range(4):
        bot = BlockBot if i == seat else GrandBot
        state = state.submit(i, bot(0).exchange(observe(state, i)))
    state = state.resolve_exchange()
    bombs = _bombs(state.players[seat].hand)
    if not bombs:
        return
    old, new = [run_match(seed, seat=seat, baseline=GrandBot, candidate=bot,
                          single_round=True).state for bot in (BlockBot, EarlyBot)]
    assert old.players[seat].received == new.players[seat].received == state.players[seat].received
    changed = old.public_history != new.public_history
    if changed:
        a, b = next((a, b) for a, b in zip(old.public_history, new.public_history) if a != b)
        assert b[1] == seat
        assert b[0] == Phase.INTERRUPT and isinstance(b[2], Play) and b[2].combination.kind == "bomb"
    a, b = old.scores
    c, d = new.scores
    return dict(seed=seed, old=old.scores, new=new.scores, changed=changed,
                sizes=sorted({len(b) for b in bombs}),
                delta=(c - d - a + b) * (-1)**seat)


if __name__ == "__main__":
    phase = sys.argv[1]
    start, n = {"dev": (5300000, 400), "holdout": (5400000, 1200)}[phase]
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
