from critical_sets import (
    find_completions,
    find_removable_clues,
    has_unique_completion,
    is_critical_set,
    is_defining_set,
)
from latin_square import display_square, generate_latin_squares, is_latin_square
from trades import find_essential_clues, find_legal_moves, find_trade_constraints


def main():
    for order in (3, 4):
        squares = generate_latin_squares(order)
        example = squares[0]
        print(f"Order {order}: {len(squares)} Latin squares")
        print("First generated square")
        display_square(example)
        print(f"Valid complete square? {is_latin_square(example)}")
        print()

    partial_square = [
        [1, 0, 3],
        [0, 3, 1],
        [3, 1, 0],
    ]
    print("Partial square (0 marks an empty cell)")
    display_square(partial_square)
    print(f"Valid complete square? {is_latin_square(partial_square)}")
    show_phase_two()
    show_phase_three()
    show_phase_four()


def show_clues(label, partial_square, target_square):
    print(label)
    display_square(partial_square)
    print(f"Possible completions: {len(find_completions(partial_square))}")
    print(f"Unique completion? {has_unique_completion(partial_square)}")
    print(f"Defining set for the target? {is_defining_set(partial_square, target_square)}")
    print(f"Critical set? {is_critical_set(partial_square, target_square)}")
    positions = []
    for row_index, column_index in find_removable_clues(partial_square):
        # Start at 1 when showing the positions to the user.
        positions.append((row_index + 1, column_index + 1))
    print(f"Removable clues (row, column): {positions}")
    print()


def show_phase_two():
    target_square = [
        [1, 2, 3],
        [2, 3, 1],
        [3, 1, 2],
    ]
    print("\nPhase 2 target square")
    display_square(target_square)
    print()

    show_clues("Three clues", [[1, 2, 0], [2, 0, 0], [0, 0, 0]], target_square)
    show_clues("Four clues", [[1, 2, 3], [2, 0, 0], [0, 0, 0]], target_square)
    show_clues("Two clues", [[1, 2, 0], [0, 0, 0], [0, 0, 0]], target_square)


def show_phase_three():
    print("Phase 3 Latin trade constraints")
    for order in (3, 4):
        target = generate_latin_squares(order)[0]
        constraints = find_trade_constraints(target)
        print(f"Order {order}: {len(constraints)} inclusion-minimal constraints")

    # These three clues form a critical set for the first order-3 square.
    target = generate_latin_squares(3)[0]
    remaining_positions = {(0, 0), (0, 1), (1, 0)}
    essential_positions = find_essential_clues(
        remaining_positions, find_trade_constraints(target)
    )
    display_positions = [(row + 1, column + 1) for row, column in sorted(essential_positions)]
    print(f"Essential clues in the three-clue example (row, column): {display_positions}")


def show_phase_four():
    print("\nPhase 4 legal clue removals")
    target = generate_latin_squares(3)[0]
    constraints = find_trade_constraints(target)
    remaining_positions = {(0, 0), (0, 1), (0, 2), (1, 0)}
    legal_moves = find_legal_moves(remaining_positions, constraints)
    print("Legal moves from the four-clue example (row, column):")
    for row, column in legal_moves:
        print(f"  ({row + 1}, {column + 1}) removes {target[row][column]}")


if __name__ == "__main__":
    main()
