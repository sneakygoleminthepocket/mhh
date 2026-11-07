import argparse
import json
import sys
from pathlib import Path

ALPHABET = {"M", "A", "N", "-"}
REQUIRED_KEYS = {
    "states",
    "alphabet",
    "start",
    "accepting",
    "transitions",
}


def read_json(filename):
    path = Path(filename)

    if not path.is_file():
        raise ValueError(f"File not found: {path}")

    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc


def normalize_string(value, where="schedule"):
    if not isinstance(value, str):
        raise ValueError(f"{where}: schedule must be a string")

    word = "".join(value.split())
    invalid = set(word) - ALPHABET

    if invalid:
        raise ValueError(
            f"{where}: invalid symbols {sorted(invalid)}"
        )

    return word


def validate_dfa(dfa, filename):
    if not isinstance(dfa, dict):
        raise ValueError(f"{filename}: DFA must be a JSON object")

    missing = REQUIRED_KEYS - set(dfa)

    if missing:
        raise ValueError(f"Missing DFA keys: {sorted(missing)}")

    states = dfa["states"]
    alphabet = dfa["alphabet"]
    accepting = dfa["accepting"]
    transitions = dfa["transitions"]

    if not isinstance(states, list) or not states:
        raise ValueError("States must be a non-empty list")

    if not all(isinstance(state, str) for state in states):
        raise ValueError("State names must be strings")

    if len(states) != len(set(states)):
        raise ValueError("Duplicate state names found")

    if (
        not isinstance(alphabet, list)
        or set(alphabet) != ALPHABET
        or len(alphabet) != len(ALPHABET)
    ):
        raise ValueError("Alphabet must contain M, A, N and - exactly once")

    if dfa["start"] not in states:
        raise ValueError("Start state does not exist")

    if not isinstance(accepting, list):
        raise ValueError("Accepting states must be a list")

    if not set(accepting).issubset(set(states)):
        raise ValueError("An accepting state does not exist")

    if not isinstance(transitions, dict):
        raise ValueError("Transitions must be a JSON object")

    if set(transitions) != set(states):
        raise ValueError("Every state must have a transition row")

    for state in states:
        row = transitions[state]

        if not isinstance(row, dict) or set(row) != set(alphabet):
            raise ValueError(
                f"State {state} does not have all required transitions"
            )

        for destination in row.values():
            if destination not in states:
                raise ValueError(
                    f"Unknown destination state: {destination}"
                )

    print(
        f"DFA structure: valid "
        f"({len(states)} states, {len(alphabet)} symbols)"
    )

    return dfa


def dfa_accepts(dfa, word):
    state = dfa["start"]

    for symbol in word:
        state = dfa["transitions"][state][symbol]

    return state in dfa["accepting"], state


def check_night_rest(word):
    for index, symbol in enumerate(word):
        if symbol != "N":
            continue

        if index == len(word) - 1:
            return False, f"N on day {index + 1} has no following rest day"

        if word[index + 1] != "-":
            return (
                False,
                f"N on day {index + 1} is followed by "
                f"{word[index + 1]!r}",
            )

    return True, "night-rest rule satisfied"


def check_rolling_workdays(word, maximum=5, window=7):
    if window <= 0:
        raise ValueError("Window size must be positive")

    if not 0 <= maximum < window:
        raise ValueError(
            "Maximum workdays must be at least 0 and less than window size"
        )

    for start in range(len(word) - window + 1):
        segment = word[start:start + window]
        workdays = sum(symbol != "-" for symbol in segment)

        if workdays > maximum:
            return (
                False,
                f"days {start + 1}-{start + window} contain "
                f"{workdays} working days",
            )

    return True, f"all complete {window}-day windows satisfy the rule"


def check_rule(word, rule, maximum, window):
    if rule == "night_rest":
        return check_night_rest(word)

    if rule == "rolling_workdays":
        return check_rolling_workdays(word, maximum, window)

    return None


def infer_rule(filename):
    name = Path(filename).name.lower()

    if "night" in name or "rest" in name:
        return "night_rest"

    if any(word in name for word in ("workday", "window", "max_5")):
        return "rolling_workdays"

    return "none"


def parse_expected(value, where):
    if isinstance(value, bool):
        return value

    if isinstance(value, str):
        value = value.strip().lower()

        if value in {"accept", "accepted", "true", "yes", "1"}:
            return True

        if value in {"reject", "rejected", "false", "no", "0"}:
            return False

    raise ValueError(
        f"{where}: expected must be accept/reject or true/false"
    )


