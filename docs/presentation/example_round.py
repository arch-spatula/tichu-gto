"""Replay the presentation's example round (slides 06-12) in the real engine.

Seat 0 is "me", 1 the right opponent, 2 the partner, 3 the left opponent.
Decisions shown on the slides are scripted; everything after the Dragon trick
is played by four BlockBots. Cards the slides do not show are dealt from the
first seed whose deal satisfies the slides' constraints.

    PYTHONPATH=. python3 -B docs/presentation/example_round.py
"""

import json
from dataclasses import replace
from pathlib import Path
from random import Random

from src.block import BlockBot
from src.game import Decline, Declare, Exchange, GiveDragon, Pass, Phase, Play, card_points
from src.generator import DECK
from src.observation import legal_actions, observe
from src.replay import Recorder, replay

SUIT = {"♣": "jade", "♠": "sword", "♦": "pagoda", "♥": "star"}


def card(text):
    return f"{text[:-1]}-{SUIT[text[-1]]}"


FIRST8 = [card(c) for c in "3♣ 5♥ 6♠ 7♦ 9♣ J♠ K♥ A♠".split()]
EXTRA6 = [card(c) for c in "2♦ 8♥ Q♣ K♣ A♦".split()] + ["dragon"]
NEEDS = {1: {card("J♥")}, 2: {"phoenix"},
         3: {"mahjong", card("10♦")}}
SENDS = {0: Exchange(right=card("3♣"), partner=card("Q♣"), left=card("2♦")),
         1: {"left": card("J♥")}, 2: {"partner": "phoenix"}, 3: {"right": "mahjong"}}


def build_deck(seed):
    rest = [c for c in DECK if c not in FIRST8 + EXTRA6]
    fixed = {c: s for s, cards in NEEDS.items() for c in cards}
    free = [c for c in rest if c not in fixed]
    Random(seed).shuffle(free)
    hands = {0: FIRST8 + EXTRA6}
    for seat in (1, 2, 3):
        mine = sorted(c for c, s in fixed.items() if s == seat)
        take = 14 - len(mine)
        cards = mine + free[:take]
        free = free[take:]
        Random(f"{seed}:{seat}").shuffle(cards)
        hands[seat] = cards
    first = [hands[s][:8] for s in range(4)]
    extra = [hands[s][8:] for s in range(4)]
    return [first[s][i] for i in range(8) for s in range(4)] + \
           [extra[s][i] for i in range(6) for s in range(4)]


def forced_exchange(bot_choice, forced):
    fields = {"right": bot_choice.right, "partner": bot_choice.partner, "left": bot_choice.left}
    (slot, value), = forced.items()
    for other, held in fields.items():
        if held == value and other != slot:
            fields[other] = fields[slot]
    fields[slot] = value
    return Exchange(**fields)


class Script:
    """Scripted choices for the slide decisions, BlockBot afterwards."""

    def __init__(self):
        self.bots = [BlockBot(0) for _ in range(4)]
        self.done = False

    def choose(self, state, seat, view, actions):
        bot = self.bots[seat].choose(view, actions)
        if self.done:
            return bot
        phase = state.phase
        if phase == Phase.GRAND:
            return Decline()
        if phase == Phase.SMALL:
            exchanged = state.players[0].received is not None
            return Declare(False) if exchanged and seat == 0 else Decline()
        if phase == Phase.EXCHANGE:
            return SENDS[0] if seat == 0 else forced_exchange(bot, SENDS[seat])
        if phase == Phase.INTERRUPT:
            return Decline()
        if phase == Phase.GIVE_DRAGON:
            self.done = True
            return GiveDragon(3)
        trick = [p.cards for _, p in state.trick]
        want = {0: ("mahjong",), 1: (card("3♣"),), 3: (card("10♦"),)}
        if seat == 0 and trick:
            want[0] = ("dragon",)
        if seat == 2 or (trick and trick[-1] == ("dragon",)):
            return Pass()
        for action in actions:
            if isinstance(action, Play) and action.cards == want[seat] and \
                    (action.cards != ("mahjong",) or action.wish == 3):
                return action
        raise ValueError(f"seat {seat}: scripted play unavailable")


def play(seed):
    record = Recorder(None, deck=build_deck(seed))
    script = Script()
    while record.state.phase != Phase.ROUND_END:
        state = record.state
        for seat in range(4):
            view = observe(state, seat)
            actions = legal_actions(view)
            if actions:
                choice = script.choose(state, seat, view, actions)
                if choice not in actions:
                    raise ValueError(f"seat {seat}: illegal {choice!r}")
                record.submit(seat, choice)
        record.resolve()
        if state.phase not in (Phase.EXCHANGE, Phase.SMALL) and record.state.phase in (
                Phase.TURN, Phase.INTERRUPT) and any(p.can_declare for p in record.state.players):
            record.offer_small()
    return record


def first_valid():
    for seed in range(1000):
        try:
            record = play(seed)
        except ValueError:
            continue
        return seed, record
    raise RuntimeError("no deal reproduces the slides")


if __name__ == "__main__":
    seed, record = first_valid()
    data = record.dumps()
    end = replay(data)
    Path(__file__).with_name("example_round.json").write_text(data)
    names = ["나", "오른쪽 상대", "파트너", "왼쪽 상대"]
    order = end.finish_order + tuple(s for s in range(4) if s not in end.finish_order)
    print(json.dumps({
        "seed": seed,
        "finish": [names[s] for s in order],
        "won_points": [card_points(p.won_cards) for p in end.players],
        "last_hand_points": card_points(end.players[order[-1]].hand),
        "declarations": [str(p.declaration) for p in end.players],
        "round_score_ours_theirs": end.round_score(),
    }, ensure_ascii=False, indent=1))
