import unittest
from dataclasses import replace
from random import Random

from src.game import Declare, Decline, GameState, Phase
from src.generator import DECK


class DeclarationTests(unittest.TestCase):
    def test_d01_round_robin_deal_and_replay(self):
        deck = list(DECK)
        Random(42).shuffle(deck)
        for starter in range(4):
            state = GameState.deal(42, starter)
            self.assertEqual(state, GameState.deal(42, starter))
            self.assertEqual(state.phase, Phase.GRAND)
            for offset in range(4):
                seat = (starter + offset) % 4
                self.assertEqual(state.players[seat].hand, tuple(deck[offset:32:4]))
                state = state.submit(seat, Decline())
            full = state.resolve_declarations()
            self.assertEqual(full.undealt, ())
            self.assertEqual(full.phase, Phase.SMALL)
            for offset in range(4):
                seat = (starter + offset) % 4
                self.assertEqual(full.players[seat].hand, tuple(deck[offset::4]))
            self.assertCountEqual([c for p in full.players for c in p.hand], DECK)

    def test_d02_grand_waits_for_every_seat_and_closes_before_card_nine(self):
        state = GameState.deal(7).submit(2, Declare(True))
        state = state.submit(0, Decline()).submit(1, Decline())
        with self.assertRaisesRegex(ValueError, "Seat 3"):
            state.resolve_declarations()
        self.assertTrue(all(len(p.hand) == 8 and p.declaration is None for p in state.players))
        full = state.submit(3, Decline()).resolve_declarations()
        self.assertEqual(full.players[2].declaration, Declare(True))
        self.assertEqual(full.pending, ())
        with self.assertRaises(ValueError):
            full.submit(0, Declare(True))
        with self.assertRaises(ValueError):
            full.submit(2, Declare(False))
        for seat in (0, 1, 3):
            full = full.submit(seat, Decline())
        self.assertEqual(full.resolve_declarations().phase, Phase.EXCHANGE)

    def test_d06_simultaneous_partner_declarations_are_order_independent(self):
        state = GameState.deal(1)
        for seat in range(4):
            state = state.submit(seat, Decline())
        state = state.resolve_declarations()
        decisions = (Declare(False), Decline(), Declare(False), Decline())
        results = []
        for order in (range(4), reversed(range(4))):
            pending = state
            for seat in order:
                pending = pending.submit(seat, decisions[seat])
                self.assertEqual(pending.players, state.players)
            results.append(pending.resolve_declarations())
        self.assertEqual(results[0], results[1])
        self.assertEqual(results[0].phase, Phase.EXCHANGE)
        self.assertEqual([p.declaration for p in results[0].players],
                         [Declare(False), None, Declare(False), None])

    def test_everyone_declares_grand(self):
        state = GameState.deal(2)
        for seat in range(4):
            state = state.submit(seat, Declare(True))
        result = state.resolve_declarations()
        self.assertEqual(result.phase, Phase.EXCHANGE)
        self.assertTrue(all(len(p.hand) == 14 for p in result.players))

    def test_d03_d07_pass_preserves_eligibility_before_first_play_or_bomb(self):
        state = GameState.deal(4)
        for seat in range(4):
            state = state.submit(seat, Decline())
        state = state.resolve_declarations()
        for seat in range(4):
            state = state.submit(seat, Decline())
        state = state.resolve_declarations()
        players = tuple(replace(p, has_played=i != 1) for i, p in enumerate(state.players))
        for phase in (Phase.TURN, Phase.INTERRUPT):
            boundary = replace(state, phase=phase, players=players, passed=frozenset({1}))
            window = boundary.offer_small()
            with self.assertRaises(ValueError):
                window.submit(0, Declare(False))
            resumed = window.submit(1, Declare(False)).resolve_declarations()
            self.assertEqual(resumed.phase, phase)
            self.assertEqual(resumed.passed, boundary.passed)
            self.assertEqual(resumed.players[1].declaration, Declare(False))
            self.assertEqual(resumed.offer_small(), resumed)

    def test_invalid_starter_and_phase(self):
        with self.assertRaises(ValueError):
            GameState.deal(42, 4)
        with self.assertRaises(ValueError):
            GameState.deal(42).offer_small()
