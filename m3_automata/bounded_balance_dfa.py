"""Requirement 3.4A: DFA for prefix-bounded morning/afternoon balance.

For every prefix p of a schedule, enforce |#M(p) - #A(p)| <= c.
N and '-' leave the difference unchanged. The trap state is permanent.

Example from repository root:
    python -m m3_automata.bounded_balance_dfa --c 2 --schedule MMMAAA
    python -m m3_automata.bounded_balance_dfa --c 2 --schedule MMAA
    python -m m3_automata.bounded_balance_dfa --c 2 --write-json m3_automata/bounded_balance_c2.json

This is the *additional fairness construction* for requirement 3.4A; it is
not a replacement for any of the three team DFAs in requirement 3.1.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ALPHABET = ["M", "A", "N", "-"]
TRAP = "trap"


def state_name(difference: int) -> str:
    """Represent the current morning-minus-afternoon difference."""
    return f"d_{difference}"


def build_bounded_balance_dfa(c: int) -> dict[str, Any]:
    """Create a complete DFA for the prefix bound |#M - #A| <= c.

    c is a nonnegative integer. All non-trap states are accepting.
    Output conforms to the team's shared transition-table JSON schema.
    """
    if isinstance(c, bool) or not isinstance(c, int) or c < 0:
        raise ValueError("c must be a nonnegative integer")

    differences = range(-c, c + 1)
    states = [state_name(d) for d in differences] + [TRAP]
    transitions: dict[str, dict[str, str]] = {}

    for d in differences:
        current = state_name(d)
        transitions[current] = {
            "M": state_name(d + 1) if d < c else TRAP,
            "A": state_name(d - 1) if d > -c else TRAP,
            "N": current,
            "-": current,
        }

    transitions[TRAP] = {symbol: TRAP for symbol in ALPHABET}
    return {
        "states": states,
        "alphabet": list(ALPHABET),
        "start": state_name(0),
        "accepting": [state_name(d) for d in differences],
        "transitions": transitions,
    }


def accepts(dfa: dict[str, Any], schedule: str) -> bool:
    """Run the DFA on one daily schedule; reject unknown symbols."""
    state = dfa["start"]
    alphabet = set(dfa["alphabet"])
    for index, symbol in enumerate(schedule):
        if symbol not in alphabet:
            raise ValueError(f"Invalid shift symbol {symbol!r} at index {index}")
        state = dfa["transitions"][state][symbol]
    return state in dfa["accepting"]


def main() -> None:
    parser = argparse.ArgumentParser(description="3.4A: bounded M/A difference DFA")
    parser.add_argument("--c", type=int, default=2, help="Bound (example default: 2)")
    parser.add_argument("--schedule", help="Schedule to check over M, A, N, -")
    parser.add_argument("--write-json", type=Path, help="Optional DFA JSON output path")
    args = parser.parse_args()

    dfa = build_bounded_balance_dfa(args.c)
    if args.write_json is not None:
        args.write_json.parent.mkdir(parents=True, exist_ok=True)
        args.write_json.write_text(json.dumps(dfa, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote DFA with {len(dfa['states'])} states to {args.write_json}")

    if args.schedule is not None:
        print("ACCEPT" if accepts(dfa, args.schedule) else "REJECT")
    elif args.write_json is None:
        print(f"Bound c={args.c}; total states={len(dfa['states'])}")
        print("Pass --schedule TEXT to check a schedule, or --write-json PATH to export.")


if __name__ == "__main__":
    main()
