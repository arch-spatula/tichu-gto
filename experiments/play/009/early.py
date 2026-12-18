from src.block import BlockBot
from src.game import Decline, Phase, Play


class EarlyBot(BlockBot):
    def play(self, view, actions):
        choice = super().play(view, actions)
        if (view.phase == Phase.INTERRUPT and isinstance(choice, Decline)
                and view.trick and view.trick[-1][0] % 2 != view.seat % 2):
            return min((a for a in actions if isinstance(a, Play)),
                       key=lambda a: (len(a.cards), a.combination.value), default=choice)
        return choice
