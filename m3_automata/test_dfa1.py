"""Tests for DFA1 (requirement 3.1): run from repository root.

    python -m unittest discover -s m3_automata -p 'test_dfa1.py' -v

Only Python's standard library is needed.
"""

from __future__ import annotations

import itertools
import json
import unittest
from pathlib import Path

try:
    from m3_automata.dfa1 import accepts, load_dfa, validate_dfa
except ModuleNotFoundError:
    # Also allow: python m3_automata/test_dfa1.py
    from dfa1 import accepts, load_dfa, validate_dfa

HERE = Path(__file__).resolve().parent


def independent_rule(word: str) -> bool:
    """Oracle independent of the DFA transitions: reject any 3-day work run."""
    return not any(
        all(day in "MAN" for day in word[index:index + 3])
        for index in range(len(word) - 2)
    )


class DFA1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dfa = load_dfa()
        cls.cases = json.loads(
            (HERE / "dfa1_test_cases.json").read_text(encoding="utf-8")
        )["cases"]

    def test_json_is_complete_dfa(self) -> None:
        validate_dfa(self.dfa)
        self.assertEqual(set(self.dfa["alphabet"]), set("MAN-"))
        self.assertEqual(len(self.dfa["states"]), 4)

    def test_handpicked_acceptance_and_rejection(self) -> None:
        for case in self.cases:
            with self.subTest(case=case["name"]):
                self.assertEqual(
                    accepts(self.dfa, case["string"]), case["expected"]
                )

    def test_all_strings_up_to_length_six(self) -> None:
        # 1+4+16+64+256+1024+4096 = 5461 different schedules.
        for length in range(7):
            for letters in itertools.product(self.dfa["alphabet"], repeat=length):
                word = "".join(letters)
                self.assertEqual(accepts(self.dfa, word), independent_rule(word), word)

    def test_real_baseline_schedules(self) -> None:
        baseline_path = HERE / "schedule_encoding.json"
        baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
        self.assertEqual(set(baseline["alphabet"]), set(self.dfa["alphabet"]))
        self.assertGreater(len(baseline["schedules"]), 0)
        horizon = len(baseline["dates"])
        for invigilator, word in baseline["schedules"].items():
            with self.subTest(invigilator=invigilator):
                self.assertEqual(len(word), horizon)
                self.assertEqual(accepts(self.dfa, word), independent_rule(word))

    def test_invalid_shift_symbol_fails_loudly(self) -> None:
        with self.assertRaises(ValueError):
            accepts(self.dfa, "M?-")


if __name__ == "__main__":
    unittest.main()
