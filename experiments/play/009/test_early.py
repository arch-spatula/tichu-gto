import unittest
from dataclasses import replace

from early import EarlyBot
from src.block import BlockBot
from src.game import Decline, GameState, Phase
from src.observation import legal_actions, observe


class EarlyTests(unittest.TestCase):
    def test_only_interrupt_opponents(self):
        lead = replace(observe(GameState.deal(1), 0), phase=Phase.TURN, hand=("5-star",))
        play = BlockBot(0).choose(lead, legal_actions(lead))
        hand = tuple("7-star 7-jade 7-sword 7-pagoda 2-star".split())
        for winner in (1, 2, 3):
            view = replace(lead, phase=Phase.INTERRUPT, trick=((winner, play),),
                           hand=hand, hand_sizes=(5, 3, 3, 3))
            actions = legal_actions(view)
            self.assertEqual(BlockBot(0).choose(view, actions), Decline())
            self.assertEqual(EarlyBot(0).choose(view, actions) == Decline(), winner == 2)
