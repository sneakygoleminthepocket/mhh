"""
m4_dynamics/stability.py — Equilibrium stability classification & perturbation tests.

MODULAR DESIGN
==============
This module is model-agnostic. It does NOT hard-code any specific recurrence.
Instead, it accepts callables that teammates provide:

    - Bách provides:  recurrence f(p), derivative f'(p), equilibrium p*
    - Vinh  provides:  data-loading / parameter calibration
    - Thuận provides:  trajectory iteration (optional — we have a generic one)

Usage by teammates
------------------
    from m4_dynamics.stability import (
        classify_stability,
        perturbation_test,
        plot_perturbations,
        plot_cobweb,
        run_stability_analysis,
    )

    # Option A: pass your own recurrence callables
    result = classify_stability(
        f       = lambda p: 0.6 * p + 0.4 * 0.185,
        f_prime = lambda p: 0.6,
        p_star  = 0.185,
    )

    # Option B: use the full pipeline with defaults
    run_stability_analysis()
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

import numpy as np

# ---------------------------------------------------------------------------
# Lazy matplotlib import (avoid crash if no display / not needed)
# ---------------------------------------------------------------------------
def _get_plt():
    import matplotlib
    matplotlib.use("Agg")  # non-interactive backend (safe for headless / CI)
    import matplotlib.pyplot as plt
    return plt


# ===================================================================
# SECTION 1 — Default recurrence (placeholder until Bách uploads)
# ===================================================================
# These are thin wrappers that teammates can REPLACE by passing their
# own callables to every public function below.  Nothing in Section 2
# or 3 ever imports these directly — they only appear as defaults.
# ===================================================================

def _default_recurrence(p: float, alpha: float, c: float) -> float:
    """Linear-affine: p_{t+1} = α·p_t + (1−α)·c"""
    return alpha * p + (1.0 - alpha) * c


def _default_derivative(p: float, alpha: float, c: float) -> float:
    """f'(p) = α  (constant for the linear-affine model)."""
    return alpha


def _default_equilibrium(alpha: float, c: float) -> float:
    """Solve p* = f(p*) → p* = c  for the linear-affine model."""
    return c


# SECTION 2 — Core analysis (model-agnostic)
# Every function takes the recurrence / derivative / equilibrium as
# CALLABLE arguments.  Teammates just pass their own functions.

def classify_stability(
    *,
    f: Optional[Callable[[float], float]] = None,
    f_prime: Optional[Callable[[float], float]] = None,
    p_star: Optional[float] = None,
    # ---- fallback: pass raw params to use the built-in default ----
    alpha: Optional[float] = None,
    c: Optional[float] = None,
) -> Dict[str, Any]:
    """Classify a fixed point using the derivative (multiplier) test.

    Parameters
    ----------
    f : callable(p) -> float, optional
        The recurrence function (single-argument).  Used only for the
        cobweb diagram; not needed for classification itself.
    f_prime : callable(p) -> float, optional
        Derivative of the recurrence.  **Required** (or supply alpha/c
        to fall back to the default linear model).
    p_star : float, optional
        The equilibrium value.  If None, computed from default model.
    alpha, c : float, optional
        Parameters for the built-in linear-affine default.  Ignored
        when f_prime and p_star are supplied explicitly.

    Returns
    -------
    dict with keys:
        equilibrium, multiplier, abs_multiplier, classification
    """
    # Resolve callable / equilibrium from explicit args or defaults
    if f_prime is not None and p_star is not None:
        multiplier = float(f_prime(p_star))
    elif alpha is not None and c is not None:
        p_star = p_star if p_star is not None else _default_equilibrium(alpha, c)
        multiplier = float(_default_derivative(p_star, alpha, c))
    else:
        raise ValueError(
            "Provide (f_prime, p_star) OR (alpha, c) for the default model."
        )

    abs_m = abs(multiplier)
    if abs_m < 1.0:
        classification = "Asymptotically Stable (Attracting)"
    elif abs_m > 1.0:
        classification = "Unstable (Repelling)"
    else:
        classification = "Marginally Stable (Non-hyperbolic)"

    return {
        "equilibrium": float(p_star),
        "multiplier": multiplier,
        "abs_multiplier": abs_m,
        "classification": classification,
    }


def iterate_recurrence(
    f: Callable[[float], float],
    p0: float,
    n_steps: int = 100,
) -> np.ndarray:
    """Iterate p_{t+1} = f(p_t) from p0 for n_steps.

    This is a generic helper.  Thuận can substitute her own iterator
    if it has extra logic (logging, clamping, etc.).
    """
    trajectory = np.empty(n_steps + 1)
    trajectory[0] = p0
    for t in range(n_steps):
        trajectory[t + 1] = f(trajectory[t])
    return trajectory


