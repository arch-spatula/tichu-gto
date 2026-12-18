"""Export a self-contained, aggregate-only Grand Tichu report."""

import argparse
import json
from pathlib import Path

from src.range_store import DATABASE
from src.range_summary import summarize

VALUES = {"kings": range(5), "queens": range(5), "mahjong": range(2),
          "dog": range(2), "minimum_plays": range(1, 9)}


def render(path, run_id):
    report = summarize(path, run_id)
    report["details"] = {
        key: {value: summarize(path, run_id, **{key: value})["cells"] for value in values}
        for key, values in VALUES.items()
    }
    template = Path(__file__).with_name("range_template.html").read_text(encoding="utf-8")
    data = json.dumps(report, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return template.replace("REPORT_JSON", data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id")
    parser.add_argument("--database", type=Path, default=DATABASE)
    parser.add_argument("--output", type=Path, default=DATABASE.with_name("ranges.html"))
    args = parser.parse_args()
    html = render(args.database, args.run_id)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(html, encoding="utf-8")
    print(args.output)
