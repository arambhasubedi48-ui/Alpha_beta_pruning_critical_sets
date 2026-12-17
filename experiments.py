"""Reproducible, bounded paired searches. No optimization in the primary run."""
import argparse
import json
import platform
from itertools import combinations
from pathlib import Path
from random import Random

from heuristics import STRATEGIES, random_order
from latin_square import generate_latin_squares
from search import alpha_beta, minimax
from trades import find_trade_constraints, find_legal_moves, find_essential_clues


def signature(positions, rules):
    # Relabeling preserves each clue's multiset of incident support sizes.
    # Collisions conservatively discard additional cases.
    supports = [rule & positions for rule in rules]
    return tuple(sorted(tuple(sorted(len(s) for s in supports if p in s))
                        for p in positions))


def cases(full):
    rng = Random(314159)
    seen = set()
    for n in (3, 4):
        targets = {}
        for square in generate_latin_squares(n):
            rules = find_trade_constraints(square)
            targets.setdefault(len(rules), (square, rules))
            if n == 3 or len(targets) == 2:
                break
        for count, (target, rules) in targets.items():
            cells = [(i, j) for i in range(n) for j in range(n)]
            stages = range(5, 10) if n == 3 else range(7, 11)
            if not full:
                stages = [6] if n == 3 else [8]
            for size in stages:
                candidates = list(combinations(cells, size))
                rng.shuffle(candidates)
                accepted = 0
                for subset in candidates:
                    positions = set(subset)
                    if len(find_legal_moves(positions, rules)) < 2:
                        continue
                    key = n, count, signature(positions, rules)
                    if key in seen:
                        continue
                    seen.add(key)
                    # Reserve first representative at each stage for evaluation.
                    split = "held" if accepted == 0 else "dev"
                    name = f"{n}-{count}-{size}-{split}"
                    yield name, split, target, rules, positions
                    accepted += 1
                    if accepted == 2:
                        break


def run(args):
    directory = Path(args.output or ("results" if args.full else "quick_results"))
    directory.mkdir(parents=True, exist_ok=True)
    mode = "bitmask_tt" if args.optimized else "reference"
    limits = dict(node_limit=args.nodes, time_limit=args.seconds)
    values = {}
    paths = [directory / f"{mode}{suffix}.jsonl" for suffix in ("", "_incomplete")]
    with paths[0].open("w") as complete, paths[1].open("w") as incomplete:
        for name, split, target, rules, positions in cases(args.full):
            print(mode, name, flush=True)
            for player in ("MAX", "MIN"):
                jobs = [(method, i) for method in ["minimax", *STRATEGIES]
                        for i in range(args.repeats)]
                jobs.extend(("random", i) for i in range(args.trials))
                Random(name + player).shuffle(jobs)
                for method, trial in jobs:
                    seed = 23000 + trial if method == "random" else None
                    ordering = random_order(seed) if seed is not None else STRATEGIES.get(method)
                    if args.optimized:
                        from optimizations import optimized_search
                        result = optimized_search(positions, rules, player, method, seed, **limits)
                    elif method == "minimax":
                        result = minimax(positions, rules, player, **limits)
                    else:
                        result = alpha_beta(positions, rules, player, ordering, **limits)
                    row = dict(result, experiment_id=f"{mode}-{name}-{player}-{method}-{trial}",
                               case=name, split=split, target=target, order=len(target),
                               positions=sorted(positions), remaining=len(positions), player=player,
                               method=method, algorithm="minimax" if method == "minimax" else "alpha_beta",
                               heuristic=method if ordering else "none", seed=seed, trial=trial,
                               optimization=mode, rules=len(rules), python=platform.python_version(),
                               essential=len(find_essential_clues(positions, rules)),
                               triples=sum(len(r & positions) == 3 for r in rules), **limits)
                    output = incomplete
                    if result["status"] == "complete":
                        key = name, player
                        if values.setdefault(key, result["value"]) != result["value"]:
                            raise ValueError(row)
                        output = complete
                    print(json.dumps(row), file=output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--optimized", action="store_true")
    parser.add_argument("--output")
    parser.add_argument("--nodes", type=int, default=250000)
    parser.add_argument("--seconds", type=float, default=5)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--trials", type=int, default=30)
    args = parser.parse_args()
    if args.trials < 30 or args.repeats < 2:
        parser.error("Use at least 30 trials and two repeats")
    run(args)
