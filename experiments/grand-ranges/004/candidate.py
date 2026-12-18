from src.strategy import candidate as partition


def call_grand(hand: tuple[str, ...]) -> bool:
    return ("dragon" in hand and "phoenix" in hand
            and sum(card.startswith("A-") for card in hand) >= 2
            and len(partition(list(hand))) <= 4)
