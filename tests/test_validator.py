import unittest

from src.generator import generate_hand
from src.validator import is_valid_combination, is_valid_partition


class CombinationTests(unittest.TestCase):
    def test_valid_combinations(self):
        for case in (
            "A-star", "mahjong", "dog", "dragon", "phoenix",
            "3-star 3-jade",
            "3-star 3-jade 3-sword",
            "3-star 3-jade 3-sword 3-pagoda",
            "3-star 3-jade 3-sword 5-jade 5-star",
            "A-star K-jade A-jade K-star",
            "10-jade J-star Q-star K-sword A-pagoda",
            "2-star 3-star 4-star 5-star 6-star 7-star",
            "mahjong 2-star 3-star 4-star 5-star",
            "phoenix 2-star",
            "phoenix A-jade A-star",
            "phoenix 3-star 3-jade 4-star",
            "phoenix 3-star 3-jade 5-star 5-jade",
            "phoenix 3-star 3-jade 3-sword 5-jade",
            "2-star 3-star phoenix 5-star 6-star",
            "mahjong 2-star phoenix 4-jade 5-star",
        ):
            with self.subTest(case=case):
                self.assertTrue(is_valid_combination(case.split()))

    def test_invalid_combinations(self):
        for case in (
            "", "joker", "2-star 2-star", "2-star 3-star",
            "dragon phoenix", "dog 2-jade", "mahjong phoenix",
            "phoenix phoenix", "3-star 3-jade 3-sword phoenix",
            "3-star 3-jade 5-star 5-jade",
            "3-star 3-jade 5-star phoenix",
            "3-star 3-jade 3-sword 4-star 5-star",
            "2-star 3-star 4-star 5-star",
            "A-star 2-star 3-star 4-star 5-star",
            "2-star 3-star 4-star 5-star 7-star",
            "2-star 3-star 4-star 7-star phoenix",
            "mahjong 2-star 3-star 4-star 4-jade",
            "mahjong 2-star 2-jade phoenix",
            "2-star 3-star 4-star 5-star 6-star 7-star 8-star 9-star 10-star J-star Q-star K-star A-star phoenix",
        ):
            with self.subTest(case=case):
                self.assertFalse(is_valid_combination(case.split()))


class PartitionTests(unittest.TestCase):
    def test_documented_example(self):
        straight = "mahjong 2-star 3-star 4-star phoenix".split()
        pairs = "6-jade 6-star 7-jade 7-star 8-jade 8-star 9-jade 9-star".split()
        hand = straight + pairs + ["dragon"]
        self.assertTrue(is_valid_partition(hand, [["dragon"], pairs, straight]))
        self.assertFalse(is_valid_partition(hand, [straight, pairs + ["dragon"]]))

    def test_exact_card_usage(self):
        hand = generate_hand(42)
        singles = [[card] for card in hand]
        self.assertTrue(is_valid_partition(hand, singles))
        self.assertFalse(is_valid_partition(hand, singles[:-1]))
        self.assertFalse(is_valid_partition(hand, singles[:-1] + [singles[0]]))
        self.assertFalse(is_valid_partition(hand, singles + [[]]))
        self.assertFalse(is_valid_partition(hand[:-1], singles[:-1]))
        duplicate = hand[:-1] + [hand[0]]
        self.assertFalse(is_valid_partition(duplicate, [[card] for card in duplicate]))
