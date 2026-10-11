# Requirement 2.10 — A plausible wrong model and a concrete counterexample

## Deliberately incorrect choice
A possible mistake is assuming that the availability constraint is already enough to prevent scheduling conflicts. Since each invigilator is checked for availability in every session, we might think the overlap constraint is unnecessary. However, being available for two sessions individually doesn't mean the invigilator can attend both when their times overlap.

Remove the **no-double-booking constraint** from the binary assignment model while retaining all other hard constraints. The original rule from Task 2.4 is

$$
 x_{ij}+x_{ik}\le 1 \quad \text{for each invigilator }i\text{ and overlapping sessions }j,k.
$$

The wrong model retains binary variables $x_{ij}\in\{0,1\}$, exact CBCT capacity $\sum_i x_{ij}=q_j$, and availability $x_{ij}=0$ whenever $b_{ij}=1$, but **omits** the inequality above.

## Constructed toy instance (not a claim about the real dataset)

Two distinct sessions take place on **1 June 2026** at overlapping times. Each requires one CBCT invigilator.

| Session ID | Campus | Time | CBCT demand |
| --- | --- | --- | ---: |
| `TOY_A` | Campus 1 | 09:30–12:00 | 1 |
| `TOY_B` | Campus 2 | 10:00–12:30 | 1 |

There are two invigilators, `CB001` and `CB002`. `CB002` is unavailable for both sessions, while `CB001` is available for both. The times intersect from 10:00 to 12:00.

## Concrete schedule permitted by the wrong model

| Invigilator | `TOY_A` | `TOY_B` |
| --- | ---: | ---: |
| `CB001` | **1** | **1** |
| `CB002` | 0 | 0 |

This satisfies both *retained* hard-constraint families:

- **Capacity:** $x_{\mathrm{CB001},A}+x_{\mathrm{CB002},A}=1$ and $x_{\mathrm{CB001},B}+x_{\mathrm{CB002},B}=1$.
- **Availability:** $x_{\mathrm{CB002},A}=x_{\mathrm{CB002},B}=0$.

But it violates the *omitted* no-overlap rule:

$$
\underbrace{x_{\mathrm{CB001},A}}_{1}+
\underbrace{x_{\mathrm{CB001},B}}_{1}=2>1.
$$

Thus `CB001` is assigned to two campuses at the same time. The wrong model admits a schedule that cannot be performed. Restoring the overlap rule makes this particular toy instance **infeasible**, because `CB002` is unavailable and `CB001` cannot cover both overlapping sessions. The correct response is to report infeasibility, not silently double-book someone.

## Reproducible check

From the repository root, run:

```bash
python m2_ilp/counterexample.py
```

The script enumerates all $2^{2\times 2}=16$ possible binary assignment vectors and checks capacity and availability first, then compares feasibility **without** and **with** the overlap constraint. It produces `m2_ilp/counterexample_result.json` deterministically, with no random choices and no solver dependency.

**Verified result:** One feasible schedule under the wrong model; zero feasible schedules under the correct model. The wrong schedule satisfies capacity and availability but fails no-double-booking (`2 > 1`).

**Scope:** This is an explicit toy demonstration for Task 2.10, not an observed violation in the real dataset or a claim that the production solver omits the rule. The production `solver.py` already includes the overlap constraint. On the provided processed dataset, no two *distinct* CBCT session IDs overlap; a constructed instance is used so the modeling error is observable.
