import unittest
from dataclasses import replace

from support import SupportBot
from src.block import BlockBot
from src.game import Declare, GameState, Phase
from src.observation import legal_actions, observe


class SupportTests(unittest.TestCase):
    def test_only_before_first_finish_with_partner_call(self):
        view = replace(observe(GameState.deal(1), 0), phase=Phase.TURN,
                       hand=("3-star", "8-star", "8-jade"),
                       declarations=(None, None, Declare(False), None))
        self.assertEqual(SupportBot(0).choose(view, legal_actions(view)).cards, ("3-star",))
        for fixed in (replace(view, finish_order=(3,)), replace(view, declarations=(None,) * 4)):
            actions = legal_actions(fixed)
            self.assertEqual(SupportBot(0).choose(fixed, actions),
                             BlockBot(0).choose(fixed, actions))
