import unittest

from src.combination import classify
from src.game import Declare, Decline, Exchange, GameState, Phase, Play
from src.generator import DECK


def exchange_state(grand_seats=()):
    state = GameState.deal(42)
    for seat in range(4):
        state = state.submit(seat, Declare(True) if seat in grand_seats else Decline())
    state = state.resolve_declarations()
    if state.phase == Phase.SMALL:
        for seat, player in enumerate(state.players):
            if player.can_declare:
                state = state.submit(seat, Decline())
        state = state.resolve_declarations()
    return state


class ExchangeTests(unittest.TestCase):
    def test_d04_no_partial_exchange_or_duplicate_submission(self):
        state = exchange_state()
        for seat in (3, 0, 2):
            choice = Exchange(*state.players[seat].hand[:3])
            state = state.submit(seat, choice)
        with self.assertRaisesRegex(ValueError, "Seat 1"):
            state.resolve_exchange()
        with self.assertRaises(ValueError):
            state.submit(2, choice)
        a, b = state.players[1].hand[:2]
        with self.assertRaises(ValueError):
            state.submit(1, Exchange(a, b, a))
        self.assertEqual(state.players, exchange_state().players)
        self.assertEqual(len(state.pending), 3)

    def test_direction_and_submission_order(self):
        state = exchange_state()
        choices = [Exchange(*player.hand[:3]) for player in state.players]
        results = []
        for order in (range(4), (2, 0, 3, 1)):
            pending = state
            for seat in order:
                pending = pending.submit(seat, choices[seat])
            self.assertEqual(pending.players, state.players)
            results.append(pending.resolve_exchange())
        result = results[0]
        self.assertEqual(result, results[1])
        self.assertEqual(result.pending, ())
        self.assertCountEqual([c for p in result.players for c in p.hand], DECK)
        for seat, player in enumerate(result.players):
            self.assertEqual(len(player.hand), 14)
            self.assertEqual(player.sent, choices[seat])
            for offset, card in enumerate(state.players[seat].hand[:3], start=1):
                self.assertIn(card, result.players[(seat + offset) % 4].hand)
        self.assertEqual(result.players[0].received,
                         Exchange(choices[1].left, choices[2].partner, choices[3].right))
        with self.assertRaises(ValueError):
            result.resolve_exchange()

    def test_d05_mahjong_transfers_lead_after_small_window(self):
        state = exchange_state()
        for seat, player in enumerate(state.players):
            if "mahjong" in player.hand:
                leader = (seat + 2) % 4
                other = [c for c in player.hand if c != "mahjong"]
                choice = Exchange(other[0], "mahjong", other[1])
            else:
                choice = Exchange(*player.hand[:3])
            state = state.submit(seat, choice)
        state = state.resolve_exchange()
        self.assertEqual(state.phase, Phase.SMALL)
        self.assertEqual(state.players[leader].received.partner, "mahjong")
        for seat in range(4):
            state = state.submit(seat, Declare(False) if seat == leader else Decline())
        state = state.resolve_declarations()
        self.assertEqual(state.phase, Phase.TURN)
        self.assertEqual(state.turn, leader)
        self.assertEqual(state.players[leader].declaration, Declare(False))
        self.assertIsNone(state.wish)
        card = next(c for c in state.players[leader].hand if c != "mahjong")
        state.submit(leader, Play((card,), classify([card])[0]))

    def test_keep_mahjong_and_skip_small_when_all_declared(self):
        state = exchange_state(range(4))
        for seat, player in enumerate(state.players):
            if "mahjong" in player.hand:
                leader = seat
            cards = [c for c in player.hand if c != "mahjong"]
            state = state.submit(seat, Exchange(*cards[:3]))
        result = state.resolve_exchange()
        self.assertEqual(result.phase, Phase.TURN)
        self.assertEqual(result.turn, leader)
        self.assertTrue(all(p.declaration == Declare(True) for p in result.players))
