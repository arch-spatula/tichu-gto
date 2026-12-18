import json
import sqlite3
import subprocess
import sys
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src.range_store import collect


class RangeStoreTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "dataset.sqlite"

    def rows(self, run):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("""
                SELECT sample_id, seed, pair, error, replay_path
                FROM samples WHERE run_id=? ORDER BY sample_id
            """, (run,)).fetchall()

    def test_abrupt_exit_then_parallel_resume_matches_uninterrupted_run(self):
        script = """
import os, sys
from src import range_store
original = range_store.compare
def stop(seed, bucket):
    if seed == 50003:
        os._exit(17)
    return original(seed, bucket)
range_store.compare = stop
range_store.collect(sys.argv[1], 'resume', 50000, 1)
"""
        child = subprocess.run([sys.executable, "-B", "-c", script, str(self.path)])
        self.assertEqual(child.returncode, 17)
        self.assertEqual(len(self.rows("resume")), 3)
        summary = collect(self.path, "resume", 50000, 1, workers=2)
        self.assertEqual((summary["skipped"], summary["complete"]), (3, 40))
        collect(self.path, "reference", 50000, 1)
        rows = self.rows("resume")
        self.assertEqual(rows, self.rows("reference"))
        self.assertEqual([r[0] for r in rows], list(range(40)))
        self.assertEqual(collect(self.path, "resume", 50000, 1)["attempted"], 0)
        for seed, count, split in ((50001, 1, "explore"), (50000, 2, "explore"),
                                   (50000, 1, "validation")):
            with self.assertRaisesRegex(ValueError, "configuration"):
                collect(self.path, "resume", seed, count, split=split)

    def test_failure_is_retried_without_replacing_complete_pairs(self):
        failure = RuntimeError("illegal choice. Failure replay: /tmp/example.json")
        with patch("src.range_store.compare", side_effect=[failure] + [{"ok": True}] * 39):
            summary = collect(self.path, "retry", 50000, 1)
        self.assertEqual(summary["complete"], 39)
        self.assertEqual(len(summary["failures"]), 1)
        before = self.rows("retry")
        self.assertEqual(before[0][2:], (None, "illegal choice", "/tmp/example.json"))
        summary = collect(self.path, "retry", 50000, 1)
        self.assertEqual(summary["attempted"], 1)
        self.assertEqual(summary["failures"], [])
        after = self.rows("retry")
        self.assertEqual(before[1:], after[1:])
        self.assertEqual(after[0][3:], (None, None))
        pair = json.loads(after[0][2])
        self.assertEqual(pair["delta"], pair["call"]["margin"] - pair["skip"]["margin"])
