from src.block import BlockBot
from src.baseline import _value
from src.game import Phase, Play


class SupportBot(BlockBot):
    def play(self, view, actions):
        choice = super().play(view, actions)
        partner = (view.seat + 2) % 4
        if (view.phase != Phase.TURN or view.trick or view.finish_order
                or not view.declarations[partner] or "mahjong" in view.hand
                or not isinstance(choice, Play) or len(choice.cards) == len(view.hand)
                or len(choice.cards) == 1 or choice.combination.kind == "bomb"):
            return choice
        return min((a for a in actions if isinstance(a, Play) and len(a.cards) == 1
                    and 2 <= _value(a.cards[0]) <= 6),
                   key=lambda a: _value(a.cards[0]), default=choice)