def load_test_cases(filename):
    raw = read_json(filename)

    if isinstance(raw, dict):
        cases = raw.get("cases")
    elif isinstance(raw, list):
        cases = raw
    else:
        cases = None

    if not isinstance(cases, list):
        raise ValueError(
            f"{filename}: expected a list or an object containing 'cases'"
        )

    result = []

    for index, item in enumerate(cases, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"{filename}: case {index} must be an object")

        name = item.get("name", f"case_{index}")
        word = item.get("string", item.get("schedule", item.get("word")))

        if word is None or "expected" not in item:
            raise ValueError(
                f"{filename}: case {index} needs string and expected"
            )

        result.append({
            "name": str(name),
            "string": normalize_string(word, f"{filename}, case {index}"),
            "expected": parse_expected(
                item["expected"], f"{filename}, case {index}"
            ),
        })

    return result


def load_baseline_strings(filename):
    raw = read_json(filename)
    declared_days = None

    if isinstance(raw, dict):
        if isinstance(raw.get("days"), int):
            declared_days = raw["days"]
        elif isinstance(raw.get("dates"), list):
            declared_days = len(raw["dates"])

        container = raw.get(
            "schedules",
            raw.get("strings", raw.get("schedule_strings")),
        )

        if isinstance(container, dict):
            schedules = [
                (
                    str(identity),
                    normalize_string(value, f"{filename}, {identity}"),
                )
                for identity, value in container.items()
            ]
            return schedules, declared_days

        if isinstance(container, list):
            raw = container
        elif container is not None:
            raise ValueError(
                f"{filename}: schedules must be an object or list"
            )
        else:
            metadata = {
                "alphabet",
                "symbol_legend",
                "multiple_shift_policy",
                "assignment_source",
                "role_scope",
                "dates",
                "days",
                "start_date",
                "end_date",
                "symbol_counts",
                "description",
                "notes",
            }

            schedules = {
                key: value
                for key, value in raw.items()
                if key not in metadata
            }

            if schedules and all(
                isinstance(value, str) for value in schedules.values()
            ):
                return [
                    (
                        str(identity),
                        normalize_string(value, f"{filename}, {identity}"),
                    )
                    for identity, value in schedules.items()
                ], declared_days

            raise ValueError(
                f"{filename}: could not find schedule strings"
            )

    if isinstance(raw, list):
        schedules = []

        for index, item in enumerate(raw, start=1):
            if isinstance(item, str):
                schedules.append((
                    f"schedule_{index}",
                    normalize_string(item, f"{filename}, item {index}"),
                ))
            elif isinstance(item, dict):
                identity = item.get(
                    "invigilator_id",
                    item.get("id", item.get("name", f"schedule_{index}")),
                )

                word = item.get(
                    "string",
                    item.get(
                        "schedule",
                        item.get("encoded_string", item.get("word")),
                    ),
                )

                if word is None:
                    raise ValueError(
                        f"{filename}: item {index} has no schedule string"
                    )

                schedules.append((
                    str(identity),
                    normalize_string(word, f"{filename}, {identity}"),
                ))
            else:
                raise ValueError(
                    f"{filename}: item {index} has an unsupported format"
                )

        return schedules, declared_days

    raise ValueError(f"{filename}: unsupported JSON format")


def test_cases(dfa, cases, rule, maximum, window):
    failures = 0

    print("\n=== Handwritten test cases ===")

    if not cases:
        print("No handwritten cases supplied.")
        return failures

    for case in cases:
        word = case["string"]
        expected = case["expected"]
        actual, final_state = dfa_accepts(dfa, word)

        passed = actual == expected
        independent = check_rule(word, rule, maximum, window)
        note = ""

        if independent is not None:
            valid, explanation = independent

            if valid != expected:
                passed = False
                note = f" | Expected result conflicts with rule: {explanation}"

            if valid != actual:
                passed = False
                note += f" | DFA/rule mismatch: {explanation}"

        status = "PASS" if passed else "FAIL"

        print(
            f"{status}: {case['name']}: {word!r}, "
            f"expected={'ACCEPT' if expected else 'REJECT'}, "
            f"actual={'ACCEPT' if actual else 'REJECT'}, "
            f"final_state={final_state}{note}"
        )

        if not passed:
            failures += 1

    return failures


