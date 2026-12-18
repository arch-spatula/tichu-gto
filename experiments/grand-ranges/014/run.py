"""Uniform conditional deals containing a specified type of bomb."""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random

from src.generator import DECK, RANKS, SUITS
from src.hand_structure import structure
from src.range_data import outcome, play_pair
from src.range_summary import _cell

TEMPLATES = {
    "four_kind": [tuple(f"{r}-{s}" for s in SUITS) for r in RANKS[:-1]],
    "straight_flush": [tuple(f"{r}-{s}" for r in RANKS[i:i + 5])
                       for s in SUITS for i in range(9)],
}


def deal(seed, kind):
    rng = Random(f"bomb:{seed}")
    seat = Random(f"seat:{seed}").randrange(4)
    templates = TEMPLATES[kind]
    bomb = rng.choice(templates)
    pool = [c for c in DECK if c != "dragon" and c not in bomb]
    hand = list(bomb) + rng.sample(pool, 8 - len(bomb))
    if sum(c.startswith("A-") for c in hand) > 1:
        return None
    if next(b for b in templates if set(b).issubset(hand)) != bomb:
        return None
    rest = [c for c in DECK if c not in hand]
    rng.shuffle(hand)
    rng.shuffle(rest)
    deck = [hand.pop() if i < 32 and i % 4 == seat else rest.pop() for i in range(56)]
    return seat, deck


def select(kind, start, size, limit=10000, band=None):
    jobs = []
    for seed in range(start, start + limit):
        result = deal(seed, kind)
        if result is None:
            continue
        seat, deck = result
        hand = deck[seat:32:4]
        f = structure(hand)
        if not f[kind] or "dragon" in hand:
            raise ValueError(seed)
        if band and (f["preserved_plays"] <= 3) != (band == "short"):
            continue
        jobs.append((seed, seat, deck, f["preserved_plays"]))
        if len(jobs) == size:
            return jobs
    raise ValueError("Insufficient eligible hands")


def sample(job):
    seed, seat, deck, kept = job
    call, skip = (outcome(r.state, seat) for r in play_pair(seed, seat, deck))
    return {"seed": seed, "seat": seat, "hand": deck[seat:32:4], "kept": kept,
            "call": call, "skip": skip, "delta": call["margin"] - skip["margin"]}


def stats(rows):
    return _cell([(r["delta"], r["call"]["rank"] == 1) for r in rows])


if __name__ == "__main__":
    path = Path(__file__).with_name("results.json")
    if path.exists():
        raise ValueError("Existing results")
    groups, cells = {}, {}
    with ProcessPoolExecutor(max_workers=8) as pool:
        for kind, start in zip(TEMPLATES, (3000000, 3010000)):
            rows = list(pool.map(sample, select(kind, start, 1200), chunksize=4))
            groups[kind] = rows
            cells[kind] = {"all": stats(rows),
                           "short": stats([r for r in rows if r["kept"] <= 3]),
                           "long": stats([r for r in rows if r["kept"] > 3])}
            print(kind, cells[kind], flush=True)
    options = [(s["ci95"][0], kind, band) for kind, bands in cells.items()
               for band, s in bands.items() if s["n"] >= 150 and s["delta_ev"] > 0]
    selected = max(options)[1:] if options else None
    with path.open("x") as file:
        json.dump(dict(groups=groups, cells=cells, selected=selected), file, ensure_ascii=False)
        file.write("\n")
    print("selected", selected)
