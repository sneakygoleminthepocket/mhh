from __future__ import annotations
import csv
import json
import math
from pathlib import Path
from typing import Any, Mapping


MODULE_DIR = Path(__file__).resolve().parent


SUMMARY_PATH = MODULE_DIR / "calibration_summary.csv"
OUTPUT_PATH = MODULE_DIR / "calibrated_parameters.json"



DEFAULT_B = 1.0
DEFAULT_R = 0.40


def calibrate_parameters(
    average_weekly_workload: float,
    average_weekly_rest: float,
    b: float = DEFAULT_B,
    r: float = DEFAULT_R,
) -> dict[str, float]:

    values = (
        average_weekly_workload,
        average_weekly_rest,
        b,
        r,
    )

    if not all(math.isfinite(value) for value in values):
        raise ValueError("All calibration inputs must be finite.")

    if average_weekly_workload <= 0:
        raise ValueError("Average weekly workload must be positive.")

    if average_weekly_rest < 0:
        raise ValueError("Average weekly rest cannot be negative.")

    if b <= 0 or r < 0:
        raise ValueError("Invalid assignment or recovery coefficient.")

    target_equilibrium = average_weekly_workload

    a = 1.0 - (
        b * average_weekly_workload
        - r * average_weekly_rest
    ) / target_equilibrium

    if not 0 < a < 1:
        raise ValueError(
            f"Calibration produced a={a:.10f}; "
            "the model requires 0 < a < 1."
        )

    return {
        "a": a,
        "b": b,
        "r": r,
        "target_equilibrium": target_equilibrium,
        "average_weekly_workload": average_weekly_workload,
        "average_weekly_rest": average_weekly_rest,
    }


def calibrate_from_summary_csv(
    path: Path = SUMMARY_PATH,
    b: float = DEFAULT_B,
    r: float = DEFAULT_R,
) -> dict[str, float]:

    with path.open(encoding="utf-8-sig", newline="") as source:
        rows = list(csv.DictReader(source))

    if len(rows) != 1:
        raise ValueError(
            f"{path} must contain exactly one calibration summary row."
        )

    try:
        workload = float(rows[0]["average_weekly_workload"])
        rest = float(rows[0]["average_weekly_rest"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(
            f"{path} does not contain valid calibration inputs."
        ) from error

    return calibrate_parameters(
        average_weekly_workload=workload,
        average_weekly_rest=rest,
        b=b,
        r=r,
    )


def update_fatigue(
    previous_fatigue: float,
    assignments: float,
    rest_days: float,
    parameters: Mapping[str, Any],
) -> float:

    try:
        a = float(parameters["a"])
        b = float(parameters["b"])
        r = float(parameters["r"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Invalid fatigue parameters.") from error

    values = (
        previous_fatigue,
        assignments,
        rest_days,
        a,
        b,
        r,
    )

    if not all(math.isfinite(float(value)) for value in values):
        raise ValueError("Recurrence inputs must be finite.")

    if assignments < 0 or rest_days < 0:
        raise ValueError("Assignments and rest days cannot be negative.")

    if not 0 < a < 1:
        raise ValueError("a must satisfy 0 < a < 1.")

    if b <= 0 or r < 0:
        raise ValueError("Invalid assignment or recovery coefficient.")

    return (
        a * previous_fatigue
        + b * assignments
        - r * rest_days
    )

def write_calibrated_parameters(
    parameters: Mapping[str, float],
    output_path: Path = OUTPUT_PATH,
) -> Path:

    required_keys = (
        "a",
        "b",
        "r",
        "target_equilibrium",
        "average_weekly_workload",
        "average_weekly_rest",
    )

    try:
        output_data = {
            key: float(parameters[key])
            for key in required_keys
        }
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(
            "Cannot save parameters: one or more required values are missing."
        ) from error


    if not all(math.isfinite(value) for value in output_data.values()):
        raise ValueError("Cannot save non-finite parameter values.")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as output:
        json.dump(output_data, output, indent=4)
        output.write("\n")


    return output_path


def main() -> None:
    parameters = calibrate_from_summary_csv()

    output_path = write_calibrated_parameters(parameters)

    print("[M4-B] Calibration completed successfully.")
    print()

    print("Calibrated parameters:")
    for name, value in parameters.items():
        print(f"  {name}: {value:.10f}")

    print()
    print(f"[M4-B] Results saved to: {output_path}")




if __name__ == "__main__":
    main()
