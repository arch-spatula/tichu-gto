"""Count the exact natural frequency of the proposed policy change."""

from itertools import combinations
from math import comb

from before import call_grand
from src.range_data import OTHER

# The partition count depends only on ranks, so all six Ace pairs are equivalent.
fixed = ("dragon", "phoenix", "dog", "A-jade", "A-star")
remaining = [c for c in OTHER if c != "dog"]
eligible = sum(call_grand(fixed + cards) for cards in combinations(remaining, 3))
count = comb(4, 2) * eligible
print(count, comb(56, 8), count / comb(56, 8))
