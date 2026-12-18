"""First-eight combinations and exact partitions of physical cards."""

from collections import Counter
from functools import cache
from itertools import combinations

from src.combination import classify
from src.generator import DECK, RANKS


def structure(hand):
    if len(hand) != 8 or len(set(hand)) != 8 or not set(hand).issubset(DECK):
        raise ValueError("Expected eight distinct cards from the deck")
    ranks = {i: RANKS.index(c.split("-")[0]) + 2 for i, c in enumerate(hand) if "-" in c}
    counts = Counter(ranks.values())
    pairs = [r for r, n in counts.items() if n >= 2]
    triples = [r for r, n in counts.items() if n >= 3]
    plays = [[] for _ in hand]
    bombs = set()
    straight = (0, 0)
    pair_run = full_house = flush = 0
    connected = 0
    for length in range(2, 9):
        for indices in combinations(range(8), length):
            options = classify([hand[i] for i in indices])
            if not options:
                continue
            mask = sum(1 << i for i in indices)
            plays[indices[0]].append(mask)
            if "phoenix" not in (hand[i] for i in indices):
                connected |= mask
            for combo in options:
                if combo.kind == "bomb":
                    bombs.add(mask)
                    if length >= 5:
                        flush = max(flush, length)
                elif combo.kind == "straight":
                    straight = max(straight, (length, int(combo.value)))
                elif combo.kind == "pair_sequence":
                    pair_run = max(pair_run, length // 2)
                elif combo.kind == "full_house":
                    full_house = max(full_house, int(combo.value))

    # A longer straight flush subsumes its shorter windows.
    maximal = {b for b in bombs if not any(b != c and b & c == b for c in bombs)}

    @cache
    def solve(mask):
        """Minimum plays, number of minimizers, most intact bombs, plays preserving them."""
        if not mask:
            return 0, 1, 0, 0
        first = mask & -mask
        best, ways, intact, kept = solve(mask ^ first)
        best += 1
        kept += 1
        for group in plays[first.bit_length() - 1]:
            if group & mask != group:
                continue
            n, count, b, k = solve(mask ^ group)
            if n + 1 < best:
                best, ways = n + 1, count
            elif n + 1 == best:
                ways += count
            b += group in maximal
            if b > intact or (b == intact and k + 1 < kept):
                intact, kept = b, k + 1
        return best, ways, intact, kept

    minimum, ways, intact, kept = solve(255)
    saving = 0
    if "phoenix" in hand:
        saving = 1 + solve(255 ^ (1 << hand.index("phoenix")))[0] - minimum
    isolated = [r for i, r in ranks.items() if not connected & (1 << i)]
    length, high = straight
    return {
        "bombs": intact, "four_kind": max((r for r, n in counts.items() if n == 4), default=0),
        "straight_flush": flush, "pairs": len(pairs), "pair_low": min(pairs, default=0),
        "pair_high": max(pairs, default=0), "triples": len(triples),
        "triple_high": max(triples, default=0), "straight": length,
        "straight_low": high - length + 1 if length else 0, "straight_high": high,
        "pair_run": pair_run, "full_house": full_house, "isolated": len(isolated),
        "low_isolated": sum(r <= 5 for r in isolated), "phoenix_saving": saving,
        "minimum_plays": minimum, "optimal_partitions": ways, "preserved_plays": kept,
        "bomb_cost": kept - minimum,
    }


# Display name and unit for the offline report and available CLI filters.
FIELDS = {
    "bombs": ("동시 보존 폭탄 수", "개"),
    "four_kind": ("최고 포카드", "rank"),
    "straight_flush": ("최장 스트레이트 플러시", "장"),
    "pairs": ("페어 가능 숫자 수", "개"),
    "pair_low": ("최저 페어", "rank"),
    "pair_high": ("최고 페어", "rank"),
    "triples": ("트리플 가능 숫자 수", "개"),
    "triple_high": ("최고 트리플", "rank"),
    "straight": ("최장 일반 스트레이트", "장"),
    "straight_low": ("최장 일반 스트레이트 시작", "rank"),
    "straight_high": ("최장 일반 스트레이트 끝", "rank"),
    "pair_run": ("최장 연속 페어", "쌍"),
    "full_house": ("풀하우스 최고 트리플", "rank"),
    "isolated": ("고립 싱글", "장"),
    "low_isolated": ("고립 싱글 중 2~5", "장"),
    "phoenix_saving": ("봉황 대체로 줄인 횟수", "회"),
    "optimal_partitions": ("최소 분할 가짓수", "가지"),
    "preserved_plays": ("폭탄 보존 시 최소 제출", "회"),
    "bomb_cost": ("폭탄 보존 추가 횟수", "회"),
}
