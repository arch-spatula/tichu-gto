import unittest
from dataclasses import replace

from response import ResponseBot
from src.block import BlockBot
from src.game import GameState, Phase
from src.observation import legal_actions, observe


class ResponseTests(unittest.TestCase):
    def test_response_when_either_opponent_has_one_card(self):
        lead = replace(observe(GameState.deal(1), 0), phase=Phase.TURN, hand=("3-star",))
        play = BlockBot(0).choose(lead, legal_actions(lead))
        for short in range(1, 4):
            sizes = [3] * 4
            sizes[short] = 1
            view = replace(lead, trick=((3, play),), hand=("5-star", "9-star", "K-star"),
                           hand_sizes=tuple(sizes))
            choice = ResponseBot(0).choose(view, legal_actions(view))
            self.assertEqual(choice.cards, ("5-star",) if short == 2 else ("K-star",))
            for fixed in (replace(view, wish=9), replace(view, trick=((2, play),)),
                          replace(view, trick=())):
                actions = legal_actions(fixed)
                self.assertEqual(ResponseBot(0).choose(fixed, actions),
                                 BlockBot(0).choose(fixed, actions))
