import json
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from src.generator import DECK
from src.range_features import features, rebuild
from src.range_store import _prepare


class RangeFeatureTests(unittest.TestCase):
    def test_special_cards_and_high_ranks(self):
        hand = "dragon phoenix mahjong dog A-star A-jade K-star Q-star".split()
        # Phoenix pairs with K for consecutive pairs of K and A, leaving four singles.
        self.assertEqual(features(hand), {
            "dragon": True, "phoenix": True, "mahjong": True, "dog": True,
            "aces": 2, "kings": 1, "queens": 1, "minimum_plays": 5,
        })
        self.assertEqual(features(hand[::-1]), features(hand))

    def test_straight_and_pair_sequence(self):
        for cards in ("mahjong 2-star 3-star 4-star phoenix 6-jade 7-star 8-star",
                      "J-jade J-star Q-jade Q-star K-jade K-star A-jade A-star"):
            self.assertEqual(features(cards.split())["minimum_plays"], 1)

    def test_reject_wrong_size_duplicate_and_unknown_card(self):
        hand = "dragon phoenix mahjong dog A-star A-jade K-star Q-star".split()
        for invalid in (hand[:-1], hand + ["2-star"], hand[:7] + ["dog"], hand[:7] + ["X"]):
            with self.assertRaises(ValueError):
                features(invalid)

    def test_rebuild_ignores_hidden_data_and_rolls_back_invalid_hand(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "test.sqlite"
            with closing(sqlite3.connect(path)) as db:
                _prepare(db, "test", 1, 1, "explore")
                hand = "A-jade A-star K-star K-jade Q-star Q-jade dog dragon".split()
                hidden = [c for c in DECK if c not in hand]
                deck = [hand[i // 4] if i < 32 and i % 4 == 0 else hidden.pop()
                        for i in range(56)]
                with db:
                    db.execute("INSERT INTO samples VALUES ('test', 0, 1, ?, NULL, NULL)",
                               (json.dumps({"hand": hand, "deck": deck}),))
                    db.execute("INSERT INTO samples VALUES ('test', 1, 2, NULL, 'failed', NULL)")
                self.assertEqual(rebuild(path, "test"), 1)
                original = db.execute("SELECT * FROM features").fetchall()
                self.assertEqual(original[0][2:], (1, 0, 0, 1, 2, 2, 2, 3))
                deck[1], deck[32] = deck[32], deck[1]
                with db:
                    db.execute("UPDATE samples SET pair=? WHERE sample_id=0",
                               (json.dumps({"hand": hand, "deck": deck, "delta": 400}),))
                self.assertEqual(rebuild(path, "test"), 1)
                self.assertEqual(db.execute("SELECT * FROM features").fetchall(), original)
                with db:
                    db.execute("UPDATE samples SET pair=? WHERE sample_id=0",
                               (json.dumps({"hand": hand[:7]}),))
                with self.assertRaises(ValueError):
                    rebuild(path, "test")
                self.assertEqual(db.execute("SELECT * FROM features").fetchall(), original)
