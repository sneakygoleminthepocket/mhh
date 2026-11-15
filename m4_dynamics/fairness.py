"""
Module 4 - Task M4-F: Workload Fairness & Long-Run Behavior Analysis
Author: Nguyen Minh Hoang
Description:
    - Relates long-run fatigue trajectories and fixed points to workload fairness.
    - Computes spread metrics (Max-Min spread, Std Dev, Variance, L1 deviation,
      Jain's Fairness Index, Gini Coefficient, Threshold Violation Penalty)
      comparing Baseline vs. Optimized schedules using consistent units
      ("equivalent shifts" with b = 1.0).
    - Exports M5-ready CSV/JSON files and publication-quality comparison plots.
"""

from __future__ import annotations
import json
from pathlib import Path
from typing import Dict, Tuple, List

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


# ==============================================================================
# 1. HÀM TÍNH CÁC CHỈ SỐ CÔNG BẰNG (FAIRNESS & SPREAD METRICS)
# ==============================================================================

def compute_gini(values: np.ndarray) -> float:
    """Tính hệ số bất bình đẳng Gini (0 = công bằng tuyệt đối, càng nhỏ càng tốt)."""
    arr = np.asarray(values, dtype=float)
    if arr.size == 0 or np.allclose(arr, 0):
        return 0.0
    arr = np.clip(arr, 0, None)
    if np.sum(arr) == 0:
        return 0.0
    sorted_arr = np.sort(arr)
    n = arr.size
    index = np.arange(1, n + 1)
    return float((np.sum((2 * index - n - 1) * sorted_arr)) / (n * np.sum(sorted_arr)))


def compute_jains_index(values: np.ndarray) -> float:
    """Tính chỉ số công bằng Jain's Fairness Index in (0, 1] (1 = công bằng tuyệt đối)."""
    arr = np.asarray(values, dtype=float)
    if arr.size == 0 or np.allclose(arr, 0):
        return 1.0
    num = (np.sum(arr)) ** 2
    den = arr.size * np.sum(arr ** 2)
    return float(num / den) if den > 0 else 1.0


def evaluate_fairness_vector(
    f_vec: np.ndarray,
    threshold: float
) -> Dict[str, float]:
    """
    Tính bộ chỉ số phân tán (Spread & Fairness Metrics) cho vector trạng thái mệt mỏi F_n
    của toàn bộ N giám thị tại một bước thời gian n (hoặc tại điểm cân bằng F*).
    Đơn vị: Số ca trực tương đương (Equivalent Shifts).
    """
    f_arr = np.asarray(f_vec, dtype=float)
    mean_val = float(np.mean(f_arr))
    max_val = float(np.max(f_arr))
    min_val = float(np.min(f_arr))
    spread_max_min = max_val - min_val
    std_val = float(np.std(f_arr, ddof=0))
    var_val = float(np.var(f_arr, ddof=0))
    iqr_val = float(np.percentile(f_arr, 75) - np.percentile(f_arr, 25))
    l1_dev = float(np.mean(np.abs(f_arr - mean_val)))

    # Soft constraint: keep trajectory below threshold
    excess = np.maximum(0.0, f_arr - threshold)
    total_excess_penalty = float(np.sum(excess))
    violators_count = int(np.sum(f_arr > threshold))

    return {
        "mean_fatigue": round(mean_val, 4),
        "max_fatigue": round(max_val, 4),
        "min_fatigue": round(min_val, 4),
        "spread_max_min": round(spread_max_min, 4),
        "std_fatigue": round(std_val, 4),
        "var_fatigue": round(var_val, 4),
        "iqr_fatigue": round(iqr_val, 4),
        "l1_mad_fatigue": round(l1_dev, 4),
        "gini_coefficient": round(compute_gini(f_arr), 4),
        "jains_fairness_index": round(compute_jains_index(f_arr), 4),
        "threshold_excess_penalty": round(total_excess_penalty, 4),
        "threshold_violators_count": violators_count,
    }


