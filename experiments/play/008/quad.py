from src.block import BlockBot
from src.game import Pass, Play
from src.observation import _bombs


class QuadBot(BlockBot):
    def play(self, view, actions):
        choice = super().play(view, actions)
        if (not isinstance(choice, Play) or choice.combination.kind == "bomb"
                or len(choice.cards) == len(view.hand)):
            return choice
        protected = {c for bomb in _bombs(view.hand) if len(bomb) == 4 for c in bomb}
        if protected.isdisjoint(choice.cards):
            return choice
        safe = tuple(a for a in actions if isinstance(a, Play)
                     and protected.isdisjoint(a.cards))
        if safe:
            return super().play(view, safe)
        return Pass() if Pass() in actions else choice
