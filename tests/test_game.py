import unittest
from copy import deepcopy
from dataclasses import replace

from src.combination import Combination, classify
from src.game import Declare, Decline, Exchange, GameState, GiveDragon, Pass, Phase, Play, Player


def play(*cards):
    return Play(cards, classify(list(cards))[0])


class GameStateTests(unittest.TestCase):
    def setUp(self):
        players = (
            Player(("mahjong", "3-star", "4-star")),
            Player(("8-star", "8-jade", "8-sword", "8-pagoda")),
            Player(("dragon",)),
            Player(("A-star",)),
        )
        self.state = GameState(Phase.TURN, players)

    def reject(self, state, seat, action):
        before = deepcopy(state)
        with self.assertRaisesRegex(ValueError, f"[Ss]eat {seat}"):
            state.submit(seat, action)
        self.assertEqual(state, before)

    def test_lead_and_wrong_seat(self):
        action = replace(play("mahjong"), wish=8)
        pending = self.state.submit(0, action)
        self.assertEqual(pending.pending, ((0, action),))
        self.assertEqual(self.state.pending, ())
        self.reject(pending, 0, action)
        self.reject(self.state, 1, play("8-star"))
        self.reject(self.state, -1, Pass())
        self.reject(self.state, 4, Pass())
        self.reject(self.state, 0, Pass())
        self.reject(self.state, 0, Decline())

    def test_phase_and_repeat_declarations(self):
        state = replace(self.state, phase=Phase.GRAND)
        self.reject(state, 0, Declare(grand=False))
        self.reject(state, 1, play("8-star"))
        pending = state.submit(2, Declare(grand=True)).submit(0, Decline())
        self.assertEqual(len(pending.pending), 2)
        self.assertEqual(pending.players, state.players)
        self.reject(pending, 2, Decline())
        players = (Player(("2-star",), has_played=True),
                   Player(("3-star",), declaration=Declare(True)), *state.players[2:])
        small = replace(state, phase=Phase.SMALL, players=players)
        self.reject(small, 0, Declare(False))
        self.reject(small, 1, Declare(False))
        small.submit(2, Declare(False))

    def test_exchange_checks_ownership_without_moving_cards(self):
        state = replace(self.state, phase=Phase.EXCHANGE)
        self.reject(state, 0, Exchange("mahjong", "mahjong", "3-star"))
        self.reject(state, 0, Exchange("mahjong", "dragon", "3-star"))
        pending = state.submit(0, Exchange("mahjong", "3-star", "4-star"))
        self.assertEqual(pending.players, self.state.players)

    def test_play_must_match_cards_and_table(self):
        self.reject(self.state, 0, play("dragon"))
        self.reject(self.state, 0, Play(("3-star",), Combination("single", 1, 14)))
        self.reject(self.state, 0, replace(play("3-star"), wish=5))
        self.reject(self.state, 0, replace(play("mahjong"), wish=15))
        state = replace(self.state, trick=((3, play("K-star")),))
        self.reject(state, 0, play("4-star"))
        state.submit(0, Pass())

    def test_selected_phoenix_role_must_beat_previous_play(self):
        cards = ("6-star", "6-jade", "8-star", "8-jade", "phoenix")
        previous = play("7-star", "7-jade", "7-sword", "A-jade", "A-star")
        players = (Player(cards), Player(("2-star",)), Player(("dragon",)), Player(("K-star",)))
        state = GameState(Phase.TURN, players, trick=((3, previous),))
        low, high = classify(list(cards))
        self.reject(state, 0, Play(cards, low))
        pending = state.submit(0, Play(cards, high))
        self.assertEqual(pending.pending[0][1].combination.phoenix_rank, 8)

    def test_out_of_turn_bomb_only_during_interrupt(self):
        bomb = play(*self.state.players[1].hand)
        state = replace(self.state, trick=((3, play("K-star")),))
        self.reject(state, 1, bomb)
        window = replace(state, phase=Phase.INTERRUPT)
        self.reject(window, 2, play("dragon"))
        self.reject(window, 0, Pass())
        self.reject(replace(window, trick=()), 1, bomb)
        pending = window.submit(1, bomb).submit(3, Decline())
        self.assertEqual(pending.trick, state.trick)
        self.assertEqual(pending.turn, 0)

    def test_dragon_winner_can_give_after_going_out(self):
        players = (*self.state.players[:2], Player(()), self.state.players[3])
        state = GameState(Phase.GIVE_DRAGON, players, trick=((2, play("dragon")),))
        self.reject(state, 0, GiveDragon(1))
        self.reject(state, 2, GiveDragon(0))
        state.submit(2, GiveDragon(1))
        self.reject(replace(state, phase=Phase.TURN, turn=2), 2, Pass())

    def test_no_actions_after_end(self):
        for phase in (Phase.ROUND_END, Phase.MATCH_END):
            self.reject(replace(self.state, phase=phase), 0, play("mahjong"))
