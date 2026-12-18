import unittest
from unittest.mock import patch

from src import range_benchmark as benchmark
from src.baseline import BaselineBot
from src.game import Declare, Decline, GameState
from src.observation import observe
from src.range_data import CallBot, SkipBot


class RangeBenchmarkTests(unittest.TestCase):
    def test_only_grand_choice_differs(self):
        state = GameState.deal(42)
        view = observe(state, 0)
        call, skip = CallBot(0), SkipBot(0)
        self.assertEqual(call.declare(view), Declare(True))
        self.assertEqual(skip.declare(view), Decline())
        for seat in range(4):
            state = state.submit(seat, Decline())
        small = observe(state.resolve_declarations(), 0)
        for bot in (call, skip):
            self.assertEqual(bot.declare(small), BaselineBot(0).declare(small))

    @patch.object(benchmark, "SEEDS", range(40000, 40001))
    def test_profile_preserves_transitions_and_restores_engine(self):
        original = benchmark.Recorder._record
        reference = benchmark.measure(1)
        result = benchmark.profile()
        self.assertEqual(result["sha256"], reference["sha256"])
        self.assertIs(benchmark.Recorder._record, original)
        self.assertGreater(result["pairs_per_second"], 0)
        self.assertEqual(set(result["stage_seconds"]),
                         {"deal", "legal_actions", "choose", "_record", "other"})
        self.assertAlmostEqual(sum(result["stage_seconds"].values()), result["seconds"])
