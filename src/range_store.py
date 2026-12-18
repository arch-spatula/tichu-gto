"""Collect paired Grand samples. Only the parent writes to SQLite."""

import argparse
import json
import platform
import sqlite3
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing, nullcontext
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

from src.range_data import compare, sample_plan
from src.replay import _RULES, _engine_version

DATABASE = Path("research/grand-tichu/dataset.sqlite")


def _version(*names):
    digest = sha256()
    for name in names:
        digest.update(Path(__file__).with_name(name + ".py").read_bytes())
    return digest.hexdigest()


def _prepare(db, run_id, first_seed, per_bucket, split):
    config = json.dumps({
        "first_seed": first_seed, "per_bucket": per_bucket, "split": split,
        "rules": _RULES, "engine": _engine_version(), "python": platform.python_version(),
        "bot": _version("baseline", "strategy", "patterns", "observation", "runner"),
        "sampler": _version("range_data"),
    }, sort_keys=True)
    db.executescript("""
        PRAGMA foreign_keys = ON;
        CREATE TABLE IF NOT EXISTS runs (
            run_id TEXT PRIMARY KEY, config TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS samples (
            run_id TEXT REFERENCES runs, sample_id INTEGER NOT NULL, seed INTEGER NOT NULL,
            pair TEXT, error TEXT, replay_path TEXT,
            PRIMARY KEY (run_id, sample_id),
            CHECK ((pair IS NULL) != (error IS NULL))
        );
    """)
    with db:
        db.execute("INSERT OR IGNORE INTO runs VALUES (?, ?)", (run_id, config))
        saved, = db.execute("SELECT config FROM runs WHERE run_id=?", (run_id,)).fetchone()
        if saved != config:
            raise ValueError("Run configuration changed. Use a new run ID.")


def _simulate(job):
    index, (seed, bucket) = job
    try:
        pair = compare(seed, bucket)
    except (RuntimeError, ValueError) as exc:
        reason, _, path = str(exc).partition(". Failure replay: ")
        return index, seed, None, reason, path or None
    return index, seed, json.dumps(pair, default=asdict), None, None


def collect(path, run_id, first_seed, per_bucket=250, workers=1, split="explore"):
    if per_bucket < 1 or workers < 1:
        raise ValueError("Expected positive per_bucket and workers")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db:
        _prepare(db, run_id, first_seed, per_bucket, split)
        done = {i for i, in db.execute(
            "SELECT sample_id FROM samples WHERE run_id=? AND pair IS NOT NULL", (run_id,))}
        jobs = [job for job in enumerate(sample_plan(first_seed, per_bucket))
                if job[0] not in done]
        failures = []
        executor = ProcessPoolExecutor(max_workers=workers) if workers > 1 and jobs else nullcontext()
        with executor as pool:
            results = (map(_simulate, jobs) if pool is None else
                       pool.map(_simulate, jobs, buffersize=2 * workers))
            for result in results:
                with db:
                    db.execute("""
                        INSERT INTO samples VALUES (?, ?, ?, ?, ?, ?)
                        ON CONFLICT(run_id, sample_id) DO UPDATE SET
                            pair=excluded.pair, error=excluded.error, replay_path=excluded.replay_path
                        WHERE samples.pair IS NULL
                    """, (run_id, *result))
                index, seed, pair, error, replay = result
                if pair is None:
                    failures.append({"sample_id": index, "seed": seed, "error": error,
                                     "replay_path": replay})
        return {"run_id": run_id, "skipped": len(done), "attempted": len(jobs),
                "complete": len(done) + len(jobs) - len(failures), "failures": failures}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id")
    parser.add_argument("first_seed", type=int)
    parser.add_argument("--per-bucket", type=int, default=250)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--split", choices=("explore", "validation"), default="explore")
    parser.add_argument("--database", type=Path, default=DATABASE)
    args = parser.parse_args()
    summary = collect(args.database, args.run_id, args.first_seed, args.per_bucket,
                      args.workers, args.split)
    print(json.dumps(summary, ensure_ascii=False))
    raise SystemExit(bool(summary["failures"]))