def test_baseline(
    dfa,
    filename,
    rule,
    maximum,
    window,
    expected_length,
    verbose,
):
    schedules, declared_days = load_baseline_strings(filename)

    if not schedules:
        raise ValueError(f"{filename}: no schedule strings found")

    if expected_length is None:
        expected_length = declared_days

    accepted = 0
    rejected = 0
    failures = 0
    invalid_lengths = 0
    rejected_ids = []

    print(f"\n=== Baseline schedule strings: {filename} ===")

    for identity, word in schedules:
        actual, final_state = dfa_accepts(dfa, word)

        if actual:
            accepted += 1
        else:
            rejected += 1
            rejected_ids.append(identity)

        if expected_length is not None and len(word) != expected_length:
            invalid_lengths += 1
            failures += 1
            print(
                f"FAIL: {identity}: length={len(word)}, "
                f"expected={expected_length}"
            )

        independent = check_rule(word, rule, maximum, window)

        if independent is not None:
            valid, explanation = independent

            if valid != actual:
                failures += 1
                print(
                    f"FAIL: {identity}: DFA says "
                    f"{'ACCEPT' if actual else 'REJECT'}, but rule checker "
                    f"says {'ACCEPT' if valid else 'REJECT'}: {explanation}"
                )

        if verbose:
            print(
                f"{identity}: "
                f"{'ACCEPT' if actual else 'REJECT'}, "
                f"length={len(word)}, final_state={final_state}"
            )

    print(f"\nSchedules tested: {len(schedules)}")
    print(f"Accepted: {accepted}")
    print(f"Rejected: {rejected}")

    if expected_length is not None:
        print(f"Expected length: {expected_length}")
        print(f"Incorrect lengths: {invalid_lengths}")

    if rejected_ids:
        print("Rejected schedule IDs:", ", ".join(rejected_ids))

    return failures


def main():
    parser = argparse.ArgumentParser(
        description="Test a DFA using handwritten and baseline strings"
    )

    parser.add_argument("--dfa", required=True)
    parser.add_argument("--cases", action="append", default=[])
    parser.add_argument("--strings", action="append", default=[])
    parser.add_argument(
        "--manual",
        nargs=2,
        action="append",
        default=[],
        metavar=("STRING", "EXPECTED"),
    )
    parser.add_argument(
        "--rule",
        choices=("auto", "night_rest", "rolling_workdays", "none"),
        default="auto",
    )
    parser.add_argument("--max-workdays", type=int, default=5)
    parser.add_argument("--window", type=int, default=7)
    parser.add_argument("--expected-length", type=int)
    parser.add_argument("--verbose", action="store_true")

    args = parser.parse_args()

    try:
        dfa = validate_dfa(read_json(args.dfa), args.dfa)

        rule = infer_rule(args.dfa) if args.rule == "auto" else args.rule

        if not args.cases and not args.strings and not args.manual:
            raise ValueError(
                "Provide at least one of --cases, --strings, or --manual"
            )

        if args.expected_length is not None and args.expected_length < 0:
            raise ValueError("--expected-length cannot be negative")

        if rule == "rolling_workdays":
            if args.window <= 0:
                raise ValueError("--window must be positive")

            if not 0 <= args.max_workdays < args.window:
                raise ValueError(
                    "--max-workdays must be at least 0 and less than --window"
                )

        print(f"DFA file: {args.dfa}")
        print(f"Rule checker: {rule}")

        cases = []

        for filename in args.cases:
            cases.extend(load_test_cases(filename))

        for index, (word, expected) in enumerate(args.manual, start=1):
            cases.append({
                "name": f"manual_{index}",
                "string": normalize_string(word, f"manual case {index}"),
                "expected": parse_expected(expected, f"manual case {index}"),
            })

        failures = test_cases(
            dfa, cases, rule, args.max_workdays, args.window
        )

        for filename in args.strings:
            failures += test_baseline(
                dfa,
                filename,
                rule,
                args.max_workdays,
                args.window,
                args.expected_length,
                args.verbose,
            )

        print("\n================================")

        if failures:
            print(f"RESULT: FAIL ({failures} test/check failure(s))")
            return 1

        print("RESULT: PASS (no test/check failures)")
        return 0

    except (ValueError, OSError, TypeError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())