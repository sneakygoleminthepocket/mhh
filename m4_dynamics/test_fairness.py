"""Unit and cross-module consistency tests for M4-F (m4_dynamics/fairness.py)."""

from __future__ import annotations

import ast
import json
import os
import sys
import tempfile
import unittest
import warnings
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = MODULE_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np
import pandas as pd

from m4_dynamics import fairness, fixed_point, prepare_data, recurrence, simulation

REAL_PERIOD_INPUTS = MODULE_DIR / "period_inputs.csv"
REAL_CALIBRATED_PARAMS = MODULE_DIR / "calibrated_parameters.json"
REAL_FIXED_POINT = MODULE_DIR / "fixed_point.json"
REAL_SCHEDULE = PROJECT_ROOT / "m2_ilp" / "schedule.csv"
REAL_PROCESSED = PROJECT_ROOT / "data" / "processed_data.csv"


def _make_valid_period_df(
    counts_by_inv: dict[str, list[tuple[int, int]]] | None = None,
) -> pd.DataFrame:
    if counts_by_inv is None:
        counts_by_inv = {
            "CB001": [(2, 2), (1, 1), (0, 0), (3, 2)],
            "CB002": [(0, 0), (3, 2), (2, 2), (1, 1)],
        }
    periods = [
        ("P1", "2026-05-18", "2026-05-24", 7),
        ("P2", "2026-05-25", "2026-05-31", 7),
        ("P3", "2026-06-01", "2026-06-07", 7),
        ("P4", "2026-06-08", "2026-06-13", 6),
    ]
    rows = []
    for inv, p_vals in counts_by_inv.items():
        for (pid, start_d, end_d, p_days), (assign_c, work_d) in zip(periods, p_vals):
            rows.append({
                "invigilator_id": inv,
                "period_id": pid,
                "start_date": start_d,
                "end_date": end_d,
                "period_days": p_days,
                "assignment_count": assign_c,
                "working_days": work_d,
                "rest_days": p_days - work_d,
            })
    return pd.DataFrame(rows)


class TestFairnessMetrics(unittest.TestCase):
    """Group 1: Gini, Jain's index, evaluate_fairness_vector, pct_reduction."""

    def test_gini_and_jains_boundaries(self) -> None:
        self.assertEqual(fairness.compute_gini(np.array([])), 0.0)
        self.assertEqual(fairness.compute_jains_index(np.array([])), 1.0)

        zeros = np.zeros(5)
        self.assertEqual(fairness.compute_gini(zeros), 0.0)
        self.assertEqual(fairness.compute_jains_index(zeros), 1.0)

        equal = np.full(4, 5.0)
        self.assertAlmostEqual(fairness.compute_gini(equal), 0.0, places=12)
        self.assertAlmostEqual(fairness.compute_jains_index(equal), 1.0, places=12)

        concentrated = np.array([0.0, 0.0, 0.0, 10.0])
        self.assertAlmostEqual(fairness.compute_gini(concentrated), 0.75, places=12)
        self.assertAlmostEqual(fairness.compute_jains_index(concentrated), 0.25, places=12)

    def test_negative_states_linear_stats_and_projected_inequality(self) -> None:
        vec = np.array([-1.0, 2.0, 5.0])
        clipped = np.array([0.0, 2.0, 5.0])
        metrics = fairness.evaluate_fairness_vector(vec, threshold=3.0)

        self.assertAlmostEqual(metrics["mean_fatigue"], 2.0, places=4)
        self.assertAlmostEqual(metrics["min_fatigue"], -1.0, places=4)
        self.assertAlmostEqual(metrics["max_fatigue"], 5.0, places=4)
        self.assertAlmostEqual(metrics["spread_max_min"], 6.0, places=4)
        self.assertAlmostEqual(metrics["std_fatigue"], round(float(np.std(vec, ddof=0)), 4), places=4)
        self.assertAlmostEqual(metrics["var_fatigue"], round(float(np.var(vec, ddof=0)), 4), places=4)
        self.assertAlmostEqual(metrics["threshold_excess_penalty"], 2.0, places=4)
        self.assertEqual(metrics["threshold_violators_count"], 1)
        self.assertAlmostEqual(metrics["gini_coefficient"], round(fairness.compute_gini(clipped), 4), places=4)
        self.assertAlmostEqual(metrics["jains_fairness_index"], round(fairness.compute_jains_index(clipped), 4), places=4)

    def test_empty_vector_raises(self) -> None:
        with self.assertRaises(ValueError):
            fairness.evaluate_fairness_vector(np.array([]), threshold=1.0)

    def test_pct_reduction(self) -> None:
        self.assertEqual(fairness.pct_reduction(0.0, 5.0), 0.0)
        self.assertEqual(fairness.pct_reduction(10.0, 8.0), 20.0)
        self.assertEqual(fairness.pct_reduction(10.0, 12.0), -20.0)
        self.assertEqual(fairness.pct_reduction(-10.0, -5.0), -50.0)
        self.assertEqual(fairness.format_reduction_pct(19.3), "-19.30%")
        self.assertEqual(fairness.format_reduction_pct(-1.09), "+1.09%")


