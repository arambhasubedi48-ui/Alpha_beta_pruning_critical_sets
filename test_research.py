import unittest
from collections import Counter

from analysis import read
from census import enumerate_games
from critical_sets import is_critical_set, has_unique_completion
from experiments import cases
from heuristics import (STRATEGIES, h1_scores, h2_scores, h3_scores, random_order,
                        row_major)
from latin_square import generate_latin_squares, is_latin_square
from optimizations import Masks, optimized_search
from search import alpha_beta, minimax
from trades import find_legal_moves, find_trade_constraints


class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.square = generate_latin_squares(3)[0]
        self.rules = find_trade_constraints(self.square)
        self.cells = {(i, j) for i in range(3) for j in range(3)}

    def test_generation_and_minimality(self):
        for n, count in [(3, 12), (4, 576)]:
            squares = generate_latin_squares(n)
            self.assertEqual(len({str(s) for s in squares}), count)
            self.assertTrue(all(map(is_latin_square, squares)))
        partial = [[1, 2, 0], [2, 0, 0], [0, 0, 0]]
        self.assertTrue(is_critical_set(partial, self.square))
        for i, j in [(0, 0), (0, 1), (1, 0)]:
            reduced = [row.copy() for row in partial]
            reduced[i][j] = 0
            self.assertFalse(has_unique_completion(reduced))

    def test_seed_and_limits(self):
        args = self.cells, self.rules, sorted(self.cells), True
        self.assertEqual(random_order(7)(*args), random_order(7)(*args))
        self.assertNotEqual(random_order(7)(*args), random_order(8)(*args))
        for search in (minimax, alpha_beta, optimized_search):
            with self.assertRaises(ValueError):
                search(set(), self.rules)
            with self.assertRaises(ValueError):
                search(self.cells, self.rules, "invalid")
            for limits in (dict(node_limit=2), dict(time_limit=0)):
                result = search(self.cells, self.rules, **limits)
                self.assertIn(result["status"], limits)
                self.assertIsNone(result["value"])
                self.assertIsNone(result["principal_variation"])
            terminal = search({(0, 0), (0, 1), (1, 0)}, self.rules)
            self.assertEqual(terminal["terminal_nodes"], 1)
            self.assertIsNone(terminal["best_move"])

    def test_table_bounds_and_scope(self):
        backend = Masks(self.cells, self.rules, "AB")
        root = backend.root
        for value, flag, window in [(2, "UPPERBOUND", (2, 4)), (4, "LOWERBOUND", (1, 4)),
                                    (3, "EXACT", (1, 5))]:
            backend.save(root, True, 2, 4, value, ())
            self.assertEqual(backend.table[root, True][0], flag)
            self.assertEqual(backend.lookup(root, True, *window), (value, ()))
            self.assertIsNone(backend.lookup(root, False, *window))
            if flag != "EXACT":
                self.assertIsNone(backend.lookup(root, True, 1, 5))
        self.assertEqual(Masks(self.cells, [], "AB").table, {})
        self.assertGreater(optimized_search(self.cells, self.rules)["cache_hits"], 0)

    def test_all_order_three_scores_and_orderings(self):
        values, _ = enumerate_games(self.square)
        self.assertEqual(len(values), 466)
        for state, expected in values.items():
            moves = find_legal_moves(state, self.rules)
            self.assertEqual(moves, sorted(p for p in state if state - {p} in values))
            args = state, self.rules, moves[::-1]
            combined = {}
            for m in moves:
                child = state - {m}
                forced = sum(child - {p} not in values for p in set(moves) - {m})
                pressure = sum(len(r & state) == 3 and len(r & child) == 2 for r in self.rules)
                combined[m] = forced, pressure
            self.assertEqual(h3_scores(*args), combined)
            for i, func in enumerate((h1_scores, h2_scores)):
                self.assertEqual(func(*args), {m: v[i] for m, v in combined.items()})
            for index, player in enumerate(("MAX", "MIN")):
                for method, order in STRATEGIES.items():
                    ranked = (order or row_major)(*args, index == 0)

                    def criterion(m):
                        a, b = combined[m]
                        return {"AB": 0, "H1": a, "H2": b, "H3": (a, b)}[method]

                    self.assertEqual(ranked, sorted(moves, key=criterion, reverse=index == 0))
                    masks = Masks(state, self.rules, method)
                    bits = masks.legal(masks.root)
                    if order:
                        bits = masks.order(masks.root, None, bits, index == 0)
                    self.assertEqual([masks.coordinates[b] for b in bits], ranked)
                    self.assertEqual(optimized_search(state, self.rules, player, method)["value"],
                                     expected[index])
                self.assertEqual(alpha_beta(state, self.rules, player)["value"], expected[index])
                self.assertEqual(optimized_search(state, self.rules, player, "minimax")["value"],
                                 expected[index])

    def test_saved_results(self):
        expected = {}
        for mode in ("reference", "bitmask_tt"):
            rows = read(mode)
            self.assertEqual(len(rows), len({r["experiment_id"] for r in rows}))
            counts = Counter()
            for r in rows:
                self.assertEqual(r["status"], "complete")
                self.assertEqual(r["remaining"], len(r["positions"]))
                self.assertLessEqual(r["unique_states"], r["nodes_visited"])
                self.assertLessEqual(r["heuristic_seconds"], r["elapsed_seconds"])
                key = r["case"], r["player"]
                self.assertEqual(expected.setdefault(key, r["value"]), r["value"])
                counts[key, r["method"]] += 1
            for case, *_ in cases(True):
                for player in ("MAX", "MIN"):
                    for method in ("minimax", *STRATEGIES, "random"):
                        self.assertGreaterEqual(counts[(case, player), method],
                                                30 if method == "random" else 3)

    def test_order_four_second_player_advantage(self):
        target = generate_latin_squares(4)[0]
        values, _ = enumerate_games(target)
        self.assertTrue(any(a < b for a, b in values.values()))
