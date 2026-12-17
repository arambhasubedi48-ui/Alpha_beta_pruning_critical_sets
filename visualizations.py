"""Plot only held-out reference measurements."""
import csv
from pathlib import Path
from statistics import mean

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from analysis import read, ROOT

OUT = Path("figures")
METHODS = ["minimax", "AB", "random", "H1", "H2", "H3"]
COLORS = ["#64748b", "#193457", "#9a6d38", "#13796d", "#bd4429", "#6848a0"]


def chart(title, ylabel):
    fig, ax = plt.subplots(figsize=(7.2, 4.4), layout="constrained")
    ax.set_title(title, loc="left", pad=15, weight="bold")
    ax.set_ylabel(ylabel)
    ax.grid(axis="y", alpha=.22)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    return fig, ax


def save(fig, name):
    for ext in ("png", "pdf"):
        fig.savefig(OUT / f"{name}.{ext}", dpi=350)
    plt.close(fig)


def main():
    OUT.mkdir(exist_ok=True)
    with (ROOT / "reference_pairs.csv").open() as file:
        data = [r for r in csv.DictReader(file) if r["split"] == "held"]

    def avg(method, field, **filters):
        return mean(float(r[field]) for r in data if r["method"] == method
                    and all(r[k] == v for k, v in filters.items()))

    for field, title, unit, start in [
        ("nodes", "Search effort by method", "Mean nodes (log scale)", 0),
        ("ms", "End-to-end search time", "Mean of median times (ms, log scale)", 0),
        ("reduction", "Node savings relative to row-major alpha-beta", "Mean paired reduction (%)", 2),
        ("overhead_ms", "Cost of ordering legal moves", "Mean of median ordering times (ms)", 2),
        ("accuracy", "Optimal first move, including ties", "Optimal first choices (%)", 1),
    ]:
        fig, ax = chart(title, unit)
        methods = METHODS[start:]
        bars = ax.bar(methods, [avg(m, field) for m in methods], color=COLORS[start:], width=.65)
        if field in ("nodes", "ms"):
            ax.set_yscale("log")
            ax.margins(y=.24)
        else:
            ax.axhline(0, color="#334155", lw=.9)
            ax.margins(y=.2)
        ax.bar_label(bars, fmt="%.2f", padding=4)
        save(fig, field)

    fig, ax = chart("Move ordering by game stage", "Mean paired node reduction (%)")
    for i in (3, 4, 5):
        for order, style in [("3", "o-"), ("4", "s--")]:
            sizes = sorted({int(r["remaining"]) for r in data if r["order"] == order})
            ax.plot(sizes, [avg(METHODS[i], "reduction", remaining=str(s), order=order)
                            for s in sizes], style, color=COLORS[i], label=f"{METHODS[i]}, order {order}")
    ax.set_xlabel("Remaining clues")
    ax.axhline(0, color="grey", lw=.8)
    ax.legend(loc="center left", bbox_to_anchor=(1, .5), frameon=False)
    save(fig, "stages")

    fig, ax = chart("Optimal scores by starting player", "Terminal clues")
    cases = sorted({r["case"] for r in data}, key=lambda c: list(map(int, c.split("-")[:3])))
    for player, marker, offset in [("MAX", "^", -.12), ("MIN", "o", .12)]:
        ax.scatter([i + offset for i in range(len(cases))],
                   [avg("AB", "value", case=c, player=player) for c in cases], label=player, marker=marker)
    ax.set_xticks(range(len(cases)), [c[:-5] for c in cases], rotation=45)
    ax.set_xlabel("Order - constraints - remaining clues")
    ax.legend(frameon=False)
    save(fig, "players")

    fig, ax = chart("Random ordering across 30 seeds per turn", "Node reduction vs. row-major (%)")
    raw = [r for r in read("reference") if r["split"] == "held" and r["method"] == "random"]
    for player, color in zip(("MAX", "MIN"), COLORS[3:]):
        by_seed = [mean(100 * (1 - r["nodes_visited"] / avg("AB", "nodes", case=r["case"], player=player))
                        for r in raw if r["player"] == player and r["seed"] == seed)
                   for seed in sorted({r["seed"] for r in raw})]
        ax.hist(by_seed, bins=10, label=player, alpha=.65, color=color, orientation="horizontal")
    ax.set_xlabel("Seeds (each averaged across positions)")
    ax.legend(frameon=False)
    save(fig, "random")

    fig, ax = chart("Order comparison at matched clue counts (7-9)", "Mean nodes (log scale)")
    for order, offset, color in [("3", -.19, COLORS[1]), ("4", .19, COLORS[3])]:
        ax.bar([i + offset for i in range(6)],
               [mean(avg(m, "nodes", order=order, remaining=str(s)) for s in (7, 8, 9))
                for m in METHODS], .36, label="Order " + order, color=color)
    ax.set_xticks(range(6), METHODS)
    ax.set_yscale("log")
    ax.legend(frameon=False)
    save(fig, "orders")


if __name__ == "__main__":
    main()