# ==============================================================================
# 2. HIỆU CHỈNH THAM SỐ & MÔ PHỎNG QUỸ ĐẠO DÀI HẠN THEO CHUẨN M4-A & DISCUSSION 1
# ==============================================================================

def calibrate_from_baseline_summary(
    l_bar: float,
    rho_bar: float,
    b: float = 1.0,
    r: float = 0.05,
    f_star_target: float | None = None,
) -> Dict[str, float]:
    """
    Hiệu chỉnh bộ hệ số (a, b, r) theo đúng phương pháp trong Discussion 1 (Thầy Mai Xuân Toàn):
      1. Đặt b = 1.0 (1 ca thi chuẩn = 1 đơn vị mệt mỏi), r = hằng số nhỏ (>= 0).
      2. Đặt mục tiêu điểm cân bằng F* khớp với tải trung bình quan sát được (mặc định F* = l_bar).
      3. Đảo phương trình F* = (b * l_bar - r * rho_bar) / (1 - a) để tìm a:
         a = 1 - (b * l_bar - r * rho_bar) / F*
    Lưu ý: Nếu F* = l_bar, cần chọn r nhỏ hoặc đặt F*_target > b*l_bar - r*rho_bar để 0 < a < 1.
    """
    net_weekly_input = b * l_bar - r * rho_bar
    if net_weekly_input <= 0:
        raise ValueError(
            f"Net weekly input (b*l_bar - r*rho_bar = {net_weekly_input:.4f}) phải > 0. "
            "Hãy giảm hệ số nghỉ r."
        )

    # Nếu không truyền f_star_target, đặt F* bằng bội số hợp lý của tải trung bình (ví dụ 2.5 * l_bar)
    # hoặc giá trị đã thống nhất với M4-B/M4-C để 0 < a < 1.
    if f_star_target is None:
        f_star_target = 2.5 * l_bar

    a = 1.0 - (net_weekly_input / f_star_target)
    if not (0.0 < a < 1.0):
        raise ValueError(
            f"Hệ số a = {a:.4f} nằm ngoài khoảng ổn định (0, 1). "
            f"Hãy chọn F*_target > {net_weekly_input:.4f}."
        )

    return {
        "a": round(float(a), 6),
        "b": round(float(b), 6),
        "r": round(float(r), 6),
        "l_bar": round(float(l_bar), 6),
        "rho_bar": round(float(rho_bar), 6),
        "net_weekly_input": round(float(net_weekly_input), 6),
        "f_star_equilibrium": round(float(f_star_target), 6),
    }


