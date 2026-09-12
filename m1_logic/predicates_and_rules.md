# Predicates 

Let $I$ be the set of invigilators, $S$ be the set of exam sessions, $C$ be the set of campuses and $Z^{+}$ be the set of positive integers.




- Assign($i$, $j$): Invigilator $i \in I$  is assigned to exam session $j \in S$.
- Busy($i$, $j$): Invigilator $i \in I$ is busy, unavailable for exam session $j \in S$.
- Overlap($j$, $k$): Exam sessions $j \in S$ and $k \in S$ overlap in time. 
- AtCampus($j$, $c$): Exam session $j \in S$ is held at campus $c \in C$.
- Prefer($i$, $c$): Invigilator $i \in I$ prefers exam sessions that are held at campus $c \in C$.

# Hard rules as FOL formula

1. No double - booking rule: For all invigilators $i$ and exam sessions $j$ different from $k$, if $i$ is assigned to $j$ and $j$ overlaps with $k$, then $i$ can't be assigned to $k$. Basically, if two sessions overlap in time, nobody can be assigned to both.

- $\forall i \in I, \forall j, k \in S \; (( \text{Assign}(i, j) \land \text{Overlap}(j, k) \land (j \neq k)) \rightarrow \neg \text{Assign}(i, k))$


- Note the symmetric property of the $\text{Overlap}$ predicate: if exam session $j$ overlaps with $k$, the converse is also true.

  - $\forall j, k \in S \; (\text{Overlap} (j, k) \leftrightarrow \text{Overlap} (k, j))$

2. Availability rule: For all invigilators $i$ and exam sessions $j$, if $i$ is unavailable for $j$, then they can't be assigned to it.

- $\forall i \in I, \forall j \in S \; (\text{Busy} (i, j) \rightarrow \neg \text{Assign} (i, j))$


3. Capacity rule: Any exam session $j$ must have exactly its own required number of invigilators (its capacity), no more no less. Let $\text{cap} (x): S \rightarrow Z^{+}$ be a function that returns the capacity of an exam session $x$ and $\text{num} (x): S \rightarrow Z^{+}$ be a function that returns the number of invigilators assigned to the exam session $x$. $\text{num} (j) \mathrel{:=} |\{i \in I:  \text{Assign} (i, j)   \}|$ (cardinality of the set containing invigilators $i$ for which $\text{Assign} (i, j)$ holds for a fixed, specific exam session $j \in S$)

- $\forall j \in S \; (\text{num} (j) = \text{cap(j)})$


