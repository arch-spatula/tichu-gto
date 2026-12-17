from dataclasses import dataclass, replace
from enum import Enum, auto
from itertools import combinations
from random import Random

from src.combination import Combination, classify
from src.generator import DECK, RANKS


def card_points(cards: tuple[str, ...]) -> int:
    values = {"5": 5, "10": 10, "K": 10, "dragon": 25, "phoenix": -25}
    return sum(values.get(card.split("-")[0], 0) for card in cards)


class Phase(Enum):
    GRAND = auto()
    SMALL = auto()
    EXCHANGE = auto()
    TURN = auto()
    INTERRUPT = auto()
    GIVE_DRAGON = auto()
    ROUND_END = auto()
    MATCH_END = auto()


@dataclass(frozen=True)
class Declare:
    grand: bool


@dataclass(frozen=True)
class Decline:
    """Skip an optional declaration or bomb opportunity."""


@dataclass(frozen=True)
class Exchange:
    right: str
    partner: str
    left: str


@dataclass(frozen=True)
class Play:
    cards: tuple[str, ...]
    combination: Combination
    wish: int | None = None


@dataclass(frozen=True)
class Pass:
    """Pass during a regular turn."""


@dataclass(frozen=True)
class GiveDragon:
    recipient: int


Action = Declare | Decline | Exchange | Play | Pass | GiveDragon

_ALLOWED = {
    Phase.GRAND: (Declare, Decline),
    Phase.SMALL: (Declare, Decline),
    Phase.EXCHANGE: (Exchange,),
    Phase.TURN: (Play, Pass),
    Phase.INTERRUPT: (Play, Decline),
    Phase.GIVE_DRAGON: (GiveDragon,),
    Phase.ROUND_END: (),
    Phase.MATCH_END: (),
}


@dataclass(frozen=True)
class Player:
    hand: tuple[str, ...]
    declaration: Declare | None = None
    has_played: bool = False
    won_cards: tuple[str, ...] = ()
    sent: Exchange | None = None
    received: Exchange | None = None

    @property
    def can_declare(self) -> bool:
        return bool(self.hand) and self.declaration is None and not self.has_played


