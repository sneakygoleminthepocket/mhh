"""Run the same M2 instance before and after adding a supplied DFA."""

import json
import random
from pathlib import Path
from statistics import pstdev
from tempfile import TemporaryDirectory

import pandas as pd

from m2_ilp.data_process import data_preprocess
from m2_ilp.parameters import extract_parameters
from m2_ilp.solver import (solver, get_busy_list, get_fixed_role,
                           check_overlap_pairs, get_soft_weights)
from m3_automata.dfa_to_ilp import calendar_days, encode_assignments
from m3_automata.product_dfa import load_dfa, dfa_accepts
from m3_automata.minimizer import run_minimization_pipeline


def prepare_dfa(seed, dfa_path=None):
    """Task 3.3 reads the DFA returned by Task 3.2B, not its count-only JSON."""
    if dfa_path is not None:
        return load_dfa(str(dfa_path)), {"source": "supplied_json", "path": str(dfa_path)}

    folder = Path("m3_automata")
    paths = [folder / "dfa_1.json", folder / "dfa_night_rest.json",
             folder / "dfa_max_5_workdays_7day_window.json"]
    # Pass all three explicitly: a missing component must not silently be skipped.
    # Keep Task 3.2B's output file untouched by directing its summary to a temp file.
    Path("tmp").mkdir(exist_ok=True)
    with TemporaryDirectory(dir="tmp") as temporary:
        result = run_minimization_pipeline(
            dfa_paths=paths, seed=seed,
            result_output_path=Path(temporary) / "task_3_3_minimization.json",
        )
    if not result["verification"]["valid"]:
        raise ValueError("Minimized DFA failed Task 3.2B equivalence checks.")

    return result["minimized_dfa"], {
        "source": "run_minimization_pipeline",
        "component_paths": [str(path) for path in paths],
        "pre_minimization": result["pre_minimization"],
        "post_minimization": result["post_minimization"],
        "verification": result["verification"],
    }


def summarize(frame, info, status, inputs, dfa, days):
    result = {"status": status}
    if frame is None or info is None:
        return result
    pairs = set(zip(frame["Invigilator ID"], frame["Session ID"]))
    words = encode_assignments(
        pairs, inputs["invigilator_list"], inputs["shift_dict"],
        inputs["fixed_role"], inputs["fixed_sessions"], days,
    )
    rejected = [person for person, word in words.items() if not dfa_accepts(dfa, word)]
    result.update({
        "objective": info["objective_value"],
        "best_objective_bound": info["best_objective_bound"],
        "max_load": info["achieved_max_load"],
        "population_std": pstdev(info["workloads"].values()),
        "penalties": info["penalties"],
        "hard_constraints_valid": info["verification"]["valid"],
        "dfa_valid": not rejected,
        "dfa_rejected_people": rejected,
        "schedules": words,
    })
    return result


def main(seed, dfa_path=None, time_limit=120):
    if time_limit <= 0:
        raise ValueError("Time limit must be positive.")
    folder = Path("m3_automata")
    dfa, dfa_input = prepare_dfa(seed, dfa_path)
    print(f"[3.3] DFA source: {dfa_input['source']}, states: {len(dfa['states'])}")

    # Rebuild from raw data without overwriting M1/M2's processed CSV.
    Path("tmp").mkdir(exist_ok=True)
    with TemporaryDirectory(dir="tmp") as temporary:
        data = pd.read_csv(data_preprocess(Path(temporary) / "processed.csv"))
    parameters = extract_parameters(data, seed)
    p = parameters["parameters"]
    shifts = {}
    for session_id in parameters["sets"]["sessions"]:
        shifts[session_id] = {
            "capacity": p["capacity"][session_id],
            "date": p["date"][session_id],
            "start_time": p["start_time"][session_id],
            "end_time": p["end_time"][session_id],
            "campuses": [{"Campus 1": "CS1", "Campus 2": "CS2"}.get(c, c)
                         for c in p["campuses_by_session"][session_id]],
            "is_late": bool(p["late_shift"][session_id]),
        }
    fixed_sessions = {}
    for _, row in data.iterrows():
        fixed_sessions[str(row["Session ID"])] = {
            "date": str(row["Date"]), "start_time": str(row["Start time"]),
        }
    fixed_role = get_fixed_role(data)
    inputs = {
        "invigilator_list": parameters["sets"]["invigilators"],
        "shift_dict": shifts,
        "overlap_pairs": [tuple(pair) for pair in p["overlap_pairs"]],
        "preference_dict": p["location_preference"],
        "weights": get_soft_weights(seed),
        "threshold_k": p["fatigue_threshold"],
        "fixed_role": fixed_role,
        "fixed_role_overlaps": check_overlap_pairs(data, fixed_role, shifts),
        "fixed_sessions": fixed_sessions,
        "time_limit_sec": time_limit,
        "relative_gap_limit": 0,
        "num_search_workers": 1,
        "random_seed": seed,
    }
    days = calendar_days()
    # Reuse M2's busy scenarios. Choose using M2 alone, then FREEZE the busy set.
    # Never relax availability just because the added DFA makes it infeasible.
    for probability in (0.6, 0.2, 0.1):
        inputs["busy_tuples"] = get_busy_list(
            inputs["invigilator_list"], shifts, random.Random(seed), probability,
        )
        before_frame, before_info, before_status = solver(**inputs)
        if before_status != "INFEASIBLE":
            break

    after_frame, after_info, after_status = None, None, "NOT_RUN"
    if before_status in ("OPTIMAL", "FEASIBLE"):
        # A suggestion, not a constraint: the solver may change every assignment.
        hint = set(zip(before_frame["Invigilator ID"], before_frame["Session ID"]))
        after_frame, after_info, after_status = solver(
            **inputs, dfa=dfa, dfa_days=days, assignment_hint=hint,
        )

    report = {
        "seed": seed, "dfa_input": dfa_input, "dfa_states": len(dfa["states"]),
        "minimized_dfa": dfa,
        "days": days, "time_limit_seconds": time_limit, "workers": 1,
        "scope": ("Minimized product of all three component DFAs."
                  if dfa_path is None else "Rules in the supplied DFA JSON only."),
        "busy_source": "M2 seeded simulation, not observed personal availability",
        "busy_probability": probability, "busy_pairs": sorted(inputs["busy_tuples"]),
        "same_inputs_before_after": True,
        "before": summarize(before_frame, before_info, before_status, inputs, dfa, days),
        "after": summarize(after_frame, after_info, after_status, inputs, dfa, days),
    }
    # Regenerate all files; remove a previous schedule if this run has no solution.
    for label, frame in (("before", before_frame), ("after", after_frame)):
        path = folder / f"task_3_3_{label}.csv"
        if frame is not None:
            frame.to_csv(path, index=False)
        elif path.exists():
            path.unlink()
    output = folder / "task_3_3_comparison.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for label in ("before", "after"):
        r = report[label]
        print(f"[3.3] {label}: {r['status']}, objective={r.get('objective')}, "
              f"max_load={r.get('max_load')}, DFA valid={r.get('dfa_valid')}")
    print(f"[3.3] Report: {output}")
    return report
