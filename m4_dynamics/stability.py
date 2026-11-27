from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple, Union

import numpy as np


def _get_plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


MODULE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = MODULE_DIR.parent

CALIBRATED_PARAMS_PATH = MODULE_DIR / "calibrated_parameters.json"
FIXED_POINT_JSON_PATH  = MODULE_DIR / "fixed_point.json"


def load_calibrated_parameters(
    path: Union[str, Path] = CALIBRATED_PARAMS_PATH,
) -> Dict[str, float]:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"[stability] calibrated_parameters.json not found at {path}.\n"
            "Run:  python -m m4_dynamics.recurrence  to generate it first."
        )
    with path.open(encoding="utf-8") as fh:
        params = json.load(fh)

    required = {"a", "b", "r", "average_weekly_workload", "average_weekly_rest"}
    missing = required - set(params)
    if missing:
        raise ValueError(f"calibrated_parameters.json is missing keys: {missing}")

    return {k: float(v) for k, v in params.items()}


def _build_m4b_recurrence(params: Dict[str, float]):
    from m4_dynamics.recurrence import update_fatigue
    _params = dict(params)
    _ell  = float(params["average_weekly_workload"])
    _rho  = float(params["average_weekly_rest"])

    def f(F: float) -> float:
        return update_fatigue(F, _ell, _rho, _params)

    return f


def _build_m4b_derivative(params: Dict[str, float]):
    a = float(params["a"])

    def f_prime(F: float) -> float:  # noqa: ARG001
        return a

    return f_prime


def _get_m4b_fixed_point(params: Dict[str, float]) -> float:
    from m4_dynamics.fixed_point import calculate_fixed_point
    return calculate_fixed_point(params)


def classify_stability(
    *,
    f: Optional[Callable[[float], float]] = None,
    f_prime: Callable[[float], float],
    p_star: float,
) -> Dict[str, Any]:
    multiplier = float(f_prime(p_star))
    abs_m = abs(multiplier)

    if abs_m < 1.0:
        label = "Asymptotically Stable (Attracting)"
    elif abs_m > 1.0:
        label = "Unstable (Repelling)"
    else:
        label = "Marginally Stable (Non-hyperbolic)"

    return {
        "equilibrium":     float(p_star),
        "multiplier":      multiplier,
        "abs_multiplier":  abs_m,
        "classification":  label,
    }


def iterate_recurrence(
    f: Callable[[float], float],
    p0: float,
    n_steps: int = 100,
) -> np.ndarray:
    trajectory = np.empty(n_steps + 1)
    trajectory[0] = float(p0)
    for t in range(n_steps):
        trajectory[t + 1] = f(trajectory[t])
    return trajectory


def perturbation_test(
    *,
    f: Callable[[float], float],
    p_star: float,
    p0_dict: Dict[str, float],
    n_steps: int = 100,
    iterate_fn: Optional[Callable] = None,
) -> Dict[str, Dict[str, Any]]:
    _iterate = iterate_fn or iterate_recurrence
    results: Dict[str, Dict[str, Any]] = {}

    for label, p0 in p0_dict.items():
        traj   = _iterate(f, p0, n_steps)
        errors = np.abs(traj - p_star)

        valid = errors > 1e-15
        if valid.sum() > 2:
            t_valid   = np.where(valid)[0]
            log_err   = np.log(errors[valid])
            slope     = np.polyfit(t_valid, log_err, 1)[0]
            emp_rate  = float(np.exp(slope))
        else:
            emp_rate  = 0.0

        results[label] = {
            "p0":            float(p0),
            "trajectory":    traj,
            "errors":        errors,
            "final_value":   float(traj[-1]),
            "converged":     bool(errors[-1] < 1e-10),
            "empirical_rate": emp_rate,
        }

    return results


def plot_perturbations(
    results: Dict[str, Dict[str, Any]],
    p_star: float,
    theoretical_rate: float,
    save_path: Union[str, Path] = MODULE_DIR / "perturbation_analysis.png",) -> None:
    plt = _get_plt()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    for label, r in results.items():
        ax1.plot(r["trajectory"], label=f"F0 = {r['p0']:.3f} ({label})")
    ax1.axhline(p_star, color="red", ls="--", label=f"F* = {p_star:.6f}")
    ax1.set_xlabel("Week n")
    ax1.set_ylabel("Fatigue F_n")
    ax1.set_title("Trajectories from Perturbed Initial Conditions")
    ax1.legend(fontsize=8)
    ax1.grid(True, alpha=0.3)

    for label, r in results.items():
        valid = r["errors"] > 1e-15
        if valid.any():
            ax2.semilogy(
                np.where(valid)[0], r["errors"][valid],
                label=f"{label} (rate ~= {r['empirical_rate']:.4f})",
            )
    ax2.set_xlabel("Week n")
    ax2.set_ylabel("|F_n - F*|")
    ax2.set_title(f"Convergence Rate (theoretical |a| = {theoretical_rate:.10f})")
    ax2.legend(fontsize=8)
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(str(save_path), dpi=150, bbox_inches="tight")
    plt.close()
    print(f"[stability] Saved perturbation plot -> {save_path}")


