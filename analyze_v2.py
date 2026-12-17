"""Paired cold-start summaries. Resample positions, keeping both turns together."""
import csv
import json
from collections import defaultdict
from pathlib import Path
from random import Random
from statistics import mean, median, stdev

from benchmark_v2 import ROOT


def save(name, rows):
    with (ROOT / (name + ".csv")).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def read(name):
    with (ROOT / (name + ".jsonl")).open() as f:
        return list(map(json.loads, f))


def key(r):
    return r["case"], r["player"], r["method"]


def paired():
    diag = {key(r): r for r in read("diagnostics")}
    groups = defaultdict(list)
    reps = json.loads((ROOT / "timings_settings.json").read_text())["reps"]
    for r in read("timings"):
        if r["status"] == "complete":
            groups[key(r)].append(r)
    rows = []
    for k, group in groups.items():
        name, player, method = k
        base = groups.get((name, player, "AB"), [])
        h3 = groups.get((name, player, "H3"), [])
        if any(len(g) != reps for g in (base, h3, group)):
            continue
        d = diag[k]
        assert all(r["value"] == d["value"] for r in group + base + h3)
        times = [1000 * r["seconds"] for r in group]
        t = median(times)
        b = median(r["seconds"] * 1000 for r in base)
        h = median(r["seconds"] * 1000 for r in h3)
        nodes = group[0]["nodes"]
        row = {field: d[field] for field in ("case", "split", "player", "method",
                                             "branching", "remaining", "value")}
        row.update(ms=t, mean_ms=mean(times), sd_ms=stdev(times) if reps > 1 else None,
                   setup_ms=median(r["setup"] for r in group)*1000,
                   search_ms=median(r["search"] for r in group)*1000,
                   nodes=nodes, nodes_sec=nodes*1000/t, us_node=t*1000/nodes,
                   gain=100*(1-t/b), vs_h3=100*(1-t/h), speedup=b/t,
                   reduction=100*(1-nodes/base[0]["nodes"]), peak_kib=d["peak_bytes"]/1024)
        for field in ("unique_states", "terminal_nodes", "cutoffs", "bound_cuts", "solved",
                      "hits", "tt_cuts", "updates", "heuristic_seconds", "update_seconds"):
            row[field] = d.get(field, None if method.endswith("-fast") else 0)
        rows.append(row)
    return rows


def interval(group):
    clusters = defaultdict(list)
    for r in group:
        clusters[r["case"]].append(r["gain"])
    vals = list(map(mean, clusters.values()))
    rng = Random(825)
    draws = sorted(sum(rng.choices(vals, k=len(vals))) / len(vals) for _ in range(3000))
    return draws[74], draws[2924]


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["split"], r["method"]].append(r)
    result = []
    for (split, method), group in sorted(groups.items()):
        lo, hi = interval(group)
        row = dict(split=split, method=method, n=len(group), ci_low=lo, ci_high=hi,
                   wins=sum(r["gain"] > 0 for r in group),
                   median_ms=median(r["ms"] for r in group),
                   median_speedup=median(r["speedup"] for r in group))
        for field in list(group[0])[7:]:
            values = [r[field] for r in group if r[field] is not None]
            row[field] = mean(values) if values else None
        result.append(row)
    return result


def ablations(rows):
    """Compare within the same instrumentation mode and engine."""
    comparisons = [
        ("AB-B", "Core"), ("Minimal", "Core"), ("Array", "Core"),
        ("Hint", "Core"), ("BasicTT", "Core"), ("NoTT", "Core"),
        ("Eager", "Core"), ("Adaptive", "Core"), ("IH3", "Eager"),
        ("Lazy-H3", "Eager"), ("IH3-B", "IH3"), ("Adaptive-B", "AB-B"),
        ("Minimal-Array-B", "Minimal-B"), ("Combined", "Core"),
        ("AB-B-fast", "Core-fast"), ("Combined-fast", "Core-fast"),
    ]
    index = {key(r): r for r in rows}
    for method, base in comparisons:
        group = []
        for r in rows:
            if r["method"] != method or r["split"] != "fresh":
                continue
            ref = index.get((r["case"], r["player"], base))
            if ref:
                group.append(dict(r, gain=100 * (1 - r["ms"] / ref["ms"])))
        if group:
            lo, hi = interval(group)
            yield dict(method=method, baseline=base, n=len(group),
                       gain=mean(r["gain"] for r in group), ci_low=lo, ci_high=hi,
                       wins=sum(r["gain"] > 0 for r in group))


