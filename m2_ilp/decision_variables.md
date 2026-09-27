## 2.2 Decision Variables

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
