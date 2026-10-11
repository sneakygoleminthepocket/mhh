"""Run Task 2.9 analysis and export JSON data plus a Markdown-ready summary."""

from __future__ import annotations

import argparse
import json
import platform
import tempfile
import time
from itertools import product
from pathlib import Path
from typing import Any

import ortools
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]

import sys

sys.path.insert(0, str(PROJECT_ROOT))

from m2_ilp.parameters import extract_parameters, save_parameters
from m2_ilp.solver import get_soft_weights, main as run_solver


def _distribution(workloads: pd.Series) -> dict[str, float | int]:
    return {
        "minimum": int(workloads.min()),
        "maximum": int(workloads.max()),
        "mean": float(workloads.mean()),
        "median": float(workloads.median()),
        "population_std": float(workloads.std(ddof=0)),
    }


def _analysis_data(
    *,
    seed: int,
    source_path: Path,
    status: str,
    parameters: dict[str, Any],
    solve_info: dict[str, Any],
    baseline: pd.Series,
    optimized: pd.Series,
    elapsed_seconds: float,
    time_limit_sec: int,
    relative_gap_limit: float,
    weights: list[float],
) -> dict[str, Any]:
    baseline_stats = _distribution(baseline)
    optimized_stats = _distribution(optimized)
    max_reduction = baseline_stats["maximum"] - optimized_stats["maximum"]
    baseline_max = baseline_stats["maximum"]
    num_invigilators = len(parameters["sets"]["invigilators"])
    num_sessions = len(parameters["sets"]["sessions"])

    try:
        source_label = source_path.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        source_label = str(source_path)

    return {
        "task": "2.9",
        "input": source_label,
        "seed": seed,
        "solver": {
            "name": "OR-Tools CP-SAT",
            "version": ortools.__version__,
            "status": status,
            "time_limit_seconds_per_attempt": time_limit_sec,
            "relative_gap_limit": relative_gap_limit,
            "search_workers": 8,
            "soft_weights": {
                "location": weights[0],
                "fatigue": weights[1],
                "late": weights[2],
            },
            "objective_value": solve_info["objective_value"],
            "penalties": solve_info["penalties"],
            "schedule_valid": solve_info["verification"]["valid"],
        },
        "runtime": {
            "end_to_end_seconds": elapsed_seconds,
            "includes_parameter_extraction_data_loading_and_retries": True,
        },
        "model": {
            "invigilators": num_invigilators,
            "sessions": num_sessions,
            "assignment_variables": num_invigilators * num_sessions,
            "total_variables": num_invigilators * num_sessions + 2 * num_invigilators + 1,
            "overlap_pairs": len(parameters["parameters"]["overlap_pairs"]),
            "constraint_complexity": "O(n + m + B + n*O)",
            "variable_complexity": "O(n*m)",
        },
        "workload_comparison": {
            "measure": "CBCT assignments per invigilator",
            "baseline": {
                **baseline_stats,
                "total_assignments": int(baseline.sum()),
                "per_invigilator": {
                    str(invigilator): int(load)
                    for invigilator, load in baseline.items()
                },
            },
            "optimized": {
                **optimized_stats,
                "total_assignments": int(optimized.sum()),
                "per_invigilator": {
                    str(invigilator): int(load)
                    for invigilator, load in optimized.items()
                },
            },
            "maximum_workload_reduction": max_reduction,
            "maximum_workload_reduction_percent": (
                100 * max_reduction / baseline_max if baseline_max else 0.0
            ),
        },
        "python_version": platform.python_version(),
    }


