import unittest
from dataclasses import replace

from quad import QuadBot
from src.block import BlockBot
from src.game import GameState, Pass, Phase
from src.observation import legal_actions, observe


class QuadTests(unittest.TestCase):
    def setUp(self):
        lead = replace(observe(GameState.deal(1), 0), phase=Phase.TURN, hand=("5-star",))
        play = BlockBot(0).choose(lead, legal_actions(lead))
        self.quad = tuple("7-star 7-jade 7-sword 7-pagoda".split())
        self.view = replace(lead, trick=((3, play),), hand=self.quad + ("2-jade",),
                            hand_sizes=(5, 3, 3, 3))

    def test_pass_or_alternative(self):
        self.assertEqual(QuadBot(0).choose(self.view, legal_actions(self.view)), Pass())
        view = replace(self.view, hand=self.quad + ("K-jade",))
        self.assertEqual(QuadBot(0).choose(view, legal_actions(view)).cards, ("K-jade",))

    def test_force_finish_and_straight_flush(self):
        flush = tuple("7-star 8-star 9-star 10-star J-star 2-jade".split())
        for view in (replace(self.view, wish=7), replace(self.view, hand=self.quad),
                     replace(self.view, hand=flush)):
            actions = legal_actions(view)
            self.assertEqual(QuadBot(0).choose(view, actions), BlockBot(0).choose(view, actions))
