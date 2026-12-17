from src.strategy import candidate as partition


def call_grand(hand: tuple[str, ...]) -> bool:
    strong = sum(c in ("dragon", "phoenix") or c.startswith("A-") for c in hand)
    return strong >= 2 and len(partition(list(hand))) <= 4
