import json
from pathlib import Path

ALPHABET = ["M", "A", "N", "-"]
MAX_WORKDAYS = 5
WINDOW_SIZE = 7
DEAD_STATE = "dead"

OUTPUT_FILE = (
    Path(__file__).resolve().parent
    / "dfa_max_5_workdays_7day_window.json"
)


def make_histories():
    histories = [""]

    for length in range(1, WINDOW_SIZE):
        for number in range(2 ** length):
            histories.append(format(number, f"0{length}b"))

    return histories


def make_state(history):
    if history == "":
        return "q_start"
    return "q_" + history


def make_dfa():
    histories = make_histories()

    states = [make_state(history) for history in histories]
    states.append(DEAD_STATE)

    accepting = [make_state(history) for history in histories]
    transitions = {}

    for history in histories:
        state = make_state(history)
        transitions[state] = {}

        for symbol in ALPHABET:
            bit = "0" if symbol == "-" else "1"
            updated = history + bit

            if len(updated) >= WINDOW_SIZE:
                window = updated[-WINDOW_SIZE:]

                if window.count("1") > MAX_WORKDAYS:
                    transitions[state][symbol] = DEAD_STATE
                    continue

            next_history = updated[-(WINDOW_SIZE - 1):]
            transitions[state][symbol] = make_state(next_history)

    transitions[DEAD_STATE] = {
        symbol: DEAD_STATE for symbol in ALPHABET
    }

    return {
        "states": states,
        "alphabet": ALPHABET,
        "start": make_state(""),
        "accepting": accepting,
        "transitions": transitions
    }


def validate_dfa(dfa):
    states = set(dfa["states"])
    alphabet = set(dfa["alphabet"])

    assert len(states) == 128
    assert dfa["start"] in states
    assert set(dfa["accepting"]).issubset(states)
    assert set(dfa["transitions"]) == states
    assert DEAD_STATE not in dfa["accepting"]

    for state in states:
        row = dfa["transitions"][state]

        assert set(row) == alphabet

        for destination in row.values():
            assert destination in states

    print("DFA validation passed")
    print(f"States: {len(states)}")
    print(f"Accepting states: {len(dfa['accepting'])}")


def main():
    dfa = make_dfa()
    validate_dfa(dfa)

    with OUTPUT_FILE.open("w", encoding="utf-8") as file:
        json.dump(dfa, file, indent=2)
        file.write("\n")

    print(f"Saved DFA to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()