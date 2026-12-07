from latin_square import generate_latin_squares, is_latin_square


def find_trade_constraints(target_square):
    """Return inclusion-minimal difference sets of zero-based (row, column) pairs."""
    if not is_latin_square(target_square):
        raise ValueError("The target must be a completed Latin square.")

    order = len(target_square)
    difference_sets = []
    for alternative in generate_latin_squares(order):
        differences = set()
        for row in range(order):
            for column in range(order):
                if alternative[row][column] != target_square[row][column]:
                    differences.add((row, column))
        # A clue in this set rules out the alternative. The target has no differences.
        if differences:
            difference_sets.append(differences)

    # Hitting a smaller set also hits every superset of it. Sorting by size
    # lets us discard supersets and duplicates in one pass.
    constraints = []
    for differences in sorted(difference_sets, key=len):
        if not any(constraint <= differences for constraint in constraints):
            constraints.append(differences)
    return constraints


def find_essential_clues(remaining_positions, constraints):
    """Return the positions that are the sole remaining clue in a constraint."""
    essential_positions = set()
    for constraint in constraints:
        covered_positions = constraint & remaining_positions
        # Removing the sole clue would allow an alternative completion.
        if len(covered_positions) == 1:
            essential_positions.update(covered_positions)
    return essential_positions
