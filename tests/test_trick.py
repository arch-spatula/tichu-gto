import unittest

from src.combination import classify
from src.game import Decline, GameState, GiveDragon, Pass, Phase, Play, Player


def turn(state, *cards):
    if cards:
        previous = state.trick[-1][1].combination if state.trick else None
        combination, = classify(list(cards), previous)
        action = Play(cards, combination)
    else:
        action = Pass()
    state = state.submit(state.turn, action).resolve_turn()
    if state.phase == Phase.INTERRUPT:
        for seat, player in enumerate(state.players):
            if player.hand:
                state = state.submit(seat, Decline())
        return state.resolve_interrupts()
    return state


class TrickTests(unittest.TestCase):
    def setUp(self):
        self.state = GameState(Phase.TURN, (
            Player(("5-star", "K-star")), Player(("8-jade", "2-jade")),
            Player(("7-star", "Q-star")), Player(("10-star", "J-star")),
        ))

    def test_t01_pass_then_reenter_or_concede(self):
        state = turn(self.state, "5-star")
        self.assertEqual(self.state.players[0].hand, ("5-star", "K-star"))
        self.assertEqual(state.players[0].hand, ("K-star",))
        self.assertFalse(state.players[0].can_declare)
        state = turn(state)
        self.assertTrue(state.players[1].can_declare)
        self.assertEqual(state.passed, {1})
        state = turn(state, "7-star")
        self.assertFalse(state.passed)
        state = turn(turn(state))
        self.assertEqual(state.turn, 1)
        self.assertEqual(state.passed, {0, 3})

        reentered = turn(state, "8-jade")
        self.assertEqual(reentered.turn, 2)
        self.assertFalse(reentered.passed)
        self.assertEqual(len(reentered.trick), 3)
        conceded = turn(state)
        self.assertEqual(conceded.turn, 2)
        self.assertEqual(conceded.players[2].won_cards, ("5-star", "7-star"))
        self.assertFalse(conceded.trick)
        self.assertFalse(conceded.passed)
        self.assertFalse(conceded.pending)
        with self.assertRaises(ValueError):
            conceded.submit(2, Pass())

    def test_t02_outgoing_winner_needs_all_three_passes(self):
        state = GameState(Phase.TURN, (Player(("5-star",)), *self.state.players[1:]))
        state = turn(state, "5-star")
        self.assertEqual(state.finish_order, (0,))
        state = turn(turn(state))
        self.assertEqual(state.turn, 3)
        self.assertTrue(state.trick)
        state = turn(state)
        self.assertEqual(state.players[0].won_cards, ("5-star",))
        self.assertEqual(state.turn, 1)
        self.assertFalse(state.trick)

    def test_skip_finished_seats_and_append_winnings(self):
        state = GameState(Phase.TURN, (
            Player(()), Player(()), Player(("3-star", "3-jade", "4-jade"), won_cards=("K-star",)),
            Player(("6-star", "7-jade"))), turn=2, finish_order=(0, 1))
        state = turn(state, "3-star", "3-jade")
        self.assertEqual(state.turn, 3)
        state = turn(state)
        self.assertEqual(state.turn, 2)
        self.assertEqual(state.players[2].won_cards, ("K-star", "3-star", "3-jade"))
        state = turn(state, "4-jade")
        self.assertEqual(state.finish_order, (0, 1, 2))
        self.assertEqual(state.phase, Phase.ROUND_END)
        self.assertFalse(state.trick)
        self.assertEqual(state.players[2].won_cards[-1], "4-jade")

    def test_outgoing_winner_skips_finished_neighbor(self):
        state = GameState(Phase.TURN, (
            Player(("5-star",)), Player(()), *self.state.players[2:]), finish_order=(1,))
        state = turn(state, "5-star")
        self.assertEqual(state.turn, 2)
        state = turn(turn(state))
        self.assertEqual(state.turn, 2)
        self.assertFalse(state.trick)
        self.assertEqual(state.finish_order, (1, 0))

    def test_double_victory_stops_immediately(self):
        state = GameState(Phase.TURN, (
            Player(()), self.state.players[1], Player(("7-star",)), self.state.players[3]),
            turn=2, finish_order=(0,))
        state = turn(state, "7-star")
        self.assertEqual(state.phase, Phase.ROUND_END)
        self.assertEqual(state.finish_order, (0, 2))
        with self.assertRaises(ValueError):
            state.submit(3, Pass())

    def test_t03_dog_transfers_lead_without_a_trick(self):
        state = GameState(Phase.TURN, (Player(("dog", "3-star")), *self.state.players[1:]))
        state = turn(state, "dog")
        self.assertEqual(state.turn, 2)
        self.assertEqual(state.discarded, ("dog",))
        self.assertFalse(state.trick)
        self.assertTrue(state.players[0].has_played)
        self.assertFalse(any(p.won_cards for p in state.players))
        self.assertEqual(turn(state, "7-star").turn, 3)

    def test_t03_dog_skips_finished_partner(self):
        state = GameState(Phase.TURN, (
            Player(("dog", "3-star")), self.state.players[1], Player(()), self.state.players[3]),
            finish_order=(2,))
        self.assertEqual(turn(state, "dog").turn, 3)

    def test_last_dog_respects_finish_order(self):
        state = GameState(Phase.TURN, (Player(("dog",)), *self.state.players[1:]))
        result = turn(state, "dog")
        self.assertEqual(result.finish_order, (0,))
        self.assertEqual(result.turn, 2)
        for order in ((2,), (1, 2)):
            players = tuple(Player(()) if i in order else p for i, p in enumerate(state.players))
            result = turn(GameState(Phase.TURN, players, finish_order=order), "dog")
            self.assertEqual(result.phase, Phase.ROUND_END)
            self.assertEqual(result.finish_order, order + (0,))
            self.assertEqual(result.discarded, ("dog",))
            self.assertFalse(result.trick)

    def test_t04_dragon_gives_whole_trick_but_retains_lead(self):
        state = GameState(Phase.TURN, (
            Player(("dragon", "4-star")), self.state.players[1], self.state.players[2],
            Player(("A-star", "6-star"), won_cards=("5-jade",))), turn=3)
        state = turn(turn(state, "A-star"), "dragon")
        state = turn(turn(turn(state)))
        self.assertEqual(state.phase, Phase.GIVE_DRAGON)
        with self.assertRaises(ValueError):
            state.resolve_dragon()
        state = state.submit(0, GiveDragon(3)).resolve_dragon()
        self.assertEqual(state.players[3].won_cards, ("5-jade", "A-star", "dragon"))
        self.assertFalse(state.players[0].won_cards)
        self.assertEqual(state.turn, 0)
        self.assertEqual(state.phase, Phase.TURN)
        self.assertFalse(state.pending or state.trick or state.passed)

    def test_t04_bomb_beats_dragon_without_gift(self):
        bomb = ("4-star", "4-jade", "4-pagoda", "4-sword")
        state = GameState(Phase.TURN, (
            Player(("dragon", "3-star")), Player(bomb + ("8-star",)), *self.state.players[2:]))
        state = turn(turn(state, "dragon"), *bomb)
        state = turn(turn(turn(state)))
        self.assertEqual(state.phase, Phase.TURN)
        self.assertEqual(state.turn, 1)
        self.assertEqual(state.players[1].won_cards, ("dragon",) + bomb)

    def test_mahjong_and_single_phoenix_in_sequence(self):
        state = GameState(Phase.TURN, (
            Player(("mahjong", "3-star")), Player(("phoenix", "4-jade")),
            Player(("2-star", "5-star")), self.state.players[3]))
        state = turn(turn(state, "mahjong"), "phoenix")
        self.assertEqual(state.trick[-1][1].combination.value, 1.5)
        state = turn(state, "2-star")
        self.assertEqual(state.turn, 3)

    def test_last_dragon_waits_for_recipient(self):
        state = GameState(Phase.TURN, (
            Player(()), Player(()), Player(("dragon",)), self.state.players[3]),
            turn=2, finish_order=(0, 1))
        state = turn(state, "dragon")
        self.assertEqual(state.phase, Phase.GIVE_DRAGON)
        self.assertEqual(state.finish_order, (0, 1, 2))
        self.assertEqual(state.trick[-1][0], 2)
        self.assertFalse(state.players[2].won_cards)
        state = state.submit(2, GiveDragon(1)).resolve_dragon()
        self.assertEqual(state.phase, Phase.ROUND_END)
        self.assertEqual(state.players[1].won_cards, ("dragon",))
        self.assertFalse(state.trick)

    def test_requires_pending_turn(self):
        with self.assertRaises(ValueError):
            self.state.resolve_turn()
        with self.assertRaises(ValueError):
            GameState.deal(1).resolve_turn()
