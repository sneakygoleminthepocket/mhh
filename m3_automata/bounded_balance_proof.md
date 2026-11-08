# 3.4A - Bounded M/A balance

Let `Sigma = {M, A, N, -}` and let `c` be a fixed nonnegative integer. We require the morning and afternoon counts to stay within the bound during the whole schedule:

`|#M(p) - #A(p)| <= c` for every prefix `p`.

## DFA construction

The DFA stores the current difference `d = #M - #A`.

- States: `d_-c, ..., d_0, ..., d_c` and `trap`.
- Start state: `d_0`.
- Accepting states: all states except `trap`.
- On `M`, increase `d` by 1. On `A`, decrease `d` by 1.
- On `N` or `-`, keep the same state.
- If the next difference would be outside `[-c, c]`, move to `trap`. Every input from `trap` stays there.

There are `2c + 2` states, including the trap state.

## Why it is regular

At each prefix, the state represents the actual difference between the number of `M` and `A` symbols, unless the bound has already been broken. In that case, the DFA stays in `trap` and rejects the schedule. So it accepts exactly the strings whose prefixes all satisfy the bound.

Since `c` is fixed, the number of states is finite. Therefore this language is regular.

For `c = 2`, `MMAA` is accepted, but `MMMAAA` is rejected because its prefix `MMM` already exceeds the bound.
