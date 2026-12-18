import unittest
from collections import Counter
from dataclasses import replace

from src.game import GameState
from src.generator import DECK
from src.range_data import BUCKETS, compare, outcome, play_pair, sample_deck, sample_plan
from src.replay import replay


class RangeDataTests(unittest.TestCase):
    def test_plan_and_conditional_deals(self):
        plan = list(sample_plan(50000))
        self.assertEqual(len(set(seed for seed, _ in plan)), 10000)
        counts = Counter(bucket for _, bucket in plan)
        self.assertEqual(counts.pop(None), 5000)
        self.assertEqual(counts, {bucket: 250 for bucket in BUCKETS})
        self.assertAlmostEqual(sum(b.probability for b in BUCKETS), 1)
        for seed, bucket in plan:
            if bucket is None:
                continue
            seat, deck = sample_deck(seed, bucket)
            hand = GameState.deal_from_deck(deck, 0).players[seat].hand
            self.assertEqual("dragon" in hand, bucket.dragon)
            self.assertEqual("phoenix" in hand, bucket.phoenix)
            self.assertEqual(sum(c.startswith("A-") for c in hand), bucket.aces)

    def test_only_target_changes_grand_and_both_replay(self):
        seat, deck = sample_deck(50039, BUCKETS[-1])
        self.assertCountEqual(deck, DECK)
        call, skip = play_pair(50039, seat, deck)
        for record in (call, skip):
            self.assertEqual(record.events[0]["deck"], deck)
            self.assertEqual(replay(record.dumps()), record.state)
        for i in range(4):
            a, b = call.events[i + 1], skip.events[i + 1]
            self.assertEqual((a["seat"], b["seat"]), (i, i))
            if i == seat:
                self.assertEqual((a["action"], a["fields"]), ("Declare", {"grand": True}))
                self.assertEqual(b["action"], "Decline")
            else:
                self.assertEqual((a["action"], a["fields"]), (b["action"], b["fields"]))

    def test_target_margin_and_later_small(self):
        for seed, bucket in ((50002, None), (50039, BUCKETS[-1])):
            row = compare(seed, bucket)
            self.assertEqual(row, compare(seed, bucket))
            self.assertEqual(row["hand"], row["deck"][row["seat"]:32:4])
            self.assertEqual(row["call"]["declaration"], "grand")
            self.assertEqual(row["skip"]["declaration"], "small")
            ac, bd = row["call"]["scores"]
            other_ac, other_bd = row["skip"]["scores"]
            sign = -1 if row["seat"] % 2 else 1
            self.assertEqual(row["delta"], sign * ((ac - bd) - (other_ac - other_bd)))

    def test_unfinished_seats(self):
        state = replace(GameState.deal(1), finish_order=(0, 2))
        self.assertIsNone(outcome(state, 1)["rank"])
        self.assertEqual(outcome(state, 2)["rank"], 2)
        self.assertEqual(outcome(replace(state, finish_order=(0, 1, 2)), 3)["rank"], 4)
