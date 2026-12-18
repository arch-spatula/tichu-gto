"""Opponent-aware exchange validated in exchange research 004."""

from dataclasses import replace

from src.exchange_candidate import ExchangeBot


class TargetingBot(ExchangeBot):
    def exchange(self, view):
        action = super().exchange(view)
        if "dog" not in view.hand:
            return action
        left = view.declarations[(view.seat - 1) % 4]
        right = view.declarations[(view.seat + 1) % 4]
        if not left and not right:
            return action
        # Prefer Grand over Small and left over right on ties.
        if right and (not left or (right.grand and not left.grand)):
            if action.left == "dog":
                return replace(action, left=action.right, right="dog")
            if action.partner == "dog":
                return replace(action, partner=action.right, right="dog")
            return replace(action, right="dog")
        if action.partner == "dog":
            return replace(action, partner=action.left, left="dog")
        return replace(action, left="dog")
