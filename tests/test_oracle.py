import unittest

from src.generator import DECK, RANKS, generate_hand
from src.oracle import minimum_plays
from src.validator import is_valid_combination


def exhaustive_minimum(hand):
    """Enumerate all set partitions, including those with illegal partial groups."""
    groups = []

    def search(index):
        if index == len(hand):
            return len(groups) if all(map(is_valid_combination, groups)) else len(hand) + 1

        best = len(hand) + 1
        for group in groups:
            group.append(hand[index])
            best = min(best, search(index + 1))
            group.pop()
        groups.append([hand[index]])
        best = min(best, search(index + 1))
        groups.pop()
        return best

    return search(0)


class OracleTests(unittest.TestCase):
    def test_known_minima(self):
        cases = [
            ([], 0),
            (["dog", "dragon", "mahjong", "phoenix"], 4),
            (["mahjong"] + [f"{rank}-star" for rank in RANKS], 1),
            ("3-star 3-jade 3-sword 3-pagoda".split(), 1),
            ("2-star 2-jade 4-star 4-jade phoenix".split(), 1),
            ("mahjong 2-star 3-star 4-star phoenix 6-jade 6-star 7-jade "
             "7-star 8-jade 8-star 9-jade 9-star dragon".split(), 3),
        ]
        for hand, expected in cases:
            with self.subTest(hand=hand):
                self.assertEqual(minimum_plays(hand), expected)

    def test_matches_exhaustive_partitions(self):
        hands = [generate_hand(seed)[:7] for seed in range(10)]
        hands.append("2-star 2-jade 3-star 3-jade 4-star 5-star 6-star phoenix".split())
        for hand in hands:
            with self.subTest(hand=hand):
                expected = exhaustive_minimum(hand)
                self.assertEqual(minimum_plays(hand), expected)
                self.assertEqual(minimum_plays(hand[::-1]), expected)

    def test_invalid_hands(self):
        for hand in (["joker"], ["dog", "dog"], list(DECK[:15])):
            with self.subTest(hand=hand), self.assertRaises(ValueError):
                minimum_plays(hand)
