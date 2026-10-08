# 2.1 Sets and Parameters

This section defines the input sets and parameters used by the ILP model. A
parameter is a fixed input to the model; it is not chosen by the solver.

## Sets

| Symbol | Meaning | Current size |
| --- | --- | ---: |
| $I$ | Set of invigilators with a `*_CBCT` role | 73 |
| $S$ | Set of exam sessions with positive CBCT demand | 54 |
| $C$ | Set of campuses recorded in the data | Campus 1 and Campus 2 |

The current processed data contains 716 baseline CBCT assignments. Secretary
and council-chair roles are excluded because this model assigns invigilators.

## Parameters extracted from the real data

| Symbol | Type | Meaning | Source |
| --- | --- | --- | --- |
| $q_j$ | Non-negative integer | Number of invigilators required by session $j$ | Number of `*_CBCT` rows for session $j$ |
| $d_j$ | Date | Date of session $j$ | `Date` |
| $u_j$ | Time | Start time of session $j$ | `Start time` |
| $v_j$ | Time | End time of session $j$ | `End time` |
| $C_j$ | Subset of $C$ | Campuses recorded for session $j$ | `Campus` |
| $o_{jk}$ | Binary | 1 if sessions $j$ and $k$ overlap; 0 otherwise | Derived from dates and time intervals |
| $s_i^0$ | Non-negative integer | Baseline workload of invigilator $i$ | Number of baseline CBCT assignments for $i$ |

Two sessions overlap when they occur on the same date and their time intervals
intersect:

$$
o_{jk}=1 \iff d_j=d_k \text{ and } u_j<v_k \text{ and } u_k<v_j.
$$

The observed session capacities range from 1 to 33 invigilators. The baseline
mean workload is 9.81 sessions per invigilator and the median is 10.

## Missing or simulated parameters

| Symbol | Type | Meaning | Construction |
| --- | --- | --- | --- |
| $b_{ij}$ | Binary | 1 if invigilator $i$ is unavailable for session $j$ | Seeded rule shared with Module 1 |
| $p_i$ | $\{\mathrm{BOTH},\mathrm{CS1},\mathrm{CS2}\}$ | Location preference of invigilator $i$ | Seeded synthetic data |
| $h_j$ | Binary | 1 if session $j$ is a late shift; 0 otherwise | 1 when $u_j=18{:}15$ |

The preference categories are:

- $p_i=\mathrm{BOTH}$: no campus preference;
- $p_i=\mathrm{CS1}$: prefers Campus 1;
- $p_i=\mathrm{CS2}$: prefers Campus 2.

All simulated values must use the committed team seed:

$$
\text{seed}=2035395110.
$$

## Team-selected parameters

| Symbol | Value or domain | Meaning |
| --- | --- | --- |
| $K$ | 10 | Workload level above which the fatigue penalty starts |
| $w_1$ | Positive number | Weight of the location-preference penalty |
| $w_2$ | Positive number | Weight of the fatigue penalty |
| $w_3$ | Positive number | Weight of the late-shift penalty |

The values of $w_1,w_2,w_3$ are supplied by the tuning stage. They are generated
or selected reproducibly from the team seed and justified by the comparison of
solver results.

## Data-quality note

Some CBCT rows have a missing value in the `Campus` column, and three sessions
contain rows from both Campus 1 and Campus 2. Therefore, the extractor stores a
list $C_j$ instead of silently forcing one campus onto each session. This keeps
missing and multi-campus information visible for preprocessing and for the
location-preference calculation.

## Reproducible extraction

The sets and parameters above are extracted by `m2_ilp/parameters.py`. Running

```bash
python m2_ilp/parameters.py
```

reads `data/processed_data.csv` and `data/seed.txt`, then generates
`m2_ilp/parameters_result.json`. The script does not modify the processed CSV.

### Interface between Tasks 2.6, 2.1, and 2.7

Task 2.6 owns CSV cleaning and the preference generator
`synthetic_fabricator(seed, invigilators)` in `data_process.py`. Task 2.1
extracts the CBCT sets and derived parameters, then calls that generator with
sorted, unique CBCT IDs and the committed seed. It checks that the returned
dictionary contains exactly these IDs, reuses Task 2.6's `_normalize_preference`
to convert the current numeric output (`0 -> BOTH`, `1 -> CS1`, `2 -> CS2`),
and validates the labels. The conversion also accepts `BOTH`, `CS1`, `CS2`
directly. Task 2.1 does not independently generate preferences.

The agreed handoff is the dictionary returned by `build_parameters()` and its
JSON export, `parameters_result.json`. Preferences are stored under
`parameters.location_preference`. Task 2.7 still needs to migrate from
`structured_output.csv` to this interface. Preference labels already match
the solver's `BOTH`/`CS1`/`CS2` convention. Recorded campus names remain
`Campus 1`/`Campus 2`; these need mapping when preparing solver input.
Task 2.6's duplicate parameter extraction in `data_encode()` remains to be
removed by its owner. Multi-campus handling and the availability source also
need agreement before the full solver integration; this interface change does
not resolve them.