def simulate_schedule_trajectories(
    period_inputs_df: pd.DataFrame,
    params: Dict[str, float],
    num_cycles: int = 5,
    f0: float = 0.0,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Mô phỏng quỹ đạo mệt mỏi F_{i, n} qua các chu kỳ lặp (tiling) của 4 giai đoạn P1..P4
    và tính điểm cân bằng lý thuyết F*_i cho từng giám thị.

    Parameters:
        period_inputs_df: DataFrame chuẩn M4-A gồm các cột:
            [invigilator_id, period_id, period_days, assignment_count, working_days, rest_days]
        params: Dict chứa {'a', 'b', 'r', 'f_star_equilibrium'}
        num_cycles: Số lần lặp chu kỳ 4 giai đoạn (mặc định 5 chu kỳ = 20 kỳ ~ 1 học kỳ)
        f0: Trạng thái mệt mỏi ban đầu F_{i, 0}

    Returns:
        traj_df: Bảng quỹ đạo chi tiết theo từng bước n và từng giám thị
        inv_eq_df: Bảng tổng hợp điểm cân bằng F*_i và tải trung bình của từng giám thị
    """
    a, b, r = params["a"], params["b"], params["r"]
    period_order = ["P1", "P2", "P3", "P4"]

    invigilators = sorted(period_inputs_df["invigilator_id"].unique())
    piv_load = (
        period_inputs_df.pivot(index="invigilator_id", columns="period_id", values="assignment_count")
        .reindex(index=invigilators, columns=period_order)
        .fillna(0.0)
    )
    piv_rest = (
        period_inputs_df.pivot(index="invigilator_id", columns="period_id", values="rest_days")
        .reindex(index=invigilators, columns=period_order)
        .fillna(0.0)
    )

    # Tính điểm cân bằng cá nhân lý thuyết F*_i từ trung bình tuần quy đổi (7/27)
    total_assign_27d = piv_load.sum(axis=1)
    total_rest_27d = piv_rest.sum(axis=1)
    weekly_load_i = (7.0 / 27.0) * total_assign_27d
    weekly_rest_i = (7.0 / 27.0) * total_rest_27d
    f_star_i = np.maximum(0.0, (b * weekly_load_i - r * weekly_rest_i) / (1.0 - a))

    inv_eq_df = pd.DataFrame({
        "invigilator_id": invigilators,
        "total_assignments_27d": total_assign_27d.values,
        "total_rest_days_27d": total_rest_27d.values,
        "weekly_equiv_load": np.round(weekly_load_i.values, 4),
        "weekly_equiv_rest": np.round(weekly_rest_i.values, 4),
        "individual_f_star": np.round(f_star_i.values, 4),
    })

    # Mô phỏng theo thời gian n = 0, 1, ..., 4 * num_cycles
    current_f = np.full(len(invigilators), float(f0))
    records: List[Dict] = []

    # Bước n = 0 (khởi tạo)
    for idx, inv_id in enumerate(invigilators):
        records.append({
            "step": 0,
            "cycle": 0,
            "period_id": "INIT",
            "invigilator_id": inv_id,
            "assignment_count": 0,
            "rest_days": 0,
            "fatigue": round(float(current_f[idx]), 4),
            "individual_f_star": round(float(f_star_i.iloc[idx]), 4),
            "team_f_star": round(float(params["f_star_equilibrium"]), 4),
        })

    step = 0
    for c in range(1, num_cycles + 1):
        for p_id in period_order:
            step += 1
            loads = piv_load[p_id].values
            rests = piv_rest[p_id].values
            # Phương trình truy hồi: F_{i, n+1} = max(0, a * F_{i, n} + b * l_{i, n} - r * rho_{i, n})
            current_f = np.maximum(0.0, a * current_f + b * loads - r * rests)
            for idx, inv_id in enumerate(invigilators):
                records.append({
                    "step": step,
                    "cycle": c,
                    "period_id": p_id,
                    "invigilator_id": inv_id,
                    "assignment_count": int(loads[idx]),
                    "rest_days": int(rests[idx]),
                    "fatigue": round(float(current_f[idx]), 4),
                    "individual_f_star": round(float(f_star_i.iloc[idx]), 4),
                    "team_f_star": round(float(params["f_star_equilibrium"]), 4),
                })

    traj_df = pd.DataFrame(records)
    return traj_df, inv_eq_df


# ==============================================================================
# 3. SO SÁNH BASELINE VS. OPTIMIZED & XUẤT DỮ LIỆU CHUẨN M5 (STREAMLIT READY)
# ==============================================================================

def build_m4f_fairness_outputs(
    baseline_period_df: pd.DataFrame,
    optimized_period_df: pd.DataFrame,
    params: Dict[str, float],
    output_dir: str | Path = "m4_dynamics",
    num_cycles: int = 5,
    threshold_multiplier: float = 1.25,
) -> Dict:
    """
    Thực thi trọn vẹn Task M4-F:
      1. Chạy mô phỏng cho lịch Baseline và lịch Optimized với CÙNG bộ tham số (a, b, r).
      2. Tính chuỗi thời gian độ phân tán (Spread over time) cho cả 2 lịch.
      3. Tính bảng đối chiếu công bằng tại trạng thái cân bằng dài hạn (Equilibrium Fairness).
      4. Xuất CSV, JSON và 2 biểu đồ PNG phục vụ trực tiếp cho Báo cáo & Module 5 (Streamlit).
    """
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    f_thresh = round(threshold_multiplier * params["f_star_equilibrium"], 4)

    # 1. Chạy mô phỏng
    base_traj, base_eq = simulate_schedule_trajectories(
        baseline_period_df, params, num_cycles=num_cycles
    )
    opt_traj, opt_eq = simulate_schedule_trajectories(
        optimized_period_df, params, num_cycles=num_cycles
    )

    # 2. Tính chuỗi thời gian Fairness (Time-series spread comparison cho M5 chart)
    steps = sorted(base_traj["step"].unique())
    ts_rows = []
    for s in steps:
        b_slice = base_traj[base_traj["step"] == s]
        o_slice = opt_traj[opt_traj["step"] == s]
        period_label = b_slice["period_id"].iloc[0]
        cycle_num = int(b_slice["cycle"].iloc[0])

        b_metrics = evaluate_fairness_vector(b_slice["fatigue"].values, f_thresh)
        o_metrics = evaluate_fairness_vector(o_slice["fatigue"].values, f_thresh)

        row = {
            "step": int(s),
            "cycle": cycle_num,
            "period_id": period_label,
            "team_f_star": params["f_star_equilibrium"],
            "fatigue_threshold": f_thresh,
        }
        for k, v in b_metrics.items():
            row[f"baseline_{k}"] = v
        for k, v in o_metrics.items():
            row[f"optimized_{k}"] = v
        ts_rows.append(row)

    fairness_ts_df = pd.DataFrame(ts_rows)
    fairness_ts_csv = out_path / "fairness_comparison.csv"
    fairness_ts_df.to_csv(fairness_ts_csv, index=False)

    # 3. Xuất bảng điểm cân bằng cá nhân của từng giám thị (Individual Equilibrium Table cho M5)
    merged_eq = base_eq.merge(
        opt_eq,
        on="invigilator_id",
        suffixes=("_baseline", "_optimized"),
    )
    merged_eq["f_star_reduction"] = np.round(
        merged_eq["individual_f_star_baseline"] - merged_eq["individual_f_star_optimized"], 4
    )
    merged_eq.to_csv(out_path / "invigilator_equilibrium_comparison.csv", index=False)

    # 4. Đánh giá tại điểm cân bằng lý thuyết F*_i và bước cuối mô phỏng n = T
    eq_base_metrics = evaluate_fairness_vector(base_eq["individual_f_star"].values, f_thresh)
    eq_opt_metrics = evaluate_fairness_vector(opt_eq["individual_f_star"].values, f_thresh)

    final_base_metrics = evaluate_fairness_vector(
        base_traj[base_traj["step"] == max(steps)]["fatigue"].values, f_thresh
    )
    final_opt_metrics = evaluate_fairness_vector(
        opt_traj[opt_traj["step"] == max(steps)]["fatigue"].values, f_thresh
    )

    def pct_reduction(b_val: float, o_val: float) -> float:
        if b_val == 0:
            return 0.0
        return round(100.0 * (b_val - o_val) / b_val, 2)

    summary_report = {
        "unit": "Equivalent Shifts (b = 1.0 shift unit)",
        "calibrated_parameters": params,
        "soft_constraint_threshold": f_thresh,
        "theoretical_equilibrium_fairness": {
            "baseline": eq_base_metrics,
            "optimized": eq_opt_metrics,
            "improvement": {
                "max_fatigue_reduction_pct": pct_reduction(
                    eq_base_metrics["max_fatigue"], eq_opt_metrics["max_fatigue"]
                ),
                "spread_max_min_reduction_pct": pct_reduction(
                    eq_base_metrics["spread_max_min"], eq_opt_metrics["spread_max_min"]
                ),
                "std_reduction_pct": pct_reduction(
                    eq_base_metrics["std_fatigue"], eq_opt_metrics["std_fatigue"]
                ),
                "variance_reduction_pct": pct_reduction(
                    eq_base_metrics["var_fatigue"], eq_opt_metrics["var_fatigue"]
                ),
                "gini_reduction_pct": pct_reduction(
                    eq_base_metrics["gini_coefficient"], eq_opt_metrics["gini_coefficient"]
                ),
                "jains_index_gain": round(
                    eq_opt_metrics["jains_fairness_index"] - eq_base_metrics["jains_fairness_index"], 4
                ),
            },
        },
        "simulated_long_run_step_T": {
            "step_T": int(max(steps)),
            "baseline": final_base_metrics,
            "optimized": final_opt_metrics,
        },
    }

    with open(out_path / "fairness_metrics.json", "w", encoding="utf-8") as f:
        json.dump(summary_report, f, indent=2, ensure_ascii=False)

    # 5. Vẽ biểu đồ chuẩn cho Báo cáo & Module 5
    plot_fairness_trajectories(fairness_ts_df, out_path / "fairness_spread_over_time.png")
    plot_equilibrium_distribution(merged_eq, params["f_star_equilibrium"], f_thresh, out_path / "equilibrium_distribution_comparison.png")

    return summary_report


# ==============================================================================
# 4. HÀM VẼ BIỂU ĐỒ (PLOTS CHO REPORT & MODULE 5)
# ==============================================================================

def plot_fairness_trajectories(fairness_ts_df: pd.DataFrame, save_path: Path) -> None:
    """
    Biểu đồ 1: Quỹ đạo độ phân tán mệt mỏi (Spread & Std Dev) và Đỉnh mệt mỏi (Max Fatigue)
    theo thời gian giữa lịch Baseline và lịch Optimized.
    """
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.2), dpi=150)
    steps = fairness_ts_df["step"]

    # Subplot 1: Max-Min Spread & Standard Deviation over time
    ax1 = axes[0]
    ax1.plot(steps, fairness_ts_df["baseline_spread_max_min"], "r--o", markersize=4, label="Baseline: Max–Min Spread")
    ax1.plot(steps, fairness_ts_df["optimized_spread_max_min"], "b-s", markersize=4, label="Optimized (M2): Max–Min Spread")
    ax1.plot(steps, fairness_ts_df["baseline_std_fatigue"], "r:", linewidth=1.8, label="Baseline: Std Dev (σ)")
    ax1.plot(steps, fairness_ts_df["optimized_std_fatigue"], "b-.", linewidth=1.8, label="Optimized (M2): Std Dev (σ)")
    ax1.set_title("Long-Run Fatigue Spread Comparison Over Time", fontsize=11, fontweight="bold")
    ax1.set_xlabel("Time Step n (Observation Periods P1–P4 Tiled)")
    ax1.set_ylabel("Fatigue Spread (Equivalent Shifts)")
    ax1.grid(True, linestyle="--", alpha=0.5)
    ax1.legend(loc="upper left", fontsize=8.5)

    # Subplot 2: Envelope [Min, Mean, Max] & Soft Threshold
    ax2 = axes[1]
    ax2.fill_between(
        steps,
        fairness_ts_df["baseline_min_fatigue"],
        fairness_ts_df["baseline_max_fatigue"],
        color="salmon",
        alpha=0.22,
        label="Baseline [Min, Max] Envelope",
    )
    ax2.fill_between(
        steps,
        fairness_ts_df["optimized_min_fatigue"],
        fairness_ts_df["optimized_max_fatigue"],
        color="dodgerblue",
        alpha=0.30,
        label="Optimized [Min, Max] Envelope",
    )
    ax2.plot(steps, fairness_ts_df["baseline_max_fatigue"], "r--", linewidth=1.6, label="Baseline Max Fatigue")
    ax2.plot(steps, fairness_ts_df["optimized_max_fatigue"], "b-", linewidth=1.8, label="Optimized Max Fatigue")
    ax2.axhline(
        fairness_ts_df["team_f_star"].iloc[0],
        color="darkgreen",
        linestyle="-.",
        linewidth=1.5,
        label=f"Team Equilibrium F* = {fairness_ts_df['team_f_star'].iloc[0]:.2f}",
    )
    ax2.axhline(
        fairness_ts_df["fatigue_threshold"].iloc[0],
        color="darkorange",
        linestyle=":",
        linewidth=1.8,
        label=f"Soft Threshold = {fairness_ts_df['fatigue_threshold'].iloc[0]:.2f}",
    )
    ax2.set_title("Fatigue Envelope & Threshold Compliance", fontsize=11, fontweight="bold")
    ax2.set_xlabel("Time Step n (Observation Periods P1–P4 Tiled)")
    ax2.set_ylabel("Fatigue State F_n (Equivalent Shifts)")
    ax2.grid(True, linestyle="--", alpha=0.5)
    ax2.legend(loc="upper left", fontsize=8.5)

    plt.tight_layout()
    plt.savefig(save_path, bbox_inches="tight")
    plt.close(fig)


def plot_equilibrium_distribution(
    merged_eq: pd.DataFrame,
    team_f_star: float,
    f_thresh: float,
    save_path: Path,
) -> None:
    """
    Biểu đồ 2: Phân phối điểm cân bằng dài hạn cá nhân F*_i (Boxplot + Histogram/Scatter)
    chứng minh lịch Optimized hội tụ các giám thị sát về điểm cân bằng chung F*.
    """
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5), dpi=150)

    # Subplot 1: Boxplot + Jitter points
    ax1 = axes[0]
    data_box = [
        merged_eq["individual_f_star_baseline"].values,
        merged_eq["individual_f_star_optimized"].values,
    ]
    bp = ax1.boxplot(
        data_box,
        tick_labels=["Baseline Schedule", "Optimized Schedule (M2)"],
        patch_artist=True,
        widths=0.45,
    )
    colors = ["#ff9999", "#99ccff"]
    for patch, color in zip(bp["boxes"], colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.75)

    ax1.axhline(team_f_star, color="darkgreen", linestyle="-.", linewidth=1.5, label=f"Target Equilibrium F* = {team_f_star:.2f}")
    ax1.axhline(f_thresh, color="darkorange", linestyle=":", linewidth=1.6, label=f"Soft Threshold = {f_thresh:.2f}")
    ax1.set_title("Distribution of Individual Long-Run Equilibria (F*_i)", fontsize=11, fontweight="bold")
    ax1.set_ylabel("Equilibrium Fatigue F*_i (Equivalent Shifts)")
    ax1.grid(True, axis="y", linestyle="--", alpha=0.5)
    ax1.legend(loc="upper right", fontsize=8.5)

    # Subplot 2: Sorted Lorentz-style / Rank Curve of F*_i
    ax2 = axes[1]
    ranks = np.arange(1, len(merged_eq) + 1)
    sorted_base = np.sort(merged_eq["individual_f_star_baseline"].values)
    sorted_opt = np.sort(merged_eq["individual_f_star_optimized"].values)

    ax2.plot(ranks, sorted_base, "r--o", markersize=3.5, label="Baseline Sorted F*_i")
    ax2.plot(ranks, sorted_opt, "b-s", markersize=3.5, label="Optimized Sorted F*_i")
    ax2.axhline(team_f_star, color="darkgreen", linestyle="-.", linewidth=1.5, label="Ideal Equal-Load Equilibrium F*")
    ax2.axhline(f_thresh, color="darkorange", linestyle=":", linewidth=1.5, label="Soft Fatigue Threshold")
    ax2.set_title("Sorted Individual Equilibria Across Roster (N Invigilators)", fontsize=11, fontweight="bold")
    ax2.set_xlabel("Invigilator Rank (Sorted by Equilibrium Fatigue)")
    ax2.set_ylabel("Individual Equilibrium F*_i (Equivalent Shifts)")
    ax2.grid(True, linestyle="--", alpha=0.5)
    ax2.legend(loc="upper left", fontsize=8.5)

    plt.tight_layout()
    plt.savefig(save_path, bbox_inches="tight")
    plt.close(fig)


def main(
    period_inputs_path: str | Path = "m4_dynamics/period_inputs.csv",
    calibration_summary_path: str | Path = "m4_dynamics/calibration_summary.csv",
    schedule_path: str | Path = "m2_ilp/schedule.csv",
    output_dir: str | Path = "m4_dynamics",
    num_cycles: int = 5,
    threshold_multiplier: float = 1.25,
) -> Dict:
    """Run M4-F using the prepared M4-A data and optimized M2 schedule."""
    period_inputs_path = Path(period_inputs_path)
    calibration_summary_path = Path(calibration_summary_path)
    schedule_path = Path(schedule_path)
    output_dir = Path(output_dir)

    for input_path in (period_inputs_path, calibration_summary_path, schedule_path):
        if not input_path.is_file():
            raise FileNotFoundError(f"Required M4-F input not found: {input_path}")
    if num_cycles < 1:
        raise ValueError("num_cycles must be at least 1")
    if threshold_multiplier <= 0:
        raise ValueError("threshold_multiplier must be positive")

    baseline_period_df = pd.read_csv(period_inputs_path)
    calibration = pd.read_csv(calibration_summary_path)
    schedule = pd.read_csv(schedule_path)
    if calibration.empty:
        raise ValueError(f"Calibration summary is empty: {calibration_summary_path}")
    required_schedule_columns = {"invigilator_id", "session_id", "assigned"}
    missing = required_schedule_columns - set(schedule.columns)
    if missing:
        raise ValueError(f"Optimized schedule is missing columns: {sorted(missing)}")

    # M2 stores one row per invigilator/session. Convert assigned sessions to
    # the same P1-P4 counts and rest-day measure used by the M4 simulation.
    schedule["assigned"] = pd.to_numeric(schedule["assigned"], errors="raise")
    assigned = schedule.loc[schedule["assigned"] > 0].copy()
    assigned["work_date"] = pd.to_datetime(
        assigned["session_id"].astype(str).str.slice(0, 8), format="%Y%m%d", errors="raise"
    ).dt.date
    period_rows = baseline_period_df[
        ["invigilator_id", "period_id", "period_days"]
    ].drop_duplicates().copy()
    period_dates = {
        row.period_id: (pd.Timestamp(row.start_date).date(), pd.Timestamp(row.end_date).date())
        for row in baseline_period_df[["period_id", "start_date", "end_date"]].drop_duplicates().itertuples(index=False)
    }
    period_lookup = {
        period_id: (start, end)
        for period_id, (start, end) in period_dates.items()
    }
    roster_ids = set(period_rows["invigilator_id"].astype(str))
    unknown_ids = set(assigned["invigilator_id"].astype(str)) - roster_ids
    if unknown_ids:
        raise ValueError(f"Optimized schedule contains IDs outside the M4 roster: {sorted(unknown_ids)[:5]}")
    assigned["invigilator_id"] = assigned["invigilator_id"].astype(str)

    period_rows["invigilator_id"] = period_rows["invigilator_id"].astype(str)
    assignment_counts = {}
    working_days = {}
    for row in period_rows.itertuples(index=False):
        start_date, end_date = period_lookup[row.period_id]
        work = assigned.loc[
            (assigned["invigilator_id"] == row.invigilator_id)
            & assigned["work_date"].between(start_date, end_date)
        ]
        key = (row.invigilator_id, row.period_id)
        assignment_counts[key] = len(work)
        working_days[key] = work["work_date"].nunique()
    period_rows["assignment_count"] = [assignment_counts[(r.invigilator_id, r.period_id)] for r in period_rows.itertuples(index=False)]
    period_rows["working_days"] = [working_days[(r.invigilator_id, r.period_id)] for r in period_rows.itertuples(index=False)]
    period_rows["rest_days"] = period_rows["period_days"] - period_rows["working_days"]

    summary = calibration.iloc[0]
    params = calibrate_from_baseline_summary(
        float(summary["average_weekly_workload"]),
        float(summary["average_weekly_rest"]),
        b=1.0,
        r=0.05,
    )
    result = build_m4f_fairness_outputs(
        baseline_period_df,
        period_rows,
        params,
        output_dir=output_dir,
        num_cycles=num_cycles,
        threshold_multiplier=threshold_multiplier,
    )
    print(f"[M4-F] Fairness outputs written to {output_dir.resolve()}")
    print(json.dumps(result["theoretical_equilibrium_fairness"]["improvement"], indent=2))
    return result


if __name__ == "__main__":
    main()
