"""Run from the repo root with PYTHONPATH=. and the frozen candidate installed."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path

from src import grand_candidate
from src.grand_eval import sample, summarize
from src.range_data import BUCKETS, compare
from src.range_summary import _cell

FOLDER = Path(__file__).parent
SEEDS = {"dev": range(70000, 71000), "holdout": range(71000, 79000),
         "rare": range(80000, 80500)}


def rare(seed):
    pair = compare(seed, BUCKETS[-1])
    return pair["delta"], pair["call"]["rank"] == 1


if __name__ == "__main__":
    split = sys.argv[1]
    seeds = SEEDS[split]
    candidate = (FOLDER / "candidate.py").read_bytes()
    if candidate != Path(grand_candidate.__file__).read_bytes():
        raise ValueError("Working candidate differs from frozen policy")
    digest = sha256(candidate).hexdigest()
    if split == "holdout":
        dev = json.loads((FOLDER / "dev.json").read_text())
        if dev["candidate"] != digest or dev["summary"]["mean_margin_delta"] <= 0:
            raise ValueError("Candidate did not qualify")
    path = FOLDER / (split + ".json")
    if path.exists():
        raise ValueError("Existing experiment result")
    with ProcessPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(rare if split == "rare" else sample, seeds))
    stats = _cell(rows) if split == "rare" else summarize(rows)
    result = {"candidate": digest, "first_seed": seeds.start, "summary": stats,
              "rows": {s: row for s, row in zip(seeds, rows) if row}}
    if split == "holdout":
        result["adopt"] = stats["changed_seeds"] >= 30 and stats["ci95"][0] > 0
    with path.open("x") as file:
        json.dump(result, file, ensure_ascii=False)
        file.write("\n")
    print(stats, result.get("adopt"))