def _render_markdown(data: dict[str, Any]) -> str:
    baseline = data["workload_comparison"]["baseline"]
    optimized = data["workload_comparison"]["optimized"]
    reduction = data["workload_comparison"]["maximum_workload_reduction"]
    reduction_percent = data["workload_comparison"]["maximum_workload_reduction_percent"]
    model = data["model"]
    solver = data["solver"]
    runtime = data["runtime"]

    if reduction > 0:
        conclusion = (
            f"The ILP reduced the maximum workload by **{reduction} assignments "
            f"({reduction_percent:.1f}%)**."
        )
    elif reduction < 0:
        conclusion = (
            f"The ILP maximum workload increased by **{abs(reduction)} assignments** "
            f"({abs(reduction_percent):.1f}%)."
        )
    else:
        conclusion = "The ILP maximum workload matched the baseline."

    return f"""# Task 2.9 — Performance results

| Run setting | Value |
| --- | ---: |
| Seed | {data["seed"]} |
| Solver status | {solver["status"]} |
| Solver | {solver["name"]} {solver["version"]} |
| Time limit per attempt | {solver["time_limit_seconds_per_attempt"]} s |
| Relative gap limit | {solver["relative_gap_limit"]:.1%} |
| Search workers | {solver["search_workers"]} |
| Soft weights (location, fatigue, late) | {solver["soft_weights"]["location"]}, {solver["soft_weights"]["fatigue"]}, {solver["soft_weights"]["late"]} |
| End-to-end runtime | {runtime["end_to_end_seconds"]:.4f} s |
| Schedule validation | {"passed" if solver["schedule_valid"] else "failed"} |

The model has {model["invigilators"]} invigilators and {model["sessions"]} sessions,
with **{model["total_variables"]:,} variables** ({model["assignment_variables"]:,}
assignment variables). Its variable count grows as $O(nm)$. The constraint
count is $3n+m+B+nO$, or $O(n+m+B+nO)$, where $B$ is the number of busy pairs
and $O$ is the number of overlapping session pairs. General binary optimization is
NP-hard; the measured runtime is specific to this seeded instance and
environment.

| Workload statistic (CBCT assignments per invigilator) | Baseline | ILP |
| --- | ---: | ---: |
| Invigilators | {len(baseline["per_invigilator"])} | {len(optimized["per_invigilator"])} |
| Total assignments | {baseline["total_assignments"]} | {optimized["total_assignments"]} |
| Minimum | {baseline["minimum"]} | {optimized["minimum"]} |
| Maximum | {baseline["maximum"]} | {optimized["maximum"]} |
| Mean | {baseline["mean"]:.2f} | {optimized["mean"]:.2f} |
| Median | {baseline["median"]:.2f} | {optimized["median"]:.2f} |
| Population standard deviation | {baseline["population_std"]:.2f} | {optimized["population_std"]:.2f} |

{conclusion} The schedule was validated against capacity, availability, and
overlap constraints. Location-preference violations: {solver["penalties"]["location_violations"]};
fatigue excess: {solver["penalties"]["fatigue_excess"]}; late assignments:
{solver["penalties"]["late_shifts"]}.
"""


