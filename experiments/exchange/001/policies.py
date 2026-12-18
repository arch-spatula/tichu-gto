from collections import Counter

from src.baseline import _value
from src.combination import classify
from src.game import Exchange
from src.grand_eval import GrandBot
from src.observation import _bombs
from src.strategy import candidate as partition


class PreserveBomb(GrandBot):
    triple = pair = run = 0

    def exchange(self, view):
        cards = sorted(view.hand, key=_value)
        ordinary = [c for c in cards if 2 <= _value(c) <= 14]
        bombs = {c for group in _bombs(view.hand) for c in group}
        counts = Counter(map(_value, ordinary))
        runs = set()
        if self.run:
            for group in partition(cards):
                if classify(group)[0].kind in ("straight", "pair_sequence"):
                    runs.update(group)

        def take(direction):
            def cost(card):
                value = _value(card)
                penalty = {2: self.pair, 3: self.triple}.get(counts[value], 0)
                return card in bombs, direction * value + penalty + self.run * (card in runs)

            choices = ordinary if direction == 1 else reversed(ordinary)
            chosen = min(choices, key=cost)
            ordinary.remove(chosen)
            return chosen

        right, left = take(1), take(1)
        if view.declarations[view.seat]:
            partner = take(1)
        elif view.declarations[(view.seat + 2) % 4] and cards[-1] in ("dragon", "phoenix"):
            partner = cards[-1]
        else:
            partner = take(-1)
        return Exchange(right, partner, left)


class PreserveTriple(PreserveBomb):
    triple = 5


class PreservePair(PreserveTriple):
    pair = 3


class PreserveRun(PreservePair):
    run = 2
