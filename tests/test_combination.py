import unittest

from src.combination import Combination, classify


class CombinationTests(unittest.TestCase):
    def test_c01_pair_sequence_length_and_bomb(self):
        previous, = classify("3-star 3-jade 4-star 4-jade".split())
        self.assertEqual(previous, Combination("pair_sequence", 4, 4))
        pairs = "4-sword 4-pagoda 5-star 5-jade".split()
        self.assertTrue(classify(pairs, previous))
        self.assertFalse(classify(pairs + ["6-jade", "6-star"], previous))
        self.assertTrue(classify("4-star 4-jade 4-sword 4-pagoda".split(), previous))

    def test_normal_responses_require_same_kind_and_higher_value(self):
        pair, = classify(["3-star", "3-jade"])
        self.assertEqual(pair, Combination("pair", 2, 3))
        self.assertFalse(classify(["3-pagoda", "3-sword"], pair))
        self.assertTrue(classify(["4-star", "4-jade"], pair))
        triple, = classify("5-star 5-jade 5-sword".split())
        self.assertEqual(triple, Combination("triple", 3, 5))
        self.assertFalse(triple.beats(pair))
        straight, = classify("2-star 3-jade 4-star 5-star 6-star".split())
        self.assertFalse(classify("7-star 7-jade 7-sword A-jade A-star".split(), straight))

    def test_c02_full_house_compares_triples(self):
        previous, = classify("7-star 7-jade 7-sword A-jade A-star".split())
        cards = "6-star 6-jade 8-star 8-jade phoenix".split()
        low = Combination("full_house", 5, 6, 6)
        high = Combination("full_house", 5, 8, 8)
        self.assertEqual(classify(cards), [low, high])
        self.assertEqual(classify(cards, previous), [high])
        self.assertEqual(classify("3-star 3-jade 3-sword A-star phoenix".split()),
                         [Combination("full_house", 5, 3, 14)])

    def test_c03_phoenix_straights(self):
        cards = "3-star 4-star 5-star 6-star phoenix".split()
        low = Combination("straight", 5, 6, 2)
        high = Combination("straight", 5, 7, 7)
        self.assertEqual(classify(cards), [low, high])
        self.assertEqual(classify(cards[::-1], low), [high])
        self.assertEqual(classify("mahjong 2-star 4-star 5-star phoenix".split()),
                         [Combination("straight", 5, 5, 3)])
        self.assertEqual(classify("J-star Q-star K-star A-star phoenix".split()),
                         [Combination("straight", 5, 14, 10)])

    def test_c04_flush_is_only_a_bomb(self):
        aces, = classify("A-star A-jade A-sword A-pagoda".split())
        cards = "3-star 4-star 5-star 6-star 7-star".split()
        self.assertEqual(classify(cards, aces), [Combination("bomb", 5, 7)])
        self.assertEqual(classify("mahjong 2-star 3-star 4-star 5-star".split()),
                         [Combination("straight", 5, 5)])

    def test_c05_no_phoenix_bomb(self):
        cards = "9-star 9-jade 9-sword phoenix".split()
        self.assertFalse(classify(cards))
        self.assertFalse(classify(cards + ["9-pagoda"]))

    def test_c06_bombs_compare_length_then_rank(self):
        previous, = classify("10-star J-star Q-star K-star A-star".split())
        self.assertTrue(classify("2-jade 3-jade 4-jade 5-jade 6-jade 7-jade".split(), previous))
        self.assertFalse(classify("10-jade J-jade Q-jade K-jade A-jade".split(), previous))
        self.assertFalse(classify(["dragon"], previous))

    def test_c07_single_phoenix_depends_on_table(self):
        for card, value in ((None, 1.5), ("8-star", 8.5), ("A-jade", 14.5)):
            previous = classify([card])[0] if card else None
            phoenix, = classify(["phoenix"], previous)
            self.assertEqual(phoenix, Combination("single", 1, value))
            self.assertTrue(classify(["dragon"], phoenix))
        self.assertFalse(classify(["phoenix"], classify(["dragon"])[0]))

    def test_dog_only_leads(self):
        dog, = classify(["dog"])
        self.assertFalse(classify(["dog"], classify(["mahjong"])[0]))
        self.assertFalse(classify("4-star 4-jade 4-sword 4-pagoda".split(), dog))

    def test_other_phoenix_roles_and_invalid_input(self):
        self.assertEqual(classify(["phoenix", "2-star"]), [Combination("pair", 2, 2, 2)])
        self.assertEqual(classify(["A-star", "phoenix", "A-jade"]),
                         [Combination("triple", 3, 14, 14)])
        self.assertEqual(classify("3-star 4-jade 4-star phoenix".split()),
                         [Combination("pair_sequence", 4, 4, 3)])
        for cards in ([], ["joker"], ["2-star", "2-star"], ["3-star", "4-star"]):
            self.assertFalse(classify(cards))
