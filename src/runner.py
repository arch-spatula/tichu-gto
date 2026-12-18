"""Run a seeded four-seat match using only player-visible choices."""

import argparse
import json
from random import Random
from tempfile import NamedTemporaryFile

from src.game import Action, Decline, Phase
from src.observation import Observation, legal_actions, observe
from src.replay import Recorder


class RandomBot:
    def __init__(self, seed: int):
        self.rng = Random(seed)

    def choose(self, view: Observation, actions: tuple[Action, ...]) -> Action:
        if view.phase in (Phase.GRAND, Phase.SMALL):
            # Frequent failed calls can drive both teams away from 1,000 points.
            if self.rng.randrange(32):
                return Decline()
            return next(a for a in actions if not isinstance(a, Decline))
        return self.rng.choice(actions)


def _step(record, bots):
    state = record.state
    for seat, bot in enumerate(bots):
        view = observe(state, seat)
        actions = legal_actions(view)
        if not actions:
            continue
        choice = bot.choose(view, actions)
        if choice not in actions:
            raise ValueError(f"Seat {seat}: illegal choice {choice!r}")
        record.submit(seat, choice)
    if not record.state.pending:
        raise ValueError("No seat can act")
    record.resolve()

    # Exchange already offers Small. Do not reopen a just-resolved window.
    if state.phase not in (Phase.EXCHANGE, Phase.SMALL) and record.state.phase in (
        Phase.TURN, Phase.INTERRUPT
    ) and any(p.can_declare for p in record.state.players):
        record.offer_small()


def deal_rng(seed: int) -> Random:
    return Random(f"deal:{seed}")


def run_match(seed: int, *, single_round=False, candidate=RandomBot, seat=None,
              baseline=RandomBot, deck=None) -> Recorder:
    deals = deal_rng(seed)
    bots = [
        (candidate if i == seat else baseline)(Random(f"bot:{seed}:{i}").getrandbits(64))
        for i in range(4)
    ]
    record = Recorder(deals.getrandbits(64), deck=deck)
    while record.state.phase != Phase.MATCH_END:
        if record.state.phase == Phase.ROUND_END:
            if single_round:
                break
            record.next_round(deals.getrandbits(64))
            continue
        try:
            _step(record, bots)
        except (ValueError, RuntimeError) as error:
            log = json.loads(record.dumps())
            log["failure"] = {"seed": seed, "phase": record.state.phase.name, "reason": str(error)}
            with NamedTemporaryFile(mode="w", prefix="tichu-failure-", suffix=".json",
                                    dir=".", delete=False) as file:
                json.dump(log, file)
            raise RuntimeError(f"{error}. Failure replay: {file.name}") from error
    return record


if __name__ == "__main__":
    from src.baseline import BaselineBot

    parser = argparse.ArgumentParser()
    parser.add_argument("seed", type=int)
    parser.add_argument("bot", nargs="?", choices=("random", "baseline"), default="random")
    args = parser.parse_args()
    match = run_match(args.seed, baseline=BaselineBot if args.bot == "baseline" else RandomBot)
    print(json.dumps({
        "seed": args.seed,
        "rounds": sum(event["op"] == "deal" for event in match.events),
        "scores": match.state.scores,
        "winner": ("AC", "BD")[match.state.match_winner],
    }))
