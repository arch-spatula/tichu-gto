from dataclasses import dataclass
from itertools import combinations, permutations

from src.combination import classify
from src.game import Action, Declare, Decline, Exchange, GameState, GiveDragon, Pass, Phase, Play
from src.generator import RANKS, SUITS


@dataclass(frozen=True, slots=True)
class Observation:
    seat: int
    hand: tuple[str, ...]
    sent: Exchange | None
    received: Exchange | None
    can_declare: bool
    submitted: bool
    phase: Phase
    turn: int
    hand_sizes: tuple[int, ...]
    declarations: tuple[Declare | None, ...]
    trick: tuple[tuple[int, Play], ...]
    passed: frozenset[int]
    wish: int | None
    finish_order: tuple[int, ...]
    scores: tuple[int, int]
    public_history: tuple[tuple[Phase, int, Declare | Play | Pass | GiveDragon], ...]


def observe(state: GameState, seat: int) -> Observation:
    if seat not in range(4):
        raise ValueError(f"Invalid seat {seat}")
    player = state.players[seat]
    return Observation(
        seat=seat, hand=player.hand, sent=player.sent, received=player.received,
        can_declare=player.can_declare, submitted=any(i == seat for i, _ in state.pending),
        phase=state.phase, turn=state.turn,
        hand_sizes=tuple(len(p.hand) for p in state.players),
        declarations=tuple(p.declaration for p in state.players),
        trick=state.trick, passed=state.passed, wish=state.wish,
        finish_order=state.finish_order, scores=state.scores,
        public_history=state.public_history,
    )


def _candidates(view: Observation):
    hand = view.hand
    if view.phase == Phase.TURN:
        if not view.trick:
            for size in range(1, len(hand) + 1):
                yield from combinations(hand, size)
            return
        yield from combinations(hand, view.trick[-1][1].combination.size)

    # Bombs can differ in length from the trick. Avoid repeating ordinary candidates.
    skip = view.trick[-1][1].combination.size if view.phase == Phase.TURN else None
    if skip != 4:
        for rank in RANKS:
            four = tuple(c for c in hand if c.startswith(rank + "-"))
            if len(four) == 4:
                yield four
    for suit in SUITS:
        suited = tuple(c for c in hand if c.endswith("-" + suit))
        for size in range(5, len(suited) + 1):
            if size != skip:
                yield from combinations(suited, size)


def legal_actions(view: Observation) -> tuple[Action, ...]:
    """Enumerate choices using only information available to this seat."""
    if view.submitted:
        return ()
    if view.phase == Phase.GIVE_DRAGON:
        if view.trick and view.trick[-1][0] == view.seat:
            return tuple(GiveDragon(i) for i in range(4) if i % 2 != view.seat % 2)
        return ()
    if not view.hand:
        return ()
    if view.phase in (Phase.GRAND, Phase.SMALL):
        return (Decline(), Declare(view.phase == Phase.GRAND)) if view.can_declare else ()
    if view.phase == Phase.EXCHANGE:
        return tuple(Exchange(*cards) for cards in permutations(view.hand, 3))
    if view.phase == Phase.TURN:
        if view.turn != view.seat:
            return ()
    elif view.phase != Phase.INTERRUPT:
        return ()

    previous = view.trick[-1][1].combination if view.trick else None
    plays = []
    for cards in _candidates(view):
        for combo in classify(list(cards), previous):
            if view.phase == Phase.INTERRUPT and combo.kind != "bomb":
                continue
            plays.append(Play(cards, combo))
            if "mahjong" in cards:
                plays.extend(Play(cards, combo, rank) for rank in range(2, 15))

    if view.phase == Phase.INTERRUPT:
        return (Decline(), *plays)
    if view.wish is not None:
        prefix = RANKS[view.wish - 2] + "-"
        forced = tuple(p for p in plays if any(c.startswith(prefix) for c in p.cards))
        if forced:
            return forced
    return (Pass(), *plays) if previous else tuple(plays)
