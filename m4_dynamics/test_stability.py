"""Unit tests for m4_dynamics/stability.py.

Covers:
  - Exact fixed-point residual
  - Theoretical attracting multiplier
  - Perturbation convergence from multiple starting points
  - Invalid / edge-case parameter handling
  - JSON output completeness
  - Pipeline runs without plots (make_plots=False)
"""

from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from m4_dynamics import stability as stab
from m4_dynamics.fixed_point import calculate_fixed_point
from m4_dynamics.recurrence import update_fatigue


# ---------------------------------------------------------------------------
# Shared calibrated values (from calibrated_parameters.json)
# ---------------------------------------------------------------------------
PARAMS = stab.load_calibrated_parameters()
A           = PARAMS["a"]           # 0.7797139141742523
B           = PARAMS["b"]
R           = PARAMS["r"]
ELL         = PARAMS["average_weekly_workload"]
RHO         = PARAMS["average_weekly_rest"]
F_STAR      = calculate_fixed_point(PARAMS)   # 2.7311009639776764
TOLERANCE   = 1e-9                             # matches simulation.py default


def _make_f():
    """Single-argument recurrence closure from real calibration."""
    _p = dict(PARAMS)
    _ell = ELL
    _rho = RHO
    return lambda F: update_fatigue(F, _ell, _rho, _p)


# ===========================================================================
class TestClassifyStability(unittest.TestCase):
    """classify_stability() must return the correct multiplier & label."""

    def test_multiplier_equals_a(self):
        result = stab.classify_stability(
            f_prime=lambda F: A,
            p_star=F_STAR,
        )
        self.assertAlmostEqual(result["multiplier"], A, places=12)

    def test_abs_multiplier_less_than_one(self):
        result = stab.classify_stability(f_prime=lambda F: A, p_star=F_STAR)
        self.assertLess(result["abs_multiplier"], 1.0)

    def test_classification_is_asymptotically_stable(self):
        result = stab.classify_stability(f_prime=lambda F: A, p_star=F_STAR)
        self.assertEqual(result["classification"], "Asymptotically Stable (Attracting)")

    def test_equilibrium_stored_correctly(self):
        result = stab.classify_stability(f_prime=lambda F: A, p_star=F_STAR)
        self.assertAlmostEqual(result["equilibrium"], F_STAR, places=12)

    def test_unstable_label(self):
        result = stab.classify_stability(f_prime=lambda _: 1.5, p_star=0.0)
        self.assertEqual(result["classification"], "Unstable (Repelling)")

    def test_marginal_label(self):
        result = stab.classify_stability(f_prime=lambda _: 1.0, p_star=0.0)
        self.assertEqual(result["classification"], "Marginally Stable (Non-hyperbolic)")


# ===========================================================================
class TestFixedPointResidual(unittest.TestCase):
    """f(F*) - F* must be zero (within floating-point tolerance)."""

    def test_residual_is_zero(self):
        f = _make_f()
        residual = abs(f(F_STAR) - F_STAR)
        self.assertLessEqual(
            residual, TOLERANCE,
            msg=f"Fixed-point residual {residual:.2e} exceeds tolerance {TOLERANCE}",
        )

    def test_known_fixed_point_value(self):
        self.assertAlmostEqual(F_STAR, 2.7311009639776764, places=10)

    def test_known_a_value(self):
        self.assertAlmostEqual(A, 0.7797139141742523, places=10)