def perturbation_test(
    *,
    f: Optional[Callable[[float], float]] = None,
    p_star: float,
    p0_dict: Dict[str, float],
    n_steps: int = 100,
    # ---- fallback defaults ----
    alpha: Optional[float] = None,
    c: Optional[float] = None,
    iterate_fn: Optional[Callable] = None,
) -> Dict[str, Dict[str, Any]]:
    """Run perturbation tests from several initial conditions.

    Parameters
    ----------
    f : callable(p) -> float, optional
        Single-argument recurrence.  If None, uses the default with
        alpha, c.
    p_star : float
        Equilibrium to measure convergence against.
    p0_dict : dict[str, float]
        Mapping  label -> initial value  (e.g. {"cold_start": 0.0}).
    n_steps : int
        Number of iterations per test.
    iterate_fn : callable(f, p0, n_steps) -> ndarray, optional
        Custom iterator (e.g. Thuận's).  Defaults to iterate_recurrence.

    Returns
    -------
    dict[label] -> {p0, trajectory, errors, final_value, converged,
                     empirical_rate}
    """
    # Build a single-argument recurrence if only alpha/c given
    if f is None:
        if alpha is None or c is None:
            raise ValueError("Supply f (callable) or (alpha, c).")
        _a, _c = alpha, c
        f = lambda p, _a=_a, _c=_c: _default_recurrence(p, _a, _c)

    _iterate = iterate_fn or iterate_recurrence
    results: Dict[str, Dict[str, Any]] = {}

    for label, p0 in p0_dict.items():
        traj = _iterate(f, p0, n_steps)
        errors = np.abs(traj - p_star)

        # Empirical convergence rate via log-linear regression
        valid = errors > 1e-15
        if valid.sum() > 2:
            t_valid = np.where(valid)[0]
            log_err = np.log(errors[valid])
            slope = np.polyfit(t_valid, log_err, 1)[0]
            empirical_rate = float(np.exp(slope))
        else:
            empirical_rate = 0.0

        results[label] = {
            "p0": float(p0),
            "trajectory": traj,
            "errors": errors,
            "final_value": float(traj[-1]),
            "converged": bool(errors[-1] < 1e-10),
            "empirical_rate": empirical_rate,
        }

    return results


# SECTION 3 — Plotting helpers

def plot_perturbations(
    results: Dict[str, Dict[str, Any]],
    p_star: float,
    theoretical_rate: float,
    save_path: Union[str, Path] = "m4_dynamics/perturbation_analysis.png",
) -> None:
    """Side-by-side trajectory + log-error convergence plot."""
    plt = _get_plt()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    for label, r in results.items():
        ax1.plot(r["trajectory"], label=f"p₀ = {r['p0']:.3f} ({label})")
    ax1.axhline(p_star, color="red", ls="--", label=f"p* = {p_star:.4f}")
    ax1.set_xlabel("Time step t")
    ax1.set_ylabel("pₜ")
    ax1.set_title("Trajectories from Perturbed Initial Conditions")
    ax1.legend(fontsize=8)
    ax1.grid(True, alpha=0.3)

    for label, r in results.items():
        valid = r["errors"] > 1e-15
        if valid.any():
            ax2.semilogy(
                np.where(valid)[0], r["errors"][valid],
                label=f"{label} (rate ≈ {r['empirical_rate']:.4f})",
            )
    ax2.set_xlabel("Time step t")
    ax2.set_ylabel("|pₜ − p*|")
    ax2.set_title(f"Convergence Rate (theoretical |λ| = {theoretical_rate:.4f})")
    ax2.legend(fontsize=8)
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(str(save_path), dpi=150, bbox_inches="tight")
    plt.close()
    print(f"[stability] Saved perturbation plot → {save_path}")


def plot_cobweb(
    f: Callable[[float], float],
    p0: float,
    p_star: float,
    n_steps: int = 30,
    p_range: Tuple[float, float] = (0.0, 0.5),
    save_path: Union[str, Path] = "m4_dynamics/cobweb_diagram.png",
) -> None:
    """Classic cobweb (staircase) diagram for a 1-D map."""
    plt = _get_plt()
    fig, ax = plt.subplots(figsize=(7, 7))

    ps = np.linspace(p_range[0], p_range[1], 400)
    ax.plot(ps, [f(p) for p in ps], "b-", lw=2, label="f(p)")
    ax.plot(ps, ps, "k--", lw=1, label="y = p")

    # Cobweb iterations
    x = p0
    for _ in range(n_steps):
        y = f(x)
        ax.plot([x, x], [x, y], "r-", lw=0.8, alpha=0.7)
        ax.plot([x, y], [y, y], "r-", lw=0.8, alpha=0.7)
        x = y

    ax.plot(p_star, p_star, "go", ms=10, zorder=5, label=f"p* = {p_star:.4f}")
    ax.set_xlabel("pₜ")
    ax.set_ylabel("pₜ₊₁")
    ax.set_title("Cobweb Diagram")
    ax.legend()
    ax.grid(True, alpha=0.3)
    ax.set_aspect("equal")

    plt.tight_layout()
    plt.savefig(str(save_path), dpi=150, bbox_inches="tight")
    plt.close()
    print(f"[stability] Saved cobweb diagram → {save_path}")


