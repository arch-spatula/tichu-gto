"""Paired four-seat evaluations over independent deals or full matches."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
from time import perf_counter

from src.baseline import BaselineBot
from src.exchange_candidate import ExchangeBot
from src.grand_eval import GrandBot
from src.game import Decline, Phase
from src.runner import RandomBot, run_match
from src.block import BlockBot
from src.targeting import TargetingBot


class NoCallBot(RandomBot):
    def choose(self, view, actions):
        choice = super().choose(view, actions)
        if view.phase in (Phase.GRAND, Phase.SMALL):
            return Decline()
        return choice


_BOTS = {"random": RandomBot, "no-call": NoCallBot, "baseline": BaselineBot,
         "grand": GrandBot, "exchange": ExchangeBot, "targeting": TargetingBot, "block": BlockBot}


def _sample(seed, unit, candidate, baseline=RandomBot):
    games = []
    failures = []
    for seat in (None, 0, 1, 2, 3):
        try:
            record = run_match(seed, single_round=unit == "round", candidate=candidate,
                               seat=seat, baseline=baseline)
        except RuntimeError as error:
            failures.append({"seed": seed, "candidate_seat": seat, "error": str(error)})
            continue
        rounds = sum(event["op"] == "deal" for event in record.events)
        games.append((record.state.scores, record.state.match_winner, rounds))
    return games, failures


def _summarize(samples, unit):
    failures = []
    completed = rounds = pairs = margin = wins = win_delta = 0
    digest = sha256()
    for games, errors in samples:
        failures.extend(errors)
        completed += len(games)
        rounds += sum(game[2] for game in games)
        if errors:
            continue  # Never compare a partial set of seats.
        digest.update(json.dumps(games).encode())
        baseline, baseline_winner, _ = games[0]
        for seat, (scores, winner, _) in enumerate(games[1:]):
            team = seat % 2
            opponent = 1 - team
            pairs += 1
            margin += (scores[team] - scores[opponent]) - (baseline[team] - baseline[opponent])
            if unit == "match":
                wins += winner == team
                win_delta += (winner == team) - (baseline_winner == team)
    result = {
        "completed": completed, "rounds": rounds, "pairs": pairs,
        "failed": len(failures), "failures": failures,
        "mean_margin_delta": margin / pairs if pairs else None,
        "results_sha256": digest.hexdigest(),
    }
    if unit == "match":
        result["candidate_win_rate"] = wins / pairs if pairs else None
        result["win_rate_delta"] = win_delta / pairs if pairs else None
    return result


def evaluate(unit, count, seed=0, candidate=NoCallBot, workers=1, baseline=RandomBot):
    if unit not in ("round", "match") or count < 1 or workers < 1:
        raise ValueError("Expected round or match, positive seed count and worker count")
    start = perf_counter()
    sample = partial(_sample, unit=unit, candidate=candidate, baseline=baseline)
    seeds = range(seed, seed + count)
    if workers == 1:
        result = _summarize(map(sample, seeds), unit)
    else:
        with ProcessPoolExecutor(max_workers=min(workers, count)) as pool:
            result = _summarize(pool.map(sample, seeds), unit)
    elapsed = perf_counter() - start
    return {
        "unit": unit, "first_seed": seed, "seed_count": count, "workers": min(workers, count),
        "baseline": baseline.__name__, "candidate": candidate.__name__, **result,
        "seconds": elapsed, "rounds_per_second": result["rounds"] / elapsed,
        "matches_per_second": result["completed"] / elapsed if unit == "match" else None,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("unit", choices=("round", "match"))
    parser.add_argument("count", type=int)
    parser.add_argument("seed", type=int)
    parser.add_argument("workers", type=int)
    parser.add_argument("candidate", nargs="?", choices=_BOTS, default="no-call")
    parser.add_argument("baseline", nargs="?", choices=_BOTS, default="random")
    args = parser.parse_args()
    if args.count < 1 or args.workers < 1:
        parser.error("count and workers must be positive")
    result = evaluate(args.unit, args.count, args.seed, workers=args.workers,
                      candidate=_BOTS[args.candidate], baseline=_BOTS[args.baseline])
    print(json.dumps(result))
    raise SystemExit(1 if result["failed"] else 0)
