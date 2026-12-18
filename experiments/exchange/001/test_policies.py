from dataclasses import replace
import unittest

from policies import PreserveBomb, PreservePair, PreserveTriple
from run import POLICIES, exchange_view, summarize
from src.game import Declare, Exchange
from src.observation import legal_actions


class ExchangeTests(unittest.TestCase):
    def view(self, cards):
        return replace(exchange_view(3100000, 0), hand=tuple(cards.split()), declarations=(None,) * 4)

    def test_four_kings_and_low_pair(self):
        v = self.view("2-star 2-jade 3-star 4-sword 6-jade 7-star 8-jade 9-star J-jade Q-star K-star K-jade K-sword K-pagoda")
        self.assertEqual(PreserveBomb(0).exchange(v), Exchange("2-star", "Q-star", "2-jade"))
        self.assertEqual(PreservePair(0).exchange(v), Exchange("3-star", "Q-star", "4-sword"))

    def test_triple_and_support(self):
        v = self.view("2-star 2-sword 2-jade 3-jade 4-star 5-star 7-pagoda 9-star J-jade Q-star K-star phoenix dragon dog")
        self.assertEqual(PreserveTriple(0).exchange(v), Exchange("3-jade", "K-star", "4-star"))
        partner = replace(v, declarations=(None, None, Declare(True), None))
        self.assertEqual(PreserveTriple(0).exchange(partner).partner, "phoenix")
        own = replace(v, declarations=(Declare(False), None, None, None))
        self.assertEqual(PreserveTriple(0).exchange(own).partner, "5-star")

    def test_flush_and_aces(self):
        v = self.view("2-star 3-star 4-star 5-star 6-star 7-jade 8-jade 9-star J-jade Q-star A-star A-jade A-sword A-pagoda")
        self.assertEqual(PreserveBomb(0).exchange(v), Exchange("7-jade", "Q-star", "8-jade"))

    def test_forced_break_is_legal_and_order_independent_of_hidden_info(self):
        v = self.view("2-star 3-star 4-star 5-star 6-star 7-star 8-star 9-star 10-star J-star Q-star K-star A-star dragon")
        actions = legal_actions(v)
        for bot in POLICIES:
            choice = bot(0).exchange(v)
            self.assertIn(choice, actions)
            self.assertEqual(choice, bot(1).exchange(replace(v, hand_sizes=(14, 1, 2, 3))))

    def test_team_sign_and_unchanged_deals(self):
        rows = {1: {"GrandBot": [1, (100, 0)], "new": [2, (0, 100)]}}
        stats = summarize(rows, "new", 4)
        self.assertEqual((stats["changed"], stats["mean"]), (1, 50))
