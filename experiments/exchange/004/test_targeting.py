import unittest
from dataclasses import replace

from experiment import BOTS, metrics
from targeting import Direct, GrandOnly, Indirect, OwnClear, target
from src.exchange_candidate import ExchangeBot
from src.game import Declare, GameState, Phase
from src.observation import legal_actions, observe


class TargetTests(unittest.TestCase):
    def view(self, left=None, right=None, own=None, partner=None, seat=0):
        hand = tuple("dog mahjong dragon phoenix 2-star 3-star 4-star 5-star 6-jade 7-star 8-star 9-star 10-star A-star".split())
        declarations = (own, right, partner, left)
        return replace(observe(GameState.deal(1), seat), hand=hand, phase=Phase.EXCHANGE,
                       declarations=declarations[-seat:] + declarations[:-seat])

    def test_target_and_direction(self):
        for seat in range(4):
            v = self.view(Declare(False), Declare(True), seat=seat)
            self.assertEqual(target(v), (seat + 1) % 4)
            self.assertEqual(Direct(0).exchange(v).right, "dog")
            self.assertEqual(Indirect(0).exchange(v).left, "dog")
            tie = self.view(Declare(True), Declare(True), seat=seat)
            self.assertEqual(target(tie), (seat - 1) % 4)

    def test_swap_and_own_priority(self):
        for own, partner in ((None, None), (Declare(False), None), (None, Declare(True))):
            v = self.view(right=Declare(False), own=own, partner=partner)
            old = ExchangeBot(0).exchange(v)
            direct = Direct(0).exchange(v)
            self.assertEqual(direct.right, "dog")
            self.assertEqual(GrandOnly(0).exchange(v), old)
            self.assertEqual(OwnClear(0).exchange(v), old if own or partner else direct)
            if own:
                self.assertEqual(direct.partner, old.right)
            if partner:
                self.assertEqual(direct.partner, old.partner)
            for bot in BOTS.values():
                self.assertIn(bot(0).exchange(v), legal_actions(v))

    def test_no_change(self):
        v = self.view(right=Declare(True))
        for view in (self.view(), replace(v, hand=v.hand[1:] + ("K-jade",))):
            for bot in BOTS.values():
                self.assertEqual(bot(0).exchange(view), ExchangeBot(0).exchange(view))

    def test_unchanged_deals_and_unranked(self):
        a = dict(cards=["2-star", "A-star", "dog"], scores=[100, 0], rank=1, double=False, wish=2)
        b = dict(cards=["dog", "A-star", "2-star"], scores=[0, 200], rank=None, double=True, wish=None)
        result = metrics({1: dict(kind="small", A=a, B=b)}, "B", 3)
        self.assertEqual(result["mean"], 100)
        self.assertEqual(result["small"]["B"]["unranked"], 1)
        self.assertIsNone(result["small"]["B"]["mean_rank"])
