# Latin trades and alpha-beta move ordering

Can the structural information contained in Latin trades improve the efficiency of alpha-beta pruning through move ordering in Latin square critical-set games?

**In this sample, H3 saved the most nodes. Row-major alpha-beta took the least time on average.** This distinction matters because every heuristic spends time scoring legal removals before pruning can begin.

See the [research report](docs/research_report.md) for proofs, examples, sources, measurement definitions and limitations.

## Game and mathematics

A Latin square of order n contains each symbol exactly once in each row and column. Fix a completed target L. A position S is a set of zero-based coordinates, each carrying its target symbol. A defining set has exactly one completion. A critical set is an inclusion-minimal defining set.

Each alternative square differs from L on a set of cells where one partial Latin square can replace another, forming a trade. Keep the inclusion-minimal difference sets C. A defining set intersects every C. Write E(S) for the union of singleton intersections between S and these constraints. Removing any clue outside E(S) preserves uniqueness.

MAX and MIN alternate legal removals, seeking respectively the largest and smallest terminal clue count. A terminal position scores |S|. Minimax takes the maximum or minimum child score according to the player. Alpha-beta skips siblings whose values cannot change an ancestor's decision.

For a legal removal m the ordering keys are

- H1 = |E(S minus {m}) minus E(S)|, counting distinct newly forced clues.
- H2 = sum over C of 1[m in C and |C intersect S| = 3], counting constraints losing their third support.
- H3 = (H1, H2), compared lexicographically.

MAX prefers larger keys and MIN smaller keys. Equal keys use ascending row and column. Row-major and seeded random ordering provide controls. No heuristic changes the legal set or terminal score.

## Reproduce

Tested on Windows with CPython 3.13.7. Only plotting requires Matplotlib. In PowerShell from this directory run

~~~powershell
py -3.13 -m venv .venv
$p = ".\.venv\Scripts\python.exe"
& $p -m pip install -r requirements.txt
& $p -B main.py
& $p -B -m unittest -v
& $p -B experiments.py
& $p -B experiments.py --full
& $p -B experiments.py --full --optimized
& $p -B analysis.py
& $p -B census.py
& $p -B visualizations.py
& $p -B -m unittest -v
~~~

On the original machine the installed interpreter can also be used directly by setting `$p = "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe"`. On other systems substitute your Python executable for `& $p`. The -B flag avoids updating legacy tracked bytecode.

The demo retains the earlier examples and full order-3 H1 comparison. Quick experiments use quick_results/. Full runs replace the corresponding raw files in results/. Use --output another_directory to isolate exploratory runs. Analysis, census, plots and the saved-data regression test use the full results/ files. Run both full modes before regenerating derivatives. Timing will vary.

Defaults are --nodes 250000 --seconds 5 --trials 30 --repeats 3 per applicable search or configuration. Limits apply to each search. To check interruption handling safely, run

~~~powershell
& $p -B experiments.py --nodes 2 --output quick_results/limited
~~~

Incomplete records have null scores and are written separately. If limits change, check coverage before comparing summaries. The published dataset has no incomplete searches.

## Project guide

| Path | Purpose |
|---|---|
| latin_square.py, critical_sets.py | Enumerate squares by backtracking, count completions and test minimality |
| trades.py | Extract minimal differences, identify essential clues and list legal moves |
| heuristics.py | Reproducible orderings with the same four-argument callback interface |
| search.py | Reference minimax and alpha-beta with optional limits and statistics |
| optimizations.py | Integer masks, incident constraints and per-search bound tables |
| experiments.py | Deterministic position selection, randomized run sequence and raw JSON Lines |
| analysis.py | Paired comparisons, subgroup statistics and first-move accuracy |
| census.py | Independent exhaustive solution by agreement sets and bottom-up recursion |
| visualizations.py | Nine held-out charts, each in PDF and 350 dpi PNG |
| test_project.py, test_research.py | Original tests and exhaustive regression checks |

Example using H3

~~~python
from latin_square import generate_latin_squares
from trades import find_trade_constraints
from heuristics import order_moves_h3
from search import alpha_beta

target = generate_latin_squares(3)[0]
positions = {(i, j) for i in range(3) for j in range(3)}
result = alpha_beta(positions, find_trade_constraints(target), "MIN",
                    move_ordering=order_moves_h3, node_limit=250000, time_limit=5)
print(result["status"], result["value"], result["principal_variation"])
~~~

## Measured results

The primary experiment used 11 development and 13 held-out positions, both starting turns, three repeats of each deterministic method and 30 seeded shuffles per configuration. Each held-out position-turn pair receives equal weight. The table uses mean nodes, mean of per-configuration median times and mean paired node reductions against row-major alpha-beta.

| Method | Nodes | Time (ms) | Reduction | Optimal first move |
|---|---:|---:|---:|---:|
| Minimax | 11304.69 | 57.836 | -968.43% | 73.08% |
| Alpha-beta | 325.50 | 2.493 | 0% | 73.08% |
| Random | 314.71 | 2.569 | 1.93% | 79.62% |
| H1 | 272.23 | 5.318 | 10.94% | 80.77% |
| H2 | 365.38 | 4.926 | -7.07% | 80.77% |
| H3 | 257.69 | 7.194 | 13.08% | 88.46% |

![Node reduction](figures/reduction.png)

Inspect [paired measurements](results/reference_pairs.csv), [summary statistics](results/reference_summary.csv), [optimized results](results/bitmask_tt_summary.csv) and the [state census](results/census.csv). Raw JSONL includes target matrices, coordinates, seeds, limits, scores and principal variations.

The sample spans one order-3 and two order-4 targets. It cannot establish general scalability. Next steps include isolating the cost of each optimization, testing more intermediate positions and investigating why pressure works better as a tie-breaker here than as a primary key.
