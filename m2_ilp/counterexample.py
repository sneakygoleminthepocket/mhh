"""Req 2.10: show why omitting the overlap rule is wrong (toy example).
Run from the repository root: python m2_ilp/counterexample.py
"""

from itertools import product
from pathlib import Path
import json

STAFF = ("CB001", "CB002")
SESSIONS = {
    "TOY_A": {"date": "2026-06-01", "start": "09:30", "end": "12:00", "campus": "Campus 1", "capacity": 1},
    "TOY_B": {"date": "2026-06-01", "start": "10:00", "end": "12:30", "campus": "Campus 2", "capacity": 1},
}
BUSY = {("CB002", "TOY_A"), ("CB002", "TOY_B")}
PAIRS = [(i, j) for i in STAFF for j in SESSIONS]

# The two sessions overlap: both take place on the same day, 10:00–12:00.
a, b = SESSIONS["TOY_A"], SESSIONS["TOY_B"]
assert a["date"] == b["date"] and a["start"] < b["end"] and b["start"] < a["end"]


def capacity_ok(x):
    return all(sum(x[i, j] for i in STAFF) == SESSIONS[j]["capacity"] for j in SESSIONS)


def availability_ok(x):
    return all(x[i, j] == 0 for i, j in BUSY)


def overlap_ok(x):
    return all(x[i, "TOY_A"] + x[i, "TOY_B"] <= 1 for i in STAFF)


# Enumerate all 2^4 = 16 binary schedules; no solver or randomness needed.
wrong, correct = [], []
for bits in product((0, 1), repeat=len(PAIRS)):
    x = dict(zip(PAIRS, bits))
    if not capacity_ok(x) or not availability_ok(x):
        continue
    wrong.append(x)          # Wrong model: overlap rule omitted.
    if overlap_ok(x):
        correct.append(x)    # Correct model: overlap rule restored.

assert len(wrong) == 1 and len(correct) == 0
x = wrong[0]
violations = [
    {"invigilator": i, "first": "TOY_A", "second": "TOY_B", "lhs": x[i, "TOY_A"] + x[i, "TOY_B"], "rhs": 1}
    for i in STAFF if x[i, "TOY_A"] + x[i, "TOY_B"] > 1
]

result = {
    "requirement": "2.10",
    "dataset_type": "constructed toy instance (not extracted from processed_data.csv)",
    "incorrect_choice": "omit no-double-booking constraints for overlapping sessions",
    "staff": list(STAFF), "sessions": SESSIONS,
    "unavailable_pairs": [{"invigilator": i, "session": j} for i, j in sorted(BUSY)],
    "wrong_model_feasible_count": len(wrong),
    "correct_model_feasible_count": len(correct),
    "wrong_model_witness": [
        {"invigilator": i, "session": j, "x": x[i, j]} for i, j in PAIRS if x[i, j] == 1
    ],
    "checks": {"capacity_satisfied": capacity_ok(x),
               "availability_satisfied": availability_ok(x),
               "no_double_booking_satisfied": overlap_ok(x)},
    "violations": violations,
}

output = Path(__file__).with_name("counterexample_result.json")
output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"Wrong model feasible: {len(wrong)}; correct model feasible: {len(correct)}")
print("Wrong-model assignment:", [(i, j) for i, j in PAIRS if x[i, j] == 1])
print("Capacity OK:", capacity_ok(x), "| Availability OK:", availability_ok(x))
for v in violations:
    print(f'INVALID: x[{v["invigilator"]},{v["first"]}] + x[{v["invigilator"]},{v["second"]}] = {v["lhs"]} > {v["rhs"]}')
print("Saved:", output)
