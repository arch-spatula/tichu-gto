import unittest
from unittest.mock import patch

from src.runner import RandomBot
from src.simulation import NoCallBot, _sample, _summarize, evaluate


class SimulationTests(unittest.TestCase):
    def test_identical_strategies_have_no_advantage(self):
        games, failures = _sample(2, "round", RandomBot)
        self.assertEqual(failures, [])
        self.assertEqual(len(games), 5)
        self.assertEqual(games, [games[0]] * 5)
        result = _summarize([(games, failures)], "round")
        self.assertEqual(result["pairs"], 4)
        self.assertEqual(result["rounds"], 5)
        self.assertEqual(result["mean_margin_delta"], 0)

    def test_paired_differences_are_from_candidate_team_perspective(self):
        games = [
            ((1000, 900), 0, 10),   # shared baseline
            ((1100, 900), 0, 11),   # A +100
            ((950, 1050), 1, 12),   # B +200
            ((900, 1000), 1, 13),   # C -200
            ((900, 1100), 1, 14),   # D +300
        ]
        result = _summarize([(games, [])], "match")
        self.assertEqual(result["mean_margin_delta"], 100)
        self.assertEqual(result["candidate_win_rate"], 0.75)
        self.assertEqual(result["win_rate_delta"], 0.25)
        self.assertEqual(result["rounds"], 60)

    @patch("src.simulation.run_match")
    def test_failed_seat_excludes_entire_seed(self, run):
        good = run.return_value
        good.state.scores = (70, 30)
        good.events = [{"op": "deal"}]
        run.side_effect = [good, good, RuntimeError("Failure replay: example.json"), good, good]
        result = evaluate("round", 1, seed=11)
        self.assertEqual(result["failed"], 1)
        self.assertEqual(result["completed"], 4)
        self.assertEqual(result["pairs"], 0)
        self.assertIsNone(result["mean_margin_delta"])
        self.assertEqual(result["failures"][0]["candidate_seat"], 1)
        self.assertEqual(result["failures"][0]["seed"], 11)
        for seat, call in zip((None, 0, 1, 2, 3), run.call_args_list):
            self.assertEqual(call.args, (11,))
            self.assertEqual(call.kwargs["seat"], seat)
            self.assertIs(call.kwargs["candidate"], NoCallBot)

    def test_reject_invalid_batch(self):
        for args in (("round", 0), ("match", -1), ("other", 1)):
            with self.assertRaises(ValueError):
                evaluate(*args)
