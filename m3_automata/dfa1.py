"""DFA1 runner for the rule: no more than 2 consecutive working days.

Load the JSON rather than hard-coding transitions. The runner is reusable by
Module 3's later product-DFA construction and isolated acceptance checks.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEFAULT_DFA = Path(__file__).with_name("dfa_1.json")


def load_dfa(path: Path = DEFAULT_DFA) -> dict[str, Any]:
    """Read a transition-table DFA from disk."""
    with path.open(encoding="utf-8") as source:
        return json.load(source)


def validate_dfa(dfa: dict[str, Any]) -> None:
    """Reject incomplete or inconsistent transition-table definitions."""
    states = dfa["states"]
    alphabet = dfa["alphabet"]
    state_set = set(states)
    symbol_set = set(alphabet)
    assert len(state_set) == len(states) and states, "States must be unique and nonempty"
    assert len(symbol_set) == len(alphabet) and alphabet, "Alphabet must be unique and nonempty"
    assert dfa["start"] in state_set, "Start state is unknown"
    assert set(dfa["accepting"]) <= state_set, "Unknown accepting state"
    assert set(dfa["transitions"]) == state_set, "Missing or extra state rows"
    for state, row in dfa["transitions"].items():
        assert set(row) == symbol_set, f"Incomplete transition row for {state}"
        assert set(row.values()) <= state_set, f"Unknown target state from {state}"


def accepts(dfa: dict[str, Any], word: str) -> bool:
    """Run a deterministic automaton; invalid schedule symbols raise ValueError."""
    state = dfa["start"]
    alphabet = set(dfa["alphabet"])
    for position, symbol in enumerate(word):
        if symbol not in alphabet:
            raise ValueError(f"Invalid symbol {symbol!r} at position {position}")
        state = dfa["transitions"][state][symbol]
    return state in dfa["accepting"]


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Check a shift schedule with DFA1")
    parser.add_argument("schedule", help="Daily string over M, A, N, -")
    args = parser.parse_args()
    automaton = load_dfa()
    validate_dfa(automaton)
    print("ACCEPT" if accepts(automaton, args.schedule) else "REJECT")
