# Weekly meeting minutes
## 2026-09-09 (week-01)
- Attendance: All present.
- Decisions: Introduced the workflow and some important notes from the assignment brief and forum.
- Task split for the coming week (who does what across all four modules):

    - Lê Xuân Hoàng Bách: Introduce predicates and write hard constraints as FOL formula.
    - Nguyễn Ngọc Minh Hoàng: Preprocess the dataset and extract a small slice of data for the toy instance.
    - Lê Huỳnh Thuận: Solve the SAT case and provide a model.
    - Nguyễn Minh Hoàng: Solve the UNSAT case and provide a minimal UNSAT core.
    - Trần Đức Vinh: Translate each clause in CNF form into (in)equalities.

## 2026-09-16 (week-02)
- Attendance: All present.
- Decisions: Keep reviewing and adjusting code, updating to match emerging requirements from assignment forum.
- Task split for the coming week (who does what across all four modules):

    - Lê Xuân Hoàng Bách: Review and improve core code for module 1.
    - Nguyễn Ngọc Minh Hoàng: Review and improve core code for module 1.
    - Lê Huỳnh Thuận: Review and improve core code for module 1.
    - Nguyễn Minh Hoàng: Review and improve core code for module 1.
    - Trần Đức Vinh: Encode LP linear constraints in Python.

## 2026-09-23 (week-03)
- Attendance: All present.
- Decisions: Chosen a custom third soft constraint, fatigue limit and set up objective function.
- Task split for the coming week (who does what across all four modules):

    - Lê Xuân Hoàng Bách: declare the chosen objective function; define soft constraints.
    - Nguyễn Ngọc Minh Hoàng: data preprocessing and generating synthetic preferences; performance and baseline comparison.
    - Lê Huỳnh Thuận: declare the types and meaning of variables; provide the counter-example (wrong model).
    - Nguyễn Minh Hoàng: implement in an ILP solver and tuning.
    - Trần Đức Vinh: extract sets and parameters; declare hard constraints.


## 2026-09-30 (week-04)
- Attendance: All present.
- Decisions: Continue working on the module; updating latest info from the forum and incorporate into current work.
- Task split for the coming week (who does what across all four modules):

    - Lê Xuân Hoàng Bách: audit and review code/pull requests.
    - Nguyễn Ngọc Minh Hoàng: data preprocessing and generating synthetic preferences; performance and baseline comparison.
    - Lê Huỳnh Thuận: review pull requests; provide the counter-example (wrong model).
    - Nguyễn Minh Hoàng: implement in an ILP solver and tuning.
    - Trần Đức Vinh: extract sets and parameters; hard constraints for solver.



## 2026-10-07 (week-05)
- Attendance: All present.
- Decisions: Reviewing and finishing up the module; updating latest info from the forum and incorporate into current work.
- Task split for the coming week (who does what across all four modules):

    - Lê Xuân Hoàng Bách: audit and review code/pull requests.
    - Nguyễn Ngọc Minh Hoàng: review code; performance and baseline comparison.
    - Lê Huỳnh Thuận: review pull requests; provide the counter-example (wrong model).
    - Nguyễn Minh Hoàng: review code; tune the solver if needed.
    - Trần Đức Vinh: review code.

  
## 2026-10-12 - 2026-10-18 (week-06)
- Centralized midterm exam week, no classes, non-module, no meeting.

## 2026-10-21 (week-07)
- Attendance: All present.
- Decisions: Split tasks, standardize DFA representations and verify to ensure compatibility during integration.
- Task split for the coming week (who does what across all four modules):

    - Lê Xuân Hoàng Bách: define temporal rule 2 and 3, implement DFA; test and verify strings and transitions.
    - Nguyễn Ngọc Minh Hoàng: encode schedule strings; minimize product DFA; report pre-/post-minimization state counts and Myhill–Nerode justification
    - Lê Huỳnh Thuận: define temporal rule 1 and build DFA, transition table and acceptance/rejection tests; show bounded M/A count difference is regular; construct counter DFA with states −c…c and trap; Prove exact #M = #A is non-regular by intersecting with M*A* and using the pumping lemma; state the ILP implication.
    - Nguyễn Minh Hoàng: build the intersection/product of all three DFAs and calculate the product state count.
    - Trần Đức Vinh: encode minimized DFA acceptance in ILP (or automaton constraint); integrate with M2, re-solve, and compare.

