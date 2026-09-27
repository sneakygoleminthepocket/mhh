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
- Each invigilator's location is simulated via the team's seed, similar to $\text{Busy}(i,j)$ in Module 1. We generate a category called $\text{pref\_code}(i)$, which is a function that randomly maps each invigilator $i$ to an integer in $\{0, 1, 2\}$ via
  the team's seed, where
  0 = balanced (no preference), 1 = prefers CS1, 2 = prefers CS2.

- The truth value for the predicate $\text{Prefer}(i, c)$ can be determined as follows:

  - $\text{Prefer}(i, c) := (\text{pref\_code}(i) = 1 \land c = \text{Campus 1}) \lor (\text{pref\_code}(i) = 2 \land c = \text{Campus 2})$ 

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

