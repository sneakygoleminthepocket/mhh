from __future__ import annotations
import json
import math

from pathlib import Path
from typing import Any, Mapping



MODULE_DIR = Path(__file__).resolve().parent

PARAMETERS_PATH = MODULE_DIR / "calibrated_parameters.json"
OUTPUT_PATH = MODULE_DIR / "fixed_point.json"




def calculate_fixed_point(
    parameters: Mapping[str, Any],
) -> float:

    try:
        a = float(parameters["a"])
        b = float(parameters["b"])
        r = float(parameters["r"])
        workload = float(parameters["average_weekly_workload"])
        rest = float(parameters["average_weekly_rest"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("Missing or invalid calibration parameters.") from error

    values = (a, b, r, workload, rest)

    if not all(math.isfinite(value) for value in values):
        raise ValueError("All parameters must be finite.")

    if not 0 < a < 1:
        raise ValueError("The calibrated coefficient a must satisfy 0 < a < 1.")

    if b <= 0 or r < 0:
        raise ValueError("Invalid assignment or recovery coefficient.")

    if workload <= 0 or rest < 0:
        raise ValueError("Invalid average workload or rest input.")

    return (b * workload - r * rest) / (1.0 - a)


def build_fixed_point_result(
    parameters: Mapping[str, Any],
) -> dict[str, Any]:

    fixed_point = calculate_fixed_point(parameters)
    target = float(parameters["target_equilibrium"])

    if not math.isfinite(target):
        raise ValueError("Target equilibrium must be finite.")

    difference = abs(fixed_point - target)

    return {
        "a": float(parameters["a"]),
        "b": float(parameters["b"]),
        "r": float(parameters["r"]),
        "average_weekly_workload": float(
            parameters["average_weekly_workload"]
        ),
        "average_weekly_rest": float(
            parameters["average_weekly_rest"]
        ),
        "fixed_point": fixed_point,
        "target_equilibrium": target,
        "absolute_difference": difference,
        "matches_target": math.isclose(
            fixed_point,
            target,
            rel_tol=1e-9,
            abs_tol=1e-9,
        ),
    }


def main() -> None:
    if not PARAMETERS_PATH.exists():
        raise FileNotFoundError(
            f"Missing {PARAMETERS_PATH}. Run M4-B calibration first."
        )

    try:
        with PARAMETERS_PATH.open(encoding="utf-8") as source:
            parameters = json.load(source)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"{PARAMETERS_PATH} is not valid JSON."
        ) from error


    if not isinstance(parameters, dict):
        raise ValueError("The calibration JSON must contain an object.")


    result = build_fixed_point_result(parameters)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT_PATH.open("w", encoding="utf-8") as output:
        json.dump(result, output, indent=4)
        output.write("\n")

    print("[M4-C] Fixed-point calculation completed.")
    print()

    print(f"Calculated fixed point: {result['fixed_point']:.10f}")
    print(f"Target equilibrium:     {result['target_equilibrium']:.10f}")
    print(f"Absolute difference:    {result['absolute_difference']:.12f}")
    print(f"Matches target:         {result['matches_target']}")
    print()

    print(f"[M4-C] Results saved to: {OUTPUT_PATH}")



if __name__ == "__main__":
    main()
