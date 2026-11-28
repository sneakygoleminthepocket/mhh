from typing import Any, Dict, List, Optional, Tuple, Union
import json
import math
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

MODULE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = MODULE_DIR.parent

DEFAULT_PERIOD_INPUTS_PATH = MODULE_DIR / "period_inputs.csv"
DEFAULT_CALIBRATED_PARAMS_PATH = MODULE_DIR / "calibrated_parameters.json"
DEFAULT_FIXED_POINT_PATH = MODULE_DIR / "fixed_point.json"
DEFAULT_PROCESSED_DATA_PATH = PROJECT_ROOT / "data" / "processed_data.csv"
DEFAULT_OPTIMIZED_SCHEDULE_PATH = PROJECT_ROOT / "m2_ilp" / "schedule_optimized.csv"
DEFAULT_BINARY_SCHEDULE_PATH = PROJECT_ROOT / "m2_ilp" / "schedule.csv"

PERIOD_ORDER = ["P1", "P2", "P3", "P4"]
EXPECTED_OBSERVATION_DAYS = 27
EXPECTED_PERIOD_DAYS = {"P1": 7, "P2": 7, "P3": 7, "P4": 6}
REQUIRED_PERIOD_COLUMNS = {
    "invigilator_id",
    "period_id",
    "start_date",
    "end_date",
    "period_days",
    "assignment_count",
    "working_days",
    "rest_days",
}
ROLE_NAMES = {
    "cbct": "CBCT",
    "thư ký": "Secretary",
    "secretary": "Secretary",
    "trưởng hđ": "Chair",
    "chair": "Chair",
}
FIXED_ROLE_CANONICAL = {"Secretary", "Chair"}


# ===================================
# TASK M4-F: VALIDATE AND LOAD INPUTS
# ===================================
# RESOLVE DEFAULT M2 SCHEDULE PATH (PREFER SCHEDULE_OPTIMIZED, FALLBACK TO SCHEDULE)
def resolve_default_schedule_path() -> Path:
    if DEFAULT_OPTIMIZED_SCHEDULE_PATH.is_file():
        return DEFAULT_OPTIMIZED_SCHEDULE_PATH
    return DEFAULT_BINARY_SCHEDULE_PATH


# VALIDATE M4-A PERIOD INPUTS CONTRACT (SECTION 6 OF M4-A SPEC)
def validate_period_inputs(
    df: pd.DataFrame,                   # Bảng period_inputs của Baseline hoặc Optimized
    name: str = "period_inputs",        # Tên định danh bảng dữ liệu để báo lỗi nếu có
) -> None:
    missing = REQUIRED_PERIOD_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"[{name}] Missing required columns: {sorted(missing)}")

    if df.empty:
        raise ValueError(f"[{name}] DataFrame is empty.")

    # 1. Chặn giá trị NaN ở mọi cột bắt buộc
    req_cols = sorted(REQUIRED_PERIOD_COLUMNS)
    if df[req_cols].isna().any().any():
        bad_cols = [col for col in req_cols if df[col].isna().any()]
        raise ValueError(f"[{name}] NaN values found in required columns: {bad_cols}")

    # 2. Chặn trùng cặp (invigilator_id, period_id) trước khi pivot
    inv_norm = df["invigilator_id"].astype(str).str.strip()
    per_norm = df["period_id"].astype(str).str.strip()
    dup_mask = pd.DataFrame({"inv": inv_norm, "per": per_norm}).duplicated()
    if dup_mask.any():
        raise ValueError(f"[{name}] Duplicate (invigilator_id, period_id) rows detected.")

    # 3. Check đủ 4 giai đoạn P1..P4 không thiếu, không thừa
    periods = set(per_norm.unique())
    if periods != set(PERIOD_ORDER):
        raise ValueError(f"[{name}] Period IDs mismatch {PERIOD_ORDER}: {sorted(periods)}")

    # 4. Check thứ tự thời gian P1 < P2 < P3 < P4, độ dài từng kỳ và tổng đúng 27 ngày
    period_meta = df[["period_id", "start_date", "end_date", "period_days"]].drop_duplicates()
    if len(period_meta) != 4:
        raise ValueError(f"[{name}] Inconsistent period metadata (expected 4 unique periods).")

    period_meta_sorted = period_meta.copy()
    period_meta_sorted["period_id"] = period_meta_sorted["period_id"].astype(str).str.strip()
    period_meta_sorted["start_dt"] = pd.to_datetime(period_meta_sorted["start_date"])
    period_meta_sorted["end_dt"] = pd.to_datetime(period_meta_sorted["end_date"])
    period_meta_sorted = period_meta_sorted.sort_values("start_dt").reset_index(drop=True)

    if period_meta_sorted["period_id"].tolist() != PERIOD_ORDER:
        raise ValueError(
            f"[{name}] Chronological period order must be {PERIOD_ORDER}, "
            f"got {period_meta_sorted['period_id'].tolist()}."
        )

    total_days = int(period_meta_sorted["period_days"].sum())
    if total_days != EXPECTED_OBSERVATION_DAYS:
        raise ValueError(
            f"[{name}] Total observation days must be {EXPECTED_OBSERVATION_DAYS}, got {total_days}."
        )

    for idx in range(len(period_meta_sorted)):
        pid = period_meta_sorted.loc[idx, "period_id"]
        p_days = int(period_meta_sorted.loc[idx, "period_days"])
        if p_days != EXPECTED_PERIOD_DAYS[pid]:
            raise ValueError(
                f"[{name}] Period {pid} must have {EXPECTED_PERIOD_DAYS[pid]} days, got {p_days}."
            )
        expected_days = (period_meta_sorted.loc[idx, "end_dt"] - period_meta_sorted.loc[idx, "start_dt"]).days + 1
        if p_days != expected_days:
            raise ValueError(f"[{name}] Period {pid} days mismatch dates.")
        if idx > 0:
            gap = (period_meta_sorted.loc[idx, "start_dt"] - period_meta_sorted.loc[idx - 1, "end_dt"]).days
            if gap != 1:
                raise ValueError(f"[{name}] Gap or overlap detected before period {pid}.")

    # 5. Check mỗi giám thị có đúng 4 bản ghi (không bỏ sót người 0 ca)
    counts_per_inv = pd.DataFrame({"inv": inv_norm, "per": per_norm}).groupby("inv")["per"].nunique()
    if (counts_per_inv != 4).any():
        bad_inv = counts_per_inv[counts_per_inv != 4].index.tolist()[:5]
        raise ValueError(f"[{name}] Invigilators missing period records: {bad_inv}")

    # 6. Check các bất biến số học: không âm, working_days <= assignment_count và working + rest == period_days
    if (df["assignment_count"] < 0).any() or (df["working_days"] < 0).any() or (df["rest_days"] < 0).any():
        raise ValueError(f"[{name}] Negative values found in assignment_count / working_days / rest_days.")

    if (df["working_days"] > df["assignment_count"]).any():
        raise ValueError(f"[{name}] Violated invariant: working_days <= assignment_count.")

    if not (df["working_days"] + df["rest_days"] == df["period_days"]).all():
        raise ValueError(f"[{name}] Violated invariant: working_days + rest_days == period_days.")