# ===========================================================================
class TestPerturbationConvergence(unittest.TestCase):
    """Every perturbed trajectory must converge to F* within 100 steps."""

    def _run(self, p0: float, n_steps: int = 100) -> dict:
        f = _make_f()
        results = stab.perturbation_test(
            f=f, p_star=F_STAR,
            p0_dict={"case": p0},
            n_steps=n_steps,
        )
        return results["case"]

    def test_cold_start_converges(self):
        r = self._run(0.0)
        self.assertTrue(r["converged"], msg=f"final_value={r['final_value']}, F*={F_STAR}")

    def test_small_below_converges(self):
        self.assertTrue(self._run(F_STAR * 0.80)["converged"])

    def test_small_above_converges(self):
        self.assertTrue(self._run(F_STAR * 1.20)["converged"])

    def test_large_below_converges(self):
        self.assertTrue(self._run(F_STAR * 0.25)["converged"])

    def test_large_above_converges(self):
        # 2 * F* ~= 5.46; needs slightly more steps due to distance
        self.assertTrue(self._run(F_STAR * 2.0, n_steps=200)["converged"])

    def test_empirical_rate_close_to_a(self):
        r = self._run(0.0, n_steps=100)
        # Empirical rate should be within 1% of theoretical |a|
        self.assertAlmostEqual(r["empirical_rate"], A, delta=0.01)

    def test_trajectory_shape(self):
        f = _make_f()
        traj = stab.iterate_recurrence(f, 0.0, 50)
        self.assertEqual(traj.shape, (51,))


# ===========================================================================
class TestInvalidParameters(unittest.TestCase):
    """classify_stability must reject invalid or incomplete inputs."""

    def test_missing_f_prime_raises(self):
        with self.assertRaises(TypeError):
            # f_prime is a required keyword argument
            stab.classify_stability(p_star=F_STAR)   # type: ignore[call-arg]

    def test_missing_p_star_raises(self):
        with self.assertRaises(TypeError):
            stab.classify_stability(f_prime=lambda _: A)   # type: ignore[call-arg]

    def test_perturbation_no_f_raises(self):
        with self.assertRaises(TypeError):
            # f is required
            stab.perturbation_test(p_star=F_STAR, p0_dict={"x": 0.0})  # type: ignore[call-arg]

    def test_missing_calibration_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            stab.load_calibrated_parameters("/nonexistent/path/calibrated_parameters.json")

    def test_calibration_missing_key_raises(self):
        bad = {k: v for k, v in PARAMS.items() if k != "a"}
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False, encoding="utf-8"
        ) as fh:
            json.dump(bad, fh)
            tmp = Path(fh.name)
        try:
            with self.assertRaises(ValueError):
                stab.load_calibrated_parameters(tmp)
        finally:
            tmp.unlink(missing_ok=True)


# ===========================================================================
class TestPipeline(unittest.TestCase):
    """run_stability_analysis() must produce a correct, complete JSON output."""

    def test_pipeline_produces_correct_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = stab.run_stability_analysis(
                output_dir=tmp, make_plots=False
            )
            # Stability block
            s = result["stability"]
            self.assertAlmostEqual(s["equilibrium"],    F_STAR, places=10)
            self.assertAlmostEqual(s["multiplier"],     A,      places=10)
            self.assertAlmostEqual(s["abs_multiplier"], A,      places=10)
            self.assertEqual(s["classification"], "Asymptotically Stable (Attracting)")

            # All perturbation cases converged
            for label, r in result["perturbations"].items():
                self.assertTrue(
                    r["converged"],
                    msg=f"Perturbation '{label}' did not converge: {r}"
                )

            # JSON was written
            json_path = Path(tmp) / "stability_results.json"
            self.assertTrue(json_path.exists())
            with json_path.open(encoding="utf-8") as fh:
                saved = json.load(fh)
            self.assertAlmostEqual(saved["stability"]["equilibrium"], F_STAR, places=10)

    def test_pipeline_accepts_custom_callables(self):
        """Custom f / f_prime / p_star override the defaults."""
        # Toy: F_{n+1} = 0.5 * F + 1  =>  F* = 2
        with tempfile.TemporaryDirectory() as tmp:
            result = stab.run_stability_analysis(
                f=lambda F: 0.5 * F + 1.0,
                f_prime=lambda F: 0.5,
                p_star=2.0,
                output_dir=tmp,
                make_plots=False,
            )
        self.assertAlmostEqual(result["stability"]["equilibrium"], 2.0, places=12)
        self.assertAlmostEqual(result["stability"]["multiplier"],  0.5, places=12)
        self.assertEqual(result["stability"]["classification"],
                         "Asymptotically Stable (Attracting)")


# ===========================================================================
if __name__ == "__main__":
    unittest.main()
