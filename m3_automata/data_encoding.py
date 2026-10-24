"""Encode each invigilator's baseline assignments as a daily shift string."""

from __future__ import annotations

import argparse
import csv
import json
from datetime import date, time, timedelta
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SESSION_DATA_PATH = PROJECT_ROOT / "data" / "processed_data.csv"
DEFAULT_OUTPUT_PATH = PROJECT_ROOT / "m3_automata" / "schedule_encoding.json"
FIRST_DAY = date(2026, 5, 18)
LAST_DAY = date(2026, 6, 13)

SESSION_COLUMNS = {"Date", "Session ID", "Roles", "Invigilator ID", "Start time"}


def _read_rows(path: Path, required_columns: set[str]) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        columns = set(reader.fieldnames or [])
        missing = sorted(required_columns - columns)
        if missing:
            raise ValueError(f"{path} is missing required columns: {missing}")
        return [
            {column: (row.get(column) or "").strip() for column in required_columns}
            for row in reader
        ]


def _session_data(session_data_path: Path) -> list[tuple[str, date, time]]:
    metadata: dict[str, tuple[date, time]] = {}
    assignments: list[tuple[str, date, time]] = []
    for row in _read_rows(session_data_path, SESSION_COLUMNS):
        role = row["Roles"]
        session_id = row["Session ID"].strip()
        invigilator_id = row["Invigilator ID"].strip()
        date_text = row["Date"].strip()
        start_text = row["Start time"].strip()
        if not session_id or not invigilator_id or not date_text or not start_text:
            raise ValueError(
                "Session rows must have an invigilator ID, session ID, date, "
                "and start time."
            )

        session = (date.fromisoformat(date_text), time.fromisoformat(start_text))
        previous = metadata.setdefault(session_id, session)
        if previous != session:
            raise ValueError(
                f"Session {session_id} has conflicting date or start-time data."
            )

        normalized_role = role.lower()
        if (
            role.endswith("_CBCT")
            or "thư ký" in normalized_role
            or "trưởng hđ" in normalized_role
        ):
            assignments.append((invigilator_id, *session))

    if not assignments:
        raise ValueError(
            f"No CBCT, Secretary, or Chair assignments found in {session_data_path}."
        )
    return assignments


def _shift_symbol(start_time: time) -> str:
    if start_time < time(12, 0):
        return "M"
    if start_time < time(18, 0):
        return "A"
    return "N"


def encode_schedule(
    session_data_path: Path = DEFAULT_SESSION_DATA_PATH,
) -> dict[str, Any]:
    """Encode original CBCT, Secretary, and Chair assignments by calendar day."""

    baseline_assignments = _session_data(session_data_path)
    invigilators: set[str] = set()
    assignments: dict[str, list[tuple[date, time]]] = {}
    for invigilator_id, session_date, start_time in baseline_assignments:
        invigilators.add(invigilator_id)
        assignments.setdefault(invigilator_id, []).append((session_date, start_time))

    dates: list[date] = []
    current_day = FIRST_DAY
    while current_day <= LAST_DAY:
        dates.append(current_day)
        current_day += timedelta(days=1)

    out_of_range_assignments = [
        (invigilator_id, session_date.isoformat())
        for invigilator_id, work_items in assignments.items()
        for session_date, _ in work_items
        if not FIRST_DAY <= session_date <= LAST_DAY
    ]
    if out_of_range_assignments:
        raise ValueError(
            "Assignments fall outside the required encoding timeline "
            f"{FIRST_DAY} through {LAST_DAY}: {out_of_range_assignments[:5]}"
        )

    schedules: dict[str, str] = {}
    symbol_counts: dict[str, dict[str, int]] = {}
    for invigilator_id in sorted(invigilators):
        daily_latest: dict[date, tuple[time, str]] = {}
        for session_date, start_time in assignments.get(invigilator_id, []):
            latest = daily_latest.get(session_date)
            if latest is None or start_time > latest[0]:
                daily_latest[session_date] = (start_time, _shift_symbol(start_time))

        word = "".join(
            daily_latest[day][1] if day in daily_latest else "-"
            for day in dates
        )
        schedules[invigilator_id] = word
        symbol_counts[invigilator_id] = {
            symbol: word.count(symbol) for symbol in ("M", "A")
        }

    return {
        "alphabet": ["M", "A", "N", "-"],
        "symbol_legend": {
            "M": "morning",
            "A": "afternoon",
            "N": "night",
            "-": "off",
        },
        "multiple_shift_policy": "latest shift category wins (N > A > M)",
        "assignment_source": "original processed baseline data",
        "role_scope": ["CBCT", "Secretary", "Chair"],
        "dates": [day.isoformat() for day in dates],
        "schedules": schedules,
        "symbol_counts": symbol_counts,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Encode baseline CBCT, Secretary, and Chair assignments as daily strings."
    )
    parser.add_argument("--session-data", type=Path, default=DEFAULT_SESSION_DATA_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    arguments = parser.parse_args()

    encoded = encode_schedule(arguments.session_data)
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(
        json.dumps(encoded, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(
        f"Encoded {len(encoded['schedules'])} invigilators across "
        f"{len(encoded['dates'])} days to {arguments.output}"
    )


if __name__ == "__main__":
    main()