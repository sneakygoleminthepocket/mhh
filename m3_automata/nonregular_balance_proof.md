# 3.4B - Exact M/A balance is not regular

Now consider the rule that the *total* numbers of morning and afternoon days are equal:

`L = {w in Sigma* : #M(w) = #A(w)}`, where `Sigma = {M, A, N, -}`.

## Proof

Assume `L` is regular. Take `R = M*A*`, which is regular. Since regular languages are closed under intersection, `L ∩ R` should also be regular. However,

`L ∩ R = {M^n A^n : n >= 0}`.

Apply the pumping lemma to this intersection. Let `p` be its pumping length and choose `w = M^p A^p`.

For any split `w = xyz` satisfying `|xy| <= p` and `|y| > 0`, `y` must contain only `M` symbols because the first `p` symbols are all `M`. So `y = M^k` for some `k > 0`.

If we pump down with `i = 0`, we get

`xz = M^(p-k) A^p`.

This string has fewer `M` symbols than `A` symbols, so it is not in `L ∩ R`. That contradicts the pumping lemma. Therefore `L ∩ R` is not regular, which also means our assumption that `L` is regular was wrong.

Hence **exact M/A balance is not regular** for schedules of arbitrary length.

## Modeling conclusion

The bounded rule in 3.4A only needs a fixed number of counter states, while exact balance may need an arbitrarily large count. For a fixed scheduling period, the exact-balance rule can instead be written as an ILP equality:

`sum_d x[d,M] = sum_d x[d,A]`

Here `x[d,M]` and `x[d,A]` are binary indicators for the daily symbols. This is a possible modeling constraint, not a claim that it is already implemented in our team's ILP.