def export_schedule_and_metrics(
    *,
    assigned: pd.DataFrame,
    invigilators: list[str],
    sessions: list[str],
    solve_info: dict[str, Any],
    baseline_workloads: pd.Series,
    schedule_path: Path,
    metrics_path: Path,
) -> dict[str, Any]:
    """Write the binary invigilator/session solution and fairness metrics."""

    required_columns = {"Invigilator ID", "Session ID"}
    missing_columns = required_columns - set(assigned.columns)
    if missing_columns:
        raise ValueError(f"Solver assignments are missing columns: {sorted(missing_columns)}")

    invigilator_ids = [str(value) for value in invigilators]
    session_ids = [str(value) for value in sessions]
    if len(set(invigilator_ids)) != len(invigilator_ids):
        raise ValueError("Invigilator IDs must be unique.")
    if len(set(session_ids)) != len(session_ids):
        raise ValueError("Session IDs must be unique.")

    assigned_pairs = [
        (str(invigilator_id).strip(), str(session_id).strip())
        for invigilator_id, session_id in assigned[
            ["Invigilator ID", "Session ID"]
        ].itertuples(index=False, name=None)
    ]
    if len(assigned_pairs) != len(set(assigned_pairs)):
        raise ValueError("Solver assignments contain duplicate invigilator/session pairs.")

    allowed_pairs = set(product(invigilator_ids, session_ids))
    unexpected_pairs = set(assigned_pairs) - allowed_pairs
    if unexpected_pairs:
        raise ValueError(f"Solver assignments contain unknown pairs: {sorted(unexpected_pairs)[:5]}")

    assigned_set = set(assigned_pairs)
    schedule = pd.DataFrame(
        (
            {
                "invigilator_id": invigilator_id,
                "session_id": session_id,
                "assigned": int((invigilator_id, session_id) in assigned_set),
            }
            for invigilator_id, session_id in product(invigilator_ids, session_ids)
        ),
        columns=["invigilator_id", "session_id", "assigned"],
    )
    optimized_workloads = pd.Series(solve_info["workloads"], dtype=int)
    optimized_workloads = optimized_workloads.reindex(invigilator_ids, fill_value=0)
    if int(schedule["assigned"].sum()) != len(assigned_pairs):
        raise ValueError("Exported schedule does not preserve the solver's assignment count.")
    if not optimized_workloads.empty and int(optimized_workloads.max()) != int(
        solve_info["achieved_max_load"]
    ):
        raise ValueError("Solver max-load metric does not match its workload values.")

    metrics = {
        "max_load": int(optimized_workloads.max()) if not optimized_workloads.empty else 0,
        "baseline_max_load": (
            int(baseline_workloads.max()) if not baseline_workloads.empty else 0
        ),
        "beats_baseline": (
            int(optimized_workloads.max()) < int(baseline_workloads.max())
            if not optimized_workloads.empty and not baseline_workloads.empty
            else False
        ),
    }

    schedule_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    schedule.to_csv(schedule_path, index=False)
    metrics_path.write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return metrics


