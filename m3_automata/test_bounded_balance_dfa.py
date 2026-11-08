"""Tests for requirement 3.4A.

Run from repository root:
    python -m unittest discover -s m3_automata -p 'test_bounded_balance_dfa.py' -v
"""

from __future__ import annotations

import itertools
import json
import unittest
from pathlib import Path

try:
    from m3_automata.bounded_balance_dfa import (
        ALPHABET,
        TRAP,
        accepts,
        build_bounded_balance_dfa,
        state_name,
    )
except ModuleNotFoundError:
    from bounded_balance_dfa import (
        ALPHABET,
        TRAP,
        accepts,
        build_bounded_balance_dfa,
        state_name,
    )

HERE = Path(__file__).resolve().parent


def prefix_rule(schedule: str, c: int) -> bool:
    """Independent rule checker: inspect every prefix's M/A count difference."""
    difference = 0
    for day in schedule:
        if day == "M":
            difference += 1
        elif day == "A":
            difference -= 1
        if abs(difference) > c:
            return False
    return True


class BoundedBalanceTests(unittest.TestCase):
    def test_complete_schema_for_multiple_bounds(self) -> None:
        for c in (0, 1, 2, 3):
            with self.subTest(c=c):
                dfa = build_bounded_balance_dfa(c)
                self.assertEqual(len(dfa["states"]), 2 * c + 2)
                self.assertEqual(set(dfa["alphabet"]), set(ALPHABET))
                self.assertEqual(dfa["start"], state_name(0))
                self.assertEqual(set(dfa["accepting"]), set(dfa["states"]) - {TRAP})
                self.assertEqual(set(dfa["transitions"]), set(dfa["states"]))
                for row in dfa["transitions"].values():
                    self.assertEqual(set(row), set(ALPHABET))
                    self.assertTrue(set(row.values()) <= set(dfa["states"]))

    def test_team_product_dfa_json_schema(self) -> None:
        """Use the team's own validator for compatibility, if available."""
        try:
            from m3_automata.product_dfa import validate_dfa
        except ModuleNotFoundError:
            self.skipTest("Product DFA module not present in this checkout")
        validate_dfa(build_bounded_balance_dfa(2), name="bounded_balance_3.4A")

    def test_handpicked_schedules(self) -> None:
        dfa = build_bounded_balance_dfa(2)
        cases = {
            "": True,
            "N---": True,
            "MMAA": True,
            "AAMM": True,
            "MA-NM": True,
            "MMMAAA": False,  # Final balance is 0; illegal earlier prefix.
            "AAAMMM": False,
            "MN-NMNM": False,  # Third morning despite night/off separators.
            "MMAA-MM": True,
        }
        for word, expected in cases.items():
            with self.subTest(word=word):
                self.assertEqual(accepts(dfa, word), expected)

    def test_trap_is_permanent(self) -> None:
        dfa = build_bounded_balance_dfa(2)
        self.assertEqual(set(dfa["transitions"][TRAP].values()), {TRAP})
        self.assertFalse(accepts(dfa, "MMMAAA---"))

    def test_exhaustively_against_independent_rule(self) -> None:
        # 5,461 words per c, times 4 values = 21,844 schedule checks.
        for c in (0, 1, 2, 3):
            dfa = build_bounded_balance_dfa(c)
            for length in range(7):
                for letters in itertools.product(ALPHABET, repeat=length):
                    word = "".join(letters)
                    self.assertEqual(accepts(dfa, word), prefix_rule(word, c), (c, word))

    def test_actual_baseline_strings_if_present(self) -> None:
        """Validate against 3.1A's real encoded schedules, not fabricated data."""
        path = HERE / "schedule_encoding.json"
        if not path.exists():
            self.skipTest("3.1A schedule_encoding.json not in checkout")
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(set(data["alphabet"]), set(ALPHABET))
        self.assertTrue(data["schedules"])
        for invigilator, word in data["schedules"].items():
            with self.subTest(invigilator=invigilator):
                self.assertEqual(len(word), len(data["dates"]))
                self.assertEqual(accepts(build_bounded_balance_dfa(2), word), prefix_rule(word, 2))

    def test_bad_inputs(self) -> None:
        for bad_c in (-1, 1.5, True, "2"):
            with self.subTest(c=bad_c), self.assertRaises(ValueError):
                build_bounded_balance_dfa(bad_c)
        with self.assertRaises(ValueError):
            accepts(build_bounded_balance_dfa(2), "M?A")


if __name__ == "__main__":
    unittest.main()
