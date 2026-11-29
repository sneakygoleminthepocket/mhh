# Design decisions (your own words)
Record, per module, WHY you chose each objective, constraint, DFA, and dynamical direction, and what you rejected.

# Logic to LP Bridge

Let $I$ be the set of invigilators and $S$ the set of exam sessions. For each $i\in I$ and $j\in S$, let $x_{ij}\in\{0,1\}$, where $x_{ij}=1$ if and only if $\text{Assign}(i,j)$ is true. Let $k_j=\text{cap}(j)$ and $n=|I|$. The values $b_{ij}$ and $o_{jk}$ are fixed binary parameters representing $\text{Busy}(i,j)$ and $\text{Overlap}(j,k)$.

# Clause to linear rule

A positive assignment literal maps to $x_{ij}$; a negated assignment literal maps to $1-x_{ij}$. Therefore, every disjunctive clause $\ell_1\lor\cdots\lor\ell_m$ maps to

$$
\sum_{r=1}^{m}v(\ell_r)\ge1,
\qquad
v(\text{Assign}(i,j))=x_{ij},\quad
v(\neg\text{Assign}(i,j))=1-x_{ij}.
$$

The equivalence holds because the assignment variables are binary.

# Hard-rule bridge

| Rule | CNF clause | Linear form | Module 2 constraint |
| --- | --- | --- | --- |
| Availability | $\neg\text{Busy}(i,j)\lor\neg\text{Assign}(i,j)$ | $b_{ij}+x_{ij}\le1$ | $x_{ij}=0$ when $b_{ij}=1$ |
| No double-booking, $j\ne k$ | $\neg\text{Overlap}(j,k)\lor\neg\text{Assign}(i,j)\lor\neg\text{Assign}(i,k)$ | $o_{jk}+x_{ij}+x_{ik}\le2$ | $x_{ij}+x_{ik}\le1$ when $o_{jk}=1$ |
| At least $k_j$ assigned | $\bigvee_{i\in T}\text{Assign}(i,j)$ for every $T\subseteq I$ with $\lvert T\rvert=n-k_j+1$ | $\sum_{i\in T}x_{ij}\ge1$ for every such $T$ | $\sum_{i\in I}x_{ij}\ge k_j$ |
| At most $k_j$ assigned | $\bigvee_{i\in U}\neg\text{Assign}(i,j)$ for every $U\subseteq I$ with $\lvert U\rvert=k_j+1$ | $\sum_{i\in U}x_{ij}\le k_j$ for every such $U$ | $\sum_{i\in I}x_{ij}\le k_j$ |
| Exact capacity | Both capacity clause families | Both capacity inequality families | $\sum_{i\in I}x_{ij}=k_j$ |

Capacity is a cardinality / pseudo-Boolean constraint. For $0<k_j<n$, its pure-CNF form uses $\binom{n}{n-k_j+1}$ at-least clauses and $\binom{n}{k_j+1}$ at-most clauses, while the ILP form uses one equality. If $k_j=0$, all assignment literals for session $j$ are false; if $k_j>n$, the instance is infeasible.

The hard constraints above are passed to Module 2. $\text{AtCampus}(j,c)$ and $\text{Prefer}(i,c)$ describe location data and preferences, not hard feasibility clauses in the current SAT encoding.

## SAT/UNSAT test design:
- Normal SAT case: `busy_probability = 0.03`
  - We use low busy probability because we want only small amount of (invigilator, shift) pairs become Busy.
  - When less invigilators are blocked, each shift still has enough available people to satisfy capacity.
  - For example, if one shift need 5 invigilators and there are 8 possible invigilators, with low busy probability maybe only 1 person is Busy, so there are still 7 available people. Because 7 >= 5, the solver can still find assignment and return SAT.
  - We know low probability does not always guarantee SAT, but with our fixed seed, this case is used as normal SAT test case.

- UNSAT stress case: `busy_probability = 0.60`
  - We use high busy probability on purpose so many (invigilator, shift) pairs become Busy.
  - This can make available invigilators smaller than required capacity.
  - For example, if one shift need 5 invigilators and there are 8 possible invigilators, if 5 of them become Busy, only 3 invigilators are available. Because 3 < 5, the capacity cannot be satisfied, so solver return UNSAT.
  - We use this case mainly to test if solver can detect UNSAT and generate unsat core.
  - This probability is only for stress testing, not mean the real busy rate is 60%.



## Module 2 — Decision Variables 

Let $I$ be the set of invigilators and $S$ the set of exam sessions.

### 1. Assignment variable

