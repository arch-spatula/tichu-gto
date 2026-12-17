from collections import Counter

from src.generator import DECK, RANKS

_RANK = {rank: value for value, rank in enumerate(RANKS, start=2)}
_CARDS = frozenset(DECK)


def is_valid_combination(cards: list[str]) -> bool:
    """Check one independent lead, including bombs."""
    size = len(cards)
    if not cards or len(set(cards)) != size or not _CARDS.issuperset(cards):
        return False
    if size == 1:
        return True
    if "dog" in cards or "dragon" in cards:
        return False

    counts = Counter(
        1 if card == "mahjong" else _RANK[card.split("-")[0]]
        for card in cards if card != "phoenix"
    )
    span = max(counts) - min(counts) + 1
    phoenix = "phoenix" in cards

    # Only the Mahjong can supply rank 1. The Phoenix can fill one gap.
    max_length = 14 if "mahjong" in cards else 13
    if 5 <= size <= max_length and len(counts) == size - phoenix and span <= size:
        return True
    if "mahjong" in cards:
        return False

    if len(counts) == 1:
        return size <= 3 or (size == 4 and not phoenix)

    if size == 5:
        groups = sorted(counts.values())
        return groups in ([1, 3], [2, 2]) if phoenix else groups == [2, 3]

    # Consecutive pairs can have one missing card covered by the Phoenix.
    return size == 2 * len(counts) and span == len(counts) and max(counts.values()) == 2


def is_valid_partition(hand: list[str], plays: list[list[str]]) -> bool:
    """Check that the plays use each of the 14 distinct cards exactly once."""
    return (
        len(hand) == len(set(hand)) == 14
        and all(is_valid_combination(play) for play in plays)
        and Counter(card for play in plays for card in play) == Counter(hand)
    )
