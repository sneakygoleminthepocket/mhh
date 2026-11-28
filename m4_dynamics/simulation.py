"""M4-D: replay the baseline and test M4-C's equal-input equilibrium."""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import fixed_point, prepare_data
from .recurrence import MODULE_DIR, update_fatigue


DEFAULT_STEPS = 100
DEFAULT_ATOL = 1e-9
DEFAULT_OUTPUT = MODULE_DIR / "simulation_outputs"


@dataclass
class Trajectory:
    fatigue: np.ndarray           # [initial state + periods, invigilators]
    fatigue_spread: np.ndarray    # max minus min, including the initial state
    workload_spread: np.ndarray   # assignments per period, excluding the initial state


@dataclass
class Verification:
    trajectory: Trajectory
    equilibrium: float            # common to every invigilator under equal inputs
    error: np.ndarray             # infinity norm of F_n - F* at every step
    residual: float               # infinity norm of f(F*) - F*
    atol: float

    @property
    def passed(self):
        return bool(self.residual <= self.atol and self.error[-1] <= self.atol)


def _finite(values, name):
    values = np.asarray(values, dtype=float)
    if not np.isfinite(values).all():
        raise ValueError(f"{name} must contain only finite values.")
    return values


def simulate(initial, assignments, rest_days, parameters, *, update=update_fatigue):
    """Replay one row of inputs per step, with one column per invigilator."""
    initial = _finite(initial, "Initial state")
    loads = _finite(assignments, "Assignments")
    rests = _finite(rest_days, "Rest days")
    if initial.ndim != 1 or initial.size == 0:
        raise ValueError("Initial state must be a nonempty vector.")
    if loads.ndim != 2 or loads.shape[1] != initial.size or rests.shape != loads.shape:
        raise ValueError("Both input matrices must have shape (steps, invigilators).")
    if (loads < 0).any() or (rests < 0).any():
        raise ValueError("Assignments and rest days must be nonnegative.")

    # Also validate the team's coefficients for a zero-step simulation.
    if len(loads) == 0:
        update_fatigue(0.0, 0.0, 0.0, parameters)
    states = np.empty((len(loads) + 1, initial.size))
    states[0] = initial
    with np.errstate(over="ignore", invalid="ignore"):
        for n, (load, rest) in enumerate(zip(loads, rests)):
            states[n + 1] = _finite([
                update(float(previous), float(count), float(days), parameters)
                for previous, count, days in zip(states[n], load, rest)
            ], f"Fatigue after step {n + 1}")
        spread = _finite(np.ptp(states, axis=1), "Fatigue spread")
    return Trajectory(states, spread, np.ptp(loads, axis=1))


def verify_equal_inputs(initial, parameters, steps=DEFAULT_STEPS, atol=DEFAULT_ATOL):
    """Test the calibrated, autonomous map for a specified horizon and absolute tolerance."""
    if isinstance(steps, bool) or not isinstance(steps, (int, np.integer)) or steps < 0:
        raise ValueError("steps must be a nonnegative integer.")
    if not np.isfinite(atol) or atol < 0:
        raise ValueError("atol must be finite and nonnegative.")

    initial = _finite(initial, "Initial state")
    star = fixed_point.calculate_fixed_point(parameters)
    # Keep an input row for the independent one-step residual even at horizon zero.
    shape = (max(1, steps), initial.size)
    loads = np.broadcast_to(float(parameters["average_weekly_workload"]), shape)
    rests = np.broadcast_to(float(parameters["average_weekly_rest"]), shape)
    trajectory = simulate(initial, loads[:steps], rests[:steps], parameters)
    reference = np.full(initial.size, star)
    check = simulate(reference, loads[:1], rests[:1], parameters)
    with np.errstate(over="ignore", invalid="ignore"):
        error = _finite(np.max(np.abs(trajectory.fatigue - reference), axis=1), "Error")
        residual = float(_finite(np.max(np.abs(check.fatigue[-1] - reference)), "Residual"))
    return Verification(trajectory, star, error, residual, float(atol))


def load_observed(path, roster, periods):
    """Align M4-A counts by ID and period. A missing record is an error, even for idle staff."""
    people = {person: i for i, person in enumerate(roster)}
    time = {period: n for n, period in enumerate(periods)}
    loads = np.full((len(periods), len(roster)), np.nan)
    rests = np.full_like(loads, np.nan)
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        required = {"period_id", "invigilator_id", "assignment_count", "rest_days"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"{path} is missing required period columns.")
        for row in reader:
            try:
                n, i = time[row["period_id"]], people[row["invigilator_id"]]
                load, rest = int(row["assignment_count"]), int(row["rest_days"])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"{path}:{reader.line_num}: invalid ID, period or count.") from exc
            if not np.isnan(loads[n, i]) or min(load, rest) < 0:
                raise ValueError(f"{path}:{reader.line_num}: duplicate record or negative count.")
            loads[n, i], rests[n, i] = load, rest
    if np.isnan(loads).any():
        raise ValueError(f"{path} is missing an invigilator-period record.")
    return loads, rests


