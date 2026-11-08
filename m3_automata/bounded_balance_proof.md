# Requirement 3.4A — Bounded morning/afternoon balance is regular

**Source:** CO2011 Integrated Assignment, Module 3, §2, requirement 3.4(a), page 5.

Let Σ = {M, A, N, -}. For a word `w`, let `#M(w)` and `#A(w)` denote
its number of morning and afternoon day symbols. We interpret the words
"never differ by more than c" as applying to **every prefix**, not only
the full schedule. Here `c` is any fixed nonnegative integer.

Define

`L_c = { w ∈ Σ* : for every prefix p of w, |#M(p) - #A(p)| ≤ c }`.

## DFA construction

- States: `Q = { d_-c, d_(-c+1), ..., d_0, ..., d_c, trap }`, where `d_k`
  means the current difference `#M - #A` equals `k`.
- Alphabet: `Σ = {M, A, N, -}`.
- Start: `d_0`.
- Accepting states: every `d_k` with `-c ≤ k ≤ c`. The trap is rejecting.
- For `M`: from `d_k`, move to `d_(k+1)` if `k < c`, otherwise `trap`.
- For `A`: from `d_k`, move to `d_(k-1)` if `k > -c`, otherwise `trap`.
- For `N` or `-`: stay at `d_k` (neither changes the M/A count).
- From `trap`: every symbol stays in `trap`.

There are `(2c + 1) + 1 = 2c + 2` states. For `c = 2`, this gives
`d_-2`, `d_-1`, `d_0`, `d_1`, `d_2`, `trap` (6 states).

## Correctness and regularity argument

We prove by induction on prefix length that, as long as no prefix has
violated the bound, the current DFA state is `d_k` with
`k = #M(prefix) - #A(prefix)`. Initially the empty prefix has difference
zero and the DFA starts in `d_0`. Reading `M` increases both the actual
difference and the DFA counter by one; `A` decreases both by one; `N` and
`-` leave both unchanged. If reading `M` from `d_c`, or `A` from `d_-c`,
would exceed the bound, the DFA enters `trap`, which can never be exited.

Therefore the DFA accepts exactly those strings for which **every prefix**
keeps the difference within `[-c, c]`. Since a finite DFA recognizes `L_c`
for each fixed `c`, this language is regular.

## Example (`c = 2`)

- `MMAA`: differences `0, 1, 2, 1, 0` → **ACCEPT**.
- `MMMAAA`: differences `0, 1, 2, 3, ...` → **REJECT**, even though its
  final difference is zero. The violation at prefix `MMM` is permanent.
- `NN--`: difference remains zero → **ACCEPT**.

`bounded_balance_dfa.py` builds this DFA for configurable `c` and may
export the standard transition-table JSON schema if needed. It is an
additional mathematical construction for 3.4A, **not** a replacement for
one of the three temporal-rule DFAs used in 3.1/3.2.

For an alternative rule requiring only the **final** difference to lie
within `[-c, c]`, this trap-counter construction would not be correct.
The choice of the all-prefix rule is essential.

## Reproducible verification

From repository root:

```bash
python -m unittest discover -s m3_automata -p 'test_bounded_balance_dfa.py' -v
python -m m3_automata.bounded_balance_dfa --c 2 --schedule MMAA
python -m m3_automata.bounded_balance_dfa --c 2 --schedule MMMAAA
```

The unit tests compare the DFA with a separately coded prefix-rule
checker for every word of length 0 to 6 and c in {0, 1, 2, 3}, as well
as the real `schedule_encoding.json` strings when available.
