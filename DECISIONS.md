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