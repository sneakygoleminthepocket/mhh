# Weekly checkpoints (one dated entry per week)
## week-01 (7-13 Sep)
- Progress: introduced predicates and FOL formula for hard rules; preprocessed the anonymized dataset to extract a slice of data used for the toy instance; encoded the CNF for the toy instance with both SAT and UNSAT cases.
- Per member: 
    - 2550010 Lê Xuân Hoàng Bách: written down the predicates and FOL formula for the hard rules.
    - 2550060 Nguyễn Ngọc Minh Hoàng: preprocessed and extracted data slice used for the toy instance.
    - 2550229 Lê Huỳnh Thuận: encoded CNF for the toy instance with SAT case.
    - 2550059 Nguyễn Minh Hoàng: encoded CNF for the toy instance with UNSAT case and merged with SAT case into a single sat_check.py file.

## week-02 (14-20 Sep)
- Progress: finished up req 1.3 for LP bridge; mainly focused on reviewing and changing, fixing code to match the latest info from the assignment forum, preparing for next module.
- Per member: 
    - 2550010 Lê Xuân Hoàng Bách: reviewed and proposed changes to code.
    - 2550060 Nguyễn Ngọc Minh Hoàng: reviewed code and proposed changes.
    - 2550229 Lê Huỳnh Thuận: reviewed and proposed changes/fixes to existing code.
    - 2550059 Nguyễn Minh Hoàng: reviewed code and suggested changes to be made.
    - 2550250 Trần Đức Vinh: wrote down rules to translate logic into LP constraints in markdown; encoded CNF of toy instance into LP constraints in Python.

## week-03 (21-27 Sep)
- Progress: defined the types and meanings for the variables; defined soft constraints as well as the objective function.
- Per member: 
    - 2550010 Lê Xuân Hoàng Bách: defined soft constraints and objective function.
    - 2550229 Lê Huỳnh Thuận: defined types and meanings of decision variables.
    - 2550060 Nguyễn Ngọc Minh Hoàng: added `data_process.py` as a standalone version for the data preprocessing task.


## week-04 (28 Sep - 4 Oct)
- Progress: extracted data, parameters and generated necessary synthetic data; built a prototype for the solver and will update if received new info from the forum.
- Per member: 
    - 2550010 Lê Xuân Hoàng Bách: reviewed code and pull requests.
    - 2550060 Nguyễn Ngọc Minh Hoàng: Python script for data processing and generating synthetic preferences.
    - 2550059 Nguyễn Minh Hoàng: prototype for the solver; reviewed code and pull requests.
    - 2550250 Trần Đức Vinh: extracted sets and parameters of the problem.


## week-05 (5-11 Oct)
- Progress: measured performance, compared against the baseline schedule; provided counter-example; generating output files and finishing up the module. 
- Per member: 
    - 2550010 Lê Xuân Hoàng Bách: reviewed code and pull requests.
    - 2550229 Lê Huỳnh Thuận: introduced counter-example (wrong model).
    - 2550060 Nguyễn Ngọc Minh Hoàng: provided performance measurement and baseline comparison; output deliverables.
    - 2550059 Nguyễn Minh Hoàng: update solver; tuning and verifying solution.
    - 2550250 Trần Đức Vinh: reviewed module work.


## week-06 (12-18 Oct)
- Centralized midterm exam week, no classes, non-module. Actual tag checkpoint pushed on 25 Oct (coinciding with week 7, or the 6th week with actual module work) due to ambiguity about GitHub checkpoint during this week, not clearly specified in the brief. No actual work during 12-18 Oct since it's non-module midterm exam week.

## week-07 (19-25 Oct)
- Progress: encoded schedule strings; defined DFA temporal rule 2.
- Per member:
    - 2550010 Lê Xuân Hoàng Bách: DFA temporal rule 2 and some simple test cases.
    - 2550060 Nguyễn Ngọc Minh Hoàng: encoded baseline schedule strings.


## week-08 (26 Oct-1 Nov)
- Progress: defined DFA temporal rule 1 and 3; DFA product, minimization and Myhill–Nerode justification.
- Per member:
    - 2550010 Lê Xuân Hoàng Bách: DFA temporal rule 3 with some test cases.
    - 2550060 Nguyễn Ngọc Minh Hoàng: product minimization; pre-/post-minimization state counts and Myhill–Nerode justification.
    - 2550059 Nguyễn Minh Hoàng: product of 3 DFAs.
    - 2550229 Lê Huỳnh Thuận: DFA temporal rule 1 and test cases.


## week-09 (02 - 08 Nov)
- Progress: test script for DFA 2 and 3; show bounded M/A count difference is regular; construct counter DFA with states −c…c and trap; proved exact #M = #A is non-regular by intersecting with M*A* and using the pumping lemma; stated the ILP implication; encoded minimized DFA acceptance in ILP, integrated with M2, re-solved, and compare.
- Per member:
    - 2550010 Lê Xuân Hoàng Bách: test script for DFA 2, 3; pull requests review.
    - 2550060 Nguyễn Ngọc Minh Hoàng: PRs reviewed.
    - 2550059 Nguyễn Minh Hoàng: audit PRs.
    - 2550229 Lê Huỳnh Thuận: bounded M/A count proof; non regular #M = #A proof and ILP implication.
    - 2550250 Trần Đức Vinh: encoded minimized DFA acceptance in ILP; integrate with M2, re-solve and comparison.


## week-10 (09-15 Nov)
- Progress: prepared data inputs for recurrence; recurrence equation and parameters calibration.
- Per member:
    - 2550010 Lê Xuân Hoàng Bách: recurrence and parameter calibration.
    - 2550250 Trần Đức Vinh: prepared, extracted data inputs from schedule dataset for recurrence and simulation.


## week-11 (16-22 Nov)
- Progress: fixed point derivation and interpretation; building blocks for stability and fairness analysis; simulated and numerically verified the equilibrium.
- Per member:
    - 2550010 Lê Xuân Hoàng Bách: derived fixed point and equilibrium interpretation.
    - 2550060 Nguyễn Ngọc Minh Hoàng: demo for stability analysis.
    - 2550059 Nguyễn Minh Hoàng: prototype for fairness metrics evaluation.
    - 2550229 Lê Huỳnh Thuận: recurrence simulation and numerical verification of fixed point.


## week-12 (23-29 Nov)
- Progress: tested and verified equilibrium stability; related back to fairness metric evaluation; completed deliverable files and integration into run_all.py pipeline.
- Per member:
    - 2550010 Lê Xuân Hoàng Bách: reviewed, checked and merged pull requests.
    - 2550060 Nguyễn Ngọc Minh Hoàng: stability analysis and verification.
    - 2550059 Nguyễn Minh Hoàng: fairness metric evaluation.
    - 2550229 Lê Huỳnh Thuận: simulation deliverable output files and pipeline integration.
