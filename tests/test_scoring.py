import unittest
from dataclasses import replace

from src.combination import classify
from src.game import Declare, GameState, GiveDragon, Phase, Play, Player, card_points
from src.generator import DECK


def finish(state):
    card, = state.players[state.turn].hand
    action = Play((card,), classify([card])[0])
    return state.submit(state.turn, action).resolve_turn()


class ScoringTests(unittest.TestCase):
    def test_card_values(self):
        self.assertEqual(card_points(DECK), 100)
        self.assertEqual(card_points(("phoenix",)), -25)
        self.assertEqual(card_points(("dragon",)), 25)
        self.assertEqual(card_points(("5-star", "10-jade", "K-sword")), 25)
        self.assertEqual(card_points(("mahjong", "dog", "A-star", "Q-star")), 0)

    def test_s01_double_victory_skips_cards_but_counts_each_declaration(self):
        state = GameState(Phase.TURN, (
            Player((), Declare(True)), Player(("K-star",), won_cards=("dragon",)),
            Player(("5-jade",), Declare(False)), Player(("phoenix",))),
            turn=2, finish_order=(0,), scores=(70, 30))
        result = finish(state)
        self.assertEqual(result.phase, Phase.ROUND_END)
        self.assertEqual(result.round_score(), (300, 0))
        self.assertEqual(result.scores, (370, 30))
        self.assertEqual(result.round_score(), (300, 0))
        self.assertEqual(state.scores, (70, 30))

    def test_s02_s03_last_hand_and_tricks(self):
        last = Player(("K-star",), won_cards=("10-star", "5-star"))
        third = Player(("2-star",))
        remaining = tuple(c for c in DECK if c not in last.hand + last.won_cards + third.hand)
        for seat, expected in ((2, (25, 75)), (3, (15, 85))):
            with self.subTest(third=seat):
                players = (Player(()), Player((), won_cards=remaining),
                           third if seat == 2 else last, last if seat == 2 else third)
                state = GameState(Phase.TURN, players, turn=seat, finish_order=(0, 1))
                result = finish(state)
                self.assertEqual(result.round_score(), expected)
                self.assertEqual(result.scores, expected)
                self.assertEqual(result.players[5 - seat], last)

    def test_s04_last_dragon_requires_gift_before_scoring(self):
        bomb = ("5-star", "5-sword", "5-jade", "5-pagoda")
        remaining = tuple(c for c in DECK if c not in bomb + ("dragon",))
        state = GameState(Phase.TURN, (
            Player((), won_cards=remaining), Player(()), Player(("dragon",)), Player(bomb)),
            turn=2, finish_order=(0, 1), scores=(50, 50))
        waiting = finish(state)
        self.assertEqual(waiting.phase, Phase.GIVE_DRAGON)
        self.assertEqual(waiting.scores, state.scores)
        with self.assertRaises(ValueError):
            waiting.round_score()
        for recipient, expected in ((1, (75, 25)), (3, (100, 0))):
            result = waiting.submit(2, GiveDragon(recipient)).resolve_dragon()
            self.assertEqual(result.round_score(), expected)
            self.assertEqual(result.scores, (50 + expected[0], 50 + expected[1]))
            with self.assertRaises(ValueError):
                result.resolve_dragon()

    def test_last_dog_and_negative_score(self):
        remaining = tuple(c for c in DECK if c not in ("dog", "phoenix"))
        state = GameState(Phase.TURN, (
            Player((), won_cards=remaining), Player((), Declare(False)),
            Player(("dog",)), Player(("phoenix",), Declare(True))),
            turn=2, finish_order=(1, 0))
        self.assertEqual(finish(state).scores, (100, -100))
        players = (state.players[0], Player(()), state.players[2], state.players[3])
        self.assertEqual(finish(replace(state, players=players)).scores, (100, -200))

    def test_bd_double_with_dog(self):
        state = GameState(Phase.TURN, (
            Player(("K-star",)), Player(()), Player(("dragon",)), Player(("dog",))),
            turn=3, finish_order=(1,))
        self.assertEqual(finish(state).scores, (0, 200))
