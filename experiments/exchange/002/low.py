from src.baseline import _value
from src.game import Exchange
from src.grand_eval import GrandBot
from src.observation import _bombs


class KeepSingle(GrandBot):
    copies = (1,)

    def exchange(self, view):
        old = super().exchange(view)
        low = _value(old.right)
        if low > 4 or sum(_value(c) == low for c in view.hand) not in self.copies:
            return old
        bombs = {c for group in _bombs(view.hand) for c in group}
        options = sorted((c for c in view.hand if c != old.partner and c not in bombs
                          and low < _value(c) <= low + 3), key=_value)
        if len(options) < 2:
            return old
        return Exchange(options[0], old.partner, options[1])


class KeepMultiple(KeepSingle):
    copies = (2, 3)


class KeepLow(KeepSingle):
    copies = (1, 2, 3)