@dataclass(frozen=True)
class GameState:
    """Seats 0..3 follow play order. Seats of equal parity are partners."""

    phase: Phase
    players: tuple[Player, Player, Player, Player]
    turn: int = 0
    trick: tuple[tuple[int, Play], ...] = ()
    passed: frozenset[int] = frozenset()
    wish: int | None = None
    finish_order: tuple[int, ...] = ()
    scores: tuple[int, int] = (0, 0)
    pending: tuple[tuple[int, Action], ...] = ()
    undealt: tuple[str, ...] = ()
    after_small: Phase = Phase.EXCHANGE
    discarded: tuple[str, ...] = ()
    public_history: tuple[tuple[Phase, int, Declare | Play | Pass | GiveDragon], ...] = ()

    @classmethod
    def deal(cls, seed: int, starter: int = 0) -> "GameState":
        """Deal eight cards per seat, keeping the rest in engine state."""
        deck = list(DECK)
        Random(seed).shuffle(deck)
        return cls.deal_from_deck(deck, starter)

    @classmethod
    def deal_from_deck(cls, deck: list[str], starter: int) -> "GameState":
        if starter not in range(4):
            raise ValueError(f"Invalid starting seat {starter}")
        if len(deck) != len(DECK) or set(deck) != set(DECK):
            raise ValueError("Expected the complete deck without duplicates")
        players = tuple(
            Player(tuple(deck[(seat - starter) % 4:32:4])) for seat in range(4)
        )
        return cls(Phase.GRAND, players, turn=starter, undealt=tuple(deck[32:]))

    def offer_small(self) -> "GameState":
        """Pause before collecting turn or interrupt choices."""
        if self.phase not in (Phase.TURN, Phase.INTERRUPT) or self.pending:
            raise ValueError("Small declarations require a fresh decision boundary")
        if not any(player.can_declare for player in self.players):
            return self
        return replace(self, phase=Phase.SMALL, after_small=self.phase)

    def resolve_declarations(self) -> "GameState":
        """Publish all declarations together once every eligible seat has replied."""
        if self.phase not in (Phase.GRAND, Phase.SMALL):
            raise ValueError("Not a declaration phase")
        choices = dict(self.pending)
        players = list(self.players)
        for seat, player in enumerate(players):
            if player.can_declare and seat not in choices:
                raise ValueError(f"Seat {seat}: missing declaration decision")
            if isinstance(choices.get(seat), Declare):
                players[seat] = replace(player, declaration=choices[seat])

        if self.phase == Phase.GRAND:
            if len(self.undealt) != 24:
                raise ValueError("Expected six remaining cards per seat")
            for seat, player in enumerate(players):
                extra = self.undealt[(seat - self.turn) % 4::4]
                players[seat] = replace(player, hand=player.hand + extra)
            phase = Phase.SMALL if any(p.can_declare for p in players) else Phase.EXCHANGE
        else:
            phase = self.after_small
        declarations = tuple(
            (self.phase, seat, action) for seat, action in sorted(self.pending)
            if isinstance(action, Declare)
        )
        return replace(self, phase=phase, players=tuple(players), pending=(),
                       public_history=self.public_history + declarations,
                       undealt=(), after_small=Phase.EXCHANGE)

    def resolve_exchange(self) -> "GameState":
        """Apply all four choices together, then offer Small before the first lead."""
        if self.phase != Phase.EXCHANGE:
            raise ValueError("Not an exchange phase")
        choices = dict(self.pending)
        for seat in range(4):
            if seat not in choices:
                raise ValueError(f"Seat {seat}: missing exchange")

        players = []
        for seat, player in enumerate(self.players):
            sent = choices[seat]
            # Directions are relative to the receiver, so left and right swap.
            received = Exchange(
                right=choices[(seat + 1) % 4].left,
                partner=choices[(seat + 2) % 4].partner,
                left=choices[(seat - 1) % 4].right,
            )
            kept = tuple(c for c in player.hand if c not in (sent.right, sent.partner, sent.left))
            hand = kept + (received.right, received.partner, received.left)
            players.append(replace(player, hand=hand, sent=sent, received=received))

        leader = next(i for i, player in enumerate(players) if "mahjong" in player.hand)
        return replace(
            self, players=tuple(players), phase=Phase.TURN, turn=leader, pending=()
        ).offer_small()

    def resolve_turn(self) -> "GameState":
        if self.phase != Phase.TURN or not self.pending:
            raise ValueError("Expected a submitted turn")
        (seat, action), = self.pending
        return self._advance(seat, action)

    def resolve_interrupts(self) -> "GameState":
        """Accept at most one bomb, starting at the next regular seat."""
        if self.phase != Phase.INTERRUPT or not self.trick:
            raise ValueError("Expected a bomb window")
        choices = dict(self.pending)
        for seat, player in enumerate(self.players):
            if player.hand and seat not in choices:
                raise ValueError(f"Seat {seat}: missing bomb decision")
        for offset in range(4):
            seat = (self.turn + offset) % 4
            action = choices.get(seat)
            if isinstance(action, Play):
                return self._advance(seat, action)

        state = replace(self, phase=Phase.TURN, pending=())
        winner = self.trick[-1][0]
        if all(not p.hand or i == winner or i in self.passed
               for i, p in enumerate(self.players)):
            return state._close_trick()
        return state

    def _advance(self, seat: int, action: Play | Pass) -> "GameState":
        history = self.public_history + ((self.phase, seat, action),)
        if isinstance(action, Pass):
            state = replace(self, passed=self.passed | {seat}, pending=(), public_history=history)
        else:
            players = list(self.players)
            hand = tuple(card for card in players[seat].hand if card not in action.cards)
            players[seat] = replace(players[seat], hand=hand, has_played=True)
            order = self.finish_order if hand else self.finish_order + (seat,)
            wish = self.wish
            if wish is None or self._fulfills(action.cards):
                wish = action.wish
            state = replace(
                self, players=tuple(players), finish_order=order, wish=wish, public_history=history,
                trick=self.trick + ((seat, action),), passed=frozenset(), pending=(),
            )
            double = len(order) == 2 and order[0] % 2 == order[1] % 2
            if action.cards == ("dog",):
                # The Dog transfers the lead without creating a trick.
                state = replace(state, trick=(), discarded=self.discarded + action.cards)
                if double or len(order) == 3:
                    return state._end_round()
                partner = (seat + 2) % 4
                leader = partner if players[partner].hand else state._next_active(partner)
                return replace(state, turn=leader)
            if double:
                return state._end_round()
            if len(order) == 3:
                return state._close_trick()

        return replace(state, phase=Phase.INTERRUPT, turn=state._next_active(seat))

    def _next_active(self, seat: int) -> int:
        for offset in range(1, 5):
            other = (seat + offset) % 4
            if self.players[other].hand:
                return other
        raise ValueError("No active player")

    def _close_trick(self) -> "GameState":
        winner, last = self.trick[-1]
        if last.cards == ("dragon",):
            return replace(self, phase=Phase.GIVE_DRAGON, turn=winner)
        return self._award_trick(winner)

    def resolve_dragon(self) -> "GameState":
        if self.phase != Phase.GIVE_DRAGON or not self.pending:
            raise ValueError("Expected a submitted Dragon recipient")
        (seat, action), = self.pending
        history = self.public_history + ((self.phase, seat, action),)
        return replace(self, public_history=history)._award_trick(action.recipient)

    def _award_trick(self, recipient: int) -> "GameState":
        winner = self.trick[-1][0]
        players = list(self.players)
        cards = tuple(card for _, play in self.trick for card in play.cards)
        player = players[recipient]
        players[recipient] = replace(player, won_cards=player.won_cards + cards)
        leader = winner if players[winner].hand else self._next_active(winner)
        state = replace(
            self, players=tuple(players), turn=leader, trick=(), passed=frozenset(),
            pending=(), phase=Phase.TURN,
        )
        return state._end_round() if len(self.finish_order) == 3 else state

    def round_score(self) -> tuple[int, int]:
        """Return this round's AC and BD points without changing the final hands."""
        if self.phase not in (Phase.ROUND_END, Phase.MATCH_END):
            raise ValueError("Round is not over")
        first, second = self.finish_order[:2]
        points = [0, 0]
        if first % 2 == second % 2:
            points[first % 2] = 200
        else:
            for seat, player in enumerate(self.players):
                if seat in self.finish_order:
                    points[seat % 2] += card_points(player.won_cards)
                else:
                    # The last player's hand and captured tricks go to different recipients.
                    points[1 - seat % 2] += card_points(player.hand)
                    points[first % 2] += card_points(player.won_cards)

        for seat, player in enumerate(self.players):
            if player.declaration:
                stake = 200 if player.declaration.grand else 100
                points[seat % 2] += stake if seat == first else -stake
        return points[0], points[1]

    def _end_round(self) -> "GameState":
        ended = replace(self, phase=Phase.ROUND_END)
        ac, bd = ended.round_score()
        scores = (self.scores[0] + ac, self.scores[1] + bd)
        if max(scores) >= 1000 and scores[0] != scores[1]:
            return replace(ended, phase=Phase.MATCH_END, scores=scores)
        return replace(ended, scores=scores)

    @property
    def match_winner(self) -> int | None:
        """Return team 0 (AC) or 1 (BD) only after the match ends."""
        if self.phase != Phase.MATCH_END:
            return None
        return 0 if self.scores[0] > self.scores[1] else 1

    def next_round(self, seed: int) -> "GameState":
        if self.phase != Phase.ROUND_END:
            raise ValueError("Expected a completed round in an ongoing match")
        state = GameState.deal(seed, starter=self.finish_order[0])
        return replace(state, scores=self.scores)

    def submit(self, seat: int, action: Action) -> "GameState":
        """Collect a choice without resolving the phase or revealing other choices."""
        if seat not in range(4):
            raise ValueError(f"Invalid seat {seat}")
        if not isinstance(action, _ALLOWED[self.phase]):
            raise ValueError(f"Seat {seat}: invalid action for {self.phase.name}")
        if any(owner == seat for owner, _ in self.pending):
            raise ValueError(f"Seat {seat}: already submitted")

        player = self.players[seat]
        if isinstance(action, GiveDragon):
            if not self.trick or self.trick[-1][0] != seat or self.trick[-1][1].cards != ("dragon",):
                raise ValueError(f"Seat {seat}: not the trick winner")
            if action.recipient not in range(4) or action.recipient % 2 == seat % 2:
                raise ValueError(f"Seat {seat}: recipient must be an opponent")
        elif not player.hand:
            raise ValueError(f"Seat {seat}: no cards left")
        elif self.phase == Phase.TURN and seat != self.turn:
            raise ValueError(f"Seat {seat}: out of turn")
        elif self.phase in (Phase.GRAND, Phase.SMALL):
            if not player.can_declare:
                raise ValueError(f"Seat {seat}: no longer eligible to declare")
            if isinstance(action, Declare) and action.grand != (self.phase == Phase.GRAND):
                raise ValueError(f"Seat {seat}: wrong declaration")

        if isinstance(action, Exchange):
            cards = {action.right, action.partner, action.left}
            if len(cards) != 3 or not cards.issubset(player.hand):
                raise ValueError(f"Seat {seat}: invalid exchange")
        if isinstance(action, Pass) and not self.trick:
            raise ValueError(f"Seat {seat}: cannot pass on lead")
        if isinstance(action, Play):
            self._validate_play(seat, action)
        if self.phase == Phase.TURN and self.wish is not None:
            skips_wish = isinstance(action, Pass) or not self._fulfills(action.cards)
            if skips_wish and self._can_fulfill():
                raise ValueError(f"Seat {seat}: must fulfill wish for {self.wish}")

        return replace(self, pending=self.pending + ((seat, action),))

    def _fulfills(self, cards: tuple[str, ...]) -> bool:
        rank = RANKS[self.wish - 2]
        return any(card.split("-")[0] == rank for card in cards)

    def _can_fulfill(self) -> bool:
        hand = self.players[self.turn].hand
        if not self._fulfills(hand):
            return False
        if not self.trick:
            return True  # A requested card can always lead as a single.
        previous = self.trick[-1][1].combination
        # Normal responses match length. Bombs may also beat any ordinary play.
        for cards in combinations(hand, previous.size):
            if self._fulfills(cards) and classify(list(cards), previous):
                return True
        rank = RANKS[self.wish - 2]
        matching = [card for card in hand if card.split("-")[0] == rank]
        if len(matching) == 4 and classify(matching, previous):
            return True
        for card in matching:
            suit = card.split("-")[1]
            suited = [c for c in hand if c.endswith("-" + suit)]
            for size in range(5, len(suited) + 1):
                for cards in combinations(suited, size):
                    if card in cards and classify(list(cards), previous):
                        return True
        return False

    def _validate_play(self, seat: int, action: Play) -> None:
        previous = self.trick[-1][1].combination if self.trick else None
        if self.phase == Phase.INTERRUPT and (not previous or action.combination.kind != "bomb"):
            raise ValueError(f"Seat {seat}: only a bomb can interrupt a trick")
        if not set(action.cards).issubset(self.players[seat].hand):
            raise ValueError(f"Seat {seat}: cards not in hand")
        if action.combination not in classify(list(action.cards), previous):
            raise ValueError(f"Seat {seat}: invalid combination")
        if action.wish is not None and (
            "mahjong" not in action.cards or action.wish not in range(2, 15)
        ):
            raise ValueError(f"Seat {seat}: invalid wish")
