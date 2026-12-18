"""Post-round diagnostics only. Never expose incoming cards to the bots."""

import json
from collections import Counter
from pathlib import Path

from run import GrandBot, exchange_view
from src.baseline import _value

rows = json.loads(Path(__file__).with_name("dev.json").read_text())["rows"]
counts = Counter()
for key, row in rows.items():
    seed = int(key)
    seat = seed % 4
    view = exchange_view(seed, seat)
    rank = _value(row["GrandBot"][0][0])
    n = sum(_value(c) == rank for c in view.hand)
    incoming = [GrandBot(0).exchange(exchange_view(seed, (seat + offset) % 4))
                for offset in (1, 2, 3)]
    received = (incoming[0].left, incoming[1].partner, incoming[2].right)
    final = n + sum(_value(c) == rank for c in received)
    counts[n, final] += 1
print(sorted(counts.items()))
