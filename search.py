from time import perf_counter

from trades import find_legal_moves


def _validate_start(remaining_positions, constraints, starting_player):
    if starting_player not in ("MAX", "MIN"):
        raise ValueError("The starting player must be MAX or MIN.")
    if any(constraint.isdisjoint(remaining_positions) for constraint in constraints):
        raise ValueError("The starting clues must uniquely determine the target.")


def minimax(remaining_positions, constraints, starting_player="MAX"):
    """Search a defining set of target clue positions without pruning."""
    _validate_start(remaining_positions, constraints, starting_player)
    nodes_visited = 0

    def search(positions, maximizing):
        nonlocal nodes_visited
        nodes_visited += 1
        legal_moves = find_legal_moves(positions, constraints)
        if not legal_moves:
            # The remaining clues form a critical set. Its size is the score.
            return len(positions)

        child_values = []
        for move in legal_moves:
            # Each child removes one clue and passes the turn to the other player.
            child_values.append(search(positions - {move}, not maximizing))
        if maximizing:
            return max(child_values)
        return min(child_values)

    start_time = perf_counter()
    value = search(remaining_positions, starting_player == "MAX")
    return {
        "value": value,
        "nodes_visited": nodes_visited,
        "elapsed_seconds": perf_counter() - start_time,
    }


def alpha_beta(remaining_positions, constraints, starting_player="MAX", move_ordering=None):
    """Use row-major moves unless a strategy reorders them at each turn."""
    _validate_start(remaining_positions, constraints, starting_player)
    nodes_visited = 0

    def search(positions, maximizing, alpha, beta):
        nonlocal nodes_visited
        nodes_visited += 1
        legal_moves = find_legal_moves(positions, constraints)
        if not legal_moves:
            return len(positions)

        if move_ordering is not None:
            legal_moves = move_ordering(positions, constraints, legal_moves, maximizing)

        best = float("-inf") if maximizing else float("inf")
        for move in legal_moves:
            child_value = search(positions - {move}, not maximizing, alpha, beta)
            if maximizing:
                best = max(best, child_value)
                alpha = max(alpha, best)
            else:
                best = min(best, child_value)
                beta = min(beta, best)
            if alpha >= beta:
                break
        return best

    start_time = perf_counter()
    value = search(remaining_positions, starting_player == "MAX", float("-inf"), float("inf"))
    return {
        "value": value,
        "nodes_visited": nodes_visited,
        "elapsed_seconds": perf_counter() - start_time,
    }
