"""Cold-cache timing, separate diagnostics and development-only configuration selection."""
import argparse
import cProfile
import gc
import json
import os
import platform
import pstats
import tracemalloc
from itertools import combinations
from pathlib import Path
from random import Random
from statistics import median, mean
from time import perf_counter

from census import enumerate_games
from experiments import cases, signature
from optimizations import Masks, optimized_search
from performance import Engine, VARIANTS
from search import _run
from trades import find_legal_moves

ROOT = Path("results/performance_v2")
OLD = list(cases(True))
TARGETS = {len(r): (t, r) for _, _, t, r, _ in OLD}


def fresh():
    rng = Random(77531)
    seen = {(len(r), signature(p, r)) for _, _, _, r, p in OLD}
    for k, (target, rules) in TARGETS.items():
        n = len(target)
        for size in (range(4, 9) if n == 3 else range(7, 12)):
            subsets = list(combinations(range(n*n), size))
            rng.shuffle(subsets)
            for subset in subsets:
                pos = {divmod(i, n) for i in subset}
                key = k, signature(pos, rules)
                if key in seen or len(find_legal_moves(pos, rules)) < 2:
                    continue
                seen.add(key)
                yield f"{n}-{k}-{size}-fresh", "fresh", target, rules, pos
                break


def legacy(pos, rules, player, method, limits):
    # Match optimized_search with a split clock around the same Masks and _run.
    start = perf_counter()
    masks = Masks(pos, rules, method)
    order = masks.order if method == "H3" else None
    setup = perf_counter() - start
    result = _run(pos, rules, player, True, order, limits["node_limit"],
                  limits["time_limit"] - setup, masks)
    result["elapsed_seconds"] = perf_counter() - start
    result["setup"] = setup
    return result


def solve(pos, rules, player, method, config, limits):
    if method in ("AB", "H3"):
        return legacy(pos, rules, player, method, limits)
    return Engine(pos, rules, player, **config, **limits).run()


def measure(case, player, configs, args, oracle, rng, file):
    name, split, target, rules, pos = case
    limits = dict(node_limit=args.nodes, time_limit=args.seconds)
    info = dict(case=name, split=split, player=player, target=target, positions=sorted(pos),
                remaining=len(pos), branching=len(find_legal_moves(pos, rules)), **limits)
    jobs = {}
    for method, config in configs.items():
        def call(m=method, c=config):
            return solve(pos, rules, player, m, c, limits)

        result = call()
        if result["status"] != "complete":
            print(json.dumps(dict(info, method=method, status=result["status"])), file=file)
            continue
        state = frozenset(pos)
        side = int(player == "MIN")
        assert result["value"] == oracle[state][side]
        for move in result["principal_variation"]:
            assert move in state
            state = state - {move}
            side ^= 1
            assert oracle[state][side] == result["value"]
        assert len(state) == result["value"] and not find_legal_moves(state, rules)
        batch = max(2, min(500, round(args.batch_ms / (1000 * result["elapsed_seconds"]))))
        jobs[method] = call, batch, result

    for rep in range(args.reps):
        methods = list(jobs)
        rng.shuffle(methods)
        for method in methods:
            call, batch, diag = jobs[method]
            gc.collect(0)
            gc.disable()
            setup = 0
            try:
                start = perf_counter()
                for _ in range(batch):
                    r = call()
                    if r["status"] != "complete":
                        break
                    assert r["value"] == diag["value"]
                    setup += r["setup"]
                elapsed = (perf_counter() - start) / batch
            finally:
                gc.enable()
            row = dict(info, method=method, rep=rep, batch=batch, status=r["status"])
            if r["status"] == "complete":
                row.update(seconds=elapsed, setup=setup / batch, search=elapsed - setup / batch,
                           value=r["value"], nodes=r["nodes_visited"])
            print(json.dumps(row), file=file)
    if args.tune:
        return
    for method, (call, _, diag) in jobs.items():
        gc.collect(0)
        tracemalloc.start()
        call()
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        record = dict(info, method=method, peak_bytes=peak, **diag)
        if method in ("AB", "H3"):
            record["tt_cuts"] = record["cache_hits"]
            # Count partial table hits separately outside all timed runs.
            masks = Masks(pos, rules, method)
            lookup = masks.lookup
            record["hits"] = 0

            def counted(s, mx, a, b):
                record["hits"] += int((s, mx) in masks.table)
                return lookup(s, mx, a, b)

            masks.lookup = counted
            _run(pos, rules, player, True, masks.order if method == "H3" else None,
                 args.nodes, args.seconds, masks)
        with (ROOT / "diagnostics.jsonl").open("a") as output:
            print(json.dumps(record), file=output)