## 2026-10-27 (week-08)
- Attendance: All present.
- Decisions: finishing temporal rules to combine into product then minimize.
- Task split for the coming week (who does what across all four modules):

    - Lê Xuân Hoàng Bách: define temporal rule 3, implement DFA; test and verify strings and transitions.
    - Nguyễn Ngọc Minh Hoàng: minimize product DFA; report pre-/post-minimization state counts and Myhill–Nerode justification
    - Lê Huỳnh Thuận: define temporal rule 1 and build DFA, transition table and acceptance/rejection tests; show bounded M/A count difference is regular; construct counter DFA with states −c…c and trap; Prove exact #M = #A is non-regular by intersecting with M*A* and using the pumping lemma; state the ILP implication.
    - Nguyễn Minh Hoàng: build the product of all three DFAs and calculate the product state count.
    - Trần Đức Vinh: encode minimized DFA acceptance in ILP (or automaton constraint); integrate with M2, re-solve, and compare.


## 2026-11-04 (week-09)
- Attendance: All present.
- Decisions: finishing the module; standardizing the output files.
- Task split for the coming week (who does what across all four modules):

    - Lê Xuân Hoàng Bách: script for testing DFA rule 2 and 3; review module work.
    - Nguyễn Ngọc Minh Hoàng: review pull requests.
    - Lê Huỳnh Thuận: show bounded M/A count difference is regular; construct counter DFA with states −c…c and trap; Prove exact #M = #A is non-regular by intersecting with M*A* and using the pumping lemma; state the ILP implication.
    - Nguyễn Minh Hoàng: review code, pull requests.
    - Trần Đức Vinh: encode minimized DFA acceptance in ILP (or automaton constraint); integrate with M2, re-solve, and compare.


## 2026-11-11 (week-10)
- Attendance: All present.
- Decisions: Chose direction B for dynamical system.
- Task split for the coming week (who does what across all four modules):

    - Lê Xuân Hoàng Bách: define the state and recurrence; parameter calibration; solve p* = f(p*) analytically and interpret the equilibrium for the chosen model.
    - Nguyễn Ngọc Minh Hoàng: classify equilibrium stability mathematically and test perturbations where appropriate.
    - Lê Huỳnh Thuận: iterate recurrence in Python; plot trajectories and numerically verify the fixed point.
    - Nguyễn Minh Hoàng: relate long-run behavior to workload fairness; compute spread/other justified metrics and prepare plots.
    - Trần Đức Vinh: prepare time-indexed workload/availability inputs from real data; justify any simulation or tiling.


## 2026-11-18 (week-11)
- Attendance: All present.
- Decisions: continue working on the fixed point, simulation and justification.
- Task split for the coming week (who does what across all four modules):

    - Lê Xuân Hoàng Bách: solve p* = f(p*) analytically and interpret the equilibrium for the chosen model.
    - Nguyễn Ngọc Minh Hoàng: classify equilibrium stability mathematically and test perturbations where appropriate.
    - Lê Huỳnh Thuận: iterate recurrence in Python; plot trajectories and numerically verify the fixed point.
    - Nguyễn Minh Hoàng: relate long-run behavior to workload fairness; compute spread/other justified metrics and prepare plots.
    - Trần Đức Vinh: support with simulation if needed, review pull requests.


## 2026-11-25 (week-12)
- Attendance: All present.
- Decisions: classify fixed point stability; relate to fairness and finishing up the module.
- Task split for the coming week (who does what across all four modules):

    - Lê Xuân Hoàng Bách: review module work and pull requests.
    - Nguyễn Ngọc Minh Hoàng: classify equilibrium stability mathematically and test perturbations where appropriate.
    - Lê Huỳnh Thuận: review and merge pull requests.
    - Nguyễn Minh Hoàng: relate long-run behavior to workload fairness; compute spread/other justified metrics and prepare plots.
    - Trần Đức Vinh: review codebase and deliverables.
