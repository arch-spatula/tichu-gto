"""Check the policy boundary once per rank multiset, counting physical hands."""

from collections import Counter
from itertools import combinations_with_replacement
from math import comb, prod
from pathlib import Path
from runpy import run_path

from src.generator import RANKS, SUITS

root = Path(__file__).resolve().parent
old = run_path(str(root.parent / "007/before.py"))["call_grand"]
new = run_path(str(root / "candidate.py"))["call_grand"]

# Both policies require Dragon, Phoenix and at least two Aces. Suits do
# not affect partition counts, so one representative per rank set suffices.
changed = 0
for ranks in combinations_with_replacement((*RANKS, "dog", "mahjong"), 4):
    counts = Counter(("A", "A", *ranks))
    if counts["A"] > 4 or counts["dog"] > 1 or counts["mahjong"] > 1:
        continue
    hand = ["dragon", "phoenix"]
    for rank, n in counts.items():
        if rank in RANKS:
            hand.extend(f"{rank}-{suit}" for suit in SUITS[:n])
        else:
            hand.append(rank)
    before, after = old(tuple(hand)), new(tuple(hand))
    if after != (before and not (counts["A"] == 2 and counts["dog"])):
        raise ValueError(hand)
    if before != after:
        changed += prod(comb(4, n) for rank, n in counts.items() if rank in RANKS)
print(changed, changed / comb(56, 8))
