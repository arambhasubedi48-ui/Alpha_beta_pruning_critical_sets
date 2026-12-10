import unittest
from itertools import combinations

from critical_sets import find_removable_clues, is_defining_set
from latin_square import generate_latin_squares
from search import alpha_beta, minimax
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


class MinimaxTests(unittest.TestCase):
    def test_players_choose_different_critical_set_sizes(self):
        first, second, third = (0, 0), (0, 1), (0, 2)
        positions = {first, second, third}
        constraints = [{first, second}, {first, third}]

        # Removing first leaves two essential clues. Either other move
        # forces one more removal and leaves just first.
        for player, expected_value in (("MAX", 2), ("MIN", 1)):
            result = minimax(positions, constraints, player)
            self.assertEqual(result["value"], expected_value)
            self.assertEqual(result["nodes_visited"], 6)
            self.assertGreaterEqual(result["elapsed_seconds"], 0)
        self.assertEqual(positions, {first, second, third})

    def test_terminal_critical_set_scores_its_remaining_clues(self):
        target = generate_latin_squares(3)[0]
        constraints = find_trade_constraints(target)
        positions = {(0, 0), (0, 1), (1, 0)}
        result = minimax(positions, constraints, "MIN")
        self.assertEqual(result["value"], 3)
        self.assertEqual(result["nodes_visited"], 1)

    def test_rejects_starting_state_that_does_not_define_the_target(self):
        target = generate_latin_squares(3)[0]
        with self.assertRaises(ValueError):
            minimax(set(), find_trade_constraints(target), "MAX")


class AlphaBetaTests(unittest.TestCase):
    def test_matches_minimax_and_prunes_for_both_starting_players(self):
        target = generate_latin_squares(3)[0]
        constraints = find_trade_constraints(target)
        positions = {(row, column) for row in range(3) for column in range(3)}

        for player in ("MAX", "MIN"):
            with self.subTest(player=player):
                baseline = minimax(positions, constraints, player)
                pruned = alpha_beta(positions, constraints, player)
                self.assertEqual(pruned["value"], baseline["value"])
                self.assertLess(pruned["nodes_visited"], baseline["nodes_visited"])


if __name__ == "__main__":
    unittest.main()
