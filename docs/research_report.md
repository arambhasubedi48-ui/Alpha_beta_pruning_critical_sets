# Latin trade structure and alpha-beta move ordering

## 1. Abstract

We compared row-major, random and three trade-based orderings in a clue-removal game. Across 26 held-out position-turn configurations the combined ordering H3 reduced visited nodes by 13.08% on average. H1 reduced visits by 10.94%, while H2 increased visits by 7.07%. All three increased median runtime on every held-out configuration in the reference implementation. Independent enumeration validated the saved principal variations and scores.

## 2. Introduction

A clue can be removable now yet become necessary after another removal. This dependence suggests a way to prioritize moves when searching for a terminal critical set. A useful ordering can expose a decisive child early enough to avoid searching siblings. Its practical benefit depends on the cost of discovering that ordering.

## 3. Mathematical background

Fix a target Latin square L. For every other square A of the same order and symbols, define D(A) as the positions where A differs from L. The two restrictions to D(A) have equal symbol sets in every row and column because both squares agree elsewhere and each line is a permutation. They therefore give interchangeable partial squares. We retain the inclusion-minimal difference sets as constraints.

**Defining-set criterion.** A clue set S taken from L is defining exactly when it hits every retained constraint. Indeed A completes S precisely when S misses D(A). Every nonempty difference set contains a minimal one by finiteness. Thus hitting all minimal sets excludes every alternative, and missing a minimal one allows its corresponding alternative.

**Legal moves.** Write E(S) for the union of all singleton supports C intersect S. A deletion destroys coverage exactly when its clue was the only remaining member of a constraint. Thus legal moves from a defining S are S minus E(S). With no legal move, every single deletion fails. Any smaller proper subset lies inside one such failed deletion and cannot restore uniqueness. This proves criticality.

These arguments justify the code. They make no prediction about the quality of an ordering.

## 4. Related work

Cavenagh [1] describes Latin trades and the relation between critical sets and minimal intersections with trades. Knuth and Moore [2] analyze alpha-beta pruning and its dependence on search order. The present comparisons test particular scoring rules in this game. This short literature check establishes background only. Priority of the proposed heuristics remains uninvestigated.

## 5. Research questions

Can the structural information contained in Latin trades improve the efficiency of alpha-beta pruning through move ordering in Latin square critical-set games?

Secondary questions concern starting-player effects, associations with essential clues and support sizes, optimal first moves, failure cases and changes across game stages.

## 6. Proposed heuristics

For legal m let T be S with m removed.

1. H1(m) = |E(T) minus E(S)|. Count distinct clues even when several constraints force the same clue.
2. H2(m) = sum over C of the indicator that |C intersect S| = 3 and |C intersect T| = 2. Each affected original constraint counts separately.
3. H3(m) = (H1(m), H2(m)). Compare H1 first, then H2.

MAX explores higher keys first, MIN lower keys. Equal keys follow increasing (row, column). Forced clues survive every continuation, so maximizing their count is a plausible local signal. Two-clue supports can become binding later, but either player may determine how. H2's direction is a hypothesis.

## 7. Algorithms and pseudocode

~~~text
solve(S, turn, alpha, beta)
    count visit and check budgets
    obtain legal removals
    if empty return |S|
    initialize best to negative infinity for MAX or positive infinity for MIN
    for m in ordered removals
        v = solve(S minus {m}, opposite turn, alpha, beta)
        update best and selected continuation on strict improvement
        MAX raises alpha to max(alpha, best)
        MIN lowers beta to min(beta, best)
        if pruning enabled and alpha >= beta stop
    return best
~~~

Minimax explores every child. Alpha-beta maintains the live score window. Bounds can avoid siblings without changing the full-window root value. Strict improvement keeps the first optimal choice on ties. Search stops at the first exhausted budget and discards the unfinished root value and line.

The optional backend numbers root cells in row-major order. Bitwise intersection computes support and population count gives its size. A two-cell support containing m forces its partner after removal. Taking the union of these partners and intersecting with currently removable bits computes H1 exactly. Incident supports of size three give H2. Distinct constraints projecting to the same mask retain multiplicity.

Every search has its own table, fixing target, root mapping, algorithm and limits. Keys include state and turn. A result at or below the incoming alpha is an UPPERBOUND, one at or above beta a LOWERBOUND, and an interior result EXACT. Only exact values or bounds already sufficient to close the requested window are reused. Minimax always uses the full window and thus memoizes exact values. Interrupted nodes are never stored as solved. No symmetry pruning is used.

