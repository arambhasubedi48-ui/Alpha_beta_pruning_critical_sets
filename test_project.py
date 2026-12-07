import unittest
from itertools import combinations

from critical_sets import find_removable_clues, is_defining_set
from latin_square import generate_latin_squares
from trades import find_essential_clues, find_legal_moves, find_trade_constraints


class TradeTests(unittest.TestCase):
    def test_constraints_are_minimal_and_cover_all_differences(self):
        for order in (3, 4):
            squares = generate_latin_squares(order)
            target = squares[0]
            constraints = find_trade_constraints(target)
            differences = []
            for alternative in squares[1:]:
                differences.append({
                    (row, column)
                    for row in range(order)
                    for column in range(order)
                    if target[row][column] != alternative[row][column]
                })

            for constraint in constraints:
                self.assertIn(constraint, differences)
                self.assertEqual(constraints.count(constraint), 1)
                self.assertFalse(any(other < constraint for other in differences))
            for difference in differences:
                self.assertTrue(any(rule <= difference for rule in constraints))

    def test_hitting_every_constraint_matches_unique_completion(self):
        for order, removal_counts in ((3, range(10)), (4, (0, 1, 2, 3, 16))):
            target = generate_latin_squares(order)[0]
            constraints = find_trade_constraints(target)
            positions = [(row, column) for row in range(order) for column in range(order)]
            for count in removal_counts:
                for removed in combinations(positions, count):
                    partial = [row.copy() for row in target]
                    for row, column in removed:
                        partial[row][column] = 0
                    remaining = set(positions).difference(removed)
                    hits_all = all(remaining & rule for rule in constraints)
                    self.assertEqual(hits_all, is_defining_set(partial, target))
                    self.assertEqual(
                        find_legal_moves(remaining, constraints),
                        find_removable_clues(partial),
                    )
                    if hits_all:
                        removable = set(find_removable_clues(partial))
                        self.assertEqual(
                            find_essential_clues(remaining, constraints),
                            remaining - removable,
                        )


if __name__ == "__main__":
    unittest.main()
