import json
import unittest
from unittest.mock import patch

from src.combination import classify
from src.game import Declare, Decline, Exchange, GiveDragon, Pass, Phase, Play
from src.replay import Recorder, replay


def start_round(recorder):
    for seat in (2, 0, 3, 1):
        recorder.submit(seat, Declare(True) if seat == 2 else Decline())
    recorder.resolve()
    for seat in (3, 1, 0):
        recorder.submit(seat, Decline())
    recorder.resolve()
    for seat, player in enumerate(recorder.state.players):
        recorder.submit(seat, Exchange(*player.hand[:3]))
    recorder.resolve()
    for seat in (0, 1, 3):
        recorder.submit(seat, Decline())
    recorder.resolve()


class ReplayTests(unittest.TestCase):
    def test_private_choices_and_actual_deck(self):
        recorder = Recorder(13, starter=3)
        recorder.submit(0, Declare(True))
        data = recorder.dumps()
        with patch("src.game.Random.shuffle", side_effect=AssertionError):
            self.assertEqual(replay(data), recorder.state)
        self.assertEqual(recorder.state.public_history, ())
        with self.assertRaises(ValueError):
            recorder.submit(0, Decline())
        self.assertEqual(recorder.dumps(), data)

    def test_round_and_next_deal(self):
        recorder = Recorder(42, starter=1)
        start_round(recorder)
        recorder.offer_small()
        for seat, player in enumerate(recorder.state.players):
            if player.can_declare:
                recorder.submit(seat, Decline())
        recorder.resolve()
        for _ in range(500):
            state = recorder.state
            if state.phase == Phase.ROUND_END:
                break
            if state.phase == Phase.INTERRUPT:
                for seat, player in enumerate(state.players):
                    if player.hand:
                        recorder.submit(seat, Decline())
            elif state.phase == Phase.GIVE_DRAGON:
                recorder.submit(state.turn, GiveDragon((state.turn + 1) % 4))
            elif state.trick:
                recorder.submit(state.turn, Pass())
            else:
                card = state.players[state.turn].hand[0]
                recorder.submit(state.turn, Play((card,), classify([card])[0]))
            recorder.resolve()
        self.assertEqual(recorder.state.phase, Phase.ROUND_END)
        self.assertEqual(replay(recorder.dumps()), recorder.state)
        recorder.next_round(43)
        self.assertEqual(replay(recorder.dumps()), recorder.state)

    def test_wish_and_pending_bomb_window(self):
        recorder = Recorder(8)
        start_round(recorder)
        recorder.submit(recorder.state.turn, Play(("mahjong",), classify(["mahjong"])[0], 8))
        recorder.resolve()
        recorder.submit(2, Decline())
        restored = replay(recorder.dumps())
        self.assertEqual(restored, recorder.state)
        self.assertEqual(restored.wish, 8)

    def test_phoenix_choice_and_interrupt(self):
        recorder = Recorder(20)
        start_round(recorder)
        cards = ("3-star", "4-star", "5-star", "6-star", "phoenix")
        _, high = classify(list(cards))
        recorder.submit(1, Play(cards, high))
        recorder.resolve()
        bomb = ("K-jade", "K-sword", "K-pagoda", "K-star")
        recorder.submit(3, Play(bomb, classify(list(bomb))[0]))
        for seat in (2, 1, 0):
            recorder.submit(seat, Decline())
        recorder.resolve()
        restored = replay(recorder.dumps())
        self.assertEqual(restored, recorder.state)
        self.assertEqual(restored.trick[0][1].combination.phoenix_rank, 7)
        self.assertEqual(restored.trick[-1][0], 3)

    def test_divergence_and_truncation(self):
        recorder = Recorder(3)
        recorder.submit(2, Decline())
        log = json.loads(recorder.dumps())
        log["events"][1]["seat"] = 1
        with self.assertRaisesRegex(ValueError, "event 2: State checksum mismatch"):
            replay(json.dumps(log))
        log["events"].pop()
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            replay(json.dumps(log))

    def test_rejects_wrong_scores_rules_and_deck(self):
        data = Recorder(7).dumps()
        for key, value in (("scores", [10, 0]), ("rules", "unknown"), ("version", 0)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                replay(json.dumps({**json.loads(data), key: value}))
        log = json.loads(data)
        log["events"][0]["deck"].pop()
        with self.assertRaisesRegex(ValueError, "event 1"):
            replay(json.dumps(log))
