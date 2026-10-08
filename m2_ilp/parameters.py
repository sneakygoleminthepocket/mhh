"""Extract the sets and fixed parameters used by the Module 2 ILP model.

This module reads the processed CSV produced by ``data_process.py``.  It does
not clean or overwrite that CSV. Task 2.6's ``synthetic_fabricator`` generates
location preferences; Task 2.1 supplies the sorted CBCT IDs and committed seed,
validates the returned values, and assembles the model parameters.
"""

from __future__ import annotations

import argparse
import json
from itertools import combinations
from pathlib import Path
from typing import Any

import pandas as pd

if __package__:
    from .data_process import _normalize_preference, synthetic_fabricator
else:
    # Support the documented command: python m2_ilp/parameters.py
    from data_process import _normalize_preference, synthetic_fabricator


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_PATH = PROJECT_ROOT / "data" / "processed_data.csv"
DEFAULT_SEED_PATH = PROJECT_ROOT / "data" / "seed.txt"
DEFAULT_OUTPUT_PATH = Path(__file__).resolve().parent / "parameters_result.json"

REQUIRED_COLUMNS = {
    "Date",
    "Session ID",
    "Roles",
    "Invigilator ID",
    "Campus",
    "Start time",
    "End time",
}

PREFERENCE_LABELS = {
    "BOTH": "No preference",
    "CS1": "Campus 1",
    "CS2": "Campus 2",
}


def read_seed(seed_path: Path = DEFAULT_SEED_PATH) -> int:
    """Read the deterministic integer seed committed by the team."""

    return int(seed_path.read_text(encoding="utf-8").strip())


def _non_empty_values(series: pd.Series) -> list[str]:
    """Return sorted, unique, non-empty string values from a Series."""

    values = {
        str(value).strip()
        for value in series
        if pd.notna(value) and str(value).strip()
    }
    return sorted(values)


def _one_required_value(group: pd.DataFrame, column: str, session_id: str) -> str:
    """Read one session-level value and reject missing or conflicting data."""

    values = _non_empty_values(group[column])
    if len(values) != 1:
        raise ValueError(
            f"Session {session_id} must have exactly one {column}; found {values}."
        )
    return values[0]