def plots(rows, totals):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out = Path("figures/performance_v2")
    out.mkdir(parents=True, exist_ok=True)
    data = {r["method"]: r for r in totals if r["split"] == "fresh"}
    methods = ["AB", "H3", "Core", "Eager", "IH3", "AB-B", "IH3-B", "Adaptive",
               "Lazy-H3", "Combined"]
    colors = ["#385570", "#385570"] + ["#277e78"]*7 + ["#ba4926"]

    def finish(fig, ax, filename, label):
        ax.set_xlabel(label)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_axisbelow(True)
        ax.grid(axis="x", alpha=.2)
        for ext in ("png", "pdf"):
            fig.savefig(out / f"{filename}.{ext}", dpi=350)
        plt.close(fig)

    for field, title, unit in [
        ("ms", "Cold end-to-end time", "Mean of batch medians (ms)"),
        ("nodes", "Search effort", "Mean recursive visits"),
        ("speedup", "Speedup over optimized AB", "Mean paired speedup (x)"),
        ("heuristic_seconds", "Ordering cost", "Mean ordering time (ms, diagnostic runs)"),
        ("us_node", "Time per visit", "Mean microseconds per node including setup"),
        ("bound_cuts", "Essential-clue bounds", "Mean closed windows plus one-move solutions"),
        ("tt_cuts", "Table reuse", "Mean immediate returns from cache"),
        ("ablation", "Individual changes from Core", "Mean paired time saved relative to Core (%)"),
        ("combined", "Combined configuration", "Mean cold runtime (ms)"),
    ]:
        fig, ax = plt.subplots(figsize=(7.4, 4.6), layout="constrained")
        ax.set_title(title + "   /   fresh positions", loc="left", weight="bold")
        names = methods
        if field == "ablation":
            names = ["BasicTT", "NoTT", "Array", "Hint", "Minimal", "AB-B", "Eager",
                     "IH3", "Lazy-H3", "Combined"]
            base = {(r["case"], r["player"]): r["ms"] for r in rows if r["method"] == "Core"}
            vals = [mean(100*(1-r["ms"]/base[r["case"], r["player"]]) for r in rows
                         if r["split"] == "fresh" and r["method"] == m) for m in names]
        elif field == "combined":
            names = ["AB", "H3", "Core", "Minimal", "Minimal-B", "Combined",
                     "Core-fast", "Combined-fast"]
            vals = [data[m]["ms"] for m in names]
        else:
            vals = [data[m][field] for m in names]
            if field == "heuristic_seconds":
                vals = [1000*v for v in vals]
            if field == "bound_cuts":
                vals = [v + data[m]["solved"] for m, v in zip(names, vals)]
        bars = ax.barh(names, vals, color=colors)
        ax.invert_yaxis()
        ax.margins(x=.24)
        ax.bar_label(bars, fmt="%.3g", padding=3)
        if field == "speedup":
            ax.axvline(1, color="black", linestyle="--", lw=.8)
        finish(fig, ax, field, unit)

    for field, label in (("branching", "Legal moves"), ("remaining", "Remaining clues")):
        fig, ax = plt.subplots(figsize=(7.4, 4.6), layout="constrained")
        ax.set_title("Fresh positions   /   time saved relative to AB", loc="left", weight="bold")
        for method in ("Core", "AB-B", "Combined", "H3", "IH3"):
            g = defaultdict(list)
            for r in rows:
                if r["method"] == method and r["split"] == "fresh":
                    g[r[field]].append(r["gain"])
            ax.plot(sorted(g), [mean(g[x]) for x in sorted(g)], "o-", label=method)
        ax.set_ylabel("Mean paired gain (%)")
        ax.axhline(0, color="black", lw=.8)
        ax.legend(frameon=False, ncol=2)
        finish(fig, ax, field, label)


if __name__ == "__main__":
    rows = paired()
    totals = summarize(rows)
    save("paired", rows)
    save("summary", totals)
    save("ablation", list(ablations(rows)))
    plots(rows, totals)
