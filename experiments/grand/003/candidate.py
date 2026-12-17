from src.strategy import candidate as partition


def call_grand(hand: tuple[str, ...]) -> bool:
    strong = sum(c in ("dragon", "phoenix") or c.startswith("A-") for c in hand)
    if strong < 2:
        return False
    limit = 3 if strong == 2 else 4
    return len(partition(list(hand))) <= limit
