from trades import find_essential_clues


def h1_scores(remaining_positions, constraints, legal_moves):
    """Count the distinct clues that become essential after each legal removal."""
    before = find_essential_clues(remaining_positions, constraints)
    scores = {}
    for move in legal_moves:
        after = find_essential_clues(remaining_positions - {move}, constraints)
        scores[move] = len(after - before)
    return scores


def order_moves_h1(remaining_positions, constraints, legal_moves, maximizing):
    """Try high scores first for MAX and low scores first for MIN."""
    scores = h1_scores(remaining_positions, constraints, legal_moves)
    # Change only the score direction so ties always follow row-major order.
    direction = -1 if maximizing else 1
    return sorted(legal_moves, key=lambda move: (direction * scores[move], move))


def row_major(positions, constraints, legal_moves, maximizing):
    return sorted(legal_moves)


def random_order(seed):
    """Create a fresh reproducible shuffle stream for one search."""
    from random import Random

    rng = Random(seed)

    def shuffle(positions, constraints, legal_moves, maximizing):
        moves = sorted(legal_moves)
        rng.shuffle(moves)
        return moves

    return shuffle


def h2_scores(positions, constraints, legal_moves):
    """Only supports of size three can shrink to size two."""
    triples = [rule & positions for rule in constraints]
    triples = [support for support in triples if len(support) == 3]
    return {move: sum(move in support for support in triples) for move in legal_moves}


def h3_scores(positions, constraints, legal_moves):
    first = h1_scores(positions, constraints, legal_moves)
    second = h2_scores(positions, constraints, legal_moves)
    return {move: (first[move], second[move]) for move in legal_moves}


def _rank(scores, maximizing):
    # Stable sorting preserves row-major ties even for descending scores.
    return sorted(sorted(scores), key=scores.get, reverse=maximizing)


def order_moves_h2(positions, constraints, legal_moves, maximizing):
    return _rank(h2_scores(positions, constraints, legal_moves), maximizing)


def order_moves_h3(positions, constraints, legal_moves, maximizing):
    return _rank(h3_scores(positions, constraints, legal_moves), maximizing)


STRATEGIES = {"AB": None, "H1": order_moves_h1, "H2": order_moves_h2, "H3": order_moves_h3}
