import unittest
from dataclasses import replace

from preserve import PreserveBot
from src.block import BlockBot
from src.game import GameState, Pass, Phase
from src.observation import legal_actions, observe


class PreserveTests(unittest.TestCase):
    def test_response_and_wish(self):
        lead = replace(observe(GameState.deal(1), 0), phase=Phase.TURN, hand=("5-star",))
        play = BlockBot(0).choose(lead, legal_actions(lead))
        for bomb in ("7-star 7-jade 7-sword 7-pagoda", "7-star 8-star 9-star 10-star J-star"):
            hand = tuple(bomb.split()) + ("2-jade",)
            view = replace(lead, trick=((3, play),), hand=hand, hand_sizes=(len(hand), 3, 3, 3))
            self.assertEqual(PreserveBot(0).choose(view, legal_actions(view)), Pass())
            forced = replace(view, wish=7)
            actions = legal_actions(forced)
            self.assertEqual(PreserveBot(0).choose(forced, actions), BlockBot(0).choose(forced, actions))
            finish = replace(view, hand=hand[:-1])
            self.assertEqual(PreserveBot(0).choose(finish, legal_actions(finish)).cards, finish.hand)
