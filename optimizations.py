"""Optional integer states and per-search transposition tables."""
from time import perf_counter

from heuristics import _rank, random_order, STRATEGIES
from search import _run


class Masks:
    def __init__(self, positions, rules, method):
        self.coordinates = {1 << i: cell for i, cell in enumerate(sorted(positions))}
        self.root = (1 << len(positions)) - 1
        # Keep duplicate projections: H2 counts original constraints.
        self.rules = [sum(bit for bit, cell in self.coordinates.items() if cell in rule)
                      for rule in rules]
        self.incident = {bit: [r for r in self.rules if r & bit] for bit in self.coordinates}
        self.method = method
        self.table = {}

    def legal(self, state):
        removable = state
        for rule in self.rules:
            support = state & rule
            if support.bit_count() == 1:
                removable &= ~support
        return [bit for bit in self.coordinates if bit & removable]

    def order(self, state, constraints, moves, maximizing):
        removable = sum(moves)
        scores = {}
        for move in moves:
            partners = pressure = 0
            for rule in self.incident[move]:
                support = rule & state
                size = support.bit_count()
                if size == 2 and self.method != "H2":
                    partners |= support ^ move
                if size == 3 and self.method != "H1":
                    pressure += 1
            # A newly forced partner must itself have been removable.
            forced = (partners & removable).bit_count()
            scores[move] = (forced, pressure)
        return _rank(scores, maximizing)

    def lookup(self, state, maximizing, alpha, beta):
        entry = self.table.get((state, maximizing))
        if entry:
            flag, value, line = entry
            # Use a bound only if it proves a cutoff for this window.
            if flag == "EXACT" or (flag == "LOWERBOUND" and value >= beta) or (
                    flag == "UPPERBOUND" and value <= alpha):
                return value, line
        return None

    def save(self, state, maximizing, alpha, beta, value, line):
        flag = "EXACT"
        if value <= alpha:
            flag = "UPPERBOUND"
        elif value >= beta:
            flag = "LOWERBOUND"
        self.table[state, maximizing] = flag, value, line


def optimized_search(positions, constraints, player="MAX", method="AB", seed=23000,
                     *, node_limit=None, time_limit=None):
    start = perf_counter()
    masks = Masks(positions, constraints, method)
    if method == "random":
        order = random_order(seed)
    elif method in ("AB", "minimax"):
        order = None
    elif method in STRATEGIES:
        order = masks.order
    else:
        raise ValueError(method)
    budget = None if time_limit is None else time_limit - (perf_counter() - start)
    result = _run(positions, constraints, player, method != "minimax", order,
                  node_limit, budget, masks)
    result["elapsed_seconds"] = perf_counter() - start
    return result
