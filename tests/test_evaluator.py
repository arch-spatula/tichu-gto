import unittest
from unittest.mock import patch

from src.evaluator import DATASETS, evaluate
from src.generator import generate_hand
from src.strategy import single


class EvaluatorTests(unittest.TestCase):
    def test_dataset_sizes_and_separation(self):
        self.assertEqual({key: len(value) for key, value in DATASETS.items()},
                         {"smoke": 100, "evaluate": 1000, "holdout": 10000})
        self.assertEqual(len(set().union(*DATASETS.values())), 11100)

    def test_single_runs_in_worker(self):
        result = evaluate(range(2), "single")
        self.assertEqual(result["mean_plays"], 14)
        self.assertEqual(result["optimal_rate"], 0)
        self.assertEqual(result["valid_rate"], 1)
        self.assertEqual(result["mean_gap"], 14 - result["mean_optimal"])
        self.assertGreater(result["ms_per_hand"], 0)

    def test_candidate_runs_in_worker(self):
        result = evaluate(range(2), "candidate")
        self.assertEqual(result["valid_rate"], 1)
        self.assertGreaterEqual(result["mean_gap"], 0)

    def test_greedy_replays_known_gap(self):
        result = evaluate(range(82, 83), "greedy")
        self.assertEqual(result["mean_gap"], 3)
        self.assertEqual(result["optimal_rate"], 0)

    @patch("src.evaluator.run_strategy")
    def test_rejects_bad_output(self, run):
        valid = single(generate_hand(0))
        for output in (None, [valid], [valid, []], [valid, valid],
                       [valid, ["dog"]], [valid, [[{}]]]):
            with self.subTest(output=output):
                run.return_value = output, 0
                with self.assertRaises(ValueError):
                    evaluate(range(2), "greedy")