def plot_results(observed, periods, checks, path):
    from matplotlib.figure import Figure

    fig = Figure(figsize=(11, 7), layout="constrained")
    (replay, spread), (steady, distance) = fig.subplots(2, 2)
    ticks = np.arange(len(periods) + 1)
    replay.plot(ticks, observed.fatigue, color="#35758a", alpha=0.24, lw=1)
    replay.plot(ticks, observed.fatigue.mean(axis=1), color="#202b36", label="Team mean")
    replay.set(title=f"Baseline replay · {observed.fatigue.shape[1]} invigilators",
               ylabel="Modeled fatigue (units)")
    replay.legend()
    spread.plot(ticks, observed.fatigue_spread, "o-", color="#35758a", label="Fatigue range")
    spread.set(title="Team spread during baseline replay", ylabel="Max − min fatigue (units)")
    spread.legend()
    for ax in (replay, spread):
        ax.set_xticks(ticks, ["Initial", *periods])
        ax.set_xlabel("Recorded period (raw counts)")

    warm = checks["Observed endpoint"]
    weeks = np.arange(len(warm.error))
    states = warm.trajectory.fatigue
    steady.fill_between(weeks, states.min(axis=1), states.max(axis=1),
                        color="#91c7c2", label="Range from observed endpoint")
    steady.plot(weeks, checks["Zero"].trajectory.fatigue[:, 0], color="#245572", label="Zero start")
    steady.axhline(warm.equilibrium, color="#86421d", ls="--", label="Predicted equilibrium")
    steady.set(title="Equal weekly inputs · team trajectories", ylabel="Modeled fatigue (units)")
    steady.legend()
    for name, check in checks.items():
        distance.plot(weeks, check.error, label=name)
    distance.axhline(warm.atol, ls="--", color="black", label="Tolerance")
    distance.set_yscale("symlog", linthresh=max(warm.atol * 0.01, np.finfo(float).eps))
    distance.set_ylim(bottom=0)
    distance.yaxis.get_major_locator().set_params(numticks=6)
    distance.set(title="Equal weekly inputs · worst individual error", ylabel="Maximum absolute error (units)")
    distance.legend()
    for ax in (steady, distance):
        ax.set_xlabel("Simulated week")
    fig.suptitle("Direction B fatigue  |  Observed inputs above, calibrated team averages below")
    fig.savefig(path, dpi=150)


def grader_fields(checks, parameters, stability_path):
    """Use M4-E's classification for this calibration and the worst terminal error."""
    stability = json.loads(stability_path.read_text(encoding="utf-8"))["stability"]
    star = checks["Zero"].equilibrium
    if not (np.isclose(stability["equilibrium"], star, rtol=1e-9, atol=1e-12)
            and np.isclose(stability["multiplier"], parameters["a"], rtol=1e-9, atol=1e-12)):
        raise ValueError("Stability results and simulation use different calibrations. Rerun M4.")
    label = stability["classification"]
    if not isinstance(label, str) or not label.strip():
        raise ValueError("Missing stability classification. Rerun M4.")
    return {
        "F_star": float(star),
        "stable": label.strip().casefold() == "asymptotically stable (attracting)",
        "final_error": max(float(check.error[-1]) for check in checks.values()),
    }


def run_simulation(steps=DEFAULT_STEPS, atol=DEFAULT_ATOL, output_dir=DEFAULT_OUTPUT):
    """Run both experiments; return roster, periods, observed trajectory and named checks."""
    parameters = json.loads(fixed_point.PARAMETERS_PATH.read_text(encoding="utf-8"))
    roster = prepare_data.read_roster(prepare_data.ROSTER_PATH)
    periods = [p for p, _, _ in prepare_data.observation_periods()]
    loads, rests = load_observed(MODULE_DIR / "period_inputs.csv", roster, periods)
    zero = np.zeros(len(roster))
    observed = simulate(zero, loads, rests, parameters)
    starts = {"Zero": zero, "Observed endpoint": observed.fatigue[-1]}
    checks = {name: verify_equal_inputs(start, parameters, steps, atol) for name, start in starts.items()}

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    report = {
        **grader_fields(checks, parameters, MODULE_DIR / "stability_results.json"),
        "coefficients": {k: parameters[k] for k in ("a", "b", "r")},
        "equal_weekly_inputs": {k: parameters[k] for k in ("average_weekly_workload", "average_weekly_rest")},
        "equilibrium": checks["Zero"].equilibrium,
        "weeks": int(steps), "absolute_tolerance": float(atol),
        "observed_periods": periods,
        "observed_fatigue_spread_including_initial": observed.fatigue_spread.tolist(),
        "observed_workload_spread": observed.workload_spread.tolist(),
        "equal_input_checks": {
            name: {"residual": check.residual, "final_max_error": float(check.error[-1]),
                   "final_fatigue_spread": float(check.trajectory.fatigue_spread[-1]), "passed": check.passed}
            for name, check in checks.items()
        },
    }
    summary = json.dumps(report, indent=2, allow_nan=False)
    plot_results(observed, periods, checks, output_dir / "trajectories.png")
    json_dir = MODULE_DIR if output_dir.resolve() == DEFAULT_OUTPUT else output_dir
    (json_dir / "simulation.json").write_text(summary + "\n", encoding="utf-8")
    print(summary)
    return roster, periods, observed, checks


def main(steps=DEFAULT_STEPS, atol=DEFAULT_ATOL, output_dir=DEFAULT_OUTPUT):
    *_, checks = run_simulation(steps, atol, output_dir)
    if not all(check.passed for check in checks.values()):
        raise SystemExit("M4-D: residual or terminal error exceeded tolerance.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--steps", type=int, default=DEFAULT_STEPS, help="Equal-input weekly updates")
    parser.add_argument("--atol", type=float, default=DEFAULT_ATOL, help="Absolute fatigue-unit tolerance")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    main(**vars(parser.parse_args()))