class TestValidatePeriodInputs(unittest.TestCase):
    """Group 2: Strict M4-A period_inputs contract validation."""

    def test_valid_dataframe_passes(self) -> None:
        fairness.validate_period_inputs(_make_valid_period_df(), name="valid")

    def test_rejects_p4_extended_to_7_days(self) -> None:
        df = _make_valid_period_df()
        mask = df["period_id"] == "P4"
        df.loc[mask, "end_date"] = "2026-06-14"
        df.loc[mask, "period_days"] = 7
        df.loc[mask, "rest_days"] = df.loc[mask, "period_days"] - df.loc[mask, "working_days"]
        with self.assertRaises(ValueError):
            fairness.validate_period_inputs(df)

    def test_rejects_wrong_individual_period_lengths_summing_to_27(self) -> None:
        df = _make_valid_period_df()
        df.loc[df["period_id"] == "P1", ["end_date", "period_days"]] = ["2026-05-23", 6]
        df.loc[df["period_id"] == "P2", "start_date"] = "2026-05-24"
        df.loc[df["period_id"] == "P4", ["end_date", "period_days"]] = ["2026-06-14", 7]
        df["rest_days"] = df["period_days"] - df["working_days"]
        with self.assertRaises(ValueError):
            fairness.validate_period_inputs(df)

    def test_rejects_swapped_period_order(self) -> None:
        df = _make_valid_period_df()
        p1_mask = df["period_id"] == "P1"
        p2_mask = df["period_id"] == "P2"
        df.loc[p1_mask, "period_id"] = "P2_TMP"
        df.loc[p2_mask, "period_id"] = "P1"
        df.loc[df["period_id"] == "P2_TMP", "period_id"] = "P2"
        with self.assertRaises(ValueError):
            fairness.validate_period_inputs(df)

    def test_rejects_gap_between_periods(self) -> None:
        df = _make_valid_period_df()
        df.loc[df["period_id"] == "P2", "start_date"] = "2026-05-26"
        df.loc[df["period_id"] == "P2", "period_days"] = 6
        df.loc[df["period_id"] == "P2", "rest_days"] = 6 - df.loc[df["period_id"] == "P2", "working_days"]
        with self.assertRaises(ValueError):
            fairness.validate_period_inputs(df)

    def test_rejects_duplicate_invigilator_period(self) -> None:
        df = _make_valid_period_df()
        dup = pd.concat([df, df.iloc[[0]]], ignore_index=True)
        with self.assertRaises(ValueError):
            fairness.validate_period_inputs(dup)

    def test_rejects_nan_negative_and_broken_invariants(self) -> None:
        df_nan = _make_valid_period_df()
        df_nan.loc[0, "assignment_count"] = np.nan
        with self.assertRaises(ValueError):
            fairness.validate_period_inputs(df_nan)

        df_neg = _make_valid_period_df()
        df_neg.loc[0, "assignment_count"] = -1
        with self.assertRaises(ValueError):
            fairness.validate_period_inputs(df_neg)

        df_sum = _make_valid_period_df()
        df_sum.loc[0, "rest_days"] = df_sum.loc[0, "rest_days"] + 1
        with self.assertRaises(ValueError):
            fairness.validate_period_inputs(df_sum)

        df_work_gt_assign = _make_valid_period_df()
        df_work_gt_assign.loc[0, "assignment_count"] = 1
        df_work_gt_assign.loc[0, "working_days"] = 2
        df_work_gt_assign.loc[0, "rest_days"] = 5
        with self.assertRaises(ValueError):
            fairness.validate_period_inputs(df_work_gt_assign)


