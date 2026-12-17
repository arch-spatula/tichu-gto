from itertools import combinations

from src.generator import DECK
from src.validator import is_valid_combination


def minimum_plays(hand: list[str]) -> int:
    """Return the exact minimum number of independent leads for up to 14 cards."""
    size = len(hand)
    if size > 14 or len(set(hand)) != size or not set(hand).issubset(DECK):
        raise ValueError("Expected up to 14 distinct cards from the deck")

    # Each bit denotes a card position. Index plays by their first card.
    plays = [[1 << i] for i in range(size)]
    for length in range(2, size + 1):
        for indices in combinations(range(size), length):
            if is_valid_combination([hand[i] for i in indices]):
                plays[indices[0]].append(sum(1 << i for i in indices))

    minimum = {0: 0}

    def solve(remaining: int) -> int:
        if remaining not in minimum:
            # Every partition has exactly one play containing the first card.
            first = (remaining & -remaining).bit_length() - 1
            minimum[remaining] = 1 + min(
                solve(remaining ^ play)
                for play in plays[first]
                if remaining & play == play
            )
        return minimum[remaining]

    return solve((1 << size) - 1)