# LOAD AND CROSS-VERIFY CALIBRATED PARAMETERS FROM M4-B & M4-C
def load_calibrated_parameters(
    calibrated_params_path: Union[str, Path] = DEFAULT_CALIBRATED_PARAMS_PATH,  # File tham số đã chốt từ M4-B
    fixed_point_path: Optional[Union[str, Path]] = DEFAULT_FIXED_POINT_PATH,   # File điểm bất động từ M4-C để đối chiếu
) -> Dict[str, Any]:
    params_file = Path(calibrated_params_path)
    with params_file.open("r", encoding="utf-8-sig") as file:
        raw = json.load(file)

    if not isinstance(raw, dict):
        raise ValueError(f"[{calibrated_params_path}] Calibration JSON must contain an object.")

    required_keys = {"a", "b", "r", "average_weekly_workload", "average_weekly_rest"}
    missing = required_keys - set(raw.keys())
    if missing:
        raise ValueError(f"[{calibrated_params_path}] Missing required keys: {sorted(missing)}")

    a = float(raw["a"])
    b = float(raw["b"])
    r = float(raw["r"])
    l_bar = float(raw["average_weekly_workload"])
    rho_bar = float(raw["average_weekly_rest"])

    # 1. Kiểm tra miền hợp lệ của toàn bộ tham số M4-B trước khi chia (1 - a)
    if not all(math.isfinite(v) for v in (a, b, r, l_bar, rho_bar)):
        raise ValueError("All calibrated parameters must be finite.")
    if not (0.0 < a < 1.0):
        raise ValueError(f"Calibrated retention rate a={a} must satisfy 0 < a < 1.")
    if b <= 0.0 or r < 0.0:
        raise ValueError(f"Invalid coefficients b={b}, r={r}.")
    if l_bar <= 0.0 or rho_bar < 0.0:
        raise ValueError(f"Invalid calibration averages: l_bar={l_bar}, rho_bar={rho_bar}.")

    computed_fp = (b * l_bar - r * rho_bar) / (1.0 - a)
    f_star = float(raw["target_equilibrium"]) if "target_equilibrium" in raw else computed_fp
    if not math.isfinite(f_star) or f_star <= 0.0:
        raise ValueError(f"Invalid target equilibrium F*={f_star}.")
    if not math.isclose(computed_fp, f_star, rel_tol=1e-9, abs_tol=1e-9):
        raise ValueError(
            f"Inconsistent M4-B parameters: (b*l_bar - r*rho_bar)/(1-a)={computed_fp:.10f} != F*={f_star:.10f}."
        )

    # 2. Đối chiếu chéo với M4-C fixed_point.json nếu tồn tại (chuẩn dung sai 1e-9)
    verified_m4c = False
    if fixed_point_path and Path(fixed_point_path).is_file():
        with Path(fixed_point_path).open("r", encoding="utf-8-sig") as file:
            fp_data = json.load(file)
        if not isinstance(fp_data, dict) or "fixed_point" not in fp_data:
            raise ValueError(f"[{fixed_point_path}] Invalid fixed-point JSON structure.")
        fp_val = float(fp_data["fixed_point"])
        if not math.isclose(fp_val, f_star, rel_tol=1e-9, abs_tol=1e-9):
            raise ValueError(f"Mismatch between M4-B F*={f_star:.10f} and M4-C fixed_point={fp_val:.10f}.")
        for coef_key, expected_val in (("a", a), ("b", b), ("r", r)):
            if coef_key in fp_data:
                coef_val = float(fp_data[coef_key])
                if not math.isclose(coef_val, expected_val, rel_tol=1e-9, abs_tol=1e-9):
                    raise ValueError(
                        f"Mismatch between M4-B {coef_key}={expected_val:.10f} and M4-C {coef_key}={coef_val:.10f}."
                    )
        verified_m4c = True

    return {
        "a": a,
        "b": b,
        "r": r,
        "l_bar": l_bar,
        "rho_bar": rho_bar,
        "net_weekly_input": b * l_bar - r * rho_bar,
        "f_star_equilibrium": f_star,
        "source": str(calibrated_params_path),
        "verified_against_m4c_fixed_point": verified_m4c,
    }


# EXTRACT UNIQUE (DATE, SESSION ID, INVIGILATOR ID) PAIRS FROM M2 SCHEDULE
def extract_assigned_pairs(
    schedule_df: pd.DataFrame,          # DataFrame đọc từ m2_ilp/schedule.csv hoặc schedule_optimized.csv
) -> pd.DataFrame:
    cols_lower = {c.strip().lower(): c for c in schedule_df.columns}

    # 1. Schema 1: bảng nhị phân m2_ilp/schedule.csv (invigilator_id, session_id, assigned)
    if {"invigilator_id", "session_id", "assigned"}.issubset(cols_lower):
        inv_col = cols_lower["invigilator_id"]
        ses_col = cols_lower["session_id"]
        asg_col = cols_lower["assigned"]

        df = schedule_df[[inv_col, ses_col, asg_col]].copy()
        df[asg_col] = pd.to_numeric(df[asg_col], errors="raise")
        df = df.loc[df[asg_col] > 0.5, [inv_col, ses_col]].copy()
        df.columns = ["invigilator_id", "session_id"]
        df["invigilator_id"] = df["invigilator_id"].astype(str).str.strip()
        df["session_id"] = df["session_id"].astype(str).str.strip()
        df["work_date"] = pd.to_datetime(df["session_id"].str.slice(0, 8), format="%Y%m%d", errors="raise")
        return df.drop_duplicates(subset=["work_date", "session_id", "invigilator_id"])

    # 2. Schema 2: bảng phân công chuẩn m2_ilp/schedule_optimized.csv (Date, Session ID, Invigilator ID)
    if {"invigilator id", "session id"}.issubset(cols_lower):
        inv_col = cols_lower["invigilator id"]
        ses_col = cols_lower["session id"]
        date_col = cols_lower.get("date")

        keep_cols = [inv_col, ses_col] + ([date_col] if date_col else [])
        df = schedule_df[keep_cols].dropna(subset=[inv_col, ses_col]).copy()
        df["invigilator_id"] = df[inv_col].astype(str).str.strip()
        df["session_id"] = df[ses_col].astype(str).str.strip()
        if date_col:
            df["work_date"] = pd.to_datetime(df[date_col], errors="raise")
        else:
            df["work_date"] = pd.to_datetime(df["session_id"].str.slice(0, 8), format="%Y%m%d", errors="raise")
        return df[["invigilator_id", "session_id", "work_date"]].drop_duplicates(
            subset=["work_date", "session_id", "invigilator_id"]
        )

    raise ValueError(
        "Unsupported M2 schedule schema. Expected ['invigilator_id', 'session_id', 'assigned'] "
        "or ['Date', 'Session ID', 'Invigilator ID']."
    )


