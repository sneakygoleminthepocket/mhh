"""Task 3.3: connect daily assignment symbols to a DFA using binary flow."""

from datetime import date, time, timedelta

from m3_automata.data_encoding import FIRST_DAY, LAST_DAY, _shift_symbol
from m3_automata.product_dfa import validate_dfa


# Thu tu nay khop voi 3.1A: neu lam nhieu ca, ca muon nhat thang.
SYMBOL_VALUE = {"-": 0, "M": 1, "A": 2, "N": 3}
VALUE_SYMBOL = "-MAN"


def calendar_days(first_day=FIRST_DAY, last_day=LAST_DAY):
    """Include rest days between the first and last exam day."""
    if first_day > last_day:
        raise ValueError("First day must not be after last day.")
    days = []
    day = first_day
    while day <= last_day:
        days.append(day.isoformat())
        day += timedelta(days=1)
    return days


def session_symbol(info):
    return _shift_symbol(time.fromisoformat(info["start_time"]))


def add_dfa_flow(model, symbols, dfa, name):
    """One layer per day; a selected edge is a DFA transition for that day."""
    validate_dfa(dfa)
    # Work backwards: discard states that cannot reach acceptance in time.
    allowed = [set() for _ in range(len(symbols) + 1)]
    allowed[-1] = set(dfa["accepting"])
    for day_index in range(len(symbols) - 1, -1, -1):
        allowed[day_index] = {
            state for state in dfa["states"]
            if any(dfa["transitions"][state][a] in allowed[day_index + 1]
                   for a in dfa["alphabet"])
        }
    # Before day 1, all flow is at the start state.
    incoming = {state: int(state == dfa["start"]) for state in dfa["states"]}

    for day_index, daily_symbol in enumerate(symbols):
        next_incoming = {state: [] for state in dfa["states"]}
        symbol_terms = []
        for state_index, state in enumerate(dfa["states"]):
            if state not in allowed[day_index]:
                model.Add(incoming[state] == 0)
                continue
            outgoing = []
            for symbol in dfa["alphabet"]:
                target = dfa["transitions"][state][symbol]
                if target not in allowed[day_index + 1]:
                    continue
                edge = model.NewBoolVar(f"{name}_{day_index}_{state_index}_{symbol}")
                outgoing.append(edge)
                next_incoming[target].append(edge)
                symbol_terms.append(SYMBOL_VALUE[symbol] * edge)

            # Flow conservation: only the current state can choose an edge.
            model.Add(sum(outgoing) == incoming[state])

        # Exactly one edge carries flow; its label must match today's schedule.
        model.Add(daily_symbol == sum(symbol_terms))
        incoming = {state: sum(edges) for state, edges in next_incoming.items()}

    # After the final day, flow must end in an accepting state.
    model.Add(sum(incoming[state] for state in dfa["accepting"]) == 1)


def add_schedule_constraints(model, x, invigilators, shifts, dfa,
                             fixed_role=None, fixed_sessions=None, days=None):
    """Map M2 session choices to daily symbols, then enforce DFA acceptance."""
    validate_dfa(dfa)
    if days is None:
        days = calendar_days()
    if not days or days != calendar_days(date.fromisoformat(days[0]),
                                         date.fromisoformat(days[-1])):
        raise ValueError("DFA days must be consecutive calendar dates.")

    fixed_role = fixed_role or set()
    fixed_sessions = fixed_sessions or {}
    by_day = {day: [] for day in days}
    for session_id, info in shifts.items():
        if info["date"] not in by_day:
            raise ValueError(f"Session outside DFA horizon: {session_id}")
        by_day[info["date"]].append(session_id)

    # Keep fixed Secretary/Chair duties, including sessions with no CBCT demand.
    fixed_values = {}
    for person, session_id in fixed_role:
        if session_id not in fixed_sessions:
            raise ValueError(f"Missing fixed-duty session metadata: {session_id}")
        info = fixed_sessions[session_id]
        if info["date"] not in by_day:
            raise ValueError(f"Fixed duty outside DFA horizon: {session_id}")
        key = (person, info["date"])
        fixed_values[key] = max(fixed_values.get(key, 0),
                                SYMBOL_VALUE[session_symbol(info)])

    # A person with only fixed duties must also satisfy the temporal rule.
    people = sorted(set(invigilators) | {person for person, _ in fixed_role})
    daily_variables = {}
    for person in people:
        daily_variables[person] = []
        for day_index, day in enumerate(days):
            candidates = [fixed_values.get((person, day), 0)]
            for session_id in by_day[day]:
                if (person, session_id) in x:
                    rank = SYMBOL_VALUE[session_symbol(shifts[session_id])]
                    candidates.append(rank * x[person, session_id])

            daily = model.NewIntVar(0, 3, f"daily_{person}_{day_index}")
            # 0 if off; otherwise the latest category among assigned/fixed duties.
            model.AddMaxEquality(daily, candidates)
            daily_variables[person].append(daily)

        add_dfa_flow(model, daily_variables[person], dfa, f"flow_{person}")

    return daily_variables


def encode_assignments(assigned_pairs, invigilators, shifts, fixed_role,
                       fixed_sessions, days):
    """Independent encoding after solving, to check the flow result."""
    people = sorted(set(invigilators) | {person for person, _ in fixed_role})
    values = {person: {day: 0 for day in days} for person in people}
    for pairs, metadata in ((assigned_pairs, shifts), (fixed_role, fixed_sessions)):
        for person, session_id in pairs:
            info = metadata[session_id]
            day = info["date"]
            values[person][day] = max(values[person][day],
                                      SYMBOL_VALUE[session_symbol(info)])
    return {person: "".join(VALUE_SYMBOL[values[person][day]] for day in days)
            for person in people}
