from dataclasses import replace

from src.baseline import _value
from src.grand_eval import GrandBot
from src.observation import _bombs


class KeepMiddle(GrandBot):
    def exchange(self, view):
        old = super().exchange(view)
        low = _value(old.right)
        if "mahjong" in view.hand or low not in (3, 4) or _value(old.left) == low:
            return old
        protected = {c for group in _bombs(view.hand) for c in group}
        options = sorted((c for c in view.hand if c != old.partner and c not in protected
                          and low < _value(c) <= low + 3), key=_value)
        if len(options) < 2:
            return old
        return replace(old, right=options[0], left=options[1])


class DogPartner(GrandBot):
    destination = "partner"

    def exchange(self, view):
        old = super().exchange(view)
        if "dog" not in view.hand or view.declarations[(view.seat + 2) % 4]:
            return old
        if view.declarations[view.seat] and self.destination != "left":
            return replace(old, partner="dog")
        if self.destination != "partner":
            return replace(old, left="dog")
        return old


class DogLeft(DogPartner):
    destination = "left"


class DogByDeclaration(DogPartner):
    destination = "conditional"
