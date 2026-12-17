from collections import Counter
from dataclasses import dataclass

from src.generator import RANKS
from src.validator import is_valid_combination


@dataclass(frozen=True)
class Combination:
    kind: str
    size: int
    value: float
    phoenix_rank: int | None = None

    def beats(self, previous: "Combination") -> bool:
        if "dog" in (self.kind, previous.kind):
            return False
        if self.kind == "bomb":
            return previous.kind != "bomb" or (self.size, self.value) > (
                previous.size, previous.value
            )
        return (
            self.kind == previous.kind
            and self.size == previous.size
            and self.value > previous.value
        )


def classify(cards: list[str], previous: Combination | None = None) -> list[Combination]:
    """Return all legal interpretations for a lead or a response."""
    if not is_valid_combination(cards):
        return []
    options = _interpret(cards, previous)
    if previous is None:
        return options
    return [play for play in options if play.beats(previous)]


def _interpret(cards: list[str], previous: Combination | None) -> list[Combination]:
    size = len(cards)
    if size == 1:
        card = cards[0]
        if card == "dog":
            return [Combination("dog", 1, 0)]
        if card == "dragon":
            return [Combination("single", 1, 15)]
        if card == "phoenix":
            if previous is None:
                return [Combination("single", 1, 1.5)]
            if previous.kind != "single" or previous.value > 14:
                return []
            return [Combination("single", 1, previous.value + 0.5)]

    ranks = Counter(
        1 if card == "mahjong" else RANKS.index(card.split("-")[0]) + 2
        for card in cards if card != "phoenix"
    )
    high = max(ranks)
    wild = "phoenix" in cards
    if len(ranks) == 1:
        kind = {1: "single", 2: "pair", 3: "triple", 4: "bomb"}[size]
        return [Combination(kind, size, high, high if wild else None)]

    if size == 5 and len(ranks) == 2:
        if 3 in ranks.values():
            triple = ranks.most_common(1)[0][0]
            missing = next(rank for rank in ranks if rank != triple) if wild else None
            return [Combination("full_house", size, triple, missing)]
        return [Combination("full_house", size, rank, rank) for rank in sorted(ranks)]

    if max(ranks.values()) == 2:
        missing = next((rank for rank, count in ranks.items() if count == 1), None)
        return [Combination("pair_sequence", size, high, missing)]

    if wild:
        # A straight may extend at either end or contain one internal gap.
        low = min(ranks)
        return [
            Combination("straight", size, max(high, rank), rank)
            for rank in range(2, 15)
            if rank not in ranks and max(high, rank) - min(low, rank) == size - 1
        ]
    flush = "mahjong" not in cards and len({card.split("-")[1] for card in cards}) == 1
    return [Combination("bomb" if flush else "straight", size, high)]
