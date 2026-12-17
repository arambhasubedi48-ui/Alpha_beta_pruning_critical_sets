from time import perf_counter

from trades import find_legal_moves


def _validate_start(remaining_positions, constraints, starting_player):
    if starting_player not in ("MAX", "MIN"):
        raise ValueError("The starting player must be MAX or MIN.")
    if any(rule.isdisjoint(remaining_positions) for rule in constraints):
        raise ValueError("The starting clues must uniquely determine the target.")


def minimax(remaining_positions, constraints, starting_player="MAX", *,
            node_limit=None, time_limit=None):
    return _run(remaining_positions, constraints, starting_player, False, None,
                node_limit, time_limit)


def alpha_beta(remaining_positions, constraints, starting_player="MAX", move_ordering=None,
               *, node_limit=None, time_limit=None):
    return _run(remaining_positions, constraints, starting_player, True, move_ordering,
                node_limit, time_limit)


class _Limit(Exception):
    pass


def _run(positions, constraints, player, prune, ordering, node_limit, time_limit,
         backend=None):
    """Count recursive entries, including the root. Depth counts removals."""
    _validate_start(positions, constraints, player)
    seen = set()
    stats = dict(nodes_visited=0, terminal_nodes=0, cutoffs=0, max_depth=0, first_move=None,
                 heuristic_seconds=0.0, heuristic_evaluations=0, cache_hits=0)
    start = perf_counter()

    def check_time():
        if time_limit is not None and perf_counter() - start >= time_limit:
            raise _Limit("time_limit")

    def visit(state, maximizing, alpha, beta, depth):
        check_time()
        if node_limit is not None and stats["nodes_visited"] >= node_limit:
            raise _Limit("node_limit")
        stats["nodes_visited"] += 1
        stats["max_depth"] = max(stats["max_depth"], depth)
        seen.add((state, maximizing))
        if backend:
            cached = backend.lookup(state, maximizing, alpha, beta)
            if cached is not None:
                stats["cache_hits"] += 1
                return cached
            moves = backend.legal(state)
        else:
            moves = find_legal_moves(state, constraints)
        if not moves:
            stats["terminal_nodes"] += 1
            return (state.bit_count() if backend else len(state)), ()

        if ordering is not None:
            tick = perf_counter()
            moves = ordering(state, constraints, moves, maximizing)
            stats["heuristic_seconds"] += perf_counter() - tick
            stats["heuristic_evaluations"] += len(moves)

        if depth == 0:
            stats["first_move"] = backend.coordinates[moves[0]] if backend else moves[0]
        low, high = alpha, beta
        best = float("-inf") if maximizing else float("inf")
        line = ()
        for index, move in enumerate(moves):
            child = state ^ move if backend else state - {move}
            value, tail = visit(child, not maximizing, alpha, beta, depth + 1)
            if (value > best if maximizing else value < best):
                best, line = value, (move,) + tail
            if prune:
                if maximizing:
                    alpha = max(alpha, best)
                else:
                    beta = min(beta, best)
                if alpha >= beta:
                    # Count only cutoffs that skip at least one sibling.
                    if index + 1 < len(moves):
                        stats["cutoffs"] += 1
                    break
        if backend:
            backend.save(state, maximizing, low, high, best, line)
        return best, line

    try:
        root = backend.root if backend else frozenset(positions)
        value, line = visit(root, player == "MAX", float("-inf"), float("inf"), 0)
        check_time()
        if backend:
            line = tuple(backend.coordinates[m] for m in line)
        stats.update(status="complete", value=value, principal_variation=line,
                     best_move=line[0] if line else None)
    except _Limit as error:
        stats.update(status=str(error), value=None, principal_variation=None, best_move=None)
    stats.update(unique_states=len(seen), elapsed_seconds=perf_counter() - start)
    return stats
