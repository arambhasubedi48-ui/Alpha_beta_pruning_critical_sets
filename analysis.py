"""Aggregate repeated measurements before making paired comparisons."""
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean, median, stdev, correlation, StatisticsError

from search import alpha_beta
from trades import find_trade_constraints, find_legal_moves

ROOT = Path("results")


def read(mode):
    with (ROOT / (mode + ".jsonl")).open() as file:
        return [json.loads(line) for line in file]


def write(name, rows):
    with (ROOT / (name + ".csv")).open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def optimal(row):
    positions = set(map(tuple, row["positions"]))
    rules = find_trade_constraints(row["target"])
    other = "MIN" if row["player"] == "MAX" else "MAX"
    values = {}
    for move in find_legal_moves(positions, rules):
        result = alpha_beta(positions - {move}, rules, other,
                            node_limit=row["node_limit"], time_limit=row["time_limit"])
        if result["status"] != "complete":
            return None
        values[move] = result["value"]
    if not values:
        return None
    best = (max if other == "MIN" else min)(values.values())
    if best != row["value"]:
        raise ValueError(row["case"])
    return {move for move in values if values[move] == best}


def pairs(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["case"], row["player"], row["method"]].append(row)
    winners = {}
    output = []
    for (case, player, method), sample in sorted(groups.items()):
        base = groups.get((case, player, "AB"))
        if not base:
            continue
        first = sample[0]
        if (case, player) not in winners:
            winners[case, player] = optimal(first)
        good = winners[case, player]
        nodes = mean(r["nodes_visited"] for r in sample)
        elapsed = median(r["elapsed_seconds"] for r in sample)
        baseline = median(r["elapsed_seconds"] for r in base)
        info = {key: first[key] for key in ("case", "split", "order", "rules", "remaining",
                                           "player", "method", "value", "essential", "triples")}
        output.append(dict(info, runs=len(sample), nodes=nodes, ms=1000 * elapsed,
                           reduction=100 * (1 - nodes / base[0]["nodes_visited"]),
                           runtime_gain=100 * (1 - elapsed / baseline), speedup=baseline / elapsed,
                           cutoff_pct=100 * sum(r["cutoffs"] for r in sample) / (nodes * len(sample)),
                           overhead_ms=1000 * median(r["heuristic_seconds"] for r in sample),
                           accuracy=100 * mean(tuple(r["first_move"]) in good for r in sample)
                           if good and "first_move" in first else None))
    return output


def summary(data):
    groups = defaultdict(list)
    for r in data:
        for label in ("all", r["player"], "order" + str(r["order"]),
                      "size" + str(r["remaining"]), "rules" + str(r["rules"])):
            groups[r["split"], label, r["method"]].append(r)
    for (split, label, method), group in sorted(groups.items()):
        row = dict(split=split, group=label, method=method, n=len(group),
                   node_wins=100 * mean(r["reduction"] > 0 for r in group),
                   time_wins=100 * mean(r["runtime_gain"] > 0 for r in group))
        for field in ("nodes", "ms", "reduction", "runtime_gain", "speedup",
                      "cutoff_pct", "overhead_ms", "accuracy"):
            x = [r[field] for r in group if r[field] is not None]
            if x:
                row[field] = mean(x)
                row[field + "_median"] = median(x)
                row[field + "_sd"] = stdev(x) if len(x) > 1 else None
            else:
                row.update({field: None, field + "_median": None, field + "_sd": None})
        yield row


def analyze():
    scores = {}
    for mode in ("reference", "bitmask_tt"):
        if not (ROOT / (mode + ".jsonl")).exists():
            continue
        rows = read(mode)
        for r in rows:
            key = r["case"], r["player"]
            if scores.setdefault(key, r["value"]) != r["value"]:
                raise ValueError(key)
        data = pairs(rows)
        if not data:
            print(mode, "no complete pairs")
            continue
        write(mode + "_pairs", data)
        totals = list(summary(data))
        write(mode + "_summary", totals)
        held = [r for r in data if r["method"] == "AB" and r["split"] == "held"]
        for a, b in (("essential", "value"), ("triples", "nodes"), ("rules", "nodes")):
            try:
                print(mode, a, b, correlation([r[a] for r in held], [r[b] for r in held]))
            except StatisticsError:
                print("Undefined correlation", a, b)
        for r in totals:
            if r["split"] == "held" and r["group"] == "all":
                print(mode, r["method"], *(round(r[k], 4) if r[k] is not None else "-"
                      for k in ("nodes", "ms", "reduction", "speedup", "node_wins",
                                "time_wins", "accuracy", "cutoff_pct", "overhead_ms")))


if __name__ == "__main__":
    analyze()