# EXTRACT FIXED-ROLE ASSIGNMENTS (THƯ KÝ, TRƯỞNG HĐ) FROM PROCESSED DATA
def extract_fixed_role_pairs(
    processed_data_path: Union[str, Path],  # Đường dẫn data/processed_data.csv
) -> pd.DataFrame:
    df = pd.read_csv(processed_data_path, encoding="utf-8-sig")
    cols_lower = {c.strip().lower(): c for c in df.columns}
    required = {"invigilator id", "session id", "roles"}
    if not required.issubset(cols_lower):
        raise ValueError(f"[{processed_data_path}] Missing columns: {sorted(required - set(cols_lower))}")

    role_col = cols_lower["roles"]
    inv_col = cols_lower["invigilator id"]
    ses_col = cols_lower["session id"]
    date_col = cols_lower.get("date")

    # 1. Ánh xạ vai trò theo đúng quy ước M4-A (loại bỏ NaN và CBCT, chỉ giữ Thư ký / Trưởng HĐ)
    canonical_roles = df[role_col].map(
        lambda val: ROLE_NAMES.get(str(val).strip().casefold().rsplit("_", 1)[-1])
        if pd.notna(val) and str(val).strip()
        else None
    )
    fixed_mask = canonical_roles.isin(FIXED_ROLE_CANONICAL)

    fixed_df = df.loc[fixed_mask].dropna(subset=[inv_col, ses_col]).copy()
    fixed_df["invigilator_id"] = fixed_df[inv_col].astype(str).str.strip()
    fixed_df["session_id"] = fixed_df[ses_col].astype(str).str.strip()
    if date_col:
        fixed_df["work_date"] = pd.to_datetime(fixed_df[date_col], errors="raise")
    else:
        fixed_df["work_date"] = pd.to_datetime(fixed_df["session_id"].str.slice(0, 8), format="%Y%m%d", errors="raise")

    return fixed_df[["invigilator_id", "session_id", "work_date"]].drop_duplicates(
        subset=["work_date", "session_id", "invigilator_id"]
    )


