"""Evaluation-only match logs. Never send a recording to a player."""

import json
from dataclasses import asdict, replace
from enum import Enum
from hashlib import sha256
from pathlib import Path

from src.combination import Combination
from src.game import Action, Declare, Decline, Exchange, GameState, GiveDragon, Pass, Phase, Play

_VERSION = 1
_RULES = "tichu-4p-D1-B1"
_ACTIONS = {cls.__name__: cls for cls in (Declare, Decline, Exchange, Play, Pass, GiveDragon)}
_RESOLVE = {
    Phase.GRAND: GameState.resolve_declarations,
    Phase.SMALL: GameState.resolve_declarations,
    Phase.EXCHANGE: GameState.resolve_exchange,
    Phase.TURN: GameState.resolve_turn,
    Phase.INTERRUPT: GameState.resolve_interrupts,
    Phase.GIVE_DRAGON: GameState.resolve_dragon,
}


def _engine_version():
    digest = sha256()
    for name in ("generator", "validator", "combination", "game", "replay"):
        digest.update(Path(__file__).with_name(name + ".py").read_bytes())
    return digest.hexdigest()


def _encode(value):
    if isinstance(value, Enum):
        return value.name
    if isinstance(value, frozenset):
        return sorted(value)
    return {"type": type(value).__name__, **vars(value)}


def _checksum(state):
    data = json.dumps(state, default=_encode, sort_keys=True, separators=(",", ":"))
    return sha256(data.encode()).hexdigest()


def _decode_action(event):
    fields = dict(event["fields"])
    cls = _ACTIONS[event["action"]]
    if cls is Play:
        fields["cards"] = tuple(fields["cards"])
        fields["combination"] = Combination(**fields["combination"])
    return cls(**fields)


def _resolve(state):
    if state.phase not in _RESOLVE:
        raise ValueError("No decision to resolve")
    return _RESOLVE[state.phase](state)


class Recorder:
    def __init__(self, seed: int, starter: int = 0, *, deck=None):
        self.events = []
        self._encoded = {}
        if deck is None:
            self._record_deal(GameState.deal(seed, starter), seed)
        else:
            self._record_deal(GameState.deal_from_deck(deck, starter), None)

    def _record(self, state, op, **fields):
        # Immutable fields shared with the last state have identical canonical JSON.
        parts = []
        for name, value in sorted(_encode(state).items()):
            if name not in self._encoded or self._encoded[name][0] is not value:
                data = json.dumps(value, default=_encode, sort_keys=True, separators=(",", ":"))
                self._encoded[name] = (value, json.dumps(name) + ":" + data)
            parts.append(self._encoded[name][1])
        checksum = sha256(("{" + ",".join(parts) + "}").encode()).hexdigest()
        self.events.append({"op": op, **fields, "checksum": checksum})
        self.state = state

    def _record_deal(self, state, seed):
        hands = [state.players[(state.turn + i) % 4].hand for i in range(4)]
        deck = [card for row in zip(*hands) for card in row] + list(state.undealt)
        self._record(state, "deal", seed=seed, starter=state.turn, deck=deck)

    def submit(self, seat: int, action: Action):
        self._record(self.state.submit(seat, action), "submit", seat=seat,
                     action=type(action).__name__, fields=asdict(action))

    def resolve(self):
        self._record(_resolve(self.state), "resolve")

    def offer_small(self):
        self._record(self.state.offer_small(), "offer_small")

    def next_round(self, seed: int):
        self._record_deal(self.state.next_round(seed), seed)

    def dumps(self) -> str:
        return json.dumps({
            "version": _VERSION, "rules": _RULES, "engine": _engine_version(),
            "events": self.events, "count": len(self.events), "scores": self.state.scores,
        })


def replay(data: str) -> GameState:
    """Recompute each transition and report the first divergent event (1-based)."""
    log = json.loads(data)
    if log["version"] != _VERSION or log["rules"] != _RULES:
        raise ValueError("Unsupported replay format or rules")
    if not log["events"] or len(log["events"]) != log["count"]:
        raise ValueError("Incomplete replay")
    state = None
    for index, event in enumerate(log["events"], 1):
        try:
            op = event["op"]
            if op == "deal":
                dealt = GameState.deal_from_deck(event["deck"], event["starter"])
                if state is not None:
                    if state.phase != Phase.ROUND_END or dealt.turn != state.finish_order[0]:
                        raise ValueError("Invalid round transition")
                    dealt = replace(dealt, scores=state.scores)
                state = dealt
            elif state is None:
                raise ValueError("Expected initial deal")
            elif op == "submit":
                state = state.submit(event["seat"], _decode_action(event))
            elif op == "resolve":
                state = _resolve(state)
            elif op == "offer_small":
                state = state.offer_small()
            else:
                raise ValueError("Unknown operation")
            if _checksum(state) != event["checksum"]:
                raise ValueError("State checksum mismatch")
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(f"Replay event {index}: {error}") from error
    if list(state.scores) != log["scores"]:
        raise ValueError("Final score mismatch")
    return state
