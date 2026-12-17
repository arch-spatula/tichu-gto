from random import Random

RANKS = ("2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A")
SUITS = ("jade", "sword", "pagoda", "star")
SPECIALS = ("dragon", "dog", "mahjong", "phoenix")
DECK = tuple(f"{rank}-{suit}" for rank in RANKS for suit in SUITS) + SPECIALS


def generate_hand(seed: int) -> list[str]:
    """Draw a reproducible 14-card hand without replacement."""
    return Random(seed).sample(DECK, 14)
