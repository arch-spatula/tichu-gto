"""Evaluation-only paired Grand Tichu samples. Decks must never reach bots."""

from dataclasses import dataclass
from math import comb
from random import Random

from src import runner
from src.baseline import BaselineBot
from src.game import Declare, Decline, Phase
from src.generator import DECK


class CallBot(BaselineBot):
    def declare(self, view):
        return Declare(True) if view.phase == Phase.GRAND else super().declare(view)


class SkipBot(BaselineBot):
    def declare(self, view):
        return Decline() if view.phase == Phase.GRAND else super().declare(view)


def play_pair(seed, seat, deck=None):
    records = [
        runner.run_match(seed, single_round=True, baseline=BaselineBot, candidate=bot,
                         seat=seat, deck=deck)
        for bot in (CallBot, SkipBot)
    ]
    call, skip = records
    if call.events[0] != skip.events[0]:
        raise ValueError(f"Different deals for seed {seed}")
    if (call.state.players[seat].declaration != Declare(True)
            or skip.state.players[seat].declaration == Declare(True)):
        raise ValueError(f"Wrong Grand decisions for seed {seed}")
    return call, skip


@dataclass(frozen=True)
class Bucket:
    dragon: bool
    phoenix: bool
    aces: int

    @property
    def probability(self):
        other = 8 - self.dragon - self.phoenix - self.aces
        return comb(4, self.aces) * comb(50, other) / comb(56, 8)


BUCKETS = tuple(Bucket(d, p, a) for d, p in (
    (False, False), (True, False), (False, True), (True, True)
) for a in range(5))
ACES = tuple(card for card in DECK if card.startswith("A-"))
OTHER = tuple(c for c in DECK if c not in ACES and c not in ("dragon", "phoenix"))


def sample_plan(first_seed, per_bucket=250):
    """One natural deal and one stratified deal per pair of consecutive seeds."""
    for i in range(per_bucket * len(BUCKETS)):
        yield first_seed + 2 * i, None
        yield first_seed + 2 * i + 1, BUCKETS[i % len(BUCKETS)]


def sample_deck(seed, bucket=None):
    seat = Random(f"seat:{seed}").randrange(4)
    rng = Random(f"range:{seed}")
    if bucket is None:
        deck = list(DECK)
        rng.shuffle(deck)
        return seat, deck
    if bucket not in BUCKETS:
        raise ValueError("Unknown Grand bucket")
    hand = rng.sample(ACES, bucket.aces)
    if bucket.dragon:
        hand.append("dragon")
    if bucket.phoenix:
        hand.append("phoenix")
    hand.extend(rng.sample(OTHER, 8 - len(hand)))
    rng.shuffle(hand)
    rest = [card for card in DECK if card not in hand]
    rng.shuffle(rest)
    deck = [hand.pop() if i < 32 and i % 4 == seat else rest.pop() for i in range(56)]
    return seat, deck


def outcome(state, seat):
    order = state.finish_order
    # A double victory leaves the two opponents unranked.
    rank = order.index(seat) + 1 if seat in order else (4 if len(order) == 3 else None)
    declaration = state.players[seat].declaration
    team = seat % 2
    return {
        "scores": state.scores,
        "margin": state.scores[team] - state.scores[1 - team],
        "rank": rank,
        "declaration": "none" if not declaration else "grand" if declaration.grand else "small",
    }


def compare(seed, bucket=None):
    seat, deck = sample_deck(seed, bucket)
    hand = deck[seat:32:4]
    actual = Bucket("dragon" in hand, "phoenix" in hand, sum(c in ACES for c in hand))
    if bucket is not None and actual != bucket:
        raise ValueError("Deal does not match requested bucket")
    call, skip = (outcome(record.state, seat) for record in play_pair(seed, seat, deck))
    return {
        "seed": seed, "seat": seat, "starter": 0, "deck": deck, "hand": hand,
        "method": "natural" if bucket is None else "stratified",
        "bucket": actual, "natural_probability": actual.probability,
        "sampling_probability": actual.probability if bucket is None else 1 / len(BUCKETS),
        "call": call, "skip": skip, "delta": call["margin"] - skip["margin"],
    }
