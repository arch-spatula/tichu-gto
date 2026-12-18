import unittest
from dataclasses import replace
from itertools import product

from src.exchange_candidate import ExchangeBot
from src.game import Declare, GameState, Phase
from src.observation import legal_actions, observe
from src.targeting import TargetingBot


class TargetingTests(unittest.TestCase):
    def test_declarations_and_receivers(self):
        hand = tuple("dog mahjong dragon phoenix 2-star 3-star 4-star 5-star 6-jade 7-star 8-star 9-star 10-star A-star".split())
        for seat in range(4):
            view = replace(observe(GameState.deal(1), seat), phase=Phase.EXCHANGE, hand=hand)
            actions = legal_actions(view)
            for calls in product((None, Declare(False), Declare(True)), repeat=4):
                current = replace(view, declarations=calls)
                actual = TargetingBot(0).choose(current, actions)
                self.assertIn(actual, actions)
                old = ExchangeBot(0).exchange(current)
                left, right = calls[seat - 1], calls[(seat + 1) % 4]
                if not left and not right:
                    self.assertEqual(actual, old)
                elif left and (left.grand or not right or not right.grand):
                    self.assertEqual(actual.left, "dog")
                    self.assertEqual(actual.right, old.right)
                else:
                    self.assertEqual(actual.right, "dog")
                    if old.left == "dog":
                        self.assertEqual(actual.left, old.right)
                    if old.partner == "dog":
                        self.assertEqual(actual.partner, old.right)

    def test_no_dog_keeps_exchange(self):
        view = replace(observe(GameState.deal(2), 0), phase=Phase.EXCHANGE,
                       hand=tuple("2-star 3-star 4-jade 5-star 6-star 7-star 8-star 9-star 10-star J-star Q-star K-star A-star phoenix".split()),
                       declarations=(None, Declare(True), None, None))
        self.assertEqual(TargetingBot(0).exchange(view), ExchangeBot(0).exchange(view))
