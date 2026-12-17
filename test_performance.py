import unittest
from copy import deepcopy

from census import enumerate_games
from experiments import cases
from heuristics import h3_scores, order_moves_h3
from incremental import bits, ranking
from performance import Engine, VARIANTS
from trades import find_essential_clues, find_legal_moves


class PerformanceTests(unittest.TestCase):
    def test_frozen_configs_and_fresh_split(self):
        from benchmark_v2 import OLD, fresh, ROOT
        from experiments import signature
        import json

        seen = set()
        settings = json.loads((ROOT / "timings_settings.json").read_text())
        for _, _, _, rules, pos in OLD + list(fresh()):
            key = len(rules), signature(pos, rules)
            self.assertNotIn(key, seen)
            seen.add(key)
            for player in ("MAX", "MIN"):
                baseline = Engine(pos, rules, player).run()
                for name in ("Combined", "Adaptive", "AB-B", "Eager", "IH3-B"):
                    options = settings["configs"][name]
                    detailed = Engine(pos, rules, player, **options).run()
                    fast = Engine(pos, rules, player, research=False, **options).run()
                    self.assertEqual(baseline["value"], detailed["value"])
                    self.assertEqual(fast["principal_variation"], detailed["principal_variation"])
                    self.assertEqual(fast["nodes_visited"], detailed["nodes_visited"])

    def check_state(self, engine, rules):
        inc = engine.inc
        cells = engine.cells
        pos = {cells[b] for b in bits(inc.state)}
        moves = find_legal_moves(pos, rules)
        self.assertEqual([cells[b] for b in bits(inc.legal)], moves)
        self.assertEqual({cells[b] for b, n in inc.forced.items() if n},
                         find_essential_clues(pos, rules))
        self.assertEqual({cells[b]: inc.score(b) for b in bits(inc.legal)},
                         h3_scores(pos, rules, moves))
        for mx in (True, False):
            expected = order_moves_h3(pos, rules, moves, mx)
            for kind, data in [("H3", inc), ("lazy", None), ("H3", None)]:
                order = ranking(inc.state, inc.legal, mx, kind, engine.rules, data)
                self.assertEqual([cells[b] for b in order], expected)

    def test_duplicate_support_and_undo(self):
        a, b, c, d, e = range(5)
        rules = [{a, b, c, 8}, {a, b, c, 9}, {a, b, c, d}, {d, e}]
        engine = Engine(set(range(5)), rules, "MAX", incremental=True)
        inc = engine.inc
        before = deepcopy(vars(inc))
        self.assertEqual(inc.pressure[1], 2)
        for move in (4, 2):
            inc.toggle(move)
            self.check_state(engine, rules)
        self.assertEqual(inc.forced[1], 2)
        for move in (2, 4):
            inc.toggle(move)
        self.assertEqual(vars(inc), before)

    def test_interruptions_and_table(self):
        _, _, _, rules, pos = next(cases(True))
        engine = Engine(pos, rules, "MAX", incremental=True, node_limit=6)
        before = deepcopy(vars(engine.inc))
        self.assertEqual(engine.run()["status"], "node_limit")
        self.assertEqual(vars(engine.inc), before)
        self.assertNotIn(engine.root * 2 + 1, engine.table)
        engine.limit = None
        self.assertEqual(engine.run()["value"], Engine(pos, rules, "MAX").run()["value"])
        self.assertIsNone(Engine(pos, rules, "MIN", time_limit=0).run()["value"])
        engine.save(1000, "LOWERBOUND", 3, (), None)
        engine.save(1000, "LOWERBOUND", 2, (), engine.table[1000])
        self.assertEqual(engine.table[1000][1], 3)

    def test_exhaustive_bounds_and_search(self):
        targets = {}
        for _, _, target, rules, _ in cases(True):
            targets.setdefault(len(rules), (target, rules))
        for target, rules in targets.values():
            values, _ = enumerate_games(target)
            for i, (state, scores) in enumerate(values.items()):
                essential = find_essential_clues(state, rules)
                low = len(essential)
                high = len(state) - int(low != len(state))
                self.assertTrue(low <= min(scores) <= max(scores) <= high)
                # Every order-3 state plus a systematic sample across sizes.
                if len(target) == 4 and (i % 509 or len(state) > 11):
                    continue
                e = Engine(state, rules, "MAX", incremental=True)
                self.check_state(e, rules)
                for move in bits(e.inc.legal):
                    e.inc.toggle(move)
                    self.check_state(e, rules)
                    e.inc.toggle(move)
                for turn, player in enumerate(("MAX", "MIN")):
                    exact = scores[turn]
                    for name, options in VARIANTS.items():
                        engine = Engine(state, rules, player, **options)
                        result = engine.run()
                        self.assertEqual(result["value"], exact, (name, state))
                        child = state
                        side = turn
                        for move in result["principal_variation"]:
                            self.assertIn(move, child)
                            child = child - {move}
                            side ^= 1
                            self.assertEqual(values[child][side], exact)
                        self.assertFalse(find_legal_moves(child, rules))
                        if name == "IH3-B":
                            for key, entry in engine.table.items():
                                subset = frozenset(engine.cells[b] for b in bits(key >> 1))
                                v = values[subset][1 - (key & 1)]
                                flag, score, _ = entry
                                self.assertTrue({"EXACT": score == v, "UPPERBOUND": v <= score,
                                                 "LOWERBOUND": v >= score}[flag])
                    for a, b in [(exact, exact + 1), (exact - 1, exact)]:
                        engine = Engine(state, rules, player, bounds=True, hint=True)
                        engine.visit(engine.root, player == "MAX", a, b)
                        self.assertEqual(engine.run()["value"], exact)
