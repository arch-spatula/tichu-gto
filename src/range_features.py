"""Rebuild Grand Tichu features from the eight visible cards only."""

import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from src.hand_structure import structure
from src.range_store import DATABASE


def features(hand):
    return _basic(hand, structure(hand)["minimum_plays"])


def _basic(hand, plays):
    ranks = [card.split("-")[0] for card in hand]
    return {
        "dragon": "dragon" in hand, "phoenix": "phoenix" in hand,
        "mahjong": "mahjong" in hand, "dog": "dog" in hand,
        "aces": ranks.count("A"), "kings": ranks.count("K"), "queens": ranks.count("Q"),
        "minimum_plays": plays,
    }


def rebuild(path, run_id):
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=rw", uri=True)) as db:
        db.execute("PRAGMA foreign_keys = ON")
        if not db.execute("SELECT 1 FROM runs WHERE run_id=?", (run_id,)).fetchone():
            raise ValueError(f"Unknown run ID: {run_id}")
        db.execute("""
            CREATE TABLE IF NOT EXISTS features (
                run_id TEXT NOT NULL, sample_id INTEGER NOT NULL,
                dragon INTEGER NOT NULL, phoenix INTEGER NOT NULL,
                mahjong INTEGER NOT NULL, dog INTEGER NOT NULL,
                aces INTEGER NOT NULL, kings INTEGER NOT NULL, queens INTEGER NOT NULL,
                minimum_plays INTEGER NOT NULL,
                PRIMARY KEY (run_id, sample_id),
                FOREIGN KEY (run_id, sample_id) REFERENCES samples
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS hand_structures (
                run_id TEXT NOT NULL, sample_id INTEGER NOT NULL, details TEXT NOT NULL,
                PRIMARY KEY (run_id, sample_id),
                FOREIGN KEY (run_id, sample_id) REFERENCES samples
            )
        """)
        with db:
            db.execute("DELETE FROM hand_structures WHERE run_id=?", (run_id,))
            db.execute("DELETE FROM features WHERE run_id=?", (run_id,))
            rows = db.execute("""
                SELECT sample_id, json_extract(pair, '$.hand')
                FROM samples WHERE run_id=? AND pair IS NOT NULL
            """, (run_id,))
            count = 0
            for i, cards in rows:
                hand = json.loads(cards)
                details = structure(hand)
                basic = _basic(hand, details.pop("minimum_plays"))
                db.execute("""
                    INSERT INTO features VALUES (
                        :run_id, :sample_id, :dragon, :phoenix, :mahjong, :dog,
                        :aces, :kings, :queens, :minimum_plays
                    )
                """, dict(run_id=run_id, sample_id=i, **basic))
                db.execute("INSERT INTO hand_structures VALUES (?, ?, ?)",
                           (run_id, i, json.dumps(details)))
                count += 1
            return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id")
    parser.add_argument("--database", type=Path, default=DATABASE)
    args = parser.parse_args()
    print(json.dumps({"run_id": args.run_id, "rows": rebuild(args.database, args.run_id)}))
