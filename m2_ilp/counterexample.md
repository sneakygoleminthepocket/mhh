# Requirement 2.10 — Wrong capacity model on a real data slice

## Plausible mistake

In scheduling, *capacity* often means a maximum number of people allowed. A modeler might therefore write an **at-most** constraint for the required CBCT staff count:

\[
\sum_{i\in I} x_{ij} \le q_j \qquad \text{(wrong model)}.
\]

But in our assignment, `q_j` is the **required number** of CBCT invigilators, not a ceiling. The correct rule from Task 2.4 is:

\[
\sum_{i\in I} x_{ij} = q_j \qquad \text{(correct model)}.
\]

The wrong model looks reasonable if `q_j` is misread as a maximum, yet it admits understaffed exam sessions.

## Slice extracted from `data/processed_data.csv`

The checker reads the actual CBCT rows (`Roles` ending in `_CBCT`) for session **`20260518_5`**:

| Field | Value from dataset |
| --- | --- |
| Date | 2026-05-18 |
| Campus | Campus 1 |
| Time | 18:15–20:45 |
| Required CBCT staff (`q_j`) | 2 |
| Recorded CBCT staff | CB001, CB002 |

No invented sessions or staff are used. The checker also reads `data/seed.txt` and recreates the team's 20% seeded busy scenario for **all** 73 CBCT staff and 54 active sessions before checking the slice. Both CB001 and CB002 are available in this scenario. This scenario is the one used by our successful solver run; the actual dataset itself does not provide an observed busy matrix.

## Invalid schedule the wrong model admits

Assign only CB001 to this session:

| Invigilator | Assignment `x` |
| --- | ---: |
| CB001 | **1** |
| CB002 | **0** |

The wrong constraint accepts this schedule because \(1+0\le 2\). Availability is satisfied because CB001 is not busy in the seeded scenario. The no-overlap rule is vacuously satisfied because the slice has one session.

However, the original exact-capacity requirement is violated:

\[
\underbrace{x_{\mathrm{CB001},j}+x_{\mathrm{CB002},j}}_{1+0=1}\ne q_j=2.
\]

This schedule leaves **one required CBCT position unfilled** and is therefore invalid. We have changed only the capacity constraint in the example, not the rest of the scheduling logic.

## Reproducible verification

From the repository root:

```bash
python m2_ilp/counterexample.py
```

The script enumerates the four binary assignments of CB001 and CB002 for this real session. It finds **four schedules** accepted by the wrong at-most model and **one** accepted by the correct exact-capacity model. The one-person schedule is accepted only by the wrong model. The resulting JSON file is regenerated deterministically from the committed dataset and team seed.

This is a **real-data slice demonstration**, not a claim that the production `solver.py` currently has this bug. The production model correctly uses capacity equality. Other sessions and their constraints are outside this intentionally small slice.
