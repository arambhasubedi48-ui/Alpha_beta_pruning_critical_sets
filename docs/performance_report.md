# Trade information and wall-clock cost

## Finding

On 13 fresh positions with two starting turns each, the development-selected Combined configuration saved **44.91%** of elapsed time relative to the original optimized row-major AB and **62.56%** relative to original optimized H3. It retained row-major ordering. The strongest evidence for a contribution from trade structure comes from adding essential-clue bounds to the same engine. That change alone saved **15.51%** on average and won 26 of 26 paired comparisons. H3 move ordering remained expensive.

## Baseline and profiling

The original implementation and historical datasets are unchanged. The original 15 tests passed before implementation. A separate full reproduction in [baseline](../results/performance_v2/baseline/) yielded the historical mean visits of 148.38 for AB and 115.46 for H3 on the old holdout. Mean configuration median times were 0.504 and 0.647 ms versus historical 0.369 and 0.662 ms. The repeated interleaved v2 timings on those same 26 configurations were 0.360 and 0.661 ms. These are separate measurements.

The cProfile workload ran all 24 historical positions MAX first, 12 times per method, without limits. Times below are seconds with profiler overhead. Function cumulative times overlap. No profile timings enter the benchmark.

| Method | Total | Key cumulative costs |
|---|---:|---|
| AB before changes | 0.375 | Legal 0.222, recursive visit 0.341, mask construction 0.025, table lookup 0.016 |
| H3 before changes | 0.733 | Ordering 0.349, legal 0.215, recursive visit 0.701, sorted 0.011 |
| AB repeat | 0.367 | Legal 0.211 |
| H3 repeat | 0.652 | Ordering 0.312, legal 0.192 |
| Core | 0.283 | Recursive visit 0.238 |
| IH3 | 1.629 | Support toggles 1.292, including contribution changes 0.943 |
| Combined | 0.166 | Recursive visit 0.118, initialization 0.046 |
| Combined-fast | 0.174 | Recursive visit 0.116, initialization 0.056 |

Original AB made 831228 population-count calls. H3 made 30072 timer calls costing 0.005 seconds. Original AB set insertion and dictionary get each took about 0.005 seconds of self time. Principal variation construction and integer child creation occur inside visit and have no isolated cProfile time. Core constructs one line per expanded node, tracks counters as attributes, uses packed integer keys and iterates only set bits. Fast mode skips diagnostic timers, unique-state tracking and detailed counts, retaining visit limits, root value and line. Neither mode omits setup from end-to-end time.

## Mathematical justification

Let S be a defining set, C a minimal trade constraint and E the union of singleton supports. If C intersects S in just x, every descendant T is a subset of S that must still hit C. Thus C intersects T in just x. This proves persistence for every essential clue. Consequently all terminal descendants contain E, so their scores and any minimax selection among them are at least |E|. No descendant gains clues. At a nonterminal node the first move removes one clue, hence the upper bound is |S| - 1. A terminal state scores |S| and is checked first.

Write L = |E| and U = |S| - 1. L >= beta proves a fail-high lower bound. U <= alpha proves a fail-low upper bound. Equality L = U means exactly one legal removal remains and the child is terminal, giving an exact score and one-move continuation. Otherwise intersect the window with (L - 1, U + 1). The one-unit margins keep attainable integer endpoints strictly inside the window. This conservative tightening ensures that an optimal endpoint receives a witnessed continuation. Cached one-sided bounds use the same margins. Unresolved cutoffs carry no invented line. Completed full-window roots were checked against independent exact continuations.

Projection gives another safe simplification. If two root supports satisfy A subset B, then every descendant hitting A hits B. Duplicate and superset masks may therefore be omitted for legality. Their original IDs must survive in H2, where separate triples count separately. No claim of mathematical novelty is made.

## Implementation

The reference algorithms stay in search.py and optimizations.py. The new Engine in performance.py builds a local row-major coordinate map, projected masks and a fresh table for each call. Use a new Engine for every independent query. Flags are EXACT, LOWERBOUND and UPPERBOUND. Keys pack state and turn. Root mapping, target, rules and settings are fixed for the life of one engine. The stored line begins with the best witnessed move if available. Optional Hint tries it first. Matching bounds are kept when stronger, exact entries take precedence, and nonterminal search results are classified against the original incoming window. Terminal scores are cached. Unfinished frames never save partial answers. A dense list indexed by the integer key is available through 18 root clues.

Incremental maintains singleton reference counts, pair multiplicities, per-clue partner masks and triple multiplicities. Pair edges toggle only when multiplicity crosses zero. The popcount of partners intersected with legal moves counts distinct newly essential clues. Each original constraint keeps its own ID, even after projection.

