import unittest
from pathlib import Path
from unittest.mock import patch

from src.baseline import BaselineBot
from src.game import Declare, Decline, GameState
from src.grand_eval import GrandBot, SEEDS, sample, summarize, verdict
from src.observation import observe
from src.runner import deal_rng, run_match


class GrandEvaluationTests(unittest.TestCase):
    def test_split_and_first_eight_only(self):
        self.assertTrue(set(SEEDS["dev"]).isdisjoint(SEEDS["holdout"]))
        state = GameState.deal(10)
        view = observe(state, 0)
        with patch("src.grand_eval.call_grand", return_value=True) as policy:
            self.assertEqual(GrandBot(0).declare(view), Declare(True))
            policy.assert_called_once_with(view.hand)
            self.assertEqual(len(view.hand), 8)
            for i in range(4):
                state = state.submit(i, Decline())
            small = observe(state.resolve_declarations(), 0)
            self.assertEqual(GrandBot(0).declare(small), BaselineBot(0).declare(small))
            self.assertEqual(policy.call_count, 1)
        with patch("src.grand_eval.call_grand", return_value=1), self.assertRaises(ValueError):
            GrandBot(0).declare(view)

    def test_seed_is_unit_and_no_change_counts_as_zero(self):
        result = summarize([[(0, True, True, 200), (1, False, False, 200)], []])
        self.assertEqual(result["pairs"], 8)
        self.assertEqual(result["changed_seeds"], 1)
        self.assertEqual(result["mean_margin_delta"], 50)
        self.assertAlmostEqual(result["ci95"][0], -48)
        self.assertAlmostEqual(result["ci95"][1], 148)

    def test_shortcut_agrees_with_full_round_comparison(self):
        seed = 20000
        initial = GameState.deal(deal_rng(seed).getrandbits(64))
        target = initial.players[1].hand
        def policy(hand):
            default = sum(c.startswith("A-") or c in ("dragon", "phoenix") for c in hand) >= 3
            return not default if hand == target else default

        with patch("src.grand_eval.call_grand", side_effect=policy):
            changes = sample(seed)
            self.assertEqual([row[0] for row in changes], [1])
            base = run_match(seed, single_round=True, baseline=BaselineBot).state
            for seat in range(4):
                result = run_match(seed, single_round=True, baseline=BaselineBot,
                                   candidate=GrandBot, seat=seat).state
                if seat == 1:
                    self.assertEqual(changes[0][3], result.scores[1] - result.scores[0]
                                     - base.scores[1] + base.scores[0])
                else:
                    self.assertEqual(result, base)

    @patch("src.grand_eval._load_result")
    def test_verdict_requires_independent_improvement(self, load):
        with patch.object(Path, "glob", return_value=[Path("002/dev.json"), Path("001/dev.json")]):
            for changed, low, expected in ((29, 1, False), (30, 0, False), (30, 1, True)):
                load.side_effect = [
                    {"mean_margin_delta": 1}, {"mean_margin_delta": 1},
                    {"changed_seeds": changed, "ci95": [low, 3]},
                ]
                decision = verdict(Path("."))
                self.assertEqual(decision["selected"], "001")
                self.assertEqual(decision["accepted"], expected)
