from src.strategy import candidate as partition


def call_grand(hand: tuple[str, ...]) -> bool:
    aces = sum(card.startswith("A-") for card in hand)
    return ("dragon" in hand and "phoenix" in hand
            and aces >= 2 and not (aces == 2 and "dog" in hand)
            and len(partition(list(hand))) <= 4)
