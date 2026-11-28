"""Numerical regression tests for M4-D, including the course brief's toy case."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from m4_dynamics import simulation as sim


# Synthetic one-person worked example, not the team's calibration.
TOY = dict(a=0.8, b=2.0, r=0.0, average_weekly_workload=1.0, average_weekly_rest=0.0)


class SimulationTests(unittest.TestCase):
    def test_grader_fields_from_upstream_classification_and_trajectories(self):
        checks = {name: sim.verify_equal_inputs([start], TOY, 1)
                  for name, start in (("Zero", 0), ("Observed endpoint", 30))}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "stability_results.json"
            for label, expected in [("Asymptotically Stable (Attracting)", True),
                                    ("Unstable (Repelling)", False),
                                    ("Marginally Stable (Non-hyperbolic)", False)]:
                stability = dict(classification=label, equilibrium=10, multiplier=TOY["a"])
                path.write_text(json.dumps({"stability": stability}))
                fields = sim.grader_fields(checks, TOY, path)
                self.assertIs(fields["stable"], expected)
                self.assertAlmostEqual(fields["F_star"], 10)
                self.assertAlmostEqual(fields["final_error"], 16)
            stability["multiplier"] = 0.6
            path.write_text(json.dumps({"stability": stability}))
            with self.assertRaisesRegex(ValueError, "different calibrations"):
                sim.grader_fields(checks, TOY, path)

    def test_course_example_and_determinism(self):
        first = sim.verify_equal_inputs([0], TOY, 100)
        again = sim.verify_equal_inputs([0], TOY, 100)
        self.assertEqual(first.trajectory.fatigue.shape, (101, 1))
        np.testing.assert_allclose(first.trajectory.fatigue[:4, 0], [0, 2, 3.6, 4.88])
        np.testing.assert_allclose(first.error, 10 * 0.8 ** np.arange(101), atol=1e-14)
        np.testing.assert_array_equal(first.trajectory.fatigue, again.trajectory.fatigue)
        self.assertAlmostEqual(first.equilibrium, 10)
        self.assertAlmostEqual(first.residual, 0)
        # Error at step 100 is about 2e-9, so the default tolerance is too tight here.
        self.assertFalse(first.passed)
        self.assertTrue(sim.verify_equal_inputs([0], TOY, 120).passed)

    def test_vector_order_recovery_and_spreads(self):
        initial = [2.0, -1.0]
        result = sim.simulate(initial, [[2, 0], [0, 3]], [[0, 1], [1, 0]],
                              dict(a=0.5, b=1, r=0.5))
        np.testing.assert_array_equal(result.fatigue, [[2, -1], [3, -1], [1, 2.5]])
        np.testing.assert_array_equal(result.fatigue_spread, [3, 4, 1.5])
        np.testing.assert_array_equal(result.workload_spread, [2, 3])
        self.assertEqual(initial, [2.0, -1.0])

    def test_constant_unequal_loads_retain_nonzero_spread(self):
        result = sim.simulate([0, 0], [[1, 3]] * 60, [[0, 0]] * 60, dict(a=0.5, b=1, r=0))
        np.testing.assert_allclose(result.fatigue[-1], [2, 6])
        self.assertAlmostEqual(result.fatigue_spread[-1], 4)

    def test_zero_steps_and_initial_error(self):
        result = sim.verify_equal_inputs([1, 20], TOY, 0)
        self.assertEqual(result.trajectory.fatigue.shape, (1, 2))
        self.assertEqual(result.trajectory.workload_spread.shape, (0,))
        np.testing.assert_array_equal(result.trajectory.fatigue[0], [1, 20])
        self.assertAlmostEqual(result.error[0], 10)
        self.assertFalse(result.passed)
        self.assertTrue(sim.verify_equal_inputs([result.equilibrium], TOY, 0).passed)

    def test_residual_can_fail_when_terminal_error_is_zero(self):
        with patch.object(sim.fixed_point, "calculate_fixed_point", return_value=5):
            result = sim.verify_equal_inputs([5], TOY, steps=0)
        self.assertEqual(result.error[0], 0)
        self.assertEqual(result.residual, 1)
        self.assertFalse(result.passed)

    def test_input_shape_and_values(self):
        cases = [
            ([], [[]], [[]]), ([[0]], [[1]], [[0]]), ([0, 1], [[1]], [[0]]),
            ([0], [[1]], [[0], [0]]), ([0], [1], [0]), ([np.nan], [[1]], [[0]]),
            ([0], [[np.inf]], [[0]]), ([0], [[1]], [[np.nan]]),
            ([0], [[-1]], [[0]]), ([0], [[1]], [[-1]]),
        ]
        for initial, load, rest in cases:
            with self.subTest(initial=initial, load=load, rest=rest), self.assertRaises(ValueError):
                sim.simulate(initial, load, rest, TOY)

    def test_invalid_parameters_even_at_zero_steps(self):
        empty = np.empty((0, 1))
        for params in ({}, dict(TOY, a=1), dict(TOY, b=np.nan), dict(TOY, r=-1)):
            with self.subTest(params=params), self.assertRaises(ValueError):
                sim.simulate([0], empty, empty, params)

    def test_invalid_horizon_and_tolerance(self):
        for steps, atol in [(-1, 0), (0.5, 0), (True, 0), (1, -1), (1, np.inf), (1, np.nan)]:
            with self.subTest(steps=steps, atol=atol), self.assertRaises(ValueError):
                sim.verify_equal_inputs([0], TOY, steps, atol)

    def test_nonfinite_state_and_spread_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "after step 1"):
            sim.simulate([0], [[1e308]], [[0]], TOY)
        with self.assertRaisesRegex(ValueError, "spread"):
            sim.simulate([-1e308, 1e308], np.empty((0, 2)), np.empty((0, 2)), TOY)

    def test_csv_alignment_and_incomplete_grids(self):
        header = "invigilator_id,period_id,assignment_count,rest_days\n"
        rows = ["B,P2,3,1\n", "A,P1,1,0\n", "B,P1,2,0\n", "A,P2,0,2\n"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "period_inputs.csv"
            path.write_text(header + "".join(rows))
            args = (path, ["A", "B"], ["P1", "P2"])
            loads, rests = sim.load_observed(*args)
            np.testing.assert_array_equal(loads, [[1, 2], [0, 3]])
            np.testing.assert_array_equal(rests, [[0, 0], [2, 1]])
            for bad in (rows[:-1], rows + rows[:1], rows + ["C,P1,0,0\n"], rows + ["A,P5,0,0\n"]):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    path.write_text(header + "".join(bad))
                    sim.load_observed(*args)