def plot_cobweb(
    f: Callable[[float], float],
    p0: float,
    p_star: float,
    n_steps: int = 30,
    p_range: Optional[Tuple[float, float]] = None,
    save_path: Union[str, Path] = MODULE_DIR / "cobweb_diagram.png",) -> None:
    if p_range is None:
        p_range = (0.0, 2.0 * p_star)

    plt = _get_plt()
    fig, ax = plt.subplots(figsize=(7, 7))

    ps = np.linspace(p_range[0], p_range[1], 400)
    ax.plot(ps, [f(p) for p in ps], "b-", lw=2, label="f(F)")
    ax.plot(ps, ps, "k--", lw=1, label="y = F")

    x = p0
    for _ in range(n_steps):
        y = f(x)
        ax.plot([x, x], [x, y], "r-", lw=0.8, alpha=0.7)
        ax.plot([x, y], [y, y], "r-", lw=0.8, alpha=0.7)
        x = y

    ax.plot(p_star, p_star, "go", ms=10, zorder=5, label=f"F* = {p_star:.6f}")
    ax.set_xlabel("F_n")
    ax.set_ylabel("F_{n+1}")
    ax.set_title("Cobweb Diagram -- M4-B Fatigue Recurrence")
    ax.legend()
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(str(save_path), dpi=150, bbox_inches="tight")
    plt.close()
    print(f"[stability] Saved cobweb diagram -> {save_path}")


def save_results(
    output: Dict[str, Any],
    path: Union[str, Path] = MODULE_DIR / "stability_results.json",
) -> None:
    def _convert(obj):
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return obj

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(output, fh, indent=2, default=_convert)
    print(f"[stability] Saved results -> {path}")


def run_stability_analysis(
    *,
    f:          Optional[Callable[[float], float]] = None,
    f_prime:    Optional[Callable[[float], float]] = None,
    p_star:     Optional[float] = None,
    iterate_fn: Optional[Callable] = None,
    output_dir: Union[str, Path] = MODULE_DIR,
    make_plots: bool = True,
) -> Dict[str, Any]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    params = load_calibrated_parameters()
    a = params["a"]

    if f is None:
        f = _build_m4b_recurrence(params)
    if f_prime is None:
        f_prime = _build_m4b_derivative(params)
    if p_star is None:
        p_star = _get_m4b_fixed_point(params)

    stability = classify_stability(f=f, f_prime=f_prime, p_star=p_star)
    print("=== Equilibrium Stability Classification ===")
    print(f"  equilibrium   : {stability['equilibrium']:.10f}")
    print(f"  multiplier    : {stability['multiplier']:.10f}")
    print(f"  abs_multiplier: {stability['abs_multiplier']:.10f}")
    print(f"  classification: {stability['classification']}")

    F_star = p_star
    p0_dict = {
        "cold_start":  0.0,
        "small_below": F_star * 0.80,
        "small_above": F_star * 1.20,
        "large_below": F_star * 0.25,
        "large_above": F_star * 2.00,
    }
    perturb = perturbation_test(
        f=f, p_star=F_star, p0_dict=p0_dict, n_steps=100, iterate_fn=iterate_fn,
    )
    print("\n=== Perturbation Test Results ===")
    for label, r in perturb.items():
        conv = "YES" if r["converged"] else "NO"
        print(
            f"  {label:<15}: F0={r['p0']:.6f} -> F_final={r['final_value']:.8f}"
            f"  converged={conv}  rate={r['empirical_rate']:.6f}"
        )

    if make_plots:
        plot_perturbations(
            perturb, F_star, stability["abs_multiplier"],
            save_path=output_dir / "perturbation_analysis.png",
        )
        plot_cobweb(
            f, p0=0.0, p_star=F_star,
            save_path=output_dir / "cobweb_diagram.png",
        )

    output = {
        "model": {
            "type":       "M4-B linear fatigue recurrence",
            "recurrence": "F_{n+1} = a*F_n + b*ell_bar - r*rho_bar",
            "a":          a,
            "b":          params["b"],
            "r":          params["r"],
            "ell_bar":    params["average_weekly_workload"],
            "rho_bar":    params["average_weekly_rest"],
        },
        "stability": stability,
        "perturbations": {
            label: {k: v for k, v in r.items() if k not in ("trajectory", "errors")}
            for label, r in perturb.items()
        },
    }
    save_results(output, output_dir / "stability_results.json")
    return output


def main() -> None:
    run_stability_analysis()


if __name__ == "__main__":
    main()
