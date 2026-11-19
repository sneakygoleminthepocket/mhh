# Fixed Point Derivation

## 1. Objective

The objective of this section is to derive the equilibrium of the selected vector fatigue model and interpret its meaning for the invigilator team.

The recurrence selected for Direction B is:

$$
F_{i,n+1}=aF_{i,n}+b\ell_{i,n}-r\rho_{i,n}
$$

where:

- $F_{i,n}$ is the modeled fatigue of invigilator $i$ during period $n$.
- $a$ is the fatigue-retention coefficient.
- $b$ is the assignment contribution coefficient.
- $r$ is the recovery contribution per rest day.
- $\ell_{i,n}$ is the number of assignments received by invigilator $i$ during period $n$.
- $\rho_{i,n}$ is the number of rest days for invigilator $i$ during period $n$.

## 2. Equilibrium Assumptions

A common equilibrium is considered under equal workload and recovery conditions across all invigilators. In this theoretical scenario, every invigilator receives the same average weekly workload and rest:

$$
\ell_{i,n}=\bar{\ell}
$$

$$
\rho_{i,n}=\bar{\rho}
$$

The recurrence therefore becomes:

$$
F_{i,n+1}=aF_{i,n}+b\bar{\ell}-r\bar{\rho}
$$

At equilibrium, the fatigue level remains unchanged between successive periods:

$$
F_{i,n+1}=F_{i,n}=F^*
$$

## 3. Fixed-Point Derivation

Substituting the equilibrium condition into the recurrence gives:

$$
F^*=aF^*+b\bar{\ell}-r\bar{\rho}
$$

Rearranging:

$$
F^*-aF^*=b\bar{\ell}-r\bar{\rho}
$$

Factoring out $F^*$:

$$
F^*(1-a)=b\bar{\ell}-r\bar{\rho}
$$

Therefore, for $a\neq 1$, the common fixed point is:

$$
\boxed{F^*=\frac{b\bar{\ell}-r\bar{\rho}}{1-a}}
$$

This expression gives the fatigue level at which the contribution from assignments and recovery balances the fatigue retained from the previous period.

## 4. Numerical Substitution

The calibration inputs obtained from the original baseline dataset by M4-A are:

$$
\bar{\ell}=2.7311009639776764
$$

$$
\bar{\rho}=5.3236935565702685
$$

The calibrated parameters obtained from M4-B are:

$$
a=0.7797139141742523
$$

$$
b=1.0,\qquad r=0.40
$$

Substituting these values into the fixed-point expression:

$$
F^*=
\frac{
1.0(2.7311009639776764)
-
0.40(5.3236935565702685)
}{
1-0.7797139141742523
}
$$

The resulting equilibrium is:

$$
\boxed{F^*\approx 2.731100964}
$$

The calculated fixed point matches the target equilibrium established during M4-B calibration, subject to floating-point precision.

## 5. Interpretation of the Fixed Point

The fixed point represents the modeled fatigue level at which the effects of retained fatigue, assignment workload, and recovery from rest days are balanced. Its value of approximately 2.7311 corresponds to the average weekly workload per invigilator, as defined by the model's calibration.

Under equal workload and rest conditions, all invigilators share this same equilibrium. It provides a common reference for examining how fatigue is distributed across the team and how evenly the workload is allocated.

The equilibrium does not mean that fatigue becomes zero. Instead, it represents a balance between the fatigue carried over from the previous period, the contribution of new assignments, and the recovery associated with rest days.

The value should be interpreted as a modeled reference level rather than a direct measurement of physiological fatigue. The dataset provides assignment and rest-day records but does not contain direct measurements of individual fatigue.

## 6. Individual Equilibria Under Different Inputs

The common equilibrium above applies to the theoretical scenario in which all invigilators receive equal workload and rest inputs.

When individual workload and rest inputs differ but remain constant across periods, the fixed point for invigilator $i$ becomes:

$$
F_i^*=\frac{b\ell_i-r\rho_i}{1-a}
$$

Therefore, differences in either assignments or rest days can produce different individual equilibrium fatigue levels.

This relationship illustrates why workload fairness cannot be evaluated through assignment counts alone. Rest opportunities also affect the resulting fatigue levels.

The common fixed point provides a reference for the equal-input scenario, while the individual fixed points describe the corresponding long-term fatigue levels under different constant workloads and recovery conditions.

## 7. Conclusion

The selected fatigue recurrence has a common fixed point of approximately 2.7311 under equal average weekly workload and rest conditions. This value matches the target equilibrium used in parameter calibration and provides a data-informed reference for the team's modeled fatigue level.

The derivation establishes the equilibrium equation and its numerical value. The stability of this equilibrium and its implications for the convergence of fatigue levels are examined separately in the stability analysis.