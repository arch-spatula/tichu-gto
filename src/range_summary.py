"""Summarize paired Grand results with natural-frequency weights."""

import argparse
import json
import sqlite3
from contextlib import closing
from dataclasses import asdict
from math import sqrt
from pathlib import Path
from random import Random
from statistics import quantiles, stdev

from src.hand_structure import FIELDS
from src.range_data import BUCKETS, Bucket
from src.range_store import DATABASE

SEED = 42
REPEATS = 2000
FILTERS = ("kings", "queens", "mahjong", "dog", "minimum_plays", *FIELDS)


def _result(n, delta, success, interval):
    if interval is None:
        verdict = "자료 부족"
    elif interval[0] > 0:
        verdict = "선언 우세"
    elif interval[1] < 0:
        verdict = "포기 우세"
    else:
        verdict = "판단 보류"
    return {"n": n, "delta_ev": delta, "success_rate": success,
            "ci95": interval, "verdict": verdict}


def _cell(pairs):
    n = len(pairs)
    if not n:
        return _result(0, None, None, None)
    deltas, wins = zip(*pairs)
    mean = sum(deltas) / n
    interval = None
    if n > 1:
        half = 1.96 * stdev(deltas) / sqrt(n)
        interval = (mean - half, mean + half)
    return _result(n, mean, sum(wins) / n, interval)


def _weighted(groups):
    # None marks an unselected pair. Resample before filtering so the
    # proportion selected in each stratum can vary across replicates.
    n = 0
    mass = total = wins = 0.0
    strata = []
    for bucket, rows in groups.items():
        selected = [pair for pair in rows if pair is not None]
        if not selected:
            continue
        weight = bucket.probability / len(rows)
        n += len(selected)
        mass += weight * len(selected)
        total += weight * sum(delta for delta, _ in selected)
        wins += weight * sum(win for _, win in selected)
        strata.append((weight, rows))
    if not n or any(not rows for rows in groups.values()):
        return _result(n, None, None, None)

    interval = None
    if n > 1 and all(len(rows) > 1 for _, rows in strata):
        rng = Random(SEED)
        estimates = []
        for _ in range(REPEATS):
            numerator = denominator = 0.0
            for weight, rows in strata:
                draw = rng.choices(rows, k=len(rows))
                values = [pair[0] for pair in draw if pair is not None]
                numerator += weight * sum(values)
                denominator += weight * len(values)
            if denominator:
                estimates.append(numerator / denominator)
        if len(estimates) == REPEATS:
            cuts = quantiles(estimates, n=40, method="inclusive")
            interval = (cuts[0], cuts[-1])
    return _result(n, total / mass, wins / mass, interval)


def load_groups(path, run_id):
    groups = {bucket: [] for bucket in BUCKETS}
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        run = db.execute("SELECT config FROM runs WHERE run_id=?", (run_id,)).fetchone()
        if not run:
            raise ValueError(f"Unknown run ID: {run_id}")
        config = json.loads(run["config"])
        rows = db.execute("""
            SELECT f.*, h.details, json_extract(s.pair, '$.delta') AS delta,
                   json_extract(s.pair, '$.call.rank') IS 1 AS success
            FROM samples s JOIN features f USING (run_id, sample_id)
            JOIN hand_structures h USING (run_id, sample_id)
            WHERE s.run_id=? AND s.pair IS NOT NULL ORDER BY s.sample_id
        """, (run_id,))
        for row in rows:
            bucket = Bucket(bool(row["dragon"]), bool(row["phoenix"]), row["aces"])
            features = dict(row)
            features.update(json.loads(features.pop("details")))
            groups[bucket].append((features, (row["delta"], row["success"])))
    if sum(map(len, groups.values())) != 2 * len(BUCKETS) * config["per_bucket"]:
        raise ValueError("Incomplete run or features. Resume collection and rebuild features.")

    return config, groups


def summarize(path, run_id, **filters):
    if filters.keys() - set(FILTERS):
        raise ValueError("Unknown hand filter")
    config, source = load_groups(path, run_id)
    groups = {b: [pair if all(f[k] == v for k, v in filters.items()) else None
                  for f, pair in rows] for b, rows in source.items()}
    cells = []
    for bucket, rows in groups.items():
        stats = (_weighted({bucket: rows}) if filters else _cell(rows))
        cells.append({**asdict(bucket), "probability": bucket.probability, **stats})
    return {"run_id": run_id, "split": config["split"], "filters": filters,
            "bootstrap": {"seed": SEED, "repeats": REPEATS},
            "overall": _weighted(groups), "cells": cells}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id")
    parser.add_argument("--database", type=Path, default=DATABASE)
    for key in FILTERS:
        parser.add_argument("--" + key.replace("_", "-"), type=int)
    args = parser.parse_args()
    filters = {k: vars(args)[k] for k in FILTERS if vars(args)[k] is not None}
    print(json.dumps(summarize(args.database, args.run_id, **filters),
                     ensure_ascii=False, indent=2))