# AGGREGATE OPTIMIZED M2 SCHEDULE INTO M4-A P1..P4 PERIOD SCHEMA
def build_optimized_period_inputs(
    baseline_period_df: pd.DataFrame,                                   # Bảng period_inputs.csv của Baseline từ M4-A
    schedule_df: pd.DataFrame,                                          # Bảng lịch tối ưu từ Module 2
    processed_data_path: Optional[Union[str, Path]] = DEFAULT_PROCESSED_DATA_PATH,  # File gốc để ghép 53 ca Thư ký/Trưởng HĐ nếu thiếu
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    assigned = extract_assigned_pairs(schedule_df)
    raw_opt_count = int(len(assigned))
    baseline_total = int(baseline_period_df["assignment_count"].sum())

    # 1. Nếu lịch M2 chỉ có CBCT (716 ca < 769 ca), tự động ghép vai trò cố định từ processed_data.csv
    fixed_roles_merged = False
    fixed_roles_added = 0
    overlap_conflicts = 0
    if raw_opt_count < baseline_total and processed_data_path and Path(processed_data_path).is_file():
        fixed_pairs = extract_fixed_role_pairs(processed_data_path)
        combined = pd.concat([assigned, fixed_pairs], ignore_index=True).drop_duplicates(
            subset=["work_date", "session_id", "invigilator_id"]
        )
        overlap_conflicts = int(raw_opt_count + len(fixed_pairs) - len(combined))
        if overlap_conflicts > 0:
            warnings.warn(
                f"Detected {overlap_conflicts} duplicate/conflicting assignment(s) between "
                f"M2 schedule and fixed roles from '{processed_data_path}'.",
                UserWarning,
            )
        fixed_roles_added = int(len(combined) - raw_opt_count)
        assigned = combined
        fixed_roles_merged = fixed_roles_added > 0
    elif raw_opt_count < baseline_total:
        warnings.warn(
            f"Optimized schedule has {raw_opt_count} assignments vs Baseline {baseline_total} "
            f"(missing {baseline_total - raw_opt_count} fixed-role assignments: Thư ký / Trưởng HĐ). "
            f"Provide '{processed_data_path}' or 'm2_ilp/schedule_optimized.csv' for an exact 3-role comparison.",
            UserWarning,
        )

    # 2. Giữ trọn vẹn danh sách N giám thị và 4 kỳ P1..P4 giống Baseline
    template = (
        baseline_period_df[["invigilator_id", "period_id", "start_date", "end_date", "period_days"]]
        .drop_duplicates()
        .copy()
    )
    template["invigilator_id"] = template["invigilator_id"].astype(str).str.strip()
    roster_ids = set(template["invigilator_id"])
    unknown_ids = set(assigned["invigilator_id"]) - roster_ids
    if unknown_ids:
        raise ValueError(f"Optimized schedule contains unknown invigilator IDs: {sorted(unknown_ids)[:5]}")

    # 3. Ánh xạ ngày thi -> kỳ P1..P4 (vectorized qua IntervalIndex)
    periods_meta = (
        baseline_period_df[["period_id", "start_date", "end_date", "period_days"]]
        .drop_duplicates()
        .copy()
    )
    periods_meta["start_dt"] = pd.to_datetime(periods_meta["start_date"])
    periods_meta["end_dt"] = pd.to_datetime(periods_meta["end_date"])
    periods_meta = periods_meta.sort_values("start_dt").reset_index(drop=True)

    intervals = pd.IntervalIndex.from_arrays(periods_meta["start_dt"], periods_meta["end_dt"], closed="both")
    idx_pos = intervals.get_indexer(assigned["work_date"])
    if (idx_pos < 0).any():
        bad_dates = sorted(assigned.loc[idx_pos < 0, "work_date"].dt.strftime("%Y-%m-%d").unique())
        raise ValueError(f"Optimized schedule has dates outside M4-A window: {bad_dates[:5]}")

    assigned = assigned.copy()
    assigned["period_id"] = periods_meta["period_id"].iloc[idx_pos].values

    # 4. Đếm số ca, số ngày làm việc (distinct dates), số ngày nghỉ theo đúng M4-A Section 4.1
    grouped = (
        assigned.groupby(["invigilator_id", "period_id"], as_index=False)
        .agg(
            assignment_count=("session_id", "count"),
            working_days=("work_date", "nunique"),
        )
    )

    opt_period_df = template.merge(grouped, on=["invigilator_id", "period_id"], how="left")
    opt_period_df["assignment_count"] = opt_period_df["assignment_count"].fillna(0).astype(int)
    opt_period_df["working_days"] = opt_period_df["working_days"].fillna(0).astype(int)
    opt_period_df["rest_days"] = opt_period_df["period_days"].astype(int) - opt_period_df["working_days"]

    validate_period_inputs(opt_period_df, name="optimized_period_inputs")

    opt_total = int(opt_period_df["assignment_count"].sum())
    if opt_total != baseline_total:
        warnings.warn(
            f"Optimized total assignments ({opt_total}) do not match Baseline total ({baseline_total}); "
            f"difference = {opt_total - baseline_total}.",
            UserWarning,
        )

    scope_audit: Dict[str, Any] = {
        "baseline_total_assignments": baseline_total,
        "optimized_raw_assignments": raw_opt_count,
        "fixed_roles_merged": fixed_roles_merged,
        "fixed_roles_added": fixed_roles_added,
        "fixed_role_overlap_conflicts": overlap_conflicts,
        "optimized_total_assignments": opt_total,
        "total_assignments_match": baseline_total == opt_total,
        "invigilator_count": int(len(roster_ids)),
    }
    return opt_period_df, scope_audit


# =====================================================
# TASK M4-F: FAIRNESS METRICS & TRAJECTORY SIMULATION
# =====================================================
# COMPUTE GINI INEQUALITY COEFFICIENT (0 = PERFECTLY EQUAL)
def compute_gini(
    values: np.ndarray,                 # Vector trạng thái mệt mỏi của N giám thị
) -> float:
    arr = np.clip(np.asarray(values, dtype=float), 0.0, None)
    total = float(np.sum(arr))
    if arr.size == 0 or math.isclose(total, 0.0, abs_tol=1e-12):
        return 0.0
    sorted_arr = np.sort(arr)
    n = arr.size
    index = np.arange(1, n + 1, dtype=float)
    return float(np.sum((2.0 * index - n - 1.0) * sorted_arr) / (n * total))


# COMPUTE JAIN'S FAIRNESS INDEX IN (0, 1] (1 = PERFECTLY FAIR)
def compute_jains_index(
    values: np.ndarray,                 # Vector trạng thái mệt mỏi của N giám thị
) -> float:
    arr = np.clip(np.asarray(values, dtype=float), 0.0, None)
    sum_sq = float(np.sum(arr ** 2))
    if arr.size == 0 or math.isclose(sum_sq, 0.0, abs_tol=1e-12):
        return 1.0
    return float((float(np.sum(arr)) ** 2) / (arr.size * sum_sq))


# EVALUATE ALL SPREAD & FAIRNESS METRICS FOR A FATIGUE VECTOR (UNIT: EQUIVALENT SHIFTS)
def evaluate_fairness_vector(
    f_vec: np.ndarray,                  # Vector F_n hoặc F* của N giám thị
    threshold: float,                   # Ngưỡng trần mệt mỏi mềm F_thresh (ca trực tương đương)
) -> Dict[str, Any]:
    f_arr = np.asarray(f_vec, dtype=float)
    if f_arr.size == 0:
        raise ValueError("f_vec must contain at least one value.")

    mean_val = float(np.mean(f_arr))
    max_val = float(np.max(f_arr))
    min_val = float(np.min(f_arr))
    spread_max_min = max_val - min_val
    std_val = float(np.std(f_arr, ddof=0))
    var_val = float(np.var(f_arr, ddof=0))
    iqr_val = float(np.percentile(f_arr, 75) - np.percentile(f_arr, 25))
    l1_dev = float(np.mean(np.abs(f_arr - mean_val)))

    # Ràng buộc mềm: giữ mọi quỹ đạo dưới ngưỡng trần F_thresh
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


# SIMULATE TILED FATIGUE TRAJECTORIES & INDIVIDUAL FIXED POINTS F*_i
def simulate_schedule_trajectories(
    period_inputs_df: pd.DataFrame,     # Bảng P1..P4 của Baseline hoặc Optimized
    params: Dict[str, Any],             # Bộ tham số cố định (a, b, r, f_star_equilibrium) từ M4-B
    num_cycles: int = 5,                # Số chu kỳ lặp (5 chu kỳ x 4 kỳ = 20 bước thời gian)
    f0: float = 0.0,                    # Trạng thái mệt mỏi khởi tạo F_{i,0}
    clamp_non_negative: bool = False,   # False: hệ tuyến tính chuẩn M4-B/C/D (F_n thuộc R); True: kẹp vật lý >= 0
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    a = float(params["a"])
    b = float(params["b"])
    r = float(params["r"])
    team_f_star = float(params["f_star_equilibrium"])

    df = period_inputs_df.copy()
    df["invigilator_id"] = df["invigilator_id"].astype(str).str.strip()
    df["period_id"] = df["period_id"].astype(str).str.strip()
    invigilators = sorted(df["invigilator_id"].unique())
    obs_days = int(df[["period_id", "period_days"]].drop_duplicates()["period_days"].sum())

    piv_load = (
        df.pivot(index="invigilator_id", columns="period_id", values="assignment_count")
        .reindex(index=invigilators, columns=PERIOD_ORDER)
        .fillna(0.0)
    )
    piv_rest = (
        df.pivot(index="invigilator_id", columns="period_id", values="rest_days")
        .reindex(index=invigilators, columns=PERIOD_ORDER)
        .fillna(0.0)
    )

    # 1. Tính tải/nghỉ trung bình tuần quy đổi (7/27) và điểm cân bằng cá nhân F*_i (giữ raw float để tránh sai số làm tròn kép)
    total_assign = piv_load.sum(axis=1)
    total_rest = piv_rest.sum(axis=1)
    weekly_load_i = (7.0 / obs_days) * total_assign
    weekly_rest_i = (7.0 / obs_days) * total_rest

    f_star_raw_i = (b * weekly_load_i - r * weekly_rest_i) / (1.0 - a)
    f_star_i = np.maximum(0.0, f_star_raw_i) if clamp_non_negative else f_star_raw_i

    inv_eq_df = pd.DataFrame({
        "invigilator_id": invigilators,
        "total_assignments_27d": total_assign.astype(int).values,
        "total_rest_days_27d": total_rest.astype(int).values,
        "weekly_equiv_load": weekly_load_i.values,
        "weekly_equiv_rest": weekly_rest_i.values,
        "individual_f_star_raw": f_star_raw_i.values,
        "individual_f_star": f_star_i.values,
    })

    # 2. Lặp hệ thức truy hồi qua các kỳ thực tế P1..P4 (không kéo dài P4 thành 7 ngày)
    current_f = np.full(len(invigilators), float(f0), dtype=float)
    f_star_arr = f_star_i.values

    step_frames: List[pd.DataFrame] = [
        pd.DataFrame({
            "step": 0,
            "cycle": 0,
            "period_id": "INIT",
            "invigilator_id": invigilators,
            "assignment_count": 0,
            "rest_days": 0,
            "fatigue": current_f.copy(),
            "individual_f_star": f_star_arr.copy(),
            "team_f_star": team_f_star,
        })
    ]

    step = 0
    for c in range(1, num_cycles + 1):
        for p_id in PERIOD_ORDER:
            step += 1
            loads = piv_load[p_id].values
            rests = piv_rest[p_id].values
            next_f = a * current_f + b * loads - r * rests
            current_f = np.maximum(0.0, next_f) if clamp_non_negative else next_f
            step_frames.append(
                pd.DataFrame({
                    "step": step,
                    "cycle": c,
                    "period_id": p_id,
                    "invigilator_id": invigilators,
                    "assignment_count": loads.astype(int),
                    "rest_days": rests.astype(int),
                    "fatigue": current_f.copy(),
                    "individual_f_star": f_star_arr.copy(),
                    "team_f_star": team_f_star,
                })
            )

    traj_df = pd.concat(step_frames, ignore_index=True)
    return traj_df, inv_eq_df


# VERIFY DIRECTION B THEOREM: EQUAL WEEKLY LOAD DRIVES SPREAD -> 0 AT RATE a^n
def verify_equal_load_convergence(
    params: Dict[str, Any],                        # Bộ tham số cố định (a, b, r, l_bar, rho_bar, f_star_equilibrium)
    initial_fatigue: Optional[np.ndarray] = None,  # Vector khởi tạo F_0 bất đồng đều (mặc định: phân phối mẫu đa trị)
    num_steps: int = 100,                          # Số tuần lặp (khớp chuẩn 100 tuần của M4-D)
    atol: float = 1e-9,                            # Ngưỡng dung sai hội tụ (khớp chuẩn 1e-9 của M4-D)
) -> Dict[str, Any]:
    if isinstance(num_steps, bool) or not isinstance(num_steps, (int, np.integer)) or num_steps < 0:
        raise ValueError("num_steps must be a nonnegative integer.")
    if not math.isfinite(atol) or atol < 0.0:
        raise ValueError("atol must be finite and nonnegative.")

    a = float(params["a"])
    b = float(params["b"])
    r = float(params["r"])
    l_bar = float(params["l_bar"])
    rho_bar = float(params["rho_bar"])
    f_star = float(params["f_star_equilibrium"])

    if initial_fatigue is None:
        current_f = np.array([0.0, 0.5 * f_star, 1.5 * f_star, 2.0 * f_star], dtype=float)
    else:
        current_f = np.asarray(initial_fatigue, dtype=float).copy()

    if current_f.ndim != 1 or current_f.size == 0 or not np.isfinite(current_f).all():
        raise ValueError("initial_fatigue must be a nonempty finite 1D vector.")

    # 1. Ghi nhận độ phân tán ban đầu trước khi áp tải tuần đồng đều (l_bar, rho_bar)
    initial_spread = float(np.ptp(current_f))
    initial_variance = float(np.var(current_f, ddof=0))
    weekly_net = b * l_bar - r * rho_bar

    # 2. Lặp hệ tuyến tính thuần túy trong num_steps tuần
    for _ in range(int(num_steps)):
        current_f = a * current_f + weekly_net

    final_spread = float(np.ptp(current_f))
    final_variance = float(np.var(current_f, ddof=0))
    theoretical_final_spread = float((a ** num_steps) * initial_spread)
    theoretical_final_variance = float((a ** (2 * num_steps)) * initial_variance)
    one_step_residual = float(abs((a * f_star + weekly_net) - f_star))
    max_abs_error_to_f_star = float(np.max(np.abs(current_f - f_star)))

    # 3. Đối chiếu tỷ lệ co hình học a^n, a^(2n) và hội tụ về F*
    geometric_decay_verified = bool(
        math.isclose(final_spread, theoretical_final_spread, rel_tol=1e-9, abs_tol=1e-12)
        and math.isclose(final_variance, theoretical_final_variance, rel_tol=1e-9, abs_tol=1e-12)
    )
    converged_to_f_star = bool(
        max_abs_error_to_f_star <= atol
        and final_spread <= atol
        and one_step_residual <= atol
    )

    return {
        "num_steps": int(num_steps),
        "atol": float(atol),
        "initial_spread": round(initial_spread, 6),
        "final_spread": final_spread,
        "theoretical_final_spread": theoretical_final_spread,
        "initial_variance": round(initial_variance, 6),
        "final_variance": final_variance,
        "theoretical_final_variance": theoretical_final_variance,
        "one_step_residual": one_step_residual,
        "max_abs_error_to_f_star": max_abs_error_to_f_star,
        "geometric_decay_verified": geometric_decay_verified,
        "converged_to_f_star": converged_to_f_star,
    }


# PERCENT REDUCTION HELPER
def pct_reduction(
    baseline_val: float,                # Giá trị chỉ số ở lịch gốc Baseline
    optimized_val: float,               # Giá trị chỉ số ở lịch tối ưu M2
) -> float:
    if math.isclose(baseline_val, 0.0, abs_tol=1e-12):
        return 0.0
    return round(100.0 * (baseline_val - optimized_val) / abs(baseline_val), 2)


# FORMAT REDUCTION PERCENTAGE SAFELY WITHOUT DOUBLE MINUS
def format_reduction_pct(
    reduction_val: float,               # Phần trăm giảm (dương = giảm, âm = tăng)
) -> str:
    if reduction_val >= 0.0:
        return f"-{reduction_val:.2f}%"
    return f"+{abs(reduction_val):.2f}%"


# =====================================================
# TASK M4-F: VISUALIZATION FOR REPORT & MODULE 5
# =====================================================
# PLOT 1: TIME-SERIES SPREAD & FATIGUE ENVELOPE COMPARISON
def plot_fairness_trajectories(
    fairness_ts_df: pd.DataFrame,       # Bảng chuỗi thời gian fairness_comparison.csv
    save_path: Union[str, Path],        # Đường dẫn lưu hình PNG
) -> None:
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    fig = Figure(figsize=(14, 5.2), dpi=150)
    FigureCanvasAgg(fig)
    ax1 = fig.add_subplot(1, 2, 1)
    ax2 = fig.add_subplot(1, 2, 2)
    steps = fairness_ts_df["step"]

    # 1. Subplot 1: Max-Min Spread & Standard Deviation theo thời gian
    ax1.plot(steps, fairness_ts_df["baseline_spread_max_min"], "r--o", markersize=4, label="Baseline: Max–Min Spread")
    ax1.plot(steps, fairness_ts_df["optimized_spread_max_min"], "b-s", markersize=4, label="Optimized (M2): Max–Min Spread")
    ax1.plot(steps, fairness_ts_df["baseline_std_fatigue"], "r:", linewidth=1.8, label="Baseline: Std Dev (σ)")
    ax1.plot(steps, fairness_ts_df["optimized_std_fatigue"], "b-.", linewidth=1.8, label="Optimized (M2): Std Dev (σ)")
    ax1.set_title("Long-Run Fatigue Spread Comparison Over Time", fontsize=11, fontweight="bold")
    ax1.set_xlabel("Time Step n (Observation Periods P1–P4 Tiled)")
    ax1.set_ylabel("Fatigue Spread (Equivalent Shifts)")
    ax1.grid(True, linestyle="--", alpha=0.5)
    ax1.legend(loc="upper left", fontsize=8.5)

    # 2. Subplot 2: Dải bao [Min, Max], Điểm cân bằng F* và Ngưỡng mệt mỏi mềm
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

    f_star_val = float(fairness_ts_df["team_f_star"].iloc[0])
    thresh_val = float(fairness_ts_df["fatigue_threshold"].iloc[0])
    ax2.axhline(0.0, color="gray", linestyle="-", linewidth=0.9, alpha=0.55)
    ax2.axhline(f_star_val, color="darkgreen", linestyle="-.", linewidth=1.5, label=f"Team Equilibrium F* = {f_star_val:.2f}")
    ax2.axhline(thresh_val, color="darkorange", linestyle=":", linewidth=1.8, label=f"Soft Threshold = {thresh_val:.2f}")
    ax2.set_title("Fatigue Envelope & Threshold Compliance", fontsize=11, fontweight="bold")
    ax2.set_xlabel("Time Step n (Observation Periods P1–P4 Tiled)")
    ax2.set_ylabel("Fatigue State F_n (Equivalent Shifts)")
    ax2.grid(True, linestyle="--", alpha=0.5)
    ax2.legend(loc="upper left", fontsize=8.5)

    fig.tight_layout()
    fig.savefig(str(save_path), bbox_inches="tight")
    fig.clear()


# PLOT 2: INDIVIDUAL LONG-RUN EQUILIBRIA DISTRIBUTION (BOXPLOT + SORTED RANK CURVE)
def plot_equilibrium_distribution(
    merged_eq: pd.DataFrame,            # Bảng đối chiếu điểm cân bằng F*_i của N giám thị
    team_f_star: float,                 # Điểm cân bằng mục tiêu chung F*
    f_thresh: float,                    # Ngưỡng mệt mỏi mềm F_thresh
    save_path: Union[str, Path],        # Đường dẫn lưu hình PNG
) -> None:
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    fig = Figure(figsize=(13.5, 5), dpi=150)
    FigureCanvasAgg(fig)
    ax1 = fig.add_subplot(1, 2, 1)
    ax2 = fig.add_subplot(1, 2, 2)

    # 1. Subplot 1: Boxplot so sánh phân phối F*_i
    data_box = [
        merged_eq["individual_f_star_baseline"].values,
        merged_eq["individual_f_star_optimized"].values,
    ]
    bp = ax1.boxplot(data_box, patch_artist=True, widths=0.45)
    ax1.set_xticks([1, 2])
    ax1.set_xticklabels(["Baseline Schedule", "Optimized Schedule (M2)"])
    for patch, color in zip(bp["boxes"], ["#ff9999", "#99ccff"]):
        patch.set_facecolor(color)
        patch.set_alpha(0.75)

    ax1.axhline(0.0, color="gray", linestyle="-", linewidth=0.9, alpha=0.55)
    ax1.axhline(team_f_star, color="darkgreen", linestyle="-.", linewidth=1.5, label=f"Target Equilibrium F* = {team_f_star:.2f}")
    ax1.axhline(f_thresh, color="darkorange", linestyle=":", linewidth=1.6, label=f"Soft Threshold = {f_thresh:.2f}")
    ax1.set_title("Distribution of Individual Long-Run Equilibria (F*_i)", fontsize=11, fontweight="bold")
    ax1.set_ylabel("Equilibrium Fatigue F*_i (Equivalent Shifts)")
    ax1.grid(True, axis="y", linestyle="--", alpha=0.5)
    ax1.legend(loc="upper right", fontsize=8.5)

    # 2. Subplot 2: Đường cong xếp hạng F*_i tăng dần qua N giám thị
    ranks = np.arange(1, len(merged_eq) + 1)
    sorted_base = np.sort(merged_eq["individual_f_star_baseline"].values)
    sorted_opt = np.sort(merged_eq["individual_f_star_optimized"].values)

    ax2.plot(ranks, sorted_base, "r--o", markersize=3.5, label="Baseline Sorted F*_i")
    ax2.plot(ranks, sorted_opt, "b-s", markersize=3.5, label="Optimized Sorted F*_i")
    ax2.axhline(0.0, color="gray", linestyle="-", linewidth=0.9, alpha=0.55)
    ax2.axhline(team_f_star, color="darkgreen", linestyle="-.", linewidth=1.5, label=f"Ideal Equal-Load Equilibrium F* = {team_f_star:.2f}")
    ax2.axhline(f_thresh, color="darkorange", linestyle=":", linewidth=1.5, label=f"Soft Fatigue Threshold = {f_thresh:.2f}")
    ax2.set_title("Sorted Individual Equilibria Across Roster (N Invigilators)", fontsize=11, fontweight="bold")
    ax2.set_xlabel("Invigilator Rank (Sorted by Equilibrium Fatigue)")
    ax2.set_ylabel("Individual Equilibrium F*_i (Equivalent Shifts)")
    ax2.grid(True, linestyle="--", alpha=0.5)
    ax2.legend(loc="upper left", fontsize=8.5)

    fig.tight_layout()
    fig.savefig(str(save_path), bbox_inches="tight")
    fig.clear()


# =====================================================
# TASK M4-F: PACKAGED PIPELINE FOR RUN_ALL & MODULE 5
# =====================================================
# GET PACKAGED FAIRNESS ANALYSIS & EXPORT M5-READY OUTPUTS
def get_fairness_analysis(
    period_inputs_path: Union[str, Path] = DEFAULT_PERIOD_INPUTS_PATH,               # File P1..P4 lịch gốc từ M4-A
    calibrated_params_path: Union[str, Path] = DEFAULT_CALIBRATED_PARAMS_PATH,       # File tham số cố định từ M4-B
    fixed_point_path: Optional[Union[str, Path]] = DEFAULT_FIXED_POINT_PATH,         # File điểm bất động từ M4-C
    schedule_path: Optional[Union[str, Path]] = None,                                # File lịch tối ưu từ Module 2 (ưu tiên schedule_optimized.csv)
    processed_data_path: Optional[Union[str, Path]] = DEFAULT_PROCESSED_DATA_PATH,   # File dữ liệu gốc để ghép đủ 3 vai trò
    output_dir: Union[str, Path] = MODULE_DIR,                                       # Thư mục xuất CSV, JSON, PNG
    num_cycles: int = 5,                                                             # Số chu kỳ lặp P1..P4
    threshold_multiplier: float = 1.25,                                              # Hệ số ngưỡng mệt mỏi mềm (F_thresh = mult * F*)
    clamp_non_negative: bool = False,                                                # False: hệ tuyến tính chuẩn M4-B/C/D; True: kẹp >= 0
) -> Dict[str, Any]:
    if num_cycles < 1:
        raise ValueError("num_cycles must be at least 1.")
    if threshold_multiplier <= 0.0:
        raise ValueError("threshold_multiplier must be positive.")

    resolved_schedule_path = Path(schedule_path) if schedule_path is not None else resolve_default_schedule_path()

    # 1. Nạp và kiểm tra dữ liệu Baseline (M4-A), Tham số (M4-B/C) và Lịch tối ưu (M2)
    baseline_period_df = pd.read_csv(period_inputs_path, encoding="utf-8-sig")
    validate_period_inputs(baseline_period_df, name=str(period_inputs_path))

    params = load_calibrated_parameters(
        calibrated_params_path=calibrated_params_path,
        fixed_point_path=fixed_point_path,
    )

    schedule_df = pd.read_csv(resolved_schedule_path, encoding="utf-8-sig")
    optimized_period_df, scope_audit = build_optimized_period_inputs(
        baseline_period_df=baseline_period_df,
        schedule_df=schedule_df,
        processed_data_path=processed_data_path,
    )
    scope_audit["schedule_source"] = str(resolved_schedule_path)

    # 2. Chạy mô phỏng song song Baseline và Optimized với CÙNG bộ (a, b, r) cố định
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    f_star_team = float(params["f_star_equilibrium"])
    f_thresh = round(threshold_multiplier * f_star_team, 4)

    base_traj, base_eq = simulate_schedule_trajectories(
        baseline_period_df,
        params,
        num_cycles=num_cycles,
        clamp_non_negative=clamp_non_negative,
    )
    opt_traj, opt_eq = simulate_schedule_trajectories(
        optimized_period_df,
        params,
        num_cycles=num_cycles,
        clamp_non_negative=clamp_non_negative,
    )

    # 3. Tính chuỗi thời gian Fairness (xuất fairness_comparison.csv cho Module 5)
    steps = sorted(base_traj["step"].unique())
    ts_rows: List[Dict[str, Any]] = []
    for s in steps:
        b_slice = base_traj.loc[base_traj["step"] == s]
        o_slice = opt_traj.loc[opt_traj["step"] == s]

        b_metrics = evaluate_fairness_vector(b_slice["fatigue"].values, f_thresh)
        o_metrics = evaluate_fairness_vector(o_slice["fatigue"].values, f_thresh)

        row: Dict[str, Any] = {
            "step": int(s),
            "cycle": int(b_slice["cycle"].iloc[0]),
            "period_id": str(b_slice["period_id"].iloc[0]),
            "team_f_star": round(f_star_team, 6),
            "fatigue_threshold": f_thresh,
        }
        for k, v in b_metrics.items():
            row[f"baseline_{k}"] = v
        for k, v in o_metrics.items():
            row[f"optimized_{k}"] = v
        ts_rows.append(row)

    fairness_ts_df = pd.DataFrame(ts_rows)
    fairness_ts_df.to_csv(out_path / "fairness_comparison.csv", index=False)

    # 4. Xuất bảng điểm cân bằng cá nhân F*_i (invigilator_equilibrium_comparison.csv, làm tròn trên bản copy khi xuất)
    merged_eq = base_eq.merge(opt_eq, on="invigilator_id", suffixes=("_baseline", "_optimized"))
    merged_eq["f_star_reduction"] = merged_eq["individual_f_star_baseline"] - merged_eq["individual_f_star_optimized"]

    merged_eq_export = merged_eq.copy()
    for col in ("weekly_equiv_load_baseline", "weekly_equiv_rest_baseline",
                "individual_f_star_baseline", "weekly_equiv_load_optimized",
                "weekly_equiv_rest_optimized", "individual_f_star_optimized",
                "f_star_reduction"):
        merged_eq_export[col] = merged_eq_export[col].round(4)
    for col in ("individual_f_star_raw_baseline", "individual_f_star_raw_optimized"):
        merged_eq_export[col] = merged_eq_export[col].round(6)
    merged_eq_export.to_csv(out_path / "invigilator_equilibrium_comparison.csv", index=False)

    # 5. Tổng hợp các chỉ số công bằng tại điểm cân bằng F*_i, kiểm chứng Direction B và quỹ đạo mô phỏng
    eq_base = evaluate_fairness_vector(base_eq["individual_f_star"].values, f_thresh)
    eq_opt = evaluate_fairness_vector(opt_eq["individual_f_star"].values, f_thresh)

    equal_load_verification = verify_equal_load_convergence(
        params=params,
        initial_fatigue=base_eq["individual_f_star"].values,
        num_steps=100,
        atol=1e-9,
    )

    last_step = int(max(steps))
    final_base = evaluate_fairness_vector(base_traj.loc[base_traj["step"] == last_step, "fatigue"].values, f_thresh)
    final_opt = evaluate_fairness_vector(opt_traj.loc[opt_traj["step"] == last_step, "fatigue"].values, f_thresh)

    sim_steps = fairness_ts_df.loc[fairness_ts_df["step"] > 0]
    cum_base_penalty = round(float(sim_steps["baseline_threshold_excess_penalty"].sum()), 4)
    cum_opt_penalty = round(float(sim_steps["optimized_threshold_excess_penalty"].sum()), 4)
    cum_base_viol = int(sim_steps["baseline_threshold_violators_count"].sum())
    cum_opt_viol = int(sim_steps["optimized_threshold_violators_count"].sum())

    last_cycle_df = fairness_ts_df.loc[fairness_ts_df["cycle"] == num_cycles]
    mean_cycle_fatigue_base = round(float(last_cycle_df["baseline_mean_fatigue"].mean()), 4)
    mean_cycle_fatigue_opt = round(float(last_cycle_df["optimized_mean_fatigue"].mean()), 4)
    mean_cycle_spread_base = round(float(last_cycle_df["baseline_spread_max_min"].mean()), 4)
    mean_cycle_spread_opt = round(float(last_cycle_df["optimized_spread_max_min"].mean()), 4)
    mean_cycle_std_base = round(float(last_cycle_df["baseline_std_fatigue"].mean()), 4)
    mean_cycle_std_opt = round(float(last_cycle_df["optimized_std_fatigue"].mean()), 4)

    summary_report: Dict[str, Any] = {
        "unit": "Equivalent Shifts (b = 1.0 shift unit)",
        "recurrence_convention": {
            "clamp_non_negative": clamp_non_negative,
            "state_space": "R^N (linear M4-B/C/D)" if not clamp_non_negative else "R_>=0^N (clamped non-negative)",
            "gini_and_jains_projection": "F_i^+ = max(0, F_i) applied inside compute_gini and compute_jains_index",
            "raw_4period_theoretical_cycle_mean": round((27.0 / 28.0) * f_star_team, 6),
            "tiling_note": (
                "Weekly-equivalent constant inputs converge monotonically to F*; "
                "4-period raw tiling (P1=7, P2=7, P3=7, P4=6 => 27 days) oscillates periodically "
                "around (27/28)*F* because P4 has 6 days instead of 7."
            ),
        },
        "calibrated_parameters": {
            "a": round(float(params["a"]), 6),
            "b": round(float(params["b"]), 6),
            "r": round(float(params["r"]), 6),
            "l_bar": round(float(params["l_bar"]), 6),
            "rho_bar": round(float(params["rho_bar"]), 6),
            "net_weekly_input": round(float(params["net_weekly_input"]), 6),
            "f_star_equilibrium": round(f_star_team, 6),
            "source": params["source"],
            "verified_against_m4c_fixed_point": params["verified_against_m4c_fixed_point"],
        },
        "scope_audit": scope_audit,
        "soft_constraint_threshold": {
            "multiplier": threshold_multiplier,
            "threshold_value": f_thresh,
        },
        "theoretical_equilibrium_fairness": {
            "raw_linear_mean_baseline": round(float(base_eq["individual_f_star_raw"].mean()), 6),
            "raw_linear_mean_optimized": round(float(opt_eq["individual_f_star_raw"].mean()), 6),
            "baseline": eq_base,
            "optimized": eq_opt,
            "improvement": {
                "max_fatigue_reduction_pct": pct_reduction(eq_base["max_fatigue"], eq_opt["max_fatigue"]),
                "spread_max_min_reduction_pct": pct_reduction(eq_base["spread_max_min"], eq_opt["spread_max_min"]),
                "std_reduction_pct": pct_reduction(eq_base["std_fatigue"], eq_opt["std_fatigue"]),
                "variance_reduction_pct": pct_reduction(eq_base["var_fatigue"], eq_opt["var_fatigue"]),
                "gini_reduction_pct": pct_reduction(eq_base["gini_coefficient"], eq_opt["gini_coefficient"]),
                "jains_index_gain": round(eq_opt["jains_fairness_index"] - eq_base["jains_fairness_index"], 4),
                "threshold_penalty_reduction_pct": pct_reduction(
                    eq_base["threshold_excess_penalty"], eq_opt["threshold_excess_penalty"]
                ),
            },
        },
        "equal_load_convergence_verification": equal_load_verification,
        "simulated_long_run_summary": {
            "num_cycles": num_cycles,
            "step_T": last_step,
            "last_cycle_mean_fatigue_baseline": mean_cycle_fatigue_base,
            "last_cycle_mean_fatigue_optimized": mean_cycle_fatigue_opt,
            "last_cycle_mean_spread_baseline": mean_cycle_spread_base,
            "last_cycle_mean_spread_optimized": mean_cycle_spread_opt,
            "last_cycle_spread_reduction_pct": pct_reduction(mean_cycle_spread_base, mean_cycle_spread_opt),
            "last_cycle_mean_std_baseline": mean_cycle_std_base,
            "last_cycle_mean_std_optimized": mean_cycle_std_opt,
            "last_cycle_std_reduction_pct": pct_reduction(mean_cycle_std_base, mean_cycle_std_opt),
            "cumulative_threshold_excess_penalty_baseline": cum_base_penalty,
            "cumulative_threshold_excess_penalty_optimized": cum_opt_penalty,
            "cumulative_threshold_penalty_reduction_pct": pct_reduction(cum_base_penalty, cum_opt_penalty),
            "cumulative_threshold_violator_steps_baseline": cum_base_viol,
            "cumulative_threshold_violator_steps_optimized": cum_opt_viol,
            "step_T_baseline": final_base,
            "step_T_optimized": final_opt,
        },
    }

    with (out_path / "fairness_metrics.json").open("w", encoding="utf-8") as file:
        json.dump(summary_report, file, indent=2, ensure_ascii=False)
        file.write("\n")

    # 6. Vẽ 2 biểu đồ so sánh cho Báo cáo & Module 5 (Matplotlib OO API thuần túy)
    plot_fairness_trajectories(fairness_ts_df, out_path / "fairness_spread_over_time.png")
    plot_equilibrium_distribution(
        merged_eq_export,
        f_star_team,
        f_thresh,
        out_path / "equilibrium_distribution_comparison.png",
    )

    return summary_report


def main(
    period_inputs_path: Union[str, Path] = DEFAULT_PERIOD_INPUTS_PATH,               # File P1..P4 lịch gốc từ M4-A
    calibrated_params_path: Union[str, Path] = DEFAULT_CALIBRATED_PARAMS_PATH,       # File tham số cố định từ M4-B
    fixed_point_path: Optional[Union[str, Path]] = DEFAULT_FIXED_POINT_PATH,         # File điểm bất động từ M4-C
    schedule_path: Optional[Union[str, Path]] = None,                                # File lịch tối ưu từ Module 2
    processed_data_path: Optional[Union[str, Path]] = DEFAULT_PROCESSED_DATA_PATH,   # File dữ liệu gốc ghép fixed roles
    output_dir: Union[str, Path] = MODULE_DIR,                                       # Thư mục lưu kết quả đầu ra
    num_cycles: int = 5,                                                             # Số chu kỳ lặp P1..P4
    threshold_multiplier: float = 1.25,                                              # Hệ số ngưỡng mệt mỏi mềm
    clamp_non_negative: bool = False,                                                # Chế độ truy hồi (mặc định tuyến tính thuần túy)
) -> Dict[str, Any]:
    resolved_schedule = Path(schedule_path) if schedule_path is not None else resolve_default_schedule_path()

    # 1. RUN M4-F FAIRNESS ANALYSIS
    print(f"Loading M4-A inputs from: {period_inputs_path}")
    print(f"Loading M4-B/C params from: {calibrated_params_path}, {fixed_point_path}")
    print(f"Loading M2 schedule from: {resolved_schedule}")

    summary = get_fairness_analysis(
        period_inputs_path=period_inputs_path,
        calibrated_params_path=calibrated_params_path,
        fixed_point_path=fixed_point_path,
        schedule_path=resolved_schedule,
        processed_data_path=processed_data_path,
        output_dir=output_dir,
        num_cycles=num_cycles,
        threshold_multiplier=threshold_multiplier,
        clamp_non_negative=clamp_non_negative,
    )

    params = summary["calibrated_parameters"]
    scope = summary["scope_audit"]
    eq_base = summary["theoretical_equilibrium_fairness"]["baseline"]
    eq_opt = summary["theoretical_equilibrium_fairness"]["optimized"]
    imp = summary["theoretical_equilibrium_fairness"]["improvement"]
    conv = summary["equal_load_convergence_verification"]
    sim = summary["simulated_long_run_summary"]
    conv_ok = conv["geometric_decay_verified"] and conv["converged_to_f_star"]
    mode_label = "Clamped non-negative" if clamp_non_negative else "Linear (M4-B/C/D consistent)"

    # 2. RESULT
    print("------------------------------")
    print("RESULT TASK M4-F: WORKLOAD FAIRNESS ANALYSIS")
    print("------------------------------")
    print(f"Recurrence mode               : {mode_label}")
    print(f"Calibrated params (M4-B/C)    : a={params['a']}, b={params['b']}, r={params['r']}, F*={params['f_star_equilibrium']}")
    print(f"Verified against M4-C F*      : {params['verified_against_m4c_fixed_point']}")
    print(f"Equal-load convergence (100w) : {'PASS' if conv_ok else 'FAIL'} (max_err={conv['max_abs_error_to_f_star']:.2e})")
    print(f"Total assignments (Base/Opt)  : {scope['baseline_total_assignments']} / {scope['optimized_total_assignments']} (fixed merged={scope['fixed_roles_merged']})")
    print(f"Soft threshold ({threshold_multiplier} * F*)    : {summary['soft_constraint_threshold']['threshold_value']} equivalent shifts")
    print(f"Max Equilibrium Fatigue F*    : {eq_base['max_fatigue']} -> {eq_opt['max_fatigue']} ({format_reduction_pct(imp['max_fatigue_reduction_pct'])})")
    print(f"Equilibrium Spread (Max-Min)  : {eq_base['spread_max_min']} -> {eq_opt['spread_max_min']} ({format_reduction_pct(imp['spread_max_min_reduction_pct'])})")
    print(f"Equilibrium Std Dev (sigma)   : {eq_base['std_fatigue']} -> {eq_opt['std_fatigue']} ({format_reduction_pct(imp['std_reduction_pct'])})")
    print(f"Equilibrium Variance          : {eq_base['var_fatigue']} -> {eq_opt['var_fatigue']} ({format_reduction_pct(imp['variance_reduction_pct'])})")
    print(f"Gini Coefficient              : {eq_base['gini_coefficient']} -> {eq_opt['gini_coefficient']} ({format_reduction_pct(imp['gini_reduction_pct'])})")
    print(f"Jain's Fairness Index         : {eq_base['jains_fairness_index']} -> {eq_opt['jains_fairness_index']} ({imp['jains_index_gain']:+.4f})")
    print(f"Threshold Violators at F*     : {eq_base['threshold_violators_count']} -> {eq_opt['threshold_violators_count']} ({format_reduction_pct(imp['threshold_penalty_reduction_pct'])} excess)")
    print(f"Cumulative Threshold Penalty  : {sim['cumulative_threshold_excess_penalty_baseline']} -> {sim['cumulative_threshold_excess_penalty_optimized']} ({format_reduction_pct(sim['cumulative_threshold_penalty_reduction_pct'])})")
    print(f"Outputs saved to directory    : {output_dir}")

    return summary


if __name__ == "__main__":
    main()
