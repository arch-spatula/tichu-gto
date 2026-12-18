"""Measure paired Grand Tichu rounds without changing the game engine."""

import json
import platform
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
from hashlib import sha256
from time import perf_counter
from unittest.mock import patch

from src import runner
from src.baseline import BaselineBot
from src.game import Declare, Decline, GameState, Phase
from src.replay import Recorder

SEEDS = range(40000, 40032)


class CallBot(BaselineBot):
    def declare(self, view):
        return Declare(True) if view.phase == Phase.GRAND else super().declare(view)


class SkipBot(BaselineBot):
    def declare(self, view):
        return Decline() if view.phase == Phase.GRAND else super().declare(view)


def run_pair(seed):
    seat = seed % 4
    records = [
        runner.run_match(seed, single_round=True, baseline=BaselineBot, candidate=bot, seat=seat)
        for bot in (CallBot, SkipBot)
    ]
    call, skip = records
    if call.events[0] != skip.events[0]:
        raise ValueError(f"Different deals for seed {seed}")
    if (call.state.players[seat].declaration != Declare(True)
            or skip.state.players[seat].declaration == Declare(True)):
        raise ValueError(f"Wrong Grand decisions for seed {seed}")
    # Include every transition, without timing JSON export of the replay file.
    digest = sha256()
    for record in records:
        for event in record.events:
            digest.update(event["checksum"].encode())
    return digest.digest()


def measure(workers):
    start = perf_counter()
    if workers == 1:
        results = list(map(run_pair, SEEDS))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(run_pair, SEEDS))
    seconds = perf_counter() - start
    return {"workers": workers, "seconds": seconds, "pairs_per_second": len(results) / seconds,
            "sha256": sha256(b"".join(results)).hexdigest()}


def profile():
    times = Counter()

    def timed(label, function):
        def wrapped(*args, **kwargs):
            start = perf_counter()
            result = function(*args, **kwargs)
            times[label] += perf_counter() - start
            return result
        return wrapped

    # These entry points do not call each other, so their durations can be added.
    with ExitStack() as stack:
        for owner, name in ((GameState, "deal"), (runner, "legal_actions"),
                            (BaselineBot, "choose"), (Recorder, "_record")):
            stack.enter_context(patch.object(owner, name, timed(name, getattr(owner, name))))
        result = measure(1)
    times["other"] = result["seconds"] - times.total()
    return {**result, "stage_seconds": dict(times)}


if __name__ == "__main__":
    runs = [measure(workers) for workers in (1, 4, 8)]
    profiled = profile()
    if len({run["sha256"] for run in [*runs, profiled]}) != 1:
        raise RuntimeError("Different simulation results across benchmark runs")
    print(json.dumps({
        "python": platform.python_version(), "first_seed": SEEDS.start,
        "pairs_per_run": len(SEEDS), "runs": runs, "profile": profiled,
    }, indent=2))
