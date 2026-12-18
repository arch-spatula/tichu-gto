"""Cross-check accepted changes by rank and re-score saved rounds."""

import json
from collections import Counter
from itertools import combinations_with_replacement
from math import comb, prod
from pathlib import Path
from statistics import mean

from before import call_grand as old
from candidate import call_grand as new
from src.generator import RANKS, SUITS
from src.range_data import Bucket, sample_deck

root = Path(__file__).parent
changed = 0
for tail in combinations_with_replacement((*RANKS, "dog", "mahjong"), 4):
    ranks = Counter(("A", "A", *tail))
    if ranks["A"] > 4 or ranks["dog"] > 1 or ranks["mahjong"] > 1:
        continue
    hand = ["dragon", "phoenix"]
    for rank, n in ranks.items():
        if rank in RANKS:
            hand.extend(f"{rank}-{suit}" for suit in SUITS[:n])
        else:
            hand.append(rank)
    before, after = old(tuple(hand)), new(tuple(hand))
    assert after == (before and not (ranks["A"] == 2 and ranks["mahjong"]))
    if before != after:
        changed += prod(comb(4, n) for r, n in ranks.items() if r in RANKS)
print("Changed hands", changed)
for path in root.glob("*.json"):
    data = json.loads(path.read_text())
    gains = []
    for r in data["rows"]:
        seat, deck = sample_deck(r["seed"], Bucket(True, True, 2))
        hand = tuple(deck[seat:32:4])
        assert seat == r["seat"] and old(hand)
        if path.stem == "holdout":
            assert not new(hand)
        a, b = r["call"]["scores"]
        x, y = r["skip"]["scores"]
        assert (a - b - x + y) * (-1)**seat == r["delta"]
        gains.append(-r["delta"])
    assert mean(gains) == data["stats"]["mean"]
