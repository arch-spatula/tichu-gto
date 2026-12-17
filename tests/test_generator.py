import unittest

from src.generator import DECK, generate_hand


class GeneratorTests(unittest.TestCase):
    def test_deck_contains_all_56_cards_once(self):
        expected = {
            f"{rank}-{suit}"
            for rank in [*range(2, 11), "J", "Q", "K", "A"]
            for suit in ("jade", "sword", "pagoda", "star")
        }
        expected.update(("dragon", "dog", "mahjong", "phoenix"))
        self.assertCountEqual(DECK, expected)

    def test_seed_replays_hand(self):
        hand = generate_hand(42)
        self.assertNotEqual(hand, generate_hand(43))
        self.assertEqual(hand, generate_hand(42))

    def test_hands_have_no_duplicates_and_cover_the_deck(self):
        seen = set()
        for seed in range(100):
            hand = generate_hand(seed)
            self.assertEqual(len(hand), 14)
            self.assertEqual(len(set(hand)), 14)
            seen.update(hand)
        self.assertEqual(seen, set(DECK))
