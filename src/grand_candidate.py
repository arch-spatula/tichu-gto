"""Working policy, reset to BaselineBot after an unsuccessful research cycle."""


def call_grand(hand: tuple[str, ...]) -> bool:
    strong = sum(c in ("dragon", "phoenix") or c.startswith("A-") for c in hand)
    return strong >= 3