The census independently excludes all subsets of agreement sets with alternative squares. It solves every remaining subset in increasing size, taking the maximum of child MIN values and minimum of child MAX values. It checks each recorded line against these values down to a terminal state. This avoids full order-4 game-tree minimax.

## 8. Experimental methodology

The initial nine tests passed. Inspection and independent checks found no mathematical error requiring correction in the original game logic. The existing invalid partial-square demonstration remains a negative example. Instrumentation changes timing relative to earlier runs.

The targets are the first generated order-3 square and the first order-4 representatives with two different minimal-constraint counts. The rows are 123/231/312, 1234/2143/3412/4321 and 1234/2143/3421/4312. They have 9, 20 and 64 constraints respectively. Different counts preclude equivalence under relabeling.

For each target and size (5-9 for order 3, 7-10 for order 4), shuffle candidate subsets with a single Random(314159) stream. Require two or more moves. For each remaining cell collect the sorted sizes of all incident supports. Sort the resulting cell profiles. Equivalent relabelings preserve this signature, so only the first instance of each signature per target is kept. Collisions can exclude distinct states. This filters samples and never prunes search. Reserve the first accepted position per stratum for evaluation and the second, where available, for development. No timing or result enters selection. Both splits were generated together with fixed scoring rules. This is an internal holdout on shared targets.

For both turns run minimax, row-major alpha-beta, H1, H2 and H3 three times each and random alpha-beta once per seed 23000 through 23029. Shuffle job order with the case name concatenated with the player as seed. Each mode has 24 positions times two turns times 45 searches. Limits were 250000 visits and five seconds per search, checked cooperatively. Both modes completed all 2160 runs each on CPython 3.13.7, Windows x64. Budget failures go into separate incomplete JSONL files. No missing data were imputed.

**Measurements.** A visit counts a recursive entry including root and cache hits. Unique states count distinct state-turn pairs. Terminal evaluations count leaves actually evaluated. Depth counts removals from root. A cutoff counts a window closure skipping at least one remaining sibling. Frequency divides cutoffs by visits. A cache return counts separately. A heuristic evaluation means one candidate passed through an explicit ordering callback, including shuffling. The default ordering adds no callback. Ordering time includes scoring and sorting or shuffling. Total search time includes instrumentation and ordering. Target generation, job scheduling, random generator creation for reference runs and result serialization are outside the timer. Optimized timing includes backend construction. Times are wall-clock measurements.

Within a configuration average nodes and take median elapsed and ordering times. Relative node reduction is 100(1 - N/N_AB), runtime gain is 100(1 - T/T_AB), speedup is T_AB/T. Average ratios across configurations with equal weights. A win is a strict improvement. Summary CSVs include medians and sample standard deviations across configurations. Root accuracy credits any optimal first move using independent full-window child searches. Repeats and random seeds are measurements of the same configuration. The two turns share a position. No independence-based significance claims are made.

## 9. Results

### Held-out reference searches

| Method | Mean nodes | Mean ms | Reduction mean / median / SD (%) | Node wins | Mean speedup | Cutoffs per 100 visits | Ordering ms | First optimal |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Minimax | 11304.69 | 57.836 | -968.43 / -248.38 / 1806.32 | 0/26 | 0.380 | 0 | 0 | 73.08% |
| Row-major AB | 325.50 | 2.493 | 0 / 0 / 0 | baseline | 1.000 | 20.17 | 0 | 73.08% |
| Random | 314.71 | 2.569 | 1.93 / 1.92 / 12.28 | 16/26 | 0.909 | 20.89 | 0.159 | 79.62% |
| H1 | 272.23 | 5.318 | 10.94 / 7.94 / 17.77 | 16/26 | 0.504 | 22.20 | 3.226 | 80.77% |
| H2 | 365.38 | 4.926 | -7.07 / -4.52 / 24.09 | 7/26 | 0.582 | 19.59 | 1.720 | 80.77% |
| H3 | 257.69 | 7.194 | 13.08 / 15.97 / 25.27 | 18/26 | 0.399 | 23.05 | 4.916 | 88.46% |

Mean paired runtime increased 110.84% for H1, 93.04% for H2 and 166.50% for H3. None won on time in the reference holdout. Ratios of aggregate means generally differ from mean paired ratios.

