import unittest
from dataclasses import replace

from src.baseline import BaselineBot
from src.combination import classify
from src.game import Declare, Decline, Exchange, GameState, GiveDragon, Pass, Phase, Play, Player
from src.observation import legal_actions, observe
from src.replay import replay
from src.runner import run_match


def play(*cards):
    return Play(cards, classify(list(cards))[0])


class BaselineTests(unittest.TestCase):
    def choose(self, hand, phase=Phase.TURN, **fields):
        state = GameState(phase, (
            Player(tuple(hand.split())), Player(("J-jade",)), Player(("Q-jade",)),
            Player(("K-jade", "K-star"))))
        view = replace(observe(state, 0), **fields)
        actions = legal_actions(view)
        choice = BaselineBot(7).choose(view, actions)
        self.assertIn(choice, actions)
        return choice

    def test_conservative_declarations(self):
        grand = "dragon phoenix A-star 2-star 3-star 5-jade 6-jade 9-jade"
        self.assertEqual(self.choose(grand, Phase.GRAND), Declare(True))
        self.assertEqual(self.choose(grand.replace("dragon", "dog"), Phase.GRAND), Decline())
        small = "dragon A-star 2-star 2-jade 3-star 3-jade 4-jade 4-star 5-star 6-jade 7-star 8-star 9-star 10-star"
        self.assertEqual(self.choose(small, Phase.SMALL), Declare(False))
        self.assertEqual(self.choose(small, Phase.SMALL, finish_order=(1,)), Decline())
        self.assertEqual(self.choose(small, Phase.SMALL,
                                     declarations=(None, None, Declare(True), None)), Decline())
        scattered = "dragon A-star 2-star 2-jade 4-star 4-jade 6-star 6-jade 8-star 8-jade 10-star 10-jade Q-star Q-sword"
        self.assertEqual(self.choose(scattered, Phase.SMALL), Decline())

    def test_exchange_supports_declaring_partner_and_preserves_own_strength(self):
        hand = "dog mahjong dragon phoenix 2-star 3-star 4-star 5-star 6-jade 7-star 8-star 9-star 10-star A-star"
        partner = self.choose(hand, Phase.EXCHANGE, declarations=(None, None, Declare(True), None))
        self.assertEqual(partner, Exchange("2-star", "phoenix", "3-star"))
        own = self.choose(hand, Phase.EXCHANGE, declarations=(Declare(True), None, None, None))
        self.assertEqual(own, Exchange("2-star", "4-star", "3-star"))

    def test_lead_preserves_pairs_and_responses_use_low_cards(self):
        hand = "2-star 2-jade 6-jade 8-star"
        self.assertEqual(self.choose(hand), play("2-star", "2-jade"))
        self.assertEqual(self.choose(hand, trick=((1, play("3-star")),)), play("6-jade"))
        self.assertEqual(self.choose(hand, trick=((2, play("3-star")),)), Pass())
        self.assertEqual(self.choose(hand, trick=((2, play("3-star")),), wish=8), play("8-star"))

    def test_partner_declaration_takes_priority_over_finishing(self):
        trick = ((2, play("7-star")),)
        self.assertEqual(self.choose("8-star", trick=trick), play("8-star"))
        self.assertEqual(self.choose("8-star", trick=trick,
                                     declarations=(None, None, Declare(False), None)), Pass())

    def test_bomb_only_for_finish_or_threat(self):
        bomb = "4-star 4-jade 4-sword 4-pagoda"
        trick = ((3, play("dragon")),)
        self.assertEqual(self.choose(bomb + " 7-star", Phase.INTERRUPT, trick=trick), Decline())
        self.assertEqual(self.choose(bomb, Phase.INTERRUPT, trick=trick), play(*bomb.split()))
        self.assertEqual(self.choose(bomb + " 7-star", Phase.INTERRUPT, trick=trick,
                                     hand_sizes=(5, 1, 1, 1)), play(*bomb.split()))

    def test_wish_and_dragon(self):
        sent = Exchange("3-star", "9-star", "6-jade")
        self.assertEqual(self.choose("mahjong 8-star", sent=sent).wish, 3)
        gift = self.choose("", Phase.GIVE_DRAGON, trick=((0, play("dragon")),))
        self.assertEqual(gift, GiveDragon(3))

    def test_four_baselines_replay(self):
        record = run_match(12, single_round=True, baseline=BaselineBot)
        self.assertEqual(record.state.phase, Phase.ROUND_END)
        self.assertEqual(replay(record.dumps()), record.state)
