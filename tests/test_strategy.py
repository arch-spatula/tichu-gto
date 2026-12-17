import unittest

from src.generator import RANKS, generate_hand
from src.strategy import greedy, single
from src.validator import is_valid_partition


class StrategyTests(unittest.TestCase):
    def test_baselines_partition_generated_hands(self):
        for seed in range(10):
            with self.subTest(seed=seed):
                hand = generate_hand(seed)
                original = hand.copy()
                singles = single(hand)
                self.assertEqual(len(singles), 14)
                self.assertTrue(is_valid_partition(original, singles))
                self.assertTrue(is_valid_partition(original, greedy(hand)))
                self.assertEqual(hand, original)

    def test_greedy_uses_whole_straight(self):
        hand = ["mahjong"] + [f"{rank}-star" for rank in RANKS]
        self.assertEqual(greedy(hand), [hand])

    def test_greedy_longest_first_then_input_order(self):
        pairs = "6-jade 6-star 7-jade 7-star 8-jade 8-star".split()
        first = ["Q-star", "Q-jade"]
        second = ["2-star", "2-jade"]
        hand = first + second + pairs + ["dog", "dragon", "mahjong", "A-star"]
        self.assertEqual(greedy(hand), [pairs, first, second] + single(hand[-4:]))

    def test_greedy_uses_phoenix_in_straight(self):
        straight = "mahjong 2-star 3-jade 4-star phoenix".split()
        hand = straight + "7-star 7-jade 9-star 9-jade J-star K-star A-star dog dragon".split()
        plays = greedy(hand)
        self.assertEqual(plays[0], straight)
        self.assertTrue(is_valid_partition(hand, plays))
