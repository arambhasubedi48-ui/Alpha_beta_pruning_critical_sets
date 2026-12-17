"""Exhaustive state census, separate from the timing experiment."""
from collections import Counter
from itertools import combinations

from analysis import read, write


def enumerate_games(target):
    """Exclude subsets contained in any alternative's agreement set."""
    from latin_square import generate_latin_squares

    n = len(target)
    cells = [(i, j) for i in range(n) for j in range(n)]
    invalid = set()
    for other in generate_latin_squares(n):
        if other == target:
            continue
        same = [p for p in cells if target[p[0]][p[1]] == other[p[0]][p[1]]]
        for size in range(len(same) + 1):
            invalid.update(map(frozenset, combinations(same, size)))

    values = {}
    counts = Counter()
    for size in range(len(cells) + 1):
        for subset in combinations(cells, size):
            state = frozenset(subset)
            if state in invalid:
                continue
            # Every child is smaller, hence already solved if defining.
            children = [values[state - {p}] for p in state if state - {p} in values]
            high = max((v[1] for v in children), default=size)
            low = min((v[0] for v in children), default=size)
            values[state] = high, low
            counts[size, high, low] += 1
    return values, counts


def main():
    rows = read("reference") + read("bitmask_tt")
    output = []
    for count in sorted({r["rules"] for r in rows}):
        group = [r for r in rows if r["rules"] == count]
        target = group[0]["target"]
        values, counts = enumerate_games(target)
        for r in group:
            assert r["target"] == target
            state = frozenset(map(tuple, r["positions"]))
            turn = int(r["player"] == "MIN")
            assert values[state][turn] == r["value"]
            for move in r["principal_variation"]:
                assert tuple(move) in state
                state = state - {tuple(move)}
                turn = 1 - turn
                assert values[state][turn] == r["value"]
            assert len(state) == r["value"] and all(state - {p} not in values for p in state)
        print(count, len(values), sum(v for (s, a, b), v in counts.items() if a != b),
              values[frozenset(max(values, key=len))])
        for (size, high, low), frequency in sorted(counts.items()):
            output.append(dict(order=len(target), rules=count, remaining=size,
                               max_first=high, min_first=low, states=frequency))
    write("census", output)


if __name__ == "__main__":
    main()
