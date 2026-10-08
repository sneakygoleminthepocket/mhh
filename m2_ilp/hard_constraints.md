# 2.4 Hard Constraints

Let $I$ be the CBCT invigilator set, $S$ the sessions with positive CBCT
demand, and $x_{ij}\in\{0,1\}$ the assignment variable from Task 2.2.
The definitions of $q_j$, $b_{ij}$ and $o_{jk}$ follow Task 2.1.
These constraints are mandatory: no objective weight can permit a violation.

## Capacity

$$
\sum_{i\in I}x_{ij}=q_j \qquad \forall j\in S.
$$

Every session receives exactly its required number of invigilators.
Here, $q_j$ counts CBCT demand only; secretary and council-chair rows do not
create CBCT positions. Equality is the team's modeling choice, consistent
with the Module 1 logic-to-LP bridge: it prevents both understaffing and
unnecessary extra assignments.

## Availability

$$
x_{ij}\leq 1-b_{ij} \qquad \forall i\in I,\ j\in S.
$$

If $b_{ij}=1$, the invigilator is unavailable and $x_{ij}=0$.
If $b_{ij}=0$, the binary domain already imposes $x_{ij}\leq1$, so the
implementation only adds constraints for busy pairs.
This is the linear translation of $\mathrm{Busy}(i,j)\Rightarrow
\neg\mathrm{Assign}(i,j)$.

Availability is an input, not inferred by declaring existing CBCT assignments
busy. Any simulated availability must use the committed team seed and
disclose the simulation rule. The agreed Task 2.1/2.6 handoff does not yet
specify the availability source; it does not contain a busy-list field.
Until that integration is settled, the current solver generates its own
seeded busy list with probability 0.03 per invigilator-session pair.

The current solver also treats a retained secretary/council-chair assignment
as unavailability for CBCT duty in that session and in every overlapping
session. This is a team modeling choice implemented by `sanitize_busy_tuples`.
Such fixed duties are not additional CBCT assignment variables.

## No double-booking

$$
x_{ij}+x_{ik}\leq1
\qquad \forall i\in I,\ \{j,k\}\subseteq S\text{ with }o_{jk}=1.
$$

An invigilator cannot take both sessions of any overlapping pair.
The Module 1 clause $\neg\mathrm{Assign}(i,j)\lor
\neg\mathrm{Assign}(i,k)$ becomes
$(1-x_{ij})+(1-x_{ik})\geq1$, giving the inequality above.

Two sessions overlap exactly when they have the same date and
$u_j<v_k$ and $u_k<v_j$. A session ending exactly when another starts is
not overlapping under this interval convention. Travel time is not included.

## Implementation and input contract

The Task 2.4 block in `solve_invigilator_assignment` in `solver.py` already
adds all three families to the OR-Tools CP-SAT model. The formulas are linear
binary constraints even though this
implementation uses CP-SAT rather than a continuous LP solver.

Under the agreed division of work, Task 2.6 cleans and normalizes the data
and supplies the seeded preference generator. Task 2.1 extracts the CBCT
sets, capacities and overlaps and assembles the single parameter dictionary
returned by `build_parameters()`, also exported as `parameters_result.json`.
Task 2.7 must consume that dictionary instead of the old
`structured_output.csv` interface. Preferences use string labels `CS1`
(prefers Campus 1), `CS2` (prefers Campus 2), and `BOTH` (no campus preference).
They affect Task 2.3's soft objective, not the hard constraints below.

| Mathematical input | Agreed Task 2.1 dictionary field |
| --- | --- |
| $I$ | `sets.invigilators` |
| $S$ | `sets.sessions` |
| $q_j$ | `parameters.capacity[j]` |
| $o_{jk}=1$ | Pairs listed in `parameters.overlap_pairs` |
| $b_{ij}$ | Availability source still to be agreed; not exported yet |

The following names describe the current solver's internal representation,
not the field layout of the new parameter dictionary:

| Mathematical input | Solver input |
| --- | --- |
| $I$ | `invigilator_list`: unique string IDs of CBCT invigilators |
| $S$ and $q_j$ | `active_shifts`: string session IDs with positive integer `capacity` |
| $b_{ij}=1$ | `effective_busy`: busy pairs after incorporating fixed duties |
| $o_{jk}=1$ | `overlap_pairs`: pairs of overlapping session IDs |
| $x_{ij}$ | `x[i, j]`: a Boolean variable for every pair in $I\times S$ |

Busy and overlap entries outside the active model are ignored; this allows
the same inputs to be used for a subset of sessions. Fixed-duty overlaps
must still be supplied even when the fixed-duty session has no CBCT demand.

Capacity, availability and no double-booking are required by the assignment.
The fatigue threshold $K$, campus preferences and late-shift penalties belong
to Task 2.3 and remain soft; they are not additional hard constraints here.

Task 2.4's mathematical formulation is settled under the input contract above.
Real-data validation depends on Task 2.7 adopting the agreed Task 2.1 inputs
and on agreement about the availability source and retained fixed duties.
This document does not certify the current
preprocessing output or a full-data schedule.
