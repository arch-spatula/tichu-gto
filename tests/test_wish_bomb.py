import unittest
from dataclasses import replace

from src.combination import classify
from src.game import Decline, GameState, Pass, Phase, Play, Player
from src.generator import SUITS


def play(*cards, wish=None):
    return Play(cards, classify(list(cards))[0], wish)


def bomb(rank):
    return play(*(f"{rank}-{suit}" for suit in SUITS))


def respond(state, requests=None):
    for seat, action in (requests or {}).items():
        state = state.submit(seat, action)
    for seat, player in enumerate(state.players):
        if player.hand and seat not in (requests or {}):
            state = state.submit(seat, Decline())
    return state.resolve_interrupts()


def advance(state, action):
    return state.submit(state.turn, action).resolve_turn()


class WishTests(unittest.TestCase):
    def facing(self, previous, *hand):
        return GameState(Phase.TURN, (
            Player(hand), Player(("2-jade",)), Player(("3-jade",)), Player(("4-jade",))),
            trick=((3, previous),), wish=8)

    def test_w01_requires_real_eight_with_phoenix(self):
        pair = play("7-star", "7-jade")
        state = self.facing(pair, "8-star", "phoenix", "K-star")
        with self.assertRaisesRegex(ValueError, "must fulfill"):
            state.submit(0, Pass())
        with self.assertRaisesRegex(ValueError, "must fulfill"):
            state.submit(0, play("K-star", "phoenix"))
        self.assertIsNone(advance(state, play("8-star", "phoenix")).wish)
        state = self.facing(pair, "phoenix", "K-star")
        self.assertEqual(advance(state, play("K-star", "phoenix")).wish, 8)

    def test_w02_unplayable_wish_survives_trick(self):
        state = self.facing(play("9-star", "9-jade"), "8-star", "8-jade", "K-star")
        for _ in range(3):
            state = respond(advance(state, Pass()))
        self.assertFalse(state.trick)
        self.assertEqual(state.wish, 8)

    def test_phoenix_standing_for_eight_does_not_clear_wish(self):
        previous = play("2-star", "3-star", "4-star", "5-star", "6-jade")
        straight = play("6-star", "7-star", "phoenix", "9-star", "10-star")
        state = self.facing(previous, *straight.cards)
        self.assertEqual(straight.combination.phoenix_rank, 8)
        self.assertEqual(advance(state, straight).wish, 8)

    def test_w03_bomb_required_only_if_strong_enough(self):
        eight = bomb("8")
        state = self.facing(play("dragon"), *eight.cards, "A-star")
        with self.assertRaisesRegex(ValueError, "must fulfill"):
            state.submit(0, Pass())
        self.assertIsNone(advance(state, eight).wish)
        state = self.facing(bomb("9"), *eight.cards)
        self.assertEqual(advance(state, Pass()).wish, 8)
        flush = play("6-star", "7-star", "8-star", "9-star", "10-star")
        state = self.facing(bomb("K"), *flush.cards)
        with self.assertRaisesRegex(ValueError, "must fulfill"):
            state.submit(0, Pass())
        self.assertIsNone(advance(state, flush).wish)

    def test_w04_interrupt_exempt_then_lead_forced(self):
        kings = bomb("K")
        state = GameState(Phase.TURN, (
            Player(("mahjong", "2-star")), Player(kings.cards + ("8-star", "9-star")),
            Player(("4-star",)), Player(("5-star",))))
        window = advance(state, play("mahjong", wish=8))
        state = respond(respond(window, {1: kings}))
        for _ in range(3):
            state = respond(advance(state, Pass()))
        self.assertEqual(state.turn, 1)
        with self.assertRaisesRegex(ValueError, "must fulfill"):
            state.submit(1, play("9-star"))
        self.assertIsNone(advance(state, play("8-star")).wish)

    def test_w05_straight_can_set_wish_and_interrupt_can_clear_it(self):
        straight = play("mahjong", "2-star", "3-star", "4-star", "5-star", wish=8)
        state = GameState(Phase.TURN, (
            Player(straight.cards + ("J-jade",)), Player(bomb("8").cards),
            Player(("7-star",)), Player(("6-star",))))
        for invalid in (1, 15):
            with self.assertRaises(ValueError):
                state.submit(0, replace(straight, wish=invalid))
        window = advance(state, straight)
        self.assertEqual(window.wish, 8)
        self.assertIsNone(respond(window, {1: bomb("8")}).wish)


class BombTests(unittest.TestCase):
    def setUp(self):
        state = GameState(Phase.TURN, (
            Player(("7-star",) + bomb("2").cards), Player(("3-star",) + bomb("K").cards),
            Player(("5-star",) + bomb("4").cards), Player(("6-star",) + bomb("9").cards)))
        self.window = advance(state, play("7-star"))

    def test_b01_self_bomb_and_missing_reply(self):
        with self.assertRaisesRegex(ValueError, "missing bomb"):
            self.window.submit(0, bomb("2")).resolve_interrupts()
        state = respond(self.window, {0: bomb("2")})
        self.assertEqual(state.finish_order, (0,))
        self.assertEqual(state.phase, Phase.INTERRUPT)
        self.assertEqual(respond(state).turn, 1)

    def test_b02_last_pass_allows_bomb(self):
        state = respond(self.window)
        for _ in range(2):
            state = respond(advance(state, Pass()))
        window = advance(state, Pass())
        self.assertEqual(window.passed, {1, 2, 3})
        state = respond(window, {2: bomb("4")})
        self.assertFalse(state.passed)
        self.assertEqual(respond(state).turn, 3)
        self.assertEqual(len(state.trick), 2)

    def test_b03_priority_independent_of_arrival_and_rebid_required(self):
        state = respond(self.window, {3: bomb("9"), 2: bomb("4")})
        self.assertEqual(state, respond(self.window, {2: bomb("4"), 3: bomb("9")}))
        self.assertEqual(state.trick[-1][0], 2)
        self.assertEqual(state.players[3], self.window.players[3])
        self.assertFalse(state.pending)
        self.assertEqual(respond(state).trick[-1][0], 2)
        self.assertEqual(respond(state, {3: bomb("9")}).trick[-1][0], 3)

    def test_b04_weaker_bomb_invalid_after_stronger_wins(self):
        state = respond(self.window, {2: bomb("4"), 1: bomb("K")})
        self.assertEqual(state.trick[-1][0], 1)
        with self.assertRaises(ValueError):
            state.submit(2, bomb("4"))

    def test_interrupt_after_last_pass_wraps_priority_to_original_leader(self):
        state = respond(self.window)
        for _ in range(2):
            state = respond(advance(state, Pass()))
        state = respond(advance(state, Pass()), {1: bomb("K"), 0: bomb("2")})
        self.assertEqual(state.trick[-1][0], 0)
        self.assertEqual(state.turn, 1)