| Stratum | H1 node reduction | H2 | H3 |
|---|---:|---:|---:|
| MAX starts | 7.51% | -2.29% | 12.19% |
| MIN starts | 14.36% | -11.86% | 13.96% |
| Order 3 | 9.29% | -7.85% | 15.61% |
| Order 4 | 11.97% | -6.59% | 11.49% |
| 20 constraints | 15.63% | 2.38% | 18.10% |
| 64 constraints | 8.30% | -15.56% | 4.89% |

![Stage comparison](../figures/stages.png)

### Separate optimized experiment

| Method | Mean nodes | Mean ms | Reduction vs optimized AB |
|---|---:|---:|---:|
| Memoized minimax | 396.31 | 0.610 | -98.87% |
| AB | 148.38 | 0.369 | 0% |
| Random | 181.36 | 0.551 | -8.89% |
| H1 | 126.31 | 0.664 | 10.27% |
| H2 | 154.54 | 0.804 | -2.30% |
| H3 | 115.46 | 0.662 | 14.94% |

H1 won on time in two optimized configurations, H3 in one and H2 in none. The combined backend changes several costs simultaneously.

### Exhaustive census

| Target constraints | Defining subsets | Scores differ by turn | Full target MAX / MIN |
|---|---:|---:|---:|
| 9 | 466 | 81 | 2 / 2 |
| 20 | 34989 | 8988 | 6 / 6 |
| 64 | 49381 | 15584 | 5 / 5 |

These are counts of labeled subsets, including equivalent states, reported as a census only. For the order-3 target, every observed turn difference arose at four remaining clues. The benchmark misses that stage.

## 10. Discussion

**Starting player.** On the 64-constraint target, {(0,0),(0,2),(0,3),(1,2),(2,0),(2,1),(2,2)} scores 5 for MAX first and 4 for MIN first. Conversely, on the 20-constraint target, {(0,0),(0,1),(1,2),(1,3),(2,0),(2,1),(3,2),(3,3)} scores 5 and 6 respectively. Thus moving first can hurt either player. The full targets alone conceal both patterns.

**Structure.** Descriptive Pearson correlations on the 26 held-out configurations were +0.693 for essential clues versus score, -0.416 for triple supports versus row-major visits and -0.166 for total constraints versus visits. Target order and game stage confound these pooled associations. At nine clues with MIN first, row-major visits were 87 and 278 on the two order-4 targets. Constraint count alone does not isolate a cause.

**Failure cases.** In 4-64-9-held with MIN first, AB used 278 visits, H1 287, H2 588 and H3 463. H2 also lost for both turns on the full order-3 square (1636 vs 1594 and 2194 vs 1897). H3 lost with MAX there (1616). At ten clues H3 saved 33.57% on average versus 8.41% at eight clues. Stage effects are uneven and based on few examples.

**Conjecture.** Pressure may be helpful mainly among moves creating the same immediate forced clues. H3's aggregate gain over H1 motivates testing this idea. The lower H3 reduction than H1 on order 4 cautions against generalization. Root accuracy alone also misses costs deeper in the tree.

## 11. Limitations

Only three targets were used. Shared descendants, small strata, signature collisions and shared turns limit inference. The sample excludes positions with fewer than two moves. Timings are short and machine-dependent. Instrumentation itself costs time. The order comparison matches remaining clues but cannot equalize distance to termination. No full unoptimized order-4 minimax was attempted. Exhaustive subset enumeration grows exponentially. No external holdout, symmetry-accelerated search or isolated optimization ablation was conducted.

## 12. Conclusion

Trade information improved pruning on average for H1 and H3 in these cases. H2 performed worse on average. Row-major alpha-beta remained the fastest mean implementation in each mode. The evidence supports a distinction between reducing search effort and reducing elapsed time.

## 13. Future work

Test whether H2 adds information specifically inside H1 ties. Compare fixed versus stage-dependent ordering on fresh positions. Measure scoring cost separately from bitmask conversion and table reuse. Stratify by branching factor and support profile. Investigate the small positions where choosing first disadvantages MAX.

## 14. References

1. Nicholas J. Cavenagh (2004). [Embedding 3-homogeneous latin trades into abelian 2-groups](https://cmuc.karlin.mff.cuni.cz/pdf/cmuc0402/cavenagh.pdf). Commentationes Mathematicae Universitatis Carolinae 45(2), 191-212.
2. Donald E. Knuth and Ronald W. Moore (1975). [An analysis of alpha-beta pruning](https://www.sciencedirect.com/science/article/pii/0004370275900193). Artificial Intelligence 6, 293-326.
