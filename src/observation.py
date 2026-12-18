from collections import Counter, defaultdict
from functools import lru_cache
from dataclasses import dataclass
from itertools import chain, combinations, permutations, product

from src.combination import classify
from src.game import Action, Declare, Decline, Exchange, GameState, GiveDragon, Pass, Phase, Play
from src.generator import RANKS, SUITS
from src.patterns import playable_patterns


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


@lru_cache(maxsize=256)
def _bombs(hand):
    bombs = []
    for rank in RANKS:
        four = tuple(c for c in hand if c.startswith(rank + "-"))
        if len(four) == 4:
            bombs.append(four)
    for suit in SUITS:
        suited = tuple(c for c in hand if c.endswith("-" + suit))
        for size in range(5, len(suited) + 1):
            bombs.extend(cards for cards in combinations(suited, size) if classify(list(cards)))
    return tuple(bombs)


def _groups(hand, size):
    ranks = [card.split("-")[0] for card in hand]
    positions = defaultdict(list)
    for index, rank in enumerate(ranks):
        positions[rank].append(index)

    # Different Phoenix interpretations can produce the same physical cards.
    indices = set()
    for pattern in playable_patterns(tuple(sorted(ranks))):
        if size is not None and len(pattern) != size:
            continue
        choices = [combinations(positions[r], n) for r, n in Counter(pattern).items()]
        for parts in product(*choices):
            indices.add(tuple(sorted(chain.from_iterable(parts))))
    # Match the original combinations order for deterministic bot tie breaks.
    for group in sorted(indices, key=lambda x: (len(x), x)):
        yield tuple(hand[i] for i in group)


def _candidates(view: Observation):
    hand = view.hand
    size = None
    if view.phase == Phase.TURN:
        if not view.trick:
            yield from combinations(hand, 1)
            yield from _groups(hand, None)
            return
        size = view.trick[-1][1].combination.size
        if size == 1:
            yield from combinations(hand, 1)
        elif size <= len(hand):
            yield from _groups(hand, size)

    yield from (cards for cards in _bombs(hand) if len(cards) != size)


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
