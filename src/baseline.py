"""Deterministic, observation-only baseline for four-player Tichu."""

from src.game import Action, Declare, Decline, Exchange, Pass, Phase, Play
from src.generator import RANKS
from src.observation import Observation
from src.strategy import candidate as partition


def _value(card):
    special = {"dog": 0, "mahjong": 1, "dragon": 15, "phoenix": 16}
    if card in special:
        return special[card]
    return RANKS.index(card.split("-")[0]) + 2


class BaselineBot:
    def __init__(self, seed: int):
        # The runner supplies a seat seed. This policy has no random choices.
        pass

    def choose(self, view: Observation, actions: tuple[Action, ...]) -> Action:
        if len(actions) == 1:
            return actions[0]
        if view.phase in (Phase.GRAND, Phase.SMALL):
            return self.declare(view)
        if view.phase == Phase.EXCHANGE:
            return self.exchange(view)
        if view.phase == Phase.GIVE_DRAGON:
            return max(actions, key=lambda a: view.hand_sizes[a.recipient])
        return self.play(view, actions)

    def declare(self, view):
        if view.finish_order or view.declarations[(view.seat + 2) % 4]:
            return Decline()
        strong = sum(_value(card) >= 14 for card in view.hand)
        if view.phase == Phase.GRAND:
            return Declare(True) if strong >= 3 else Decline()
        if strong >= 2 and len(partition(list(view.hand))) <= 5:
            return Declare(False)
        return Decline()

    def exchange(self, view):
        cards = sorted(view.hand, key=_value)
        # Keep the lead and avoid giving the Dog to an opponent.
        ordinary = [c for c in cards if 2 <= _value(c) <= 14]
        right, left = ordinary[:2]
        if view.declarations[view.seat]:
            partner = ordinary[2]
        elif view.declarations[(view.seat + 2) % 4]:
            partner = cards[-1]
        else:
            partner = ordinary[-1]
        return Exchange(right, partner, left)

    def play(self, view, actions):
        plays = [a for a in actions if isinstance(a, Play)]
        stop = Decline() if view.phase == Phase.INTERRUPT else Pass()
        partner = (view.seat + 2) % 4
        if view.trick:
            winner = view.trick[-1][0]
            if winner == partner and view.declarations[partner] and not view.finish_order and stop in actions:
                return stop

        for action in plays:
            if len(action.cards) == len(view.hand):
                return action

        if view.trick and stop in actions:
            if winner in (partner, view.seat):
                return stop
            ordinary = [p for p in plays if p.combination.kind != "bomb"]
            if ordinary:
                plays = ordinary
            elif view.hand_sizes[winner] != 1:
                return stop

        groups = {frozenset(group) for group in partition(list(view.hand))}
        # Preserve a minimum partition where possible, then spend the weakest high card.
        def priority(action):
            combo = action.combination
            return (frozenset(action.cards) not in groups, combo.kind == "bomb",
                    -len(action.cards), combo.value)

        choice = min(plays, key=priority)
        if "mahjong" in choice.cards and view.sent:
            rank = _value(view.sent.right)
            for action in plays:
                if action.cards == choice.cards and action.combination == choice.combination and action.wish == rank:
                    return action
        return choice