~~~text
toggle(move)
    flip move in state and legal masks
    for each incident constraint ID
        unregister old support if its size is at most three
        flip move in the support and adjust its size
        register new support if its size is at most three

toggle(move)
try
    search child
finally
    toggle(move)
~~~

A 4 to 3 change adds triple pressure, a 3 to 2 change exchanges pressure for a pair, and a 2 to 1 change exchanges a pair for a forced clue. Reversing the same transitions restores the parent. A legal move was unforced before removal, so restoring its legal bit is safe. Undo occurs even on a budget exception.

For r rules, d incident rules, k legal moves and n root cells, assume small integer masks fit constant-cost operations. Scanning legality costs O(r). Incremental legality reads one mask and each update or undo costs O(d). Initial incidence storage is proportional to the sum of projected support sizes. Ranking from maintained scores costs O(k log k). Eager ranking scans all supports once and sorts. Lazy ranks H1 first and scans for pressure only inside tied groups, with an extra pass when ties exist. Projection minimization costs O(r squared) worst case. Dictionary storage grows with visited states, dense allocation costs O(2^n) time and space, and stored lines can add a factor of n. Game-tree search remains exponential or worse without state reuse.

## Experimental protocol

Windows 11 build 26300, Intel Core Ultra 7 165U, CPython 3.13.7 x64. See [settings](../results/performance_v2/timings_settings.json). Development used only the 11 old development positions, both turns. Mean of per-configuration median end-to-end milliseconds for adaptive threshold pairs (first H1, first H3) was 0.331 for (4,7), 0.376 for (3,6), 0.291 for (5,8) and 0.245 for (6,9). Direct play applies at one move. The last pair was frozen. Fresh Adaptive selected direct 416 times, row-major 1161 times, H1 428 times and H3 47 times.

The independent combination candidates were Array-B 0.180 ms, Minimal-B 0.127, Minimal-Array-B 0.124, Adaptive-B with initial thresholds 0.291 and IH3-B 1.514. The winner was frozen as Combined before fresh evaluation. Its configuration duplicates Minimal-Array-B by design. Separate measurements of these labels are repeats of the same configuration, with no independent evidential weight. The final Adaptive-B benchmark uses the selected adaptive thresholds. The [frozen file](../results/performance_v2/frozen.json) records the decision.

All 24 prior positions were rerun. The 13 fresh positions are one per available size and target after filtering, with three order-3 positions (4 to 6 clues) and ten order-4 positions (7 to 11 clues). Seed 77531 shuffles subsets. Require at least two legal moves. Reject matching support signatures against all earlier and fresh positions. Equivalent relabelings preserve these signatures. Some distinct positions can collide. Both turns are tested. The old holdout is historical evidence only.

Each method gets a cold warm-up for calibration and independent census verification. Every timed invocation rebuilds all state and tables. Five shuffled rounds per position-turn use seed 63842, targeting 5 ms batches with 2 to 500 solves. GC generation zero is collected before each batch and cyclic collection suspended uniformly during timing. The outer timer includes invocation, engine initialization, search, returned results and a lightweight value check. Setup covers per-search mask and table construction. Search time is the residual including wrapper overhead. Target generation, common trade enumeration, independent verification, cProfile and tracemalloc are separate. Original controls call the same Masks and _run as optimized_search with a split clock. A separate lookup wrapper measures historical partial hits. Peak KiB is single-call traced Python allocation, excluding untracked native memory. Diagnostic heuristic and update costs are single observations, with updates counting both forward and reverse rule touches.

The complete timing file contains 8880 batches and 432280 timed searches across 37 positions, two turns, 24 labels and five repetitions. No full measurement timed out. The defaults are 250000 nodes and five seconds per solve. Incomplete rows carry status only with identifying fields and are excluded from exact summaries. Only complete five-round groups with both controls are compared.

For each configuration use the median batch seconds per solve. The primary gain is the mean of 100(1 - time / control time) across configurations. Speedup averages control time / time. Node reduction uses the same percentage formula on visits. These differ from ratios of means. Approximate 95% percentile intervals use 3000 bootstrap samples of positions, pairing the two turns within each sampled position, seed 825. These summarize variation within this small selected sample. They do not account for shared targets or all timing uncertainty.

## Fresh evaluation

