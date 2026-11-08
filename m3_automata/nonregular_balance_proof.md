# Requirement 3.4B - Exact M/A balance is not regular

**Source:** CO2011 Integrated Assignment, Module 3, §3.4(b)–(c), page 5.

## Claim

Let `Σ = {M, A, N, -}`. For a schedule string `w`, `#M(w)` and `#A(w)`
are the numbers of morning and afternoon day symbols, respectively.
Consider

`L = { w ∈ Σ* : #M(w) = #A(w) }`.

**Claim:** `L` is not a regular language when schedule length is unbounded.

## Proof (intersection + pumping lemma)

**1. Assume for contradiction** that `L` is regular.

**2. Intersect with a regular language.** Let

`R = M*A* = { M^i A^j : i, j ≥ 0 }`.

`R` is regular because `M*A*` is a regular expression. Regular languages
are closed under intersection, so if `L` were regular, then `L ∩ R`
would also be regular. But

`L ∩ R = { M^n A^n : n ≥ 0 }`.

Indeed, a word in `R` has all its `M` symbols first, followed by all its
`A` symbols. It belongs to `L` exactly when the two counts are equal.

**3. Apply the pumping lemma.** Since `L ∩ R` is assumed regular, it has
a pumping length `p ≥ 1`. Choose

`w = M^p A^p`.

This word is in `L ∩ R` and has length at least `p`. For **any** split
`w = xyz` with `|xy| ≤ p` and `|y| > 0`, the substring `y` lies entirely
inside the first block of `M` symbols. Thus `y = M^k` for some `k ≥ 1`.

The pumping lemma requires `xy^i z ∈ L ∩ R` for every integer `i ≥ 0`.
Take `i = 0` (remove `y`). The resulting string is

`xz = M^(p-k) A^p`.

It has `p-k` morning symbols but `p` afternoon symbols, so their counts
are unequal. Therefore `xz ∉ L ∩ R`, contradicting the pumping lemma.

**4. Conclusion.** `L ∩ R` is not regular. Since the intersection of two
regular languages would be regular, our initial assumption that `L` is
regular is false. Hence **`L` is not regular**.

## Modeling implication for our invigilator schedule

- **3.4A (regular):** With a fixed `c`, keeping the M/A difference in
  `[-c, c]` for **every prefix** only needs a bounded counter, with
  states `-c, ..., c` and a trap. This is a finite-state rule.
- **3.4B (non-regular):** Requiring `#M(w) = #A(w)` over schedules of
  *arbitrary* length requires matching potentially unbounded counts;
  a single DFA with finitely many states cannot recognize this language.
- **ILP:** For a finite scheduling horizon, exact balance is easy to
  express by a linear equality. If `x[d,M]` and `x[d,A]` are binary
  indicators for the day-symbol choices, enforce

  `sum_d x[d,M] = sum_d x[d,A]`.

  This describes the modeling approach, not a claim that our team's
  Module 2 ILP already implements these particular indicators.

**Scope clarification:** The non-regularity proof concerns *unbounded*
schedule lengths. With a fixed finite term length, only finitely many
schedule strings are possible. This does not change the theorem above
or the assignment's conclusion about using an ILP for the exact
counting constraint.

## Quick examples to explain during the defense

- `MMAA`: accepted by exact balance (`2 = 2`).
- `MMA`: rejected by exact balance (`2 ≠ 1`).
- `MMMAAA`: accepted by **exact final balance** (`3 = 3`), but rejected
  by **3.4A's prefix bound** when `c = 2` (the prefix `MMM` reaches `3`).

The last example shows why the 3.4A and 3.4B languages are **not the same rule**.
