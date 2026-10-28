"""Run: python -m unittest m3_automata.test_dfa_to_ilp -v"""

import itertools
import unittest
from pathlib import Path

from ortools.sat.python import cp_model

from m2_ilp.solver import solver
from m3_automata.dfa_to_ilp import (SYMBOL_VALUE, add_dfa_flow,
                                   add_schedule_constraints, encode_assignments)
from m3_automata.product_dfa import load_dfa, dfa_accepts


DFA = load_dfa(str(Path(__file__).with_name("dfa_night_rest.json")))


class DfaToIlpTests(unittest.TestCase):
    def test_flow_matches_direct_dfa_for_all_short_words(self):
        # Includes empty word, final N rejection, traps, and rest after N.
        for length in range(4):
            for letters in itertools.product("MAN-", repeat=length):
                word = "".join(letters)
                model = cp_model.CpModel()
                add_dfa_flow(model, [SYMBOL_VALUE[c] for c in word], DFA, "test")
                engine = cp_model.CpSolver()
                engine.parameters.num_search_workers = 1
                feasible = engine.Solve(model) in (cp_model.OPTIMAL, cp_model.FEASIBLE)
                self.assertEqual(feasible, dfa_accepts(DFA, word), word)

    def test_daily_encoding_matches_independent_encoder(self):
        days = ["2026-05-18", "2026-05-19", "2026-05-20"]
        shifts = {
            "morning": {"date": days[0], "start_time": "07:00"},
            "afternoon": {"date": days[0], "start_time": "13:00"},
        }
        fixed = {"night": {"date": days[1], "start_time": "18:15"}}
        # Both M and A selected on day 1 => A; fixed N on day 2; rest on day 3.
        duties = {("A", "night"), ("fixed_only", "night")}
        model = cp_model.CpModel()
        x = {("A", session): model.NewBoolVar(session) for session in shifts}
        for variable in x.values():
            model.Add(variable == 1)
        daily = add_schedule_constraints(model, x, ["A"], shifts, DFA, duties, fixed, days)
        engine = cp_model.CpSolver()
        self.assertEqual(engine.Solve(model), cp_model.OPTIMAL)
        words = encode_assignments(set(x), ["A"], shifts, duties, fixed, days)
        self.assertEqual(words, {"A": "AN-", "fixed_only": "-N-"})
        for person, variables in daily.items():
            self.assertEqual([engine.Value(v) for v in variables],
                             [SYMBOL_VALUE[c] for c in words[person]])

    def test_solver_reassigns_to_obey_dfa(self):
        days = ["2026-05-18", "2026-05-19"]
        shifts = {"morning": {"date": days[1], "start_time": "07:00", "capacity": 1}}
        fixed = {"night": {"date": days[0], "start_time": "18:15"}}
        inputs = dict(invigilator_list=["A", "B"], shift_dict=shifts,
                      overlap_pairs=[], busy_tuples=set(),
                      preference_dict={}, weights=[1, 1, 1],
                      fixed_role={("A", "night")}, fixed_sessions=fixed,
                      dfa=DFA, dfa_days=days, num_search_workers=1,
                      time_limit_sec=5, relative_gap_limit=0)
        frame, info, status = solver(**inputs)
        self.assertEqual(status, "OPTIMAL")
        self.assertEqual(frame["Invigilator ID"].tolist(), ["B"])
        self.assertTrue(info["dfa"]["valid"])
        # B becomes unavailable: M2 is still feasible, M2+DFA is not.
        inputs["busy_tuples"] = {("B", "morning")}
        self.assertEqual(solver(**inputs)[2], "INFEASIBLE")
        inputs["dfa"] = None
        self.assertEqual(solver(**inputs)[2], "OPTIMAL")

    def test_missing_fixed_metadata_and_missing_rest_day_fail(self):
        for metadata, days in (({}, ["2026-05-18"]),
                               ({}, ["2026-05-18", "2026-05-20"])):
            with self.assertRaises(ValueError):
                add_schedule_constraints(cp_model.CpModel(), {}, ["A"], {}, DFA,
                                         {("A", "missing")}, metadata, days)


if __name__ == "__main__":
    unittest.main()
