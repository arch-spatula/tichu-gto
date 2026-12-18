"""High single leads against one-card opponents, play study 004."""

from src.baseline import _value
from src.game import Phase, Play
from src.targeting import TargetingBot


class BlockBot(TargetingBot):
    def play(self, view, actions):
        choice = super().play(view, actions)
        if (view.trick or view.phase == Phase.INTERRUPT or "mahjong" in view.hand
                or not isinstance(choice, Play) or len(choice.cards) != 1
                or len(view.hand) == 1 or not 2 <= _value(choice.cards[0]) <= 14
                or 1 not in (view.hand_sizes[view.seat - 1], view.hand_sizes[(view.seat + 1) % 4])):
            return choice
        return max((a for a in actions if isinstance(a, Play) and len(a.cards) == 1
                    and _value(choice.cards[0]) < _value(a.cards[0]) <= 14),
                   key=lambda a: _value(a.cards[0]), default=choice)