def profile(configs):
    for method, cfg in configs.items():
        pr = cProfile.Profile()
        pr.enable()
        for _ in range(12):
            for _, _, _, rules, pos in OLD:
                if method in ("AB", "H3"):
                    optimized_search(pos, rules, method=method)
                else:
                    Engine(pos, rules, "MAX", **cfg).run()
        pr.disable()
        with (ROOT / ("profile_" + method + ".txt")).open("w") as f:
            pstats.Stats(pr, stream=f).strip_dirs().sort_stats("time").print_stats()


def freeze(path, configs, repeats):
    groups = {}
    for row in map(json.loads, path.read_text().splitlines()):
        if row["status"] == "complete":
            groups.setdefault((row["case"], row["player"], row["method"]), []).append(row["seconds"])
    scores = {}
    for method in configs:
        times = [v for (*_, m), v in groups.items() if m == method and len(v) == repeats]
        if len(times) == 2 * sum(c[1] == "dev" for c in OLD):
            scores[method] = mean(map(median, times))
    threshold = min((m for m in scores if m.startswith("T")), key=scores.get)
    winner = min((m for m in scores if not m.startswith("T")), key=scores.get)
    frozen = dict(thresholds=configs[threshold]["thresholds"], winner=winner,
                  combined=configs[winner], development_seconds=scores)
    (ROOT / "frozen.json").write_text(json.dumps(frozen, indent=2))
    print(frozen)


def main():
    global ROOT
    parser = argparse.ArgumentParser()
    parser.add_argument("--tune", action="store_true")
    parser.add_argument("--profile", action="store_true")
    parser.add_argument("--nodes", type=int, default=250000)
    parser.add_argument("--seconds", type=float, default=5)
    parser.add_argument("--reps", type=int, default=5)
    parser.add_argument("--batch-ms", type=float, default=5)
    parser.add_argument("--output", default=str(ROOT))
    args = parser.parse_args()
    ROOT = Path(args.output)
    ROOT.mkdir(parents=True, exist_ok=True)
    if args.tune:
        configs = {f"T{a}-{b}": dict(order="adaptive", thresholds=(a, b))
                   for a, b in [(4, 7), (3, 6), (5, 8), (6, 9)]}
        for name in ("Array-B", "Minimal-B", "Minimal-Array-B", "Adaptive-B", "IH3-B"):
            configs[name] = VARIANTS[name]
        positions = [c for c in OLD if c[1] == "dev"]
    else:
        frozen = json.loads((ROOT / "frozen.json").read_text())
        configs = {"AB": {}, "H3": {}, **VARIANTS, "Combined": frozen["combined"]}
        configs["Adaptive"] = dict(order="adaptive", thresholds=frozen["thresholds"])
        configs["Adaptive-B"] = dict(configs["Adaptive"], bounds=True)
        for method in ("Core", "AB-B", "Combined", "Eager", "IH3-B"):
            configs[method + "-fast"] = dict(configs[method], research=False)
        if args.profile:
            profile({m: configs[m] for m in ("AB", "H3", "Core", "IH3", "Combined", "Combined-fast")})
            return
        positions = OLD + list(fresh())
        (ROOT / "diagnostics.jsonl").write_text("")
    prefix = "development" if args.tune else "timings"
    path = ROOT / (prefix + ".jsonl")
    meta = dict(vars(args), configs=configs, cpu=os.getenv("PROCESSOR_IDENTIFIER"),
                platform=platform.platform(), python=platform.python_version())
    (ROOT / (prefix + "_settings.json")).write_text(json.dumps(meta, indent=2))
    rng = Random(63842)
    oracles = {k: enumerate_games(t)[0] for k, (t, _) in TARGETS.items()}
    with path.open("w") as file:
        for case in positions:
            print(case[0], flush=True)
            for player in ("MAX", "MIN"):
                measure(case, player, configs, args, oracles[len(case[3])], rng, file)
    if args.tune:
        freeze(path, configs, args.reps)


if __name__ == "__main__":
    main()