class TestLoadCalibratedParameters(unittest.TestCase):
    """Group 3: M4-B and M4-C parameter cross-verification."""

    def test_valid_cross_verification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            l_bar, rho_bar, b, r = 2.7, 5.3, 1.0, 0.4
            f_star = l_bar
            a = 1.0 - (b * l_bar - r * rho_bar) / f_star
            p_path = tmp_dir / "calibrated_parameters.json"
            fp_path = tmp_dir / "fixed_point.json"
            p_path.write_text(json.dumps({
                "a": a, "b": b, "r": r,
                "target_equilibrium": f_star,
                "average_weekly_workload": l_bar,
                "average_weekly_rest": rho_bar,
            }), encoding="utf-8")
            fp_path.write_text(json.dumps({
                "a": a, "b": b, "r": r, "fixed_point": f_star,
            }), encoding="utf-8")
            loaded = fairness.load_calibrated_parameters(p_path, fp_path)
            self.assertTrue(loaded["verified_against_m4c_fixed_point"])
            self.assertAlmostEqual(loaded["f_star_equilibrium"], f_star, places=12)

    def test_mismatch_fixed_point_or_coefficients_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            l_bar, rho_bar, b, r = 2.7, 5.3, 1.0, 0.4
            a = 1.0 - (b * l_bar - r * rho_bar) / l_bar
            p_path = tmp_dir / "calibrated_parameters.json"
            fp_path = tmp_dir / "fixed_point.json"
            p_path.write_text(json.dumps({
                "a": a, "b": b, "r": r,
                "target_equilibrium": l_bar,
                "average_weekly_workload": l_bar,
                "average_weekly_rest": rho_bar,
            }), encoding="utf-8")

            fp_path.write_text(json.dumps({"a": a, "b": b, "r": r, "fixed_point": l_bar + 1e-4}), encoding="utf-8")
            with self.assertRaises(ValueError):
                fairness.load_calibrated_parameters(p_path, fp_path)

            fp_path.write_text(json.dumps({"a": a + 1e-4, "b": b, "r": r, "fixed_point": l_bar}), encoding="utf-8")
            with self.assertRaises(ValueError):
                fairness.load_calibrated_parameters(p_path, fp_path)

    def test_invalid_parameter_domains_raise(self) -> None:
        base = {"a": 0.75, "b": 1.0, "r": 0.4, "average_weekly_workload": 2.7, "average_weekly_rest": 5.3}
        bad_cases = [
            {"a": 0.0}, {"a": 1.0}, {"b": 0.0}, {"r": -0.1},
            {"average_weekly_workload": 0.0}, {"average_weekly_rest": -1.0},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            p_path = Path(tmp) / "bad.json"
            for patch_vals in bad_cases:
                payload = dict(base, **patch_vals)
                if payload["a"] != 1.0:
                    payload["target_equilibrium"] = (
                        payload["b"] * payload["average_weekly_workload"]
                        - payload["r"] * payload["average_weekly_rest"]
                    ) / (1.0 - payload["a"])
                p_path.write_text(json.dumps(payload), encoding="utf-8")
                with self.subTest(patch_vals=patch_vals), self.assertRaises(ValueError):
                    fairness.load_calibrated_parameters(p_path, fixed_point_path=None)


class TestScheduleExtractionAndMerge(unittest.TestCase):
    """Group 4: M2 schema parsing, ROLE_NAMES mapping, and fixed-role merging."""

    def test_schema1_noise_threshold_and_schema2(self) -> None:
        df1 = pd.DataFrame({
            "invigilator_id": ["CB001", "CB001", "CB002"],
            "session_id": ["20260518_1", "20260519_1", "20260525_1"],
            "assigned": [1.0, 1e-9, 0.99],
        })
        res1 = fairness.extract_assigned_pairs(df1)
        self.assertEqual(len(res1), 2)
        self.assertSetEqual(set(res1["invigilator_id"]), {"CB001", "CB002"})

        df2 = pd.DataFrame({
            "Date": ["2026-05-18", "2026-05-25"],
            "Session ID": ["20260518_1", "20260525_1"],
            "Invigilator ID": ["CB001", "CB002"],
        })
        res2 = fairness.extract_assigned_pairs(df2)
        self.assertEqual(len(res2), 2)

    def test_extract_fixed_role_pairs_uses_role_names_and_ignores_nan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proc_path = Path(tmp) / "processed.csv"
            pd.DataFrame({
                "Date": ["2026-05-18", "2026-05-19", "2026-05-20", "2026-05-21", "2026-05-22"],
                "Session ID": ["20260518_1", "20260519_1", "20260520_1", "20260521_1", "20260522_1"],
                "Roles": ["LTK_CBCT", "cbct", "CS1_Thư ký", "Trưởng HĐ", np.nan],
                "Invigilator ID": ["CB001", "CB001", "CB001", "CB002", "CB002"],
            }).to_csv(proc_path, index=False)
            fixed = fairness.extract_fixed_role_pairs(proc_path)
            self.assertEqual(len(fixed), 2)
            self.assertSetEqual(set(fixed["session_id"]), {"20260520_1", "20260521_1"})

    def test_synthetic_fixed_role_merge_and_warnings(self) -> None:
        base_df = _make_valid_period_df({
            "CB001": [(2, 2), (0, 0), (0, 0), (0, 0)],
            "CB002": [(0, 0), (1, 1), (0, 0), (0, 0)],
        })
        sched_df = pd.DataFrame({
            "invigilator_id": ["CB001", "CB002"],
            "session_id": ["20260518_1", "20260525_1"],
            "assigned": [1, 1],
        })
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            proc_ok = tmp_dir / "proc_ok.csv"
            pd.DataFrame({
                "Date": ["2026-05-19"],
                "Session ID": ["20260519_1"],
                "Roles": ["CS1_Thư ký"],
                "Invigilator ID": ["CB001"],
            }).to_csv(proc_ok, index=False)

            opt_df, audit = fairness.build_optimized_period_inputs(base_df, sched_df, proc_ok)
            self.assertTrue(audit["fixed_roles_merged"])
            self.assertTrue(audit["total_assignments_match"])
            self.assertEqual(audit["fixed_role_overlap_conflicts"], 0)
            self.assertEqual(int(opt_df["assignment_count"].sum()), 3)

            # Conflict + total mismatch warning
            proc_conflict = tmp_dir / "proc_conflict.csv"
            pd.DataFrame({
                "Date": ["2026-05-18"],
                "Session ID": ["20260518_1"],
                "Roles": ["CS1_Thư ký"],
                "Invigilator ID": ["CB001"],
            }).to_csv(proc_conflict, index=False)
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                _, audit_c = fairness.build_optimized_period_inputs(base_df, sched_df, proc_conflict)
            self.assertEqual(audit_c["fixed_role_overlap_conflicts"], 1)
            self.assertFalse(audit_c["total_assignments_match"])
            self.assertGreaterEqual(len(caught), 1)

            # Missing processed_data.csv warning
            with warnings.catch_warnings(record=True) as caught_m:
                warnings.simplefilter("always")
                _, audit_m = fairness.build_optimized_period_inputs(base_df, sched_df, tmp_dir / "missing.csv")
            self.assertFalse(audit_m["fixed_roles_merged"])
            self.assertGreaterEqual(len(caught_m), 1)

    @unittest.skipUnless(
        REAL_PERIOD_INPUTS.is_file() and REAL_SCHEDULE.is_file() and REAL_PROCESSED.is_file(),
        "Real repository dataset files are required",
    )
    def test_real_dataset_716_plus_53_equals_769(self) -> None:
        base_df = pd.read_csv(REAL_PERIOD_INPUTS, encoding="utf-8-sig")
        sched_df = pd.read_csv(REAL_SCHEDULE, encoding="utf-8-sig")
        _, audit = fairness.build_optimized_period_inputs(base_df, sched_df, REAL_PROCESSED)
        self.assertEqual(audit["baseline_total_assignments"], 769)
        self.assertEqual(audit["optimized_raw_assignments"], 716)
        self.assertEqual(audit["fixed_roles_added"], 53)
        self.assertEqual(audit["optimized_total_assignments"], 769)
        self.assertEqual(audit["fixed_role_overlap_conflicts"], 0)
        self.assertEqual(audit["invigilator_count"], 73)
        self.assertTrue(audit["total_assignments_match"])


class TestCrossModuleConsistency(unittest.TestCase):
    """Group 5: 100% mathematical consistency with M4-A, M4-B, M4-C, and M4-D."""

    def test_role_names_and_window_match_m4a(self) -> None:
        self.assertEqual(fairness.ROLE_NAMES, prepare_data.ROLE_NAMES)
        self.assertEqual(fairness.EXPECTED_OBSERVATION_DAYS, prepare_data.OBSERVATION_DAYS)

    @unittest.skipUnless(REAL_CALIBRATED_PARAMS.is_file(), "Real calibrated_parameters.json required")
    def test_recurrence_matches_m4b_update_fatigue(self) -> None:
        params = fairness.load_calibrated_parameters(REAL_CALIBRATED_PARAMS, REAL_FIXED_POINT)
        df = _make_valid_period_df()
        traj_df, _ = fairness.simulate_schedule_trajectories(df, params, num_cycles=1, f0=1.25, clamp_non_negative=False)
        for inv in ("CB001", "CB002"):
            sub = traj_df.loc[traj_df["invigilator_id"] == inv].sort_values("step").reset_index(drop=True)
            prev_f = 1.25
            for step in range(1, 5):
                expected = recurrence.update_fatigue(
                    prev_f,
                    float(sub.loc[step, "assignment_count"]),
                    float(sub.loc[step, "rest_days"]),
                    params,
                )
                actual = float(sub.loc[step, "fatigue"])
                self.assertAlmostEqual(actual, expected, places=12)
                prev_f = expected

    @unittest.skipUnless(
        REAL_PERIOD_INPUTS.is_file() and REAL_CALIBRATED_PARAMS.is_file(),
        "Real M4-A/B/C files required",
    )
    def test_linear_mean_equilibrium_matches_m4c_fixed_point(self) -> None:
        base_df = pd.read_csv(REAL_PERIOD_INPUTS, encoding="utf-8-sig")
        params = fairness.load_calibrated_parameters(REAL_CALIBRATED_PARAMS, REAL_FIXED_POINT)
        _, eq_df = fairness.simulate_schedule_trajectories(base_df, params, num_cycles=1, clamp_non_negative=False)
        mean_eq = float(eq_df["individual_f_star"].mean())
        m4c_fp = fixed_point.calculate_fixed_point(json.loads(REAL_CALIBRATED_PARAMS.read_text(encoding="utf-8")))
        self.assertAlmostEqual(mean_eq, m4c_fp, places=9)

    @unittest.skipUnless(
        REAL_PERIOD_INPUTS.is_file() and REAL_CALIBRATED_PARAMS.is_file() and prepare_data.ROSTER_PATH.is_file(),
        "Real M4-A/B/D files required",
    )
    def test_cycle1_matches_m4d_simulation_exactly(self) -> None:
        base_df = pd.read_csv(REAL_PERIOD_INPUTS, encoding="utf-8-sig")
        params = fairness.load_calibrated_parameters(REAL_CALIBRATED_PARAMS, REAL_FIXED_POINT)
        traj_df, _ = fairness.simulate_schedule_trajectories(base_df, params, num_cycles=1, f0=0.0, clamp_non_negative=False)

        roster = prepare_data.read_roster(prepare_data.ROSTER_PATH)
        periods = [p for p, _, _ in prepare_data.observation_periods()]
        loads, rests = simulation.load_observed(REAL_PERIOD_INPUTS, roster, periods)
        m4d_traj = simulation.simulate(np.zeros(len(roster)), loads, rests, params)

        piv = traj_df.pivot(index="step", columns="invigilator_id", values="fatigue").reindex(columns=roster)
        np.testing.assert_allclose(piv.values, m4d_traj.fatigue, atol=1e-9, rtol=1e-9)
        actual_spread = np.ptp(piv.values, axis=1)
        np.testing.assert_allclose(actual_spread, m4d_traj.fatigue_spread, atol=1e-9, rtol=1e-9)
        np.testing.assert_allclose(np.round(actual_spread, 4), [0.0, 4.2, 9.8748, 11.0916, 17.4713], atol=1e-4)

    @unittest.skipUnless(REAL_PERIOD_INPUTS.is_file() and REAL_CALIBRATED_PARAMS.is_file(), "Real files required")
    def test_clamped_mode_opt_in(self) -> None:
        base_df = pd.read_csv(REAL_PERIOD_INPUTS, encoding="utf-8-sig")
        params = fairness.load_calibrated_parameters(REAL_CALIBRATED_PARAMS, REAL_FIXED_POINT)
        traj_df, eq_df = fairness.simulate_schedule_trajectories(base_df, params, num_cycles=2, clamp_non_negative=True)
        self.assertTrue((traj_df["fatigue"] >= 0.0).all())
        self.assertTrue((eq_df["individual_f_star"] >= 0.0).all())


class TestEqualLoadConvergence(unittest.TestCase):
    """Group 6: Direction B equal-load geometric contraction theorem."""

    @unittest.skipUnless(REAL_CALIBRATED_PARAMS.is_file(), "Real calibrated_parameters.json required")
    def test_verify_equal_load_convergence(self) -> None:
        params = fairness.load_calibrated_parameters(REAL_CALIBRATED_PARAMS, REAL_FIXED_POINT)
        init_vec = np.linspace(-2.0, 12.0, 73)
        res = fairness.verify_equal_load_convergence(params, initial_fatigue=init_vec, num_steps=100, atol=1e-9)
        self.assertTrue(res["geometric_decay_verified"])
        self.assertTrue(res["converged_to_f_star"])
        self.assertLessEqual(res["one_step_residual"], 1e-9)
        expected_spread = (params["a"] ** 100) * float(np.ptp(init_vec))
        self.assertAlmostEqual(res["final_spread"], expected_spread, places=12)


class TestArchitectureAndPipeline(unittest.TestCase):
    """Group 7: Zero internal imports, no global matplotlib backend, CWD-independent E2E."""

    def test_zero_internal_imports_no_sys_path_no_mpl_use(self) -> None:
        source = (MODULE_DIR / "fairness.py").read_text(encoding="utf-8")
        self.assertNotIn("matplotlib.use(", source)
        self.assertNotIn("sys.path", source)

        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertFalse(alias.name.startswith("m4_dynamics"))
                    self.assertNotEqual(alias.name, "sys")
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                self.assertFalse(module.startswith("m4_dynamics"))

    @unittest.skipUnless(
        REAL_PERIOD_INPUTS.is_file()
        and REAL_CALIBRATED_PARAMS.is_file()
        and REAL_FIXED_POINT.is_file()
        and REAL_SCHEDULE.is_file()
        and REAL_PROCESSED.is_file(),
        "Real repository dataset files required",
    )
    def test_end_to_end_pipeline_cwd_independent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "m4_out"
            cwd_before = os.getcwd()
            try:
                os.chdir(MODULE_DIR)
                summary = fairness.get_fairness_analysis(output_dir=out_dir)
            finally:
                os.chdir(cwd_before)

            for fname in (
                "fairness_metrics.json",
                "fairness_comparison.csv",
                "invigilator_equilibrium_comparison.csv",
                "fairness_spread_over_time.png",
                "equilibrium_distribution_comparison.png",
            ):
                target = out_dir / fname
                self.assertTrue(target.is_file(), f"Missing output {fname}")
                self.assertGreater(target.stat().st_size, 0)

            self.assertIn("recurrence_convention", summary)
            self.assertIn("equal_load_convergence_verification", summary)
            self.assertFalse(summary["recurrence_convention"]["clamp_non_negative"])
            self.assertAlmostEqual(
                summary["theoretical_equilibrium_fairness"]["baseline"]["mean_fatigue"],
                2.7311,
                places=4,
            )


if __name__ == "__main__":
    unittest.main()
