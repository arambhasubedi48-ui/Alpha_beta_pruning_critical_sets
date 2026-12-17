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
