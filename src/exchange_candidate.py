"""Exchange policy validated against GrandBot in exchange study 003."""

from dataclasses import replace

from src.grand_eval import GrandBot


class ExchangeBot(GrandBot):
    def exchange(self, view):
        choice = super().exchange(view)
        if "dog" not in view.hand or view.declarations[(view.seat + 2) % 4]:
            return choice
        if view.declarations[view.seat]:
            return replace(choice, partner="dog")
        return replace(choice, left="dog")