For every invigilator $i \in I$ and exam session $j \in S$:

$$
x_{ij} \in \{0,1\}
$$

where:

- $x_{ij}=1$ if invigilator $i$ is assigned to exam session $j$.
- $x_{ij}=0$ otherwise.

This is the primary **binary decision variable** of the ILP model.

---

### 2. Workload quantity

For each invigilator $i \in I$, define:

$$
s_i = \sum_{j \in S} x_{ij}
$$

where $s_i$ is the total number of exam sessions assigned to invigilator $i$.

Because $s_i$ is the sum of binary assignment variables, it is a **non-negative integer quantity**:

$$
s_i \in \mathbb{Z}_{\geq 0}
$$

$s_i$ is a **derived integer quantity**, not an independent decision variable: once the assignment variables $x_{ij}$ are fixed, the value of $s_i$ is determined. In implementation, it may therefore be represented directly by the sum above rather than declared as a separate solver variable.

---

### 3. Maximum-workload fairness variable

Define:

$$
t \geq 0
$$

with the fairness bound:

$$
t \geq s_i
\qquad
\forall i \in I
$$

The variable $t$ represents an upper bound on every invigilator's workload. Since the objective minimizes $t$, its optimal value is driven to the maximum workload among all invigilators:

$$
t = \max_{i \in I} s_i
$$

We model $t$ as a **non-negative continuous auxiliary variable**. Since each $s_i$ is integer-valued and the objective minimizes $t$, its optimal value matches the maximum workload among the invigilators.

---

### 4. Fatigue excess variable

For each invigilator $i \in I$, define the auxiliary variable:

$$
e_i \geq 0
$$

subject to:

$$
e_i \geq s_i - K
$$

where $K=10$ is the team's selected fatigue limit.

The variable $e_i$ measures the amount by which invigilator $i$ exceeds the fatigue limit. When $s_i \leq K$, $e_i$ can remain $0$; when $s_i > K$, it must be at least $s_i-K$.

We model $e_i$ as a **non-negative continuous auxiliary variable**. Because the fatigue penalty is minimized with a positive weight, $e_i$ is driven to the smallest feasible value satisfying $e_i \geq s_i-K$:

$$
e_i = \max(0, s_i-K)
$$

---

### Variable type summary

| Symbol | Type | Meaning |
| --- | --- | --- |
| $x_{ij}$ | Binary | $1$ if invigilator $i$ is assigned to session $j$; $0$ otherwise |
| $s_i$ | Derived non-negative integer quantity | Total number of sessions assigned to invigilator $i$; not an independent decision variable |
| $t$ | Non-negative continuous auxiliary variable (modeling choice) | Maximum-workload fairness surrogate |
| $e_i$ | Non-negative continuous auxiliary variable (modeling choice) | Excess workload above the fatigue limit $K$ |


# Soft constraints

## Fatigue limit
- We set the fatigue limit as $K = 10$. This is the rounded average workload across the orignal 
  baseline after filtering out non-invigilator roles (73 invigilators, 54 sessions with capacity > 0, mean 9.81 sessions/person, median 10). In that baseline, only about 38% (28 out of 73) of invigilators were assigned past that limit, so we think that $K = 10$ is a pretty reasonable threshold since it's not too low that the majority would exceed it, nor is it too high that nobody can possibly exceed it. 

- Linearization: for each invigilator $i$, an auxiliary variable $e_{i} \geq 0$
  represents their excess load. $e_{i} \geq s_{i} - K$ (where $s_{i} = \sum_{j \in S} x_{ij}$ is the total number of sessions assigned to $i$) forces
  $e_{i}$ to be at least the amount over the limit when $s_{i} > K$ and lets it sit
  at 0 otherwise.

- Accumulative penalty: $P_{fatigue} = \sum_{i \in I} e_{i}$

## Location preference
- Each invigilator's location is simulated via the team's seed, similar to $\text{Busy}(i,j)$ in Module 1. We generate a category called $\text{pref}(i)$, which is a function that randomly maps each invigilator $i$ to an integer in $\\{0, 1, 2\\}$ via
  the team's seed, where
  0 = balanced (no preference), 1 = prefers CS1, 2 = prefers CS2.

- The truth value for the predicate $\text{Prefer}(i, c)$ can be determined as follows:

  - $\text{Prefer}(i, c) := (\text{pref}(i) = 1 \land c = \text{Campus 1}) \lor (\text{pref}(i) = 2 \land c = \text{Campus 2})$ 