def extract_parameters(data: pd.DataFrame, seed: int) -> dict[str, Any]:
    """Extract real parameters and include Task 2.6's seeded preferences.

    Only rows whose role ends in ``_CBCT`` belong to the invigilator model.
    Sessions with no CBCT row are therefore outside the set S.
    """

    missing_columns = sorted(REQUIRED_COLUMNS - set(data.columns))
    if missing_columns:
        raise ValueError(f"Processed data is missing columns: {missing_columns}")

    roles = data["Roles"].astype("string").str.strip()
    cbct_data = data[roles.str.endswith("_CBCT", na=False)].copy()
    if cbct_data.empty:
        raise ValueError("Processed data contains no *_CBCT rows.")

    invigilators = _non_empty_values(cbct_data["Invigilator ID"])
    sessions = _non_empty_values(cbct_data["Session ID"])
    if not invigilators or not sessions:
        raise ValueError("The invigilator and session sets must not be empty.")

    capacity: dict[str, int] = {}
    session_date: dict[str, str] = {}
    start_time: dict[str, str] = {}
    end_time: dict[str, str] = {}
    campuses_by_session: dict[str, list[str]] = {}

    for session_id in sessions:
        group = cbct_data[
            cbct_data["Session ID"].astype("string").str.strip() == session_id
        ]
        capacity[session_id] = int(len(group))
        session_date[session_id] = _one_required_value(group, "Date", session_id)
        start_time[session_id] = _one_required_value(
            group, "Start time", session_id
        )
        end_time[session_id] = _one_required_value(group, "End time", session_id)
        campuses_by_session[session_id] = _non_empty_values(group["Campus"])

    overlap: list[list[str]] = []
    for first_session, second_session in combinations(sessions, 2):
        same_date = session_date[first_session] == session_date[second_session]
        intervals_intersect = (
            start_time[first_session] < end_time[second_session]
            and start_time[second_session] < end_time[first_session]
        )
        if same_date and intervals_intersect:
            overlap.append([first_session, second_session])

    invigilator_ids = cbct_data["Invigilator ID"].astype("string").str.strip()
    load_counts = invigilator_ids.value_counts()
    baseline_workload = {
        invigilator_id: int(load_counts.get(invigilator_id, 0))
        for invigilator_id in invigilators
    }

    # _non_empty_values supplies sorted, unique IDs, so CSV row order does not
    # change which random preference is assigned to each CBCT invigilator.
    location_preference = synthetic_fabricator(seed, invigilators)
    if set(location_preference) != set(invigilators):
        raise ValueError("Task 2.6 preferences must cover exactly the CBCT IDs.")
    # Reuse Task 2.6's conversion while its generator still returns 0/1/2.
    # This also accepts the canonical labels if the generator returns them.
    location_preference = {
        invigilator_id: _normalize_preference(value)
        for invigilator_id, value in location_preference.items()
    }
    if any(value not in PREFERENCE_LABELS
           for value in location_preference.values()):
        raise ValueError("Preferences must normalize to BOTH, CS1, or CS2.")

    late_shift = {
        session_id: int(start_time[session_id] == "18:15")
        for session_id in sessions
    }
    campus_is_missing = cbct_data["Campus"].isna() | (
        cbct_data["Campus"].astype("string").str.strip() == ""
    )
    sessions_with_missing_campus_rows = _non_empty_values(
        cbct_data.loc[campus_is_missing, "Session ID"]
    )
    sessions_without_campus = [
        session_id
        for session_id in sessions
        if not campuses_by_session[session_id]
    ]
    multi_campus_sessions = [
        session_id
        for session_id in sessions
        if len(campuses_by_session[session_id]) > 1
    ]
    campuses = sorted(
        {
            campus
            for session_campuses in campuses_by_session.values()
            for campus in session_campuses
        }
    )

    return {
        "seed": seed,
        "sets": {
            "invigilators": invigilators,
            "sessions": sessions,
            "campuses": campuses,
        },
        "parameters": {
            "capacity": capacity,
            "date": session_date,
            "start_time": start_time,
            "end_time": end_time,
            "campuses_by_session": campuses_by_session,
            "overlap_pairs": overlap,
            "baseline_workload": baseline_workload,
            "location_preference": location_preference,
            "location_preference_labels": PREFERENCE_LABELS,
            "late_shift": late_shift,
            "fatigue_threshold": 10,
        },
        "data_quality": {
            "missing_campus_row_count": int(campus_is_missing.sum()),
            "sessions_with_missing_campus_rows": sessions_with_missing_campus_rows,
            "sessions_without_campus": sessions_without_campus,
            "multi_campus_sessions": multi_campus_sessions,
        },
    }


def build_parameters(
    data_path: Path = DEFAULT_DATA_PATH,
    seed_path: Path = DEFAULT_SEED_PATH,
) -> dict[str, Any]:
    """Load the processed CSV and seed, then return all extracted parameters."""

    data = pd.read_csv(data_path)
    return extract_parameters(data, read_seed(seed_path))


def save_parameters(parameters: dict[str, Any], output_path: Path) -> None:
    """Save a generated, human-readable JSON result."""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(parameters, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA_PATH)
    parser.add_argument("--seed-file", type=Path, default=DEFAULT_SEED_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    arguments = parser.parse_args()

    parameters = build_parameters(arguments.data, arguments.seed_file)
    save_parameters(parameters, arguments.output)

    sets = parameters["sets"]
    model_parameters = parameters["parameters"]
    data_quality = parameters["data_quality"]
    missing_campus_rows = data_quality["missing_campus_row_count"]
    affected_sessions = data_quality["sessions_with_missing_campus_rows"]
    sessions_without_campus = data_quality["sessions_without_campus"]
    multi_campus = parameters["data_quality"]["multi_campus_sessions"]
    print(f"Seed: {parameters['seed']}")
    print(f"Invigilators: {len(sets['invigilators'])}")
    print(f"Sessions: {len(sets['sessions'])}")
    print(f"Campuses: {sets['campuses']}")
    print(f"Overlap pairs: {len(model_parameters['overlap_pairs'])}")
    print(f"Late sessions: {sum(model_parameters['late_shift'].values())}")
    print(f"Rows with missing campus: {missing_campus_rows}")
    print(f"Sessions containing a missing-campus row: {len(affected_sessions)}")
    print(f"Sessions with no recorded campus: {len(sessions_without_campus)}")
    print(f"Sessions with multiple campuses: {len(multi_campus)}")
    print(f"Saved parameters to: {arguments.output}")


if __name__ == "__main__":
    main()