# SECTION 4 — Data loading helpers

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_m2_parameters(
    path: Union[str, Path] = PROJECT_ROOT / "m2_ilp" / "parameters_result.json",
) -> Dict[str, Any]:
    """Load parameters from Module 2 output.

    Returns dict with keys: n_invigilators, n_sessions, K,
    baseline_workload (dict), mean_workload, max_baseline.
    """
    with open(path, encoding="utf-8") as fh:
        params = json.load(fh)

    bw = params["parameters"]["baseline_workload"]
    vals = list(bw.values())
    return {
        "n_invigilators": len(params["sets"]["invigilators"]),
        "n_sessions": len(params["sets"]["sessions"]),
        "K": params["parameters"]["fatigue_threshold"],
        "baseline_workload": bw,
        "mean_workload": sum(vals) / len(vals) if vals else 0.0,
        "max_baseline": max(vals) if vals else 0,
    }


def save_results(
    output: Dict[str, Any],
    path: Union[str, Path] = PROJECT_ROOT / "m4_dynamics" / "stability_results.json",
) -> None:
    """Write JSON results (strips numpy arrays automatically)."""
    def _convert(obj):
        if isinstance(obj, (np.integer,)):
            return int(obj)
        if isinstance(obj, (np.floating,)):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return obj

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(output, fh, indent=2, default=_convert)
    print(f"[stability] Saved results → {path}")


# SECTION 5 — High-level pipeline

def run_stability_analysis(
    *,
    # --- plug in teammate code here ---
    f: Optional[Callable[[float], float]] = None,
    f_prime: Optional[Callable[[float], float]] = None,
    p_star: Optional[float] = None,
    iterate_fn: Optional[Callable] = None,
    data_loader: Optional[Callable[[], Dict[str, Any]]] = None,
    # --- fallback defaults ---
    alpha: float = 0.6,
    output_dir: Union[str, Path] = PROJECT_ROOT / "m4_dynamics",
) -> Dict[str, Any]:
    """Full pipeline: classify stability, run perturbations, plot, save.

    Integration points (keyword arguments)
    ---------------------------------------
    f          : Bách's recurrence  f(p) -> float
    f_prime    : Bách's derivative  f'(p) -> float
    p_star     : Bách's equilibrium value
    iterate_fn : Thuận's iterator   iterate(f, p0, n_steps) -> ndarray
    data_loader: Vinh's loader      () -> dict  (must return keys
                 n_sessions, K, max_baseline at minimum)

    If none are supplied, built-in defaults are used so the script is
    always runnable for testing.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Load data
    loader = data_loader or load_m2_parameters
    data = loader()
    n_sess = data["n_sessions"]
    K = data["K"]
    max_bl = data["max_baseline"]
    c = K / n_sess  # normalized fair target

    # 2. Build recurrence callables (use teammate's or defaults)
    if f is None:
        _a, _c = alpha, c
        f = lambda p, _a=_a, _c=_c: _default_recurrence(p, _a, _c)
    if f_prime is None:
        _a2, _c2 = alpha, c
        f_prime = lambda p, _a=_a2, _c=_c2: _default_derivative(p, _a, _c)
    if p_star is None:
        p_star = _default_equilibrium(alpha, c)

    # 3. Classify stability
    stability = classify_stability(f=f, f_prime=f_prime, p_star=p_star)
    print("=== Equilibrium Stability Classification ===")
    for k, v in stability.items():
        print(f"  {k}: {v}")

    # 4. Perturbation tests
    p0_dict = {
        "cold_start":        0.0,
        "small_below":       p_star - 0.05,
        "small_above":       p_star + 0.05,
        "baseline_overload": max_bl / n_sess,
        "extreme_high":      0.5,
    }
    perturb = perturbation_test(
        f=f, p_star=p_star, p0_dict=p0_dict,
        n_steps=100, iterate_fn=iterate_fn,
    )
    print("\n=== Perturbation Test Results ===")
    for label, r in perturb.items():
        print(
            f"  {label}: p0={r['p0']:.4f} → p_final={r['final_value']:.6f}, "
            f"converged={r['converged']}, rate={r['empirical_rate']:.4f}"
        )

    # 5. Plots
    plot_perturbations(
        perturb, p_star, stability["abs_multiplier"],
        save_path=output_dir / "perturbation_analysis.png",
    )
    plot_cobweb(
        f, p0=max_bl / n_sess, p_star=p_star,
        save_path=output_dir / "cobweb_diagram.png",
    )

    # 6. Save JSON
    output = {
        "model_params": {"alpha": alpha, "c": c},
        "data": {k: v for k, v in data.items() if k != "baseline_workload"},
        "stability": stability,
        "perturbations": {
            label: {k: v for k, v in r.items() if k not in ("trajectory", "errors")}
            for label, r in perturb.items()
        },
    }
    save_results(output, output_dir / "stability_results.json")

    return output


# CLI entry point

def main():
    """Run with built-in defaults. Override via run_stability_analysis()."""
    run_stability_analysis()


if __name__ == "__main__":
    main()
