import unittest
from dataclasses import replace

from src.block import BlockBot
from src.game import GameState, Phase
from src.observation import legal_actions, observe
from src.targeting import TargetingBot


class BlockTests(unittest.TestCase):
    def setUp(self):
        self.view = replace(observe(GameState.deal(1), 0), phase=Phase.TURN,
                            hand=("3-star", "9-star", "K-star"), hand_sizes=(3, 1, 2, 3))

    def test_high_lead_only_against_opponent_with_one_card(self):
        for other in range(1, 4):
            sizes = [3] * 4
            sizes[other] = 1
            view = replace(self.view, hand_sizes=tuple(sizes))
            chosen = BlockBot(0).choose(view, legal_actions(view))
            self.assertEqual(chosen.cards, ("3-star",) if other == 2 else ("K-star",))

    def test_preserves_wish_pair_finish_and_response(self):
        lead = TargetingBot(0).choose(self.view, legal_actions(self.view))
        for view in (replace(self.view, wish=9),
                     replace(self.view, hand=("3-star", "3-jade", "K-star")),
                     replace(self.view, hand=("3-star", "3-jade")),
                     replace(self.view, trick=((3, lead),))):
            actions = legal_actions(view)
            self.assertEqual(BlockBot(0).choose(view, actions),
                             TargetingBot(0).choose(view, actions))