- Each invigilator $i$ falls into only one of these three categories:
    - Prefers CS1: $\text{Prefer}(i, \text{Campus 1}) \land \neg \text{Prefer}(i, \text{Campus 2})$
    - Prefers CS2: $\neg \text{Prefer}(i, \text{Campus 1}) \land \text{Prefer}(i, \text{Campus 2})$
    - No preference:  $\neg \text{Prefer}(i, \text{Campus 1}) \land \neg \text{Prefer}(i, \text{Campus 2})$



- $\text{Violation}(i,j) = 1$ if invigilator $i$ has a preference and
  session $j$'s campus differs from that preference; 0 otherwise. Invigilators with no preference will always get $\text{Violation}(i,j) = 0$ since they can be assiged to any campus with no risk of violating their preference. 

- Accumulative penalty: $P_{location} = \sum_{i \in I} \sum_{j \in S} \text{Violation} (i, j) \times x_{ij} $


## Late shifts

- We have decided to choose late shifts (shift with late working hours) as our third soft constraint. We define a shift as late if its working hours span from 18g15 to 20g45 for two reasons:
  - Realistically, this is usually the time for dinner with family in Vietnam and is also rest time after a long workday so assigning an invigilator to an exam session during these hours is really inconventient for them and probably frustrating too.
  - In the specific context of this problem, this is also the latest shift found in the original dataset so we decided to choose it for convenience.

- We want to discourage assigning invigilators to those late sessions by introducing this as our third soft constraint, meaning it can be violated if needed but will be penalized. 


- $\text{Late}(j) = 1$ if session $j$'s start time is 18g15 (thus ends at 20g45), otherwise 0.
- Accumulative penalty: $P_{late} = \sum_{i \in I} \sum_{j \in S} \text{Late} (j) \times x_{ij}$


## Objective function

- We define our objective function as: $Z = t + w_{1} \times P_{location} + w_{2} \times P_{fatigue} + w_{3} \times P_{late}$ where $w_{1}, w_{2}, w_{3}$ are the weights of location, fatigue and late shift penalty, respectively.

- Weight mapping:
  - $w_{1}$ = weights[0]
  - $w_{2}$ = weights[1] 
  - $w_{3}$ = weights[2]


- In objective function $Z$, the term $t$ is the fairness surrogate defined as the maximum workload of each invigilator: $t \geq \sum_{j \in S} x_{ij} = s_{i} \quad \forall i \in I$. The bottleneck of that constraint is the invigilator currently with the most workload  ($t$ must be at least $\max_{i \in I} s_{i}$) so our goal is to minimize $t$ to redistribute workload from the most heavily burdened invigilators to others. This ensures a balanced and fair distribution of labor among invigilators. The weighted penalties are added to $t$ to penalize the objective function when a soft constraint is violated (when its acummulative penalty increments past 0). This is because we aim to minimize $t$ so when there are penalties, they will act as obstacles to this process by increasing the whole function $Z$, working against the minimization instead. Configuring it this way will make the ILP solver avoid violating those soft constraints and only take this risk when the tradeoff is really worth it.


- Our core problem will look like this:

    - minimize $Z = t + w_{1} \times P_{location} + w_{2} \times P_{fatigue} + w_{3} \times P_{late}$


  subject to:

  - $t \geq s_i, \quad \text{where} \ s_{i} = \sum_{j \in S} x_{ij} \quad \forall i \in I$           (fairness bound)
  - $e_{i} \geq 0, \quad e_{i} \geq s_{i} - K \quad \forall i \in I$              (fatigue linearization)
  - Capacity rule (Module 1)
  - Availability rule (Module 1)
  - Overlap / no-double-booking rule (Module 1)
  - $x_{ij} \in \{0, 1\} \quad \forall i \in I, j \in S$
  - $t \in \mathbb{R}, e_{i} \in \mathbb{R}$

# Module 3 — Schedule encoding and M/A balance

## Task 3.1A: baseline encoding convention

We encode the original baseline assignments from `data/processed_data.csv`,
including CBCT, Secretary (`Thư ký`), and Chair (`Trưởng HĐ`) roles. We do not
use Module 2's optimized schedule for this baseline representation because it
is a reassigned roster rather than the original schedule. Each invigilator has
one symbol for every calendar day from May 18 through June 13, 2026, inclusive
(27 symbols), using only `{M, A, N, -}`. Missing dates and dates without an
included assignment remain in the word; the symbol is `-` only if there is no
included assignment that day.

When multiple shifts occur on one day, the latest category wins (`N > A > M`).
This preserves whether a night shift occurred for temporal DFA rules, while
keeping the required one-symbol-per-day alphabet. It intentionally does not
preserve the number of sessions on a day: for example, a morning-plus-afternoon
day and an afternoon-only day both encode as `A`.

