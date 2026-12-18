"""Export a self-contained, aggregate-only Grand Tichu report."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path

from src.hand_structure import FIELDS
from src.range_store import DATABASE
from src.range_summary import _weighted, load_groups, summarize

VALUES = {"kings": range(5), "queens": range(5), "mahjong": range(2),
          "dog": range(2), "minimum_plays": range(1, 9)}


def _details(job):
    key, groups = job
    values = VALUES.get(key) or sorted({v for rows in groups.values() for v, _ in rows})
    details = {}
    for value in values:
        cells = []
        for bucket, rows in groups.items():
            selected = [pair if v == value else None for v, pair in rows]
            stats = _weighted({bucket: selected})
            cells.append({**asdict(bucket), "probability": bucket.probability, **stats})
        details[value] = cells
    return key, details


def render(path, run_id, mapper=map):
    report = summarize(path, run_id)
    _, source = load_groups(path, run_id)
    jobs = ((key, {b: [(f[key], pair) for f, pair in rows] for b, rows in source.items()})
            for key in (*VALUES, *FIELDS))
    report["details"] = dict(mapper(_details, jobs))
    report["fields"] = FIELDS
    template = Path(__file__).with_name("range_template.html").read_text(encoding="utf-8")
    data = json.dumps(report, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return template.replace("REPORT_JSON", data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id")
    parser.add_argument("--database", type=Path, default=DATABASE)
    parser.add_argument("--output", type=Path, default=DATABASE.with_name("ranges.html"))
    args = parser.parse_args()
    with ProcessPoolExecutor(max_workers=8) as pool:
        html = render(args.database, args.run_id, pool.map)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(html, encoding="utf-8")
    print(args.output)
