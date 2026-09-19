"""
    x[i, j] = 1  if invigilator i is assigned to session j
    x[i, j] = 0  otherwise
"""

import random

import pandas as pd
import pulp

try:
    # ``python -m m1_logic.logic_to_lp``
    from .sat_check import (
        data_preprocess,
        get_busy_list,
        load_processing,
        overlap,
    )
except ImportError:
    # ``python m1_logic/logic_to_lp.py``
    from sat_check import data_preprocess, get_busy_list, load_processing, overlap


DEMO_SESSION_IDS = ["20260602_2", "20260602_3", "20260602_5"]
DEMO_BUSY_PROBABILITY = 0.03


def create_assignment_variables(invigilators, shifts):
    # Create all binary variables x[i,j].

    assignment = {}

    for invigilator_index, invigilator_id in enumerate(invigilators):
        for shift_index, shift in enumerate(shifts):
            shift_id = shift["id"]

            # Short numeric names avoid problems when an ID contains spaces.
            variable_name = f"x_{invigilator_index}_{shift_index}"
            assignment[(invigilator_id, shift_id)] = pulp.LpVariable(
                variable_name,
                lowBound=0,
                upBound=1,
                cat=pulp.LpBinary,
            )

    return assignment


def clause_to_linear(literals):
    """
    A literal is written as ``(variable, is_negated)``.

        Assign(i,j)      becomes x[i,j]
        NOT Assign(i,j)  becomes 1 - x[i,j]
    """

    linear_terms = []

    for variable, is_negated in literals:
        if is_negated:
            linear_terms.append(1 - variable)
        else:
            linear_terms.append(variable)

    return pulp.lpSum(linear_terms)


def add_availability_constraints(model, assignment, busy_list):
    #Convert Busy(i,j) -> NOT Assign(i,j) into x[i,j] = 0.

    for constraint_index, busy_pair in enumerate(busy_list):
        invigilator_id, shift_id = busy_pair
        key = (invigilator_id, shift_id)

        if key not in assignment:
            raise ValueError(f"Unknown busy pair: {key}")

        constraint_name = f"availability_{constraint_index}"
        model += assignment[key] == 0, constraint_name


def add_overlap_constraints(model, assignment, invigilators, overlaps):
    """
    The general clause:
        (1 - x[i,j]) + (1 - x[i,k]) >= 1

    which is equivalent to:
        x[i,j] + x[i,k] <= 1
    """

    for overlap_index, overlap_pair in enumerate(overlaps):
        first_shift, second_shift = overlap_pair

        for invigilator_index, invigilator_id in enumerate(invigilators):
            first_key = (invigilator_id, first_shift)
            second_key = (invigilator_id, second_shift)

            if first_key not in assignment or second_key not in assignment:
                raise ValueError(f"Unknown overlap pair: {overlap_pair}")

            literals = [
                (assignment[first_key], True),
                (assignment[second_key], True),
            ]
            linear_clause = clause_to_linear(literals)
            constraint_name = f"overlap_{overlap_index}_{invigilator_index}"
            model += linear_clause >= 1, constraint_name


def add_capacity_constraints(model, assignment, invigilators, shifts):

    #sum(x[i,j] for every i) = capacity[j]

    number_of_invigilators = len(invigilators)

    for shift_index, shift in enumerate(shifts):
        shift_id = shift["id"]
        capacity = int(shift["capacity"])

        if capacity < 0:
            raise ValueError(f"Capacity cannot be negative: {shift_id}")

        if capacity > number_of_invigilators:
            print(
                f"Warning: {shift_id} needs {capacity} invigilators, "
                f"but only {number_of_invigilators} are available."
            )

        variables_in_this_shift = []
        for invigilator_id in invigilators:
            key = (invigilator_id, shift_id)
            variables_in_this_shift.append(assignment[key])

        constraint_name = f"capacity_{shift_index}"
        model += (
            pulp.lpSum(variables_in_this_shift) == capacity,
            constraint_name,
        )


def build_logic_to_lp_model(shifts, invigilators, busy_list, overlaps):
    """Build the binary LP model from the same inputs used by sat_check.py.

    Returns both the PuLP model and the x[i,j] variable dictionary. 
    """

    model = pulp.LpProblem("logic_to_lp_bridge", pulp.LpMinimize)
    assignment = create_assignment_variables(invigilators, shifts)

    #checks feasibility, no optimization objective 
    model += 0, "feasibility_objective"

    add_availability_constraints(model, assignment, busy_list)
    add_overlap_constraints(model, assignment, invigilators, overlaps)
    add_capacity_constraints(model, assignment, invigilators, shifts)

    return model, assignment


def run_demo():
    # Use the same preprocessing, representative sessions, and seeded busy-list
    # generator as sat_check.py.
    processed_csv = data_preprocess()
    processed_data = pd.read_csv(processed_csv)
    demo_data = processed_data[
        processed_data["Session ID"].isin(DEMO_SESSION_IDS)
    ].copy()
    shifts, invigilators = load_processing(demo_data)
    overlaps = overlap(shifts)

    with open("data/seed.txt", "r", encoding="utf-8") as seed_file:
        seed = int(seed_file.read().strip())
    busy_list = get_busy_list(
        invigilators,
        shifts,
        random.Random(seed),
        DEMO_BUSY_PROBABILITY,
    )

    print(
        f"Loaded real data: {len(shifts)} shifts, "
        f"{len(invigilators)} invigilators, {len(overlaps)} overlaps, "
        f"{len(busy_list)} busy pairs."
    )

    model, assignment = build_logic_to_lp_model(
        shifts,
        invigilators,
        busy_list,
        overlaps,
    )

    model.solve(pulp.PULP_CBC_CMD(msg=False))
    print(f"Status: {pulp.LpStatus[model.status]}")

    if pulp.LpStatus[model.status] == "Optimal":
        for key, variable in assignment.items():
            print(f"Assign{key} = {int(pulp.value(variable))}")


if __name__ == "__main__":
    run_demo()
