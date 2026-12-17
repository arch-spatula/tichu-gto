import json
import unittest
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src.game import Declare, Decline, Pass, Phase
from src.observation import observe
from src.replay import Recorder, replay
from src.runner import RandomBot, _step, run_match


class RunnerTests(unittest.TestCase):
    def test_bot_decisions_reproduce_and_use_only_legal_actions(self):
        view = observe(Recorder(42).state, 0)
        choices = (Declare(True), Decline())
        sequences = []
        for _ in range(2):
            bot = RandomBot(10)
            sequences.append([bot.choose(view, choices) for _ in range(200)])
        self.assertEqual(sequences[0], sequences[1])
        self.assertEqual(set(sequences[0]), set(choices))

    def test_round_completes_and_replays(self):
        record = Recorder(8)
        bots = [RandomBot(i) for i in range(4)]
        for _ in range(1000):
            if record.state.phase == Phase.ROUND_END:
                break
            _step(record, bots)
        self.assertEqual(record.state.phase, Phase.ROUND_END)
        self.assertEqual(record.state.scores, record.state.round_score())
        self.assertEqual(replay(record.dumps()), record.state)

    def test_simultaneous_choices_see_same_public_information(self):
        record = Recorder(32)
        views = []

        def choose(view, actions):
            views.append(view)
            return Declare(True)

        with patch.object(RandomBot, "choose", side_effect=choose):
            _step(record, [RandomBot(i) for i in range(4)])
        self.assertEqual([v.seat for v in views], list(range(4)))
        for view in views:
            self.assertEqual(view.declarations, (None,) * 4)
            self.assertFalse(view.public_history)
            self.assertFalse(hasattr(view, "players"))
        self.assertEqual(record.state.phase, Phase.EXCHANGE)

    def check_failure(self, reason):
        with TemporaryDirectory() as directory, chdir(directory):
            with self.assertRaisesRegex(RuntimeError, reason):
                run_match(15)
            path, = Path(directory).glob("tichu-failure-*.json")
            data = path.read_text()
            failure = json.loads(data)["failure"]
            self.assertEqual(failure["seed"], 15)
            self.assertEqual(failure["phase"], "GRAND")
            self.assertIn(reason, failure["reason"])
            return replay(data)

    def test_illegal_choice_retains_prior_submissions(self):
        with patch.object(RandomBot, "choose", side_effect=[Decline(), Pass()]):
            restored = self.check_failure("Seat 1: illegal choice")
        self.assertEqual(restored.pending, ((0, Decline()),))

    def test_no_actions_saves_replay(self):
        with patch("src.runner.legal_actions", return_value=()):
            restored = self.check_failure("No seat can act")
        self.assertEqual(restored.pending, ())