## Using the encoding for Task 3.4

For an encoded word $w$, `symbol_counts[i]["M"]` and
`symbol_counts[i]["A"]` count days whose **final** symbol is `M` or `A`. They
are day-category totals, not counts of all morning or afternoon sessions that
may have occurred before a later shift overwrote the symbol. These totals are
useful for inspecting a schedule's end-of-term balance:

$$
\#M(w)-\#A(w)
$$

The bounded-balance DFA for `|\#M-\#A| \le c` must still read the whole word in
order. It tracks the running difference in states `-c, \ldots, c`, increments
on `M`, decrements on `A`, and leaves the difference unchanged on `N` or `-`.
Any transition outside the bound goes to a rejecting trap state. The final
`symbol_counts` totals alone cannot establish that every prefix stayed within
the bound; different symbol orders can have equal totals but different
intermediate differences. Exact `#M = #A` over arbitrary-length strings is a
separate non-regular condition, as described in the assignment brief.


## Module 4 Modeling Decisions

### 4.1. Selection of Direction B: Vector Fatigue and Fairness

We selected Direction B to model fatigue across the entire invigilator team and examine how evenly it is distributed. Each invigilator has an individual fatigue value that changes according to their assignments and rest days. By analyzing the spread of these values, measured using the maximum–minimum difference or variance, we can evaluate workload fairness over time. Under equal workload and recovery conditions, all invigilators share a common equilibrium, providing a reference for evaluating long-term workload distribution. The model also allows a fatigue threshold to be incorporated as a soft constraint in the scheduling process, connecting the dynamical analysis with the assignment problem.

### 4.2. Choice of Assignment Contribution Coefficient ($b$)

We set $b = 1.0$ so that each assignment contributes one fatigue unit before accounting for retained fatigue and recovery. This provides a simple and interpretable reference scale in which workload is directly represented by the number of assignments. It also allows the modeled equilibrium to be expressed conveniently in relation to the observed average weekly workload. The coefficient is a modeling choice that defines the scale of assignment-related fatigue, rather than a value directly measured from the dataset.

### 4.3. Choice of Recovery Coefficient ($r$)

We set $r = 0.40$ to represent partial recovery from rest days. Under this assumption, each rest day reduces the modeled fatigue input by 0.40 units, allowing recovery to offset part of the workload contribution without assuming that one rest day completely cancels the effect of an assignment. This provides a simple representation of gradual fatigue recovery within the recurrence. Since the dataset does not contain direct measurements of fatigue or recovery, the value is treated as a modeling assumption rather than an experimentally estimated recovery rate. Its suitability is checked through the resulting parameter calibration, which must produce a valid retention coefficient satisfying $0 < a < 1$.

### 4.4. Selection of the Target Equilibrium

We set the target equilibrium to the observed average weekly workload:

$$
F^* = \bar{\ell}
$$

The dataset provides assignment and rest-day records but does not contain direct measurements of individual fatigue, so the actual long-term fatigue level cannot be determined empirically. We therefore use the average weekly workload as a data-based reference for the fatigue scale. Under repeated average workload and recovery conditions, the modeled fatigue level is expected to balance at this reference value. This choice also provides a consistent basis for calibrating the retention coefficient using the baseline workload and rest-day averages.

### 4.5. Calibration of the Retention Coefficient ($a$)

With the target equilibrium defined as $F^* = \bar{\ell}$, the equilibrium condition is:

$$
F^* = aF^* + b\bar{\ell} - r\bar{\rho}
$$

Rearranging gives:

$$
a = 1 - \frac{b\bar{\ell} - r\bar{\rho}}{F^*}
$$

Using the average values calculated from the original baseline dataset:

- Average weekly workload: $\bar{\ell} = 2.731100964$
- Average weekly rest: $\bar{\rho} = 5.323693557$

Together with the selected coefficients $b = 1.0$ and $r = 0.40$, the calibrated retention coefficient is:

$$
a = 1 - \frac{1.0(2.731100964) - 0.40(5.323693557)}{2.731100964}
$$

$$
\boxed{a = 0.7797139142}
$$

The resulting value satisfies $0 < a < 1$, meaning that the model retains part of the previous period's fatigue while allowing its value to be adjusted by subsequent workload and recovery inputs.

The parameters therefore have different origins: $b$ and $r$ are modeling choices, the target equilibrium is defined using the observed average workload, and $a$ is calculated from the calibration condition using the baseline data. These values are model parameters and should not be interpreted as direct physiological measurements of fatigue or recovery.