| Method | Visits | Setup ms | Search ms | Total ms | Gain vs AB | Gain vs H3 | Speedup vs AB |
|---|---:|---:|---:|---:|---:|---:|---:|
| AB | 157.38 | 0.038 | 0.447 | 0.484 | 0% | 34.32% | 1.00 |
| H3 | 154.04 | 0.039 | 1.338 | 1.380 | -79.58% | 0% | 0.66 |
| Core | 157.38 | 0.031 | 0.334 | 0.366 | 25.54% | 51.91% | 1.36 |
| Eager | 154.04 | 0.032 | 0.962 | 0.995 | -43.22% | 17.78% | 0.80 |
| IH3 | 154.04 | 0.064 | 4.467 | 4.535 | -431.14% | -181.99% | 0.27 |
| AB-B | 129.81 | 0.031 | 0.286 | 0.317 | 37.38% | 59.19% | 1.62 |
| IH3-B | 116.08 | 0.062 | 2.969 | 3.031 | -262.31% | -96.02% | 0.37 |
| Adaptive | 160.42 | 0.033 | 0.533 | 0.564 | 13.18% | 47.49% | 1.22 |
| Lazy-H3 | 154.04 | 0.034 | 1.221 | 1.254 | -76.66% | 0.14% | 0.67 |
| Combined | 129.81 | 0.038 | 0.193 | 0.231 | 44.91% | 62.56% | 1.90 |

Setup and search medians are computed separately. The mean total time and mean paired gain can point in different directions because configurations differ greatly in cost. Adaptive illustrates this effect.

Across fresh configurations the median of median times was 0.142 ms for AB, 0.198 for H3 and 0.088 for Combined. The corresponding means of all batch averages were 0.580, 1.411 and 0.262 ms. Mean within-configuration sample standard deviations were 0.210, 0.270 and 0.066 ms. Combined won all 26 comparisons with AB, with a paired gain interval of 39.85% to 50.10%. It used 20.36 KiB mean traced peak versus 13.69 for AB. Historical holdout Combined took 0.193 ms and saved 38.17% vs AB and 58.63% vs H3.

![Fresh time](../figures/performance_v2/ms.png)

## Ablations and negative findings

| Change | Matched control | Mean time saved | Wins |
|---|---|---:|---:|
| Bounds | Core | 15.51% | 26/26 |
| Projected minimal rules | Core | 9.98% | 19/26 |
| Array | Core | -5.53% | 12/26 |
| Hash move first | Core | -2.83% | 8/26 |
| Disable terminal caching and bound tightening | Core | -13.63% | 2/26 |
| Disable table | Core | -73.45% | 4/26 |
| Eager H3 | Core | -92.80% | 0/26 |
| Adaptive | Core | -16.72% | 4/26 |
| IH3 | Eager | -245.92% | 0/26 |
| Lazy-H3 | Eager | -21.80% | 1/26 |
| IH3-B | IH3 | 28.81% | 26/26 |
| Combined | Core | 25.37% | 24/26 |
| Combined-fast | Core-fast | 27.12% | 23/26 |

AB-B averaged 8.23 mathematical window closures and 8.81 exact one-move solutions, with 23.88% mean paired node reduction. Its gain interval versus Core was 11.67% to 19.49%. Fast mode confirmed the bounds effect at 13.34% versus Core-fast. Combined-fast had the smallest mean configuration median at 0.213 ms versus 0.343 for Core-fast. The 27.12% paired saving has an interval of 18.23% to 35.39%. Historical engines always collect diagnostics. Comparing fast mode against them mixes instrumentation with algorithm changes.

IH3 lowered the ordering timer to about 0.15 ms but spent about 3.89 ms on approximately 9050 support updates per search. Even cached children require reversible changes before lookup. Lazy evaluation avoided some pressure calculations but paid for grouping and repeated scanning. The array's standalone interval includes zero, and the dense version of Minimal-B lost 1.40% on average against its dictionary equivalent. The frozen choice was retained. Timing differences between identical Combined and Minimal-Array-B labels illustrate noise.

## Correctness and limitations

The 19 tests include exhaustive order-3 engine checks, all 84836 defining states for the interval proof's numerical check, systematic order-4 engine checks, narrow-window table reuse, duplicate projections, undo and interruption. Every benchmark warm-up line was independently followed through the bottom-up census to a terminal state, and timed values matched. Tests cover both modes on the selected positions.

Only three targets were used. The fresh holdout shares targets and possible descendants with earlier work. Order 4 dominates it. No CPU affinity or frequency lock was imposed. Batches reduce noise but warm-up calibration can vary. Dense tables scale poorly, and no native implementation or higher-order benchmark was attempted. The evidence supports essential-clue pruning on this workload. It does not establish a speed advantage for H3 ordering or a universal ranking of implementations.

Next investigate skipping updates on table hits, compressing support transitions, additional targets, and a separately frozen comparison of sparse and dense tables by root size. Test whether the H3 computation pays off at larger branching factors.

## Reproduction

See the [README](../README.md#performance-study-v2) for commands. [Paired data](../results/performance_v2/paired.csv), [summaries](../results/performance_v2/summary.csv), [ablations](../results/performance_v2/ablation.csv), [raw timing](../results/performance_v2/timings.jsonl) and [diagnostics](../results/performance_v2/diagnostics.jsonl) are saved separately from the original study.
