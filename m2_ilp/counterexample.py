#req 2.10, showing wrong capacity with a real data slice
#run it from repo root: python m2_ilp/counterexample.py

import csv
import json
import random
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "data" / "processed_data.csv"
SEED_FILE = ROOT / "data" / "seed.txt"
SESSION_ID = "20260518_5"  #take this session from processed_data.csv
BUSY_PROBABILITY = 0.20  #same 20% busy case that solver worked

#only take CBCT rows, other roles not count as CBCT
with DATA_FILE.open(encoding="utf-8-sig", newline="") as file:
    rows = [row for row in csv.DictReader(file) if row["Roles"].strip().endswith("_CBCT")]

staff = sorted({row["Invigilator ID"].strip() for row in rows})
sessions = sorted({row["Session ID"].strip() for row in rows})
slice_rows = [row for row in rows if row["Session ID"].strip() == SESSION_ID]
if not slice_rows:
    raise ValueError(f"Session {SESSION_ID} not found in processed data")

people = sorted({row["Invigilator ID"].strip() for row in slice_rows})
capacity = len(slice_rows)
assert capacity == 2 and len(people) == 2, "Expected a real two-person CBCT session"

#make busy pairs with team seed, use full list same as solver
seed = int(SEED_FILE.read_text(encoding="utf-8").strip())
rng = random.Random(seed)
busy = {
    (i, j)
    for i in staff
    for j in sessions
    if rng.random() < BUSY_PROBABILITY
}
assert all((i, SESSION_ID) not in busy for i in people), "Chosen staff are busy; choose another slice"

#wrong one only check upper limit, so missing staff can still pass
def wrong_capacity_ok(x):
    return sum(x[i] for i in people) <= capacity


def correct_capacity_ok(x):
    return sum(x[i] for i in people) == capacity


def availability_ok(x):
    return all(x[i] == 0 for i in people if (i, SESSION_ID) in busy)


wrong_count = correct_count = 0
for bits in product((0, 1), repeat=len(people)):
    x = dict(zip(people, bits))
    if availability_ok(x) and wrong_capacity_ok(x):
        wrong_count += 1
    if availability_ok(x) and correct_capacity_ok(x):
        correct_count += 1

#assign 1 person only, wrong model say ok but actually need 2
witness = {people[0]: 1, people[1]: 0}
assert wrong_count == 4 and correct_count == 1
assert availability_ok(witness) and wrong_capacity_ok(witness)
assert not correct_capacity_ok(witness)

result = {
    "requirement": "2.10",
    "source": "data/processed_data.csv",
    "session_id": SESSION_ID,
    "date": slice_rows[0]["Date"],
    "campus": slice_rows[0]["Campus"],
    "start_time": slice_rows[0]["Start time"],
    "end_time": slice_rows[0]["End time"],
    "required_cbct": capacity,
    "staff_from_data": people,
    "seed": seed,
    "busy_probability": BUSY_PROBABILITY,
    "available_in_slice": {i: (i, SESSION_ID) not in busy for i in people},
    "wrong_rule": "sum(x[i,session]) <= required_cbct",
    "correct_rule": "sum(x[i,session]) == required_cbct",
    "wrong_model_feasible_count": wrong_count,
    "correct_model_feasible_count": correct_count,
    "wrong_model_witness": witness,
    "checks": {
        "wrong_capacity_satisfied": wrong_capacity_ok(witness),
        "availability_satisfied": availability_ok(witness),
        "correct_capacity_satisfied": correct_capacity_ok(witness),
    },
}

output = Path(__file__).with_name("counterexample_result.json")
output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"Real session: {SESSION_ID}, required CBCT: {capacity}, staff: {people}")
print(f"Wrong model feasible: {wrong_count}; correct model feasible: {correct_count}")
print(f"Invalid witness: {witness} (assigned {sum(witness.values())}, required {capacity})")
print("Availability OK:", availability_ok(witness))
print("Wrong capacity OK:", wrong_capacity_ok(witness))
print("Correct capacity OK:", correct_capacity_ok(witness), "(intentional violation)")
print("Saved:", output)
