from itertools import combinations

from src.validator import is_valid_combination


def single(hand: list[str]) -> list[list[str]]:
    return [[card] for card in hand]


def greedy(hand: list[str]) -> list[list[str]]:
    """Take the longest legal play, breaking ties by input order."""
    remaining = hand.copy()
    plays = []
    while remaining:
        play = next(
            list(candidate)
            for size in range(len(remaining), 0, -1)
            for candidate in combinations(remaining, size)
            if is_valid_combination(list(candidate))
        )
        plays.append(play)
        remaining = [card for card in remaining if card not in play]
    return plays


def candidate(hand: list[str]) -> list[list[str]]:
    ranks = [card.split("-")[0] for card in hand]
    return greedy(sorted(hand, key=lambda card: ranks.count(card.split("-")[0])))


if __name__ == "__main__":
    import json
    import sys

    strategy = {"single": single, "greedy": greedy, "candidate": candidate}[sys.argv[1]]
    json.dump([strategy(hand) for hand in json.load(sys.stdin)], sys.stdout)