### 4.6. Equal Input Assumption for the Common Equilibrium

We derive the common equilibrium under the assumption that all invigilators receive equal average weekly workload and rest days:

$$
\ell_{i,n} = \bar{\ell},
\qquad
\rho_{i,n} = \bar{\rho}
$$

This provides an idealized reference scenario in which differences in fatigue inputs are removed, allowing the common equilibrium to be examined. The assumption is used for the theoretical fixed-point derivation rather than as a claim that the actual schedule distributes assignments and rest days equally. Individual equilibrium levels are considered separately when workload and recovery inputs differ.

### 4.7. M4-F Fairness Evaluation Decisions

#### Fixed parameters and 3-role alignment
- We keep the parameters $(a = 0.779714,\ b = 1.0,\ r = 0.40)$ fixed from the baseline calibration when evaluating the Module 2 schedule. We do not re-calibrate on the optimized schedule because we want to compare both schedules on the exact same fatigue scale.
- The baseline `period_inputs.csv` has 769 total assignments across 73 invigilators (including CBCT, Secretary, and Chair), while `m2_ilp/schedule.csv` only contains 716 CBCT assignments. If we compared 716 directly against 769, the optimized schedule would look artificially less tiring just because 53 shifts are missing. So we merge the 53 fixed Secretary and Chair assignments from `data/processed_data.csv` into the M2 schedule so both sides have the same 769 assignments and 73 invigilators.

#### Linear state space ($\mathbb{R}^N$) vs. projection for Gini and Jain's index
- We keep the linear recurrence $F_{i,n+1} = aF_{i,n} + b\ell_{i,n} - r\rho_{i,n}$ unconstrained on $\mathbb{R}^N$ (without clamping negative values to $0$ after each step) so that M4-F matches M4-B, M4-C, and M4-D.
- When an invigilator has very few shifts and many rest days (for example in light periods P1 and P2, or `CB009` with 8 shifts and 22 rest days giving $F_i^* = -0.9415$), their modeled fatigue goes negative. We treat negative values as leftover recovery rather than clamping them to zero inside the loop, because clamping at zero throws away recovery credit in light weeks and pushes the simulated mean higher than $F^*$.
- For `mean`, `min`, `max`, `spread`, `std`, `variance`, and threshold excess, we compute directly on the linear vector in $\mathbb{R}^N$. Only inside `compute_gini` and `compute_jains_index` do we clip values at $0$ ($F_i^+ = \max(0, F_i)$), because Gini and Jain's index are standardly defined only for non-negative values.

#### Weekly-equivalent convergence vs. 4-period raw tiling
- When every invigilator receives constant weekly average inputs $(\bar{\ell}, \bar{\rho})$, the recurrence converges monotonically to $F^* = 2.731101$, and spread shrinks by $a^n$ (variance by $a^{2n}$) at each week.
- When we tile the 4 actual periods (`P1=7, P2=7, P3=7, P4=6`, total 27 days) over 5 cycles (20 steps), the schedule does not settle to a flat line because P1–P4 have different workloads and P4 only has 6 days instead of 7. Under the linear recurrence, the 4-step cycle average approaches $\frac{27}{28}F^* \approx 2.633562$ rather than $F^*$. We report both the constant-input check and the 5-cycle tiled replay so neither view is hidden.

#### Soft threshold choice and fairness tradeoff
- We set the soft fatigue threshold to $F_{\text{thresh}} = 1.25 F^* \approx 3.4139$ equivalent shifts, giving a 25% buffer above the team equilibrium. We use this threshold to count how many invigilators stay under a reasonable workload ceiling rather than treating it as a hard rule.
- Comparing the individual equilibria $F_i^*$, the Module 2 schedule reduces peak fatigue (`13.4169 -> 10.8277`, `-19.30%`), Gini (`0.4319 -> 0.3162`, `-26.79%`), and violators above the threshold (`37 -> 21`), while raising Jain's index (`0.6108 -> 0.7065`).
- In the 5-cycle tiled simulation, however, cumulative excess above `3.4139` increases slightly (`1106.72 -> 1108.07`, `+0.12%`). This happens because Module 2 moves shifts from heavily overloaded people to mid-tier people and spreads shifts across more separate days, which slightly lowers average rest days (raising the linear mean from `2.7311` to `2.9891`). As a result, more people in the middle sit slightly above `3.4139` during peak period P4, even though the worst peak fatigue drops sharply (`21.28 -> 13.97`).