def analyze(
    seed: int,
    data_path: Path,
    output_path: Path,
    markdown_output_path: Path,
    schedule_output_path: Path,
    metrics_output_path: Path,
    time_limit_sec: int = 120,
    relative_gap_limit: float = 0.02,
) -> dict[str, Any]:
    data_path = data_path.resolve()
    output_path = output_path.resolve()
    elapsed_start = time.perf_counter()
    data = pd.read_csv(data_path)
    parameters = extract_parameters(data, seed)
    cbct_rows = data[
        data["Roles"].astype("string").str.strip().str.endswith("_CBCT", na=False)
    ].copy()
    cbct_rows["Invigilator ID"] = cbct_rows["Invigilator ID"].astype("string").str.strip()
    invigilators = parameters["sets"]["invigilators"]
    baseline = (
        cbct_rows.dropna(subset=["Invigilator ID"])
        .groupby("Invigilator ID")
        .size()
        .reindex(invigilators, fill_value=0)
        .astype(int)
    )
    if int(baseline.sum()) != sum(parameters["parameters"]["capacity"].values()):
        raise ValueError("Baseline CBCT assignments do not match extracted session capacities.")

    weights = get_soft_weights(seed)
    with tempfile.TemporaryDirectory(prefix="task_2_9_") as temporary_directory:
        parameter_path = Path(temporary_directory) / "parameters_result.json"
        save_parameters(parameters, parameter_path)
        assigned, solve_info, status = run_solver(
            seed=seed,
            path=str(data_path),
            parameter_path=str(parameter_path),
            time_limit_sec=time_limit_sec,
            relative_gap_limit=relative_gap_limit,
            run_sensitivity=False,
        )
    elapsed_seconds = time.perf_counter() - elapsed_start

    if status not in {"OPTIMAL", "FEASIBLE"} or assigned is None or solve_info is None:
        raise RuntimeError(f"Task 2.9 requires a feasible verified schedule; solver status was {status}.")
    if not solve_info.get("verification", {}).get("valid", False):
        raise RuntimeError("Task 2.9 cannot report an invalid solver schedule.")
    solver_metrics = export_schedule_and_metrics(
        assigned=assigned,
        invigilators=invigilators,
        sessions=parameters["sets"]["sessions"],
        solve_info=solve_info,
        baseline_workloads=baseline,
        schedule_path=schedule_output_path.resolve(),
        metrics_path=metrics_output_path.resolve(),
    )
    optimized = (
        pd.Series(solve_info["workloads"], dtype=int)
        .reindex(invigilators, fill_value=0)
        .astype(int)
    )
    analysis_data = _analysis_data(
        seed=seed,
        source_path=data_path,
        status=status,
        parameters=parameters,
        solve_info=solve_info,
        baseline=baseline,
        optimized=optimized,
        elapsed_seconds=elapsed_seconds,
        time_limit_sec=time_limit_sec,
        relative_gap_limit=relative_gap_limit,
        weights=weights,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(analysis_data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    markdown_output_path.parent.mkdir(parents=True, exist_ok=True)
    markdown_output_path.write_text(_render_markdown(analysis_data), encoding="utf-8")
    return {
        "status": status,
        "data_file": output_path,
        "markdown_file": markdown_output_path,
        "schedule_file": schedule_output_path,
        "metrics_file": metrics_output_path,
        "baseline_max": int(baseline.max()),
        "ilp_max": int(optimized.max()),
        "beats_baseline": solver_metrics["beats_baseline"],
        "elapsed_seconds": elapsed_seconds,
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=None, help="defaults to data/seed.txt")
    parser.add_argument("--data", type=Path, default=PROJECT_ROOT / "data" / "processed_data.csv")
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "m2_ilp" / "task_2_9_results.json",
        help="path for the machine-readable JSON results",
    )
    parser.add_argument(
        "--markdown-output",
        type=Path,
        default=PROJECT_ROOT / "m2_ilp" / "task_2_9_results.md",
        help="path for a Markdown section ready to paste into the report",
    )
    parser.add_argument(
        "--schedule-output",
        type=Path,
        default=PROJECT_ROOT / "m2_ilp" / "schedule.csv",
        help="path for the binary invigilator/session assignment CSV",
    )
    parser.add_argument(
        "--metrics-output",
        type=Path,
        default=PROJECT_ROOT / "m2_ilp" / "metrics.json",
        help="path for baseline fairness metrics JSON",
    )
    parser.add_argument("--time-limit-sec", type=int, default=120)
    parser.add_argument("--relative-gap-limit", type=float, default=0.02)
    arguments = parser.parse_args()

    if arguments.time_limit_sec <= 0:
        parser.error("--time-limit-sec must be positive")
    if not 0 <= arguments.relative_gap_limit < 1:
        parser.error("--relative-gap-limit must be between 0 (inclusive) and 1 (exclusive)")

    seed = arguments.seed
    if seed is None:
        seed = int((PROJECT_ROOT / "data" / "seed.txt").read_text(encoding="utf-8").strip())
    result = analyze(
        seed=seed,
        data_path=arguments.data,
        output_path=arguments.output,
        markdown_output_path=arguments.markdown_output,
        schedule_output_path=arguments.schedule_output,
        metrics_output_path=arguments.metrics_output,
        time_limit_sec=arguments.time_limit_sec,
        relative_gap_limit=arguments.relative_gap_limit,
    )
    print(
        f"JSON results written to {result['data_file']}\n"
        f"Markdown section written to {result['markdown_file']}\n"
        f"Schedule written to {result['schedule_file']}\n"
        f"Metrics written to {result['metrics_file']}\n"
        f"Status: {result['status']}; baseline max: {result['baseline_max']}; "
        f"ILP max: {result['ilp_max']}; beats baseline: {result['beats_baseline']}; "
        f"elapsed: {result['elapsed_seconds']:.3f}s"
    )


if __name__ == "__main__":
    main()
