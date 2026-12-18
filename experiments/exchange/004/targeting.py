from dataclasses import replace

from src.exchange_candidate import ExchangeBot


def target(view):
    left, right = (view.seat - 1) % 4, (view.seat + 1) % 4
    for grand in (True, False):
        for seat in (left, right):
            declaration = view.declarations[seat]
            if declaration and declaration.grand == grand:
                return seat
    return None


class Direct(ExchangeBot):
    own_clear = grand_only = indirect = False

    def exchange(self, view):
        action = super().exchange(view)
        if "dog" not in view.hand:
            return action
        seat = target(view)
        if seat is None or (self.grand_only and not view.declarations[seat].grand):
            return action
        if self.own_clear and (view.declarations[view.seat] or view.declarations[(view.seat + 2) % 4]):
            return action
        right = seat == (view.seat + 1) % 4
        dest = "right" if right != self.indirect else "left"
        incoming = getattr(action, dest)
        if incoming == "dog":
            return action
        changes = {dest: "dog"}
        for side in ("partner", "left"):
            if getattr(action, side) == "dog":
                changes[side] = incoming
        return replace(action, **changes)


class OwnClear(Direct):
    own_clear = True


class GrandOnly(Direct):
    grand_only = True


class Indirect(Direct):
    indirect = True
