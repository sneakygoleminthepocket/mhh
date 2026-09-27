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
