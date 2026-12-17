"""Optional v2 engine. Original optimized_search remains the historical control."""
from time import perf_counter

from incremental import Incremental, bits, ranking
from search import _Limit, _validate_start

VARIANTS = {
    "Core": {},
    "Eager": dict(order="H3"),
    "IH3": dict(order="H3", incremental=True),
    "AB-B": dict(bounds=True),
    "IH3-B": dict(order="H3", incremental=True, bounds=True),
    "Adaptive": dict(order="adaptive"),
    "Lazy-H3": dict(order="lazy"),
    "Array": dict(table="array"),
    "NoTT": dict(table="none"),
    "Hint": dict(hint=True),
    "BasicTT": dict(enhanced=False),
    "Array-B": dict(bounds=True, table="array"),
    "Adaptive-B": dict(order="adaptive", bounds=True),
    "Minimal": dict(minimal=True),
    "Minimal-B": dict(minimal=True, bounds=True),
    "Minimal-Array-B": dict(minimal=True, bounds=True, table="array"),
}


class Engine:
    def __init__(self, positions, constraints, player, *, order="row", incremental=False,
                 bounds=False, thresholds=(4, 7), table="dict", enhanced=True,
                 hint=False, research=True, node_limit=None, time_limit=None, minimal=False):
        self.start = perf_counter()
        _validate_start(positions, constraints, player)
        self.deadline = None if time_limit is None else self.start + time_limit
        self.limit = node_limit
        self.maximizing = player == "MAX"
        self.root = (1 << len(positions)) - 1
        self.cells = dict(zip(bits(self.root), sorted(positions)))
        indexes = {cell: b for b, cell in self.cells.items()}
        self.rules = [sum(indexes.get(p, 0) for p in rule) for rule in constraints]
        self.legal_rules = self.rules
        if minimal:
            # Hitting a subset implies hitting a superset throughout this subtree.
            # Preserve all original rule IDs for ordering (especially H2).
            self.legal_rules = []
            for mask in sorted(set(self.rules), key=int.bit_count):
                for prior in self.legal_rules:
                    if mask & prior == prior:
                        break
                else:
                    self.legal_rules.append(mask)
        self.inc = Incremental(self.root, self.rules) if incremental else None
        self.bounds = bounds
        self.order = order
        self.thresholds = thresholds
        self.enhanced = enhanced
        self.hint = hint
        self.research = research
        self.seen = set() if research else None
        self.choices = dict.fromkeys(("direct", "row", "H1", "H3", "lazy"), 0)
        self.nodes = self.hits = self.tt_cuts = self.cuts = self.bound_cuts = 0
        self.terminals = self.updates = self.solved = 0
        self.order_time = self.update_time = 0.0
        self.array = table == "array"
        if self.array and len(positions) > 18:
            raise ValueError("Use a dictionary above 18 root clues")
        self.table = [None] * (2 << len(positions)) if self.array else (
            None if table == "none" else {})
        self.ready = perf_counter()

    def save(self, key, flag, value, line, old):
        if self.table is None:
            return
        if old and (old[0] == "EXACT" or (old[0] == flag and (
                (flag == "LOWERBOUND" and old[1] >= value) or
                (flag == "UPPERBOUND" and old[1] <= value)))):
            return
        # The first element of the stored line is the hash move.
        self.table[key] = flag, value, line

    def toggle(self, move):
        if self.research:
            tick = perf_counter()
            self.inc.toggle(move)
            self.updates += len(self.inc.incident[move])
            self.update_time += perf_counter() - tick
        else:
            self.inc.toggle(move)

    def visit(self, state, maximizing, alpha, beta):
        if self.limit is not None and self.nodes >= self.limit:
            raise _Limit("node_limit")
        if self.deadline is not None and perf_counter() >= self.deadline:
            raise _Limit("time_limit")
        self.nodes += 1
        key = (state << 1) | maximizing
        if self.research:
            self.seen.add(key)
        original_a, original_b = alpha, beta
        old = None
        if self.table is not None:
            old = self.table[key] if self.array else self.table.get(key)
        if old:
            flag, value, line = old
            if self.research:
                self.hits += 1
            if (flag == "EXACT" or (flag == "LOWERBOUND" and value >= beta)
                    or (flag == "UPPERBOUND" and value <= alpha)):
                if self.research:
                    self.tt_cuts += 1
                return value, line
            # Keep equality inside the integer window. A boundary optimum
            # must have a witnessed continuation, even on a cache re-search.
            if self.enhanced:
                if flag == "LOWERBOUND":
                    alpha = max(alpha, value - 1)
                else:
                    beta = min(beta, value + 1)

        if self.inc:
            legal = self.inc.legal
        else:
            legal = state
            for rule in self.legal_rules:
                support = rule & state
                if support.bit_count() == 1:
                    legal &= ~support
        if not legal:
            if self.research:
                self.terminals += 1
            score = state.bit_count()
            if self.enhanced:
                self.save(key, "EXACT", score, (), old)
            return score, ()

        count = legal.bit_count()
        if self.bounds:
            upper = state.bit_count() - 1
            lower = upper + 1 - count
            if lower == upper:
                # Exactly one removal remains. All other clues are forced.
                if self.research:
                    self.solved += 1
                self.save(key, "EXACT", lower, (legal,), old)
                return lower, (legal,)
            if lower >= beta or upper <= alpha:
                if self.research:
                    self.bound_cuts += 1
                if lower >= beta:
                    self.save(key, "LOWERBOUND", lower, (), old)
                    return lower, ()
                self.save(key, "UPPERBOUND", upper, (), old)
                return upper, ()
            alpha = max(alpha, lower - 1)
            beta = min(beta, upper + 1)

        kind = self.order
        if count == 1:
            kind = "direct"
        elif kind == "adaptive":
            h1, h3 = self.thresholds
            kind = "row" if count < h1 else "H1" if count < h3 else "H3"
        if self.research:
            self.choices[kind] += 1
        preferred = old[2][0] if self.hint and old and old[2] else 0
        if kind in ("direct", "row"):
            moves = bits(legal)
        else:
            if self.research:
                tick = perf_counter()
            moves = ranking(state, legal, maximizing, kind, self.rules, self.inc)
            if self.research:
                self.order_time += perf_counter() - tick
        if preferred:
            moves = [preferred] + [b for b in moves if b != preferred]

        best = -1 if maximizing else self.root.bit_count() + 1
        for i, move in enumerate(moves):
            if self.inc:
                self.toggle(move)
            try:
                value, tail = self.visit(state ^ move, not maximizing, alpha, beta)
            finally:
                if self.inc:
                    self.toggle(move)
            if value > best if maximizing else value < best:
                best, chosen, continuation = value, move, tail
            if maximizing:
                if best > alpha:
                    alpha = best
            elif best < beta:
                beta = best
            if alpha >= beta:
                if self.research and i + 1 < count:
                    self.cuts += 1
                break
        line = (chosen,) + continuation
        flag = ("UPPERBOUND" if best <= original_a else
                "LOWERBOUND" if best >= original_b else "EXACT")
        self.save(key, flag, best, line, old)
        return best, line

    def run(self):
        try:
            value, line = self.visit(self.root, self.maximizing, -1, len(self.cells) + 1)
            pv = tuple(self.cells[b] for b in line)
            if self.deadline is not None and perf_counter() >= self.deadline:
                raise _Limit("time_limit")
            status = "complete"
        except _Limit as exc:
            status, value, pv = str(exc), None, None
        result = dict(status=status, value=value, principal_variation=pv,
                      best_move=pv[0] if pv else None, nodes_visited=self.nodes,
                      setup=self.ready - self.start)
        if self.research:
            result.update(unique_states=len(self.seen), terminal_nodes=self.terminals,
                          cutoffs=self.cuts, bound_cuts=self.bound_cuts, solved=self.solved,
                          hits=self.hits, tt_cuts=self.tt_cuts, choices=self.choices,
                          heuristic_seconds=self.order_time, updates=self.updates,
                          update_seconds=self.update_time)
        result["elapsed_seconds"] = perf_counter() - self.start
        return result
