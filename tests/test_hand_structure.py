import unittest

from src.generator import generate_hand
from src.hand_structure import structure
from src.oracle import minimum_plays


class HandStructureTests(unittest.TestCase):
    def test_four_kind_tradeoff_and_overlapping_flush(self):
        hand = "2-star 2-jade 2-sword 2-pagoda 3-star 4-star 5-star 6-jade".split()
        f = structure(hand)
        self.assertEqual((f["pairs"], f["triples"], f["four_kind"]), (1, 1, 2))
        self.assertEqual((f["minimum_plays"], f["optimal_partitions"]), (2, 4))
        self.assertEqual((f["preserved_plays"], f["bomb_cost"]), (5, 3))
        hand[-1] = "6-star"
        f = structure(hand)
        self.assertEqual((f["bombs"], f["straight_flush"], f["bomb_cost"]), (1, 5, 0))

    def test_disjoint_and_nested_bombs(self):
        f = structure("2-star 2-jade 2-sword 2-pagoda 3-star 3-jade 3-sword 3-pagoda".split())
        self.assertEqual((f["bombs"], f["four_kind"], f["pair_run"]), (2, 3, 2))
        f = structure([f"{n}-star" for n in range(2, 10)])
        self.assertEqual((f["bombs"], f["straight_flush"], f["straight"]), (1, 8, 0))

    def test_wild_interpretations_and_singles(self):
        f = structure("2-star 2-sword 3-star 3-jade phoenix 7-star J-star A-jade".split())
        self.assertEqual((f["full_house"], f["optimal_partitions"]), (3, 4))
        self.assertEqual((f["isolated"], f["low_isolated"], f["phoenix_saving"]), (3, 0, 1))
        f = structure("mahjong 2-star 3-star 4-star phoenix 9-star K-star dog".split())
        self.assertEqual((f["straight_low"], f["straight_high"]), (1, 5))
        self.assertEqual(f["low_isolated"], 3)

    def test_independent_minimum_and_order(self):
        for seed in range(100):
            hand = generate_hand(seed)[:8]
            f = structure(hand)
            self.assertEqual(f["minimum_plays"], minimum_plays(hand))
            self.assertEqual(f, structure(hand[::-1]))
            self.assertGreaterEqual(f["bomb_cost"], 0)
