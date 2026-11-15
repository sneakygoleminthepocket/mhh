"""Prepare period-level workload and rest counts for Module 4."""

import csv
from ast import literal_eval
from datetime import date, timedelta
from pathlib import Path


MODULE_DIR = Path(__file__).resolve().parent
DATA_DIR = MODULE_DIR.parent / "data"
BASELINE_PATH = DATA_DIR / "processed_data.csv"
ROSTER_PATH = DATA_DIR / "structured_output.csv"
FIRST_DAY = date(2026, 5, 18)
LAST_DAY = date(2026, 6, 13)
OBSERVATION_DAYS = (LAST_DAY - FIRST_DAY).days + 1

ROLE_NAMES = {
    "cbct": "CBCT",
    "thư ký": "Secretary",
    "secretary": "Secretary",
    "trưởng hđ": "Chair",
    "chair": "Chair",
}


def read_roster(path):
    """Read the full roster from the invigilators section of the CSV."""
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        roster_rows = [row["value"] for row in reader if row["section"] == "invigilators"]

    if len(roster_rows) != 1:
        raise ValueError(f"{path} must contain exactly one invigilators section.")

    roster = literal_eval(roster_rows[0])
    if not isinstance(roster, list) or not roster:
        raise ValueError(f"{path} must contain a non-empty list of invigilator IDs.")
    if any(not isinstance(person, str) or not person.strip() for person in roster):
        raise ValueError(f"{path} contains an invalid invigilator ID.")

    roster = [person.strip() for person in roster]
    if len(set(roster)) != len(roster):
        raise ValueError(f"{path} contains duplicate invigilator IDs.")
    return sorted(roster)


def read_assignments(path, roster, *, require_all_roles=False):
    """Group distinct (date, session ID) pairs by invigilator."""
    assignments = {person: set() for person in roster}
    roles_seen = set()
    required_columns = {"Date", "Session ID", "Roles", "Invigilator ID"}

    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        missing_columns = required_columns - set(reader.fieldnames or [])
        if missing_columns:
            raise ValueError(f"{path} is missing columns: {sorted(missing_columns)}")

        for line_number, row in enumerate(reader, start=2):
            role_text = (row["Roles"] or "").strip().casefold()
            if not role_text:
                raise ValueError(f"{path}:{line_number} is missing a role.")
            # The baseline prefixes each role with a campus, e.g. LTK_CBCT.
            role = ROLE_NAMES.get(role_text.rsplit("_", 1)[-1])
            if role is None:
                continue

            person = (row["Invigilator ID"] or "").strip()
            session_id = (row["Session ID"] or "").strip()
            if person not in assignments:
                raise ValueError(f"{path}:{line_number} has an ID outside the roster: {person!r}")
            if not session_id:
                raise ValueError(f"{path}:{line_number} is missing a session ID.")

            date_text = (row["Date"] or "").strip()
            try:
                work_date = date.fromisoformat(date_text)
            except ValueError as error:
                raise ValueError(f"{path}:{line_number} has an invalid date: {date_text!r}") from error
            if not FIRST_DAY <= work_date <= LAST_DAY:
                raise ValueError(f"{path}:{line_number} falls outside the observation window.")

            # A set counts repeated rows and roles for the same person and session once.
            assignments[person].add((work_date, session_id))
            roles_seen.add(role)

    missing_roles = set(ROLE_NAMES.values()) - roles_seen
    if require_all_roles and missing_roles:
        raise ValueError(f"{path} is missing baseline roles: {sorted(missing_roles)}")

    return assignments


def observation_periods():
    """Split the observation window into consecutive periods of up to seven days."""
    periods = []
    start_date = FIRST_DAY
    while start_date <= LAST_DAY:
        end_date = min(start_date + timedelta(days=6), LAST_DAY)
        period_id = f"P{len(periods) + 1}"
        periods.append((period_id, start_date, end_date))
        start_date = end_date + timedelta(days=1)
    return periods


def build_period_inputs(assignments):
    """Build one output row for each invigilator and period."""
    periods = observation_periods()
    rows = []
    for person, person_assignments in assignments.items():
        total_count = 0
        for period_id, start_date, end_date in periods:
            period_days = (end_date - start_date).days + 1
            period_assignments = [
                (work_date, session_id)
                for work_date, session_id in person_assignments
                if start_date <= work_date <= end_date
            ]
            assignment_count = len(period_assignments)
            working_days = len({work_date for work_date, _ in period_assignments})
            rest_days = period_days - working_days
            rows.append({
                "invigilator_id": person,
                "period_id": period_id,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "period_days": period_days,
                "assignment_count": assignment_count,
                "working_days": working_days,
                "rest_days": rest_days,
            })
            total_count += assignment_count

        if total_count != len(person_assignments):
            raise ValueError(f"Period assignment counts do not cover all assignments for {person}.")

    return rows


def build_calibration_summary(baseline_assignments):
    """Calculate weekly-equivalent averages using the entire baseline roster."""
    invigilator_count = len(baseline_assignments)
    total_assignments = 0
    total_rest_days = 0
    for person_assignments in baseline_assignments.values():
        total_assignments += len(person_assignments)
        working_dates = {work_date for work_date, _ in person_assignments}
        total_rest_days += OBSERVATION_DAYS - len(working_dates)

    mean_assignments = total_assignments / invigilator_count
    mean_rest_days = total_rest_days / invigilator_count
    weekly_factor = 7 / OBSERVATION_DAYS
    return {
        "invigilator_count": invigilator_count,
        "observation_days": OBSERVATION_DAYS,
        "total_assignments": total_assignments,
        "mean_assignments_27d": mean_assignments,
        "mean_rest_days_27d": mean_rest_days,
        "average_weekly_workload": weekly_factor * mean_assignments,
        "average_weekly_rest": weekly_factor * mean_rest_days,
    }


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    roster = read_roster(ROSTER_PATH)
    baseline = read_assignments(BASELINE_PATH, roster, require_all_roles=True)
    period_inputs = build_period_inputs(baseline)
    calibration_summary = build_calibration_summary(baseline)

    write_csv(MODULE_DIR / "period_inputs.csv", period_inputs)
    write_csv(MODULE_DIR / "calibration_summary.csv", [calibration_summary])
    print(f"[M4-A] Wrote {len(period_inputs)} period rows and the baseline calibration summary.")


if __name__ == "__main__":
    main()
