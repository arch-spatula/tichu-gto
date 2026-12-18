import json
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from src.range_data import BUCKETS
from src.range_features import rebuild
from src.range_store import _prepare
from src.range_summary import _cell, _weighted, summarize


class RangeSummaryTests(unittest.TestCase):
    def test_paired_interval_and_verdicts(self):
        self.assertEqual(_cell([])["verdict"], "자료 부족")
        self.assertEqual(_cell([(200, 1)])["verdict"], "자료 부족")
        self.assertEqual(_cell([(10, 1), (20, 1)])["verdict"], "선언 우세")
        self.assertEqual(_cell([(-10, 0), (-20, 0)])["verdict"], "포기 우세")
        stats = _cell([(-10, 1), (10, 0)])
        self.assertEqual(stats["ci95"], (-19.6, 19.6))
        self.assertEqual(stats["verdict"], "판단 보류")

    def test_filter_uses_unfiltered_stratum_sizes(self):
        # Dragon only and Phoenix only have the same probability.
        groups = {BUCKETS[5]: [(100, 1)] * 2,
                  BUCKETS[10]: [(10, 0)] * 2 + [None] * 2}
        stats = _weighted(groups)
        self.assertEqual(stats["n"], 4)
        self.assertAlmostEqual(stats["delta_ev"], 70)
        self.assertAlmostEqual(stats["success_rate"], 2 / 3)
        self.assertEqual(stats, _weighted(groups))
        self.assertAlmostEqual(stats["ci95"][0], 55)
        self.assertAlmostEqual(stats["ci95"][1], 100)
        self.assertIsNone(_weighted({BUCKETS[0]: [None]})["delta_ev"])

    def test_natural_weight_and_sqlite_filters(self):
        self.assertAlmostEqual(sum(b.probability for b in BUCKETS), 1)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "dataset.sqlite"
            with closing(sqlite3.connect(path)) as db:
                _prepare(db, "demo", 0, 1, "explore")
                with db:
                    for i, b in enumerate(BUCKETS * 2):
                        hand = ["A-" + suit for suit in ("star", "jade", "pagoda", "sword")[:b.aces]]
                        if b.dragon:
                            hand.append("dragon")
                        if b.phoenix:
                            hand.append("phoenix")
                        hand.extend(f"{r}-star" for r in range(2, 10 - len(hand)))
                        pair = {"hand": hand, "delta": 70 if b.dragon else 0,
                                "call": {"rank": 1 if b.dragon else None}}
                        db.execute("INSERT INTO samples VALUES ('demo', ?, ?, ?, NULL, NULL)",
                                   (i, i, json.dumps(pair)))
                rebuild(path, "demo")
                stats = summarize(path, "demo")
                self.assertEqual(len(stats["cells"]), 20)
                self.assertEqual(stats["overall"]["n"], 40)
                # A specific card occurs in 8/56 hands, regardless of oversampling.
                self.assertAlmostEqual(stats["overall"]["delta_ev"], 10)
                self.assertAlmostEqual(stats["overall"]["success_rate"], 1 / 7)
                self.assertEqual(summarize(path, "demo", dog=1)["overall"]["n"], 0)
                with db:
                    db.execute("DELETE FROM features WHERE sample_id=1")
                with self.assertRaisesRegex(ValueError, "Incomplete"):
                    summarize(path, "demo")
