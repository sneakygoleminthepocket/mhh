#!/usr/bin/env python3
"""
run_all.py  -  THE single entry point for the CO2011 SEM261 assignment.

Grading runs exactly:  python run_all.py --seed $(cat data/seed.txt)
It must reproduce EVERY number in your report from a clean clone, with no manual steps.
Fill in each stage to call your module code; keep the CLI and the stage order stable.

This skeleton ships in the course template repository ("Use this template", not a fork).
"""
import argparse, sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True, help="from data/seed.txt")
    ap.add_argument("--dfa", help="Optional M3 DFA JSON override; default: minimize all three component DFAs")
    ap.add_argument("--time-limit", type=int, default=120, help="M3 time limit per solve in seconds")
    ap.add_argument("--stage", default="all",
                    choices=["all", "m1", "m2", "m3", "m4", "m5"])
    a = ap.parse_args()

    if a.stage in ("all", "m1"):
        from m1_logic.sat_check import main as m1_main
        m1_main(a.seed)
    if a.stage in ("all", "m2"):
        from m2_ilp.solver import main as m2_solver
        from m2_ilp.performance_analysis import main as m2_analysis
        m2_solver(a.seed)
        m2_analysis()
    if a.stage in ("all", "m3"):
        from m3_automata.compare_m2 import main as m3_compare
        m3_compare(a.seed, a.dfa, a.time_limit)

        #the bounded balance DFA
        from m3_automata.bounded_balance_dfa import (
            build_bounded_balance_dfa,
            accepts,
        )

        c = 2
        balance_dfa = build_bounded_balance_dfa(c)

        print("\n=== 3.4A: Bounded Balance DFA ===")
        print(f"Bound: c = {c}")
        print(f"Number of states: {len(balance_dfa['states'])}")

        for schedule in ["MMAA", "MMMAAA"]:
            result = "ACCEPT" if accepts(balance_dfa, schedule) else "REJECT"
            print(f"{schedule}: {result}")

    if a.stage in ("all", "m4"):
        from m4_dynamics.prepare_data import main as m4_prepare_data
        from m4_dynamics.recurrence import main as m4_recurrence
        from m4_dynamics.fixed_point import main as m4_fixed_point
        from m4_dynamics.simulation import main as m4_simulation
        from m4_dynamics.stability import run_stability_analysis
        from m4_dynamics.fairness import main as m4_fairness


        m4_prepare_data()
        m4_recurrence()
        m4_fixed_point()
        run_stability_analysis(make_plots=True)
        m4_simulation()
        m4_fairness()


    if a.stage in ("all", "m5"):
        pass  # TODO: (optional) precompute artifacts the Streamlit app loads
    print(f"[run_all] seed={a.seed} stage={a.stage}: fill in each stage.")

if __name__ == "__main__":
    main()
