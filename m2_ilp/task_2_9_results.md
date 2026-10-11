# Task 2.9 — Performance results

| Run setting | Value |
| --- | ---: |
| Seed | 2035395110 |
| Solver status | OPTIMAL |
| Solver | OR-Tools CP-SAT 9.10.4067 |
| Time limit per attempt | 120 s |
| Relative gap limit | 2.0% |
| Search workers | 8 |
| Soft weights (location, fatigue, late) | 0.93, 1.14, 1.36 |
| End-to-end runtime | 0.9943 s |
| Schedule validation | passed |

The model has 73 invigilators and 54 sessions,
with **4,089 variables** (3,942
assignment variables). Its variable count grows as $O(nm)$. The constraint
count is $3n+m+B+nO$, or $O(n+m+B+nO)$, where $B$ is the number of busy pairs
and $O$ is the number of overlapping session pairs. General binary optimization is
NP-hard; the measured runtime is specific to this seeded instance and
environment.

| Workload statistic (CBCT assignments per invigilator) | Baseline | ILP |
| --- | ---: | ---: |
| Invigilators | 73 | 73 |
| Total assignments | 716 | 716 |
| Minimum | 2 | 3 |
| Maximum | 16 | 10 |
| Mean | 9.81 | 9.81 |
| Median | 10.00 | 10.00 |
| Population standard deviation | 2.34 | 1.14 |

The ILP reduced the maximum workload by **6 assignments (37.5%)**. The schedule was validated against capacity, availability, and
overlap constraints. Location-preference violations: 0;
fatigue excess: 0; late assignments:
25.
