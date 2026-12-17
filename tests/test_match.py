import unittest
from dataclasses import replace

from src.combination import classify
from src.game import Declare, Exchange, GameState, Pass, Phase, Play, Player
from src.generator import DECK


def finish_split_round(scores, declaration=None):
    """B, A, C finish in order. Each team gets 50 card points."""
    ac = ("dragon", "K-star", "10-star", "5-star")
    bd = tuple(card for card in DECK if card not in ac + ("2-star", "3-star"))
    state = GameState(Phase.TURN, (
        Player((), won_cards=ac), Player((), won_cards=bd),
        Player(("2-star",), declaration), Player(("3-star",))),
        turn=2, finish_order=(1, 0), scores=scores)
    last = Play(("2-star",), classify(["2-star"])[0])
    return state.submit(2, last).resolve_turn()


class MatchTests(unittest.TestCase):
    def test_s05_target_and_simultaneous_crossing(self):
        for scores, expected, winner in (
            ((950, 940), (1000, 990), 0),
            ((960, 980), (1010, 1030), 1),
            ((940, 950), (990, 1000), 1),
        ):
            with self.subTest(scores=scores):
                state = finish_split_round(scores)
                self.assertEqual(state.scores, expected)
                self.assertEqual(state.round_score(), (50, 50))
                self.assertEqual(state.phase, Phase.MATCH_END)
                self.assertEqual(state.match_winner, winner)
                with self.assertRaises(ValueError):
                    state.next_round(42)
                with self.assertRaises(ValueError):
                    state.submit(3, Pass())

    def test_s05_tie_continues_until_a_team_leads(self):
        for score in (950, 1000):
            state = finish_split_round((score, score))
            self.assertEqual(state.scores, (score + 50, score + 50))
            self.assertEqual(state.phase, Phase.ROUND_END)
            self.assertIsNone(state.match_winner)
            next_state = state.next_round(42)
            self.assertEqual(next_state.phase, Phase.GRAND)
            self.assertEqual(next_state.scores, state.scores)
            self.assertIsNone(next_state.match_winner)
            result = finish_split_round(next_state.scores, Declare(False))
            self.assertEqual(result.match_winner, 1)

    def test_declaration_penalty_applies_before_target_check(self):
        state = finish_split_round((980, 900), Declare(False))
        self.assertEqual(state.scores, (930, 950))
        self.assertEqual(state.phase, Phase.ROUND_END)
        self.assertIsNone(state.match_winner)

    def test_next_round_resets_state_and_starts_with_first_finisher(self):
        exchange = Exchange("5-star", "6-jade", "9-star")
        state = GameState(Phase.TURN, (
            Player(("2-star",)), Player(("3-star",), sent=exchange, has_played=True),
            Player(("4-star",)), Player((), Declare(True), won_cards=("dragon",))),
            turn=1, finish_order=(3,), scores=(300, 400), wish=8, discarded=("dog",))
        last = Play(("3-star",), classify(["3-star"])[0])
        ended = state.submit(1, last).resolve_turn()
        self.assertEqual(ended.scores, (300, 800))
        self.assertEqual(ended.next_round(17),
                         replace(GameState.deal(17, starter=3), scores=(300, 800)))
        with self.assertRaises(ValueError):
            state.next_round(17)
