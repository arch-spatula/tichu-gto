import unittest
from dataclasses import replace

from src.exchange_candidate import ExchangeBot
from src.game import Declare, GameState, Phase
from src.grand_eval import GrandBot
from src.observation import legal_actions, observe
from src.replay import replay
from src.runner import run_match


class ExchangeCandidateTests(unittest.TestCase):
    def test_public_declarations_and_relative_directions(self):
        hand = tuple("dog mahjong dragon phoenix 2-star 3-star 4-star 5-star 6-jade 7-star 8-star 9-star 10-star A-star".split())
        for seat in range(4):
            view = replace(observe(GameState.deal(1), seat), phase=Phase.EXCHANGE, hand=hand)
            actions = legal_actions(view)
            for own in (None, Declare(False), Declare(True)):
                for partner in (None, Declare(False), Declare(True)):
                    declarations = [None] * 4
                    declarations[seat] = own
                    declarations[(seat + 2) % 4] = partner
                    current = replace(view, declarations=tuple(declarations))
                    expected = GrandBot(0).exchange(current)
                    if not partner:
                        expected = replace(expected, partner="dog") if own else replace(expected, left="dog")
                    actual = ExchangeBot(0).choose(current, actions)
                    self.assertEqual(actual, expected)
                    self.assertIn(actual, actions)

    def test_no_dog_uses_baseline_exchange(self):
        view = replace(observe(GameState.deal(1), 0), phase=Phase.EXCHANGE,
                       hand=tuple("mahjong dragon phoenix 2-star 3-star 4-star 5-star 6-jade 7-star 8-star 9-star 10-star J-star A-star".split()))
        self.assertEqual(ExchangeBot(0).exchange(view), GrandBot(0).exchange(view))

    def test_round_replays(self):
        record = run_match(42, single_round=True, baseline=ExchangeBot)
        self.assertEqual(replay(record.dumps()), record.state)
