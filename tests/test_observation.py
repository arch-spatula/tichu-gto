import unittest
from dataclasses import FrozenInstanceError, replace
from itertools import combinations
from unittest.mock import patch

from src.combination import classify
from src.game import Declare, Decline, Exchange, GameState, GiveDragon, Pass, Phase, Play, Player
from src.observation import legal_actions, observe


def play(*cards):
    return Play(cards, classify(list(cards))[0])


class ObservationTests(unittest.TestCase):
    def test_leads_match_exhaustive_order_including_phoenix_and_bombs(self):
        view = observe(GameState.deal(1), 0)
        for cards in (
            "mahjong 2-star 3-star 4-star 5-star 6-star phoenix 4-jade 4-sword 4-pagoda",
            "7-jade 8-star 7-star 8-sword 9-star 9-jade 10-star phoenix dragon dog",
        ):
            hand = tuple(cards.split())
            lead = replace(view, phase=Phase.TURN, turn=0, hand=hand)
            exhaustive = (group for n in range(1, len(hand) + 1)
                          for group in combinations(hand, n))
            with patch("src.observation._candidates", return_value=exhaustive):
                expected = legal_actions(lead)
            self.assertEqual(legal_actions(lead), expected)

    def assert_hidden(self, first, second, seat=0):
        a, b = observe(first, seat), observe(second, seat)
        self.assertEqual(a, b)
        self.assertEqual(legal_actions(a), legal_actions(b))

    def test_deck_and_pending_declarations_are_private(self):
        state = GameState.deal(1)
        view = observe(state, 0)
        self.assertEqual(view.hand_sizes, (8, 8, 8, 8))
        self.assertEqual(view.hand, state.players[0].hand)
        self.assertEqual(legal_actions(view), (Decline(), Declare(True)))
        self.assert_hidden(state, replace(state, undealt=state.undealt[::-1]))
        pending = state.submit(2, Declare(True)).submit(1, Decline())
        self.assert_hidden(state, pending)
        self.assertFalse(legal_actions(observe(pending, 2)))
        result = pending.submit(0, Declare(True)).submit(3, Decline()).resolve_declarations()
        public = observe(result, 1)
        self.assertEqual(public.declarations, (Declare(True), None, Declare(True), None))
        self.assertEqual(public.public_history, (
            (Phase.GRAND, 0, Declare(True)), (Phase.GRAND, 2, Declare(True))))
        self.assertFalse(legal_actions(observe(result, 0)))
        with self.assertRaises(FrozenInstanceError):
            view.turn = 3
        with self.assertRaises(ValueError):
            observe(state, -1)

    def test_only_own_exchange_is_visible(self):
        state = GameState.deal(12)
        for i in range(4):
            state = state.submit(i, Declare(True))
        state = state.resolve_declarations()
        self.assertEqual(len(legal_actions(observe(state, 0))), 14 * 13 * 12)
        choices = [Exchange(*p.hand[:3]) for p in state.players]
        for i in (0, 2, 3):
            state = state.submit(i, choices[i])
        b = choices[1]
        first = state.submit(1, b)
        second = state.submit(1, Exchange(b.partner, b.right, b.left))
        self.assert_hidden(first, second)
        first, second = first.resolve_exchange(), second.resolve_exchange()
        self.assert_hidden(first, second)
        view = observe(first, 0)
        self.assertEqual(view.sent, choices[0])
        self.assertEqual(view.received.right, b.left)
        self.assertEqual(len(view.public_history), 4)

    def test_other_hands_do_not_affect_leads_or_responses(self):
        state = GameState(Phase.TURN, (
            Player(("mahjong", "8-star", "phoenix")), Player(("A-star",)),
            Player(("K-star",)), Player(("Q-star",))))
        other = replace(state, players=(state.players[0], *state.players[2:], state.players[1]))
        self.assert_hidden(state, other)
        self.assertFalse(legal_actions(observe(state, 2)))
        leads = legal_actions(observe(state, 0))
        self.assertEqual({p.wish for p in leads if "mahjong" in p.cards}, {None, *range(2, 15)})
        for action in leads:
            state.submit(0, action)
        trick = ((3, play("7-star", "7-jade")),)
        response = replace(state, trick=trick, wish=8)
        self.assert_hidden(response, replace(other, trick=trick, wish=8))
        self.assertEqual(legal_actions(observe(response, 0)), (play("8-star", "phoenix"),))

    def test_unselected_bomb_and_other_decisions_are_hidden(self):
        low = play("4-star", "4-sword", "4-jade", "4-pagoda")
        high = play("5-star", "5-sword", "5-jade", "5-pagoda")
        state = GameState(Phase.TURN, (
            Player(("7-star", "9-star")), Player(low.cards + ("2-star",)),
            Player(high.cards + ("3-star",)), Player(("A-jade",))))
        window = state.submit(0, play("7-star")).resolve_turn()
        self.assertEqual(legal_actions(observe(window, 1)), (Decline(), low))
        self.assertEqual(legal_actions(observe(window, 0)), (Decline(),))
        pending = window.submit(2, high).submit(1, low)
        self.assert_hidden(window, pending)
        result = pending.submit(0, Decline()).submit(3, Decline()).resolve_interrupts()
        self.assertEqual(observe(result, 0).public_history, (
            (Phase.TURN, 0, play("7-star")), (Phase.INTERRUPT, 1, low)))

    def test_passes_and_gift_remain_public_after_trick(self):
        state = GameState(Phase.TURN, (
            Player(("dragon",)), Player(("3-star",)), Player(("4-star",)), Player(("5-star",))))
        state = state.submit(0, play("dragon")).resolve_turn()
        while state.phase != Phase.GIVE_DRAGON:
            for seat in (1, 2, 3):
                state = state.submit(seat, Decline())
            state = state.resolve_interrupts()
            if state.phase == Phase.TURN:
                self.assertEqual(legal_actions(observe(state, state.turn)), (Pass(),))
                state = state.submit(state.turn, Pass()).resolve_turn()
        self.assertEqual(legal_actions(observe(state, 0)), (GiveDragon(1), GiveDragon(3)))
        result = state.submit(0, GiveDragon(3)).resolve_dragon()
        view = observe(result, 2)
        self.assertFalse(view.trick)
        self.assertEqual(view.finish_order, (0,))
        self.assertEqual(view.public_history[-1], (Phase.GIVE_DRAGON, 0, GiveDragon(3)))
        self.assertEqual([a for _, _, a in view.public_history[1:4]], [Pass()] * 3)
