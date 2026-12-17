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


def _patterns():
    from src.generator import RANKS

    for rank in RANKS:
        for count in (2, 3, 4):
            yield (rank,) * count
        for pair in RANKS:
            if pair != rank:
                yield (rank,) * 3 + (pair,) * 2
    for ranks, minimum, copies in ((("mahjong",) + RANKS, 5, 1), (RANKS, 2, 2)):
        for start in range(len(ranks)):
            for end in range(start + minimum, len(ranks) + 1):
                yield ranks[start:end] * copies


def candidate(hand: list[str]) -> list[list[str]]:
    from collections import Counter

    ranks = tuple(sorted(card.split("-")[0] for card in hand))
    available = Counter(ranks)
    plays = {rank: [(rank,)] for rank in available}
    for pattern in _patterns():
        missing = Counter(pattern) - available
        if not missing:
            plays[min(pattern)].append(pattern)
        if "phoenix" not in available or missing.total() > 1:
            continue
        if len(pattern) == 4 and len(set(pattern)) == 1:
            continue
        # Even a complete play can use the Phoenix to save a card for later.
        for rank in sorted(set(missing or pattern) - {"mahjong"}):
            wild = list(pattern)
            wild.remove(rank)
            wild.append("phoenix")
            plays[min(wild)].append(wild)

    solutions = {(): []}

    def solve(remaining):
        if remaining in solutions:
            return solutions[remaining]
        best = None
        for play in plays[remaining[0]]:
            rest = list(remaining)
            for rank in play:
                if rank not in rest:
                    break
                rest.remove(rank)
            else:
                result = [play] + solve(tuple(rest))
                if best is None or len(result) < len(best):
                    best = result
        solutions[remaining] = best
        return best

    cards = {rank: [] for rank in available}
    for card in hand:
        cards[card.split("-")[0]].append(card)
    return [[cards[rank].pop() for rank in play] for play in solve(ranks)]


if __name__ == "__main__":
    import json
    import sys

    strategy = {"single": single, "greedy": greedy, "candidate": candidate}[sys.argv[1]]
    json.dump([strategy(hand) for hand in json.load(sys.stdin)], sys.stdout)
