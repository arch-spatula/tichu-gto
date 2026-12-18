from collections import Counter
from functools import lru_cache

from src.generator import RANKS, SPECIALS


def _patterns():
    for rank in RANKS:
        for count in (2, 3, 4):
            yield (rank,) * count
        for pair in RANKS:
            if pair != rank:
                yield (rank,) * 3 + (pair,) * 2
    for ranks, minimum, copies in ((("mahjong",) + RANKS, 5, 1), (RANKS, 2, 2)):
        for start in range(len(ranks)):
            for end in range(start + minimum, len(ranks) + 1):
                yield ranks[start:end] * copies


def _variants():
    for pattern in _patterns():
        if len(pattern) > 14:
            continue
        yield pattern
        if len(pattern) == 4 and len(set(pattern)) == 1:
            continue
        # Preserve partition tie breaks, including optional Phoenix substitutions.
        for rank in sorted(set(pattern) - {"mahjong"}):
            wild = list(pattern)
            wild.remove(rank)
            yield (*wild, "phoenix")


# Four bits per rank. Three copies occupy 0111 and thus also contain a pair.
_OFFSET = {rank: 4 * i for i, rank in enumerate(RANKS + SPECIALS)}


def _mask(ranks):
    return sum(((1 << n) - 1) << _OFFSET[r] for r, n in Counter(ranks).items())


_PATTERNS = tuple((_mask(p), p) for p in _variants())


@lru_cache(maxsize=256)
def playable_patterns(ranks):
    hand = _mask(ranks)
    return tuple(p for required, p in _PATTERNS if hand & required == required)
