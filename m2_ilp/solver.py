from typing import Any, Dict, Iterable, List, Optional, Set, Tuple
import pandas as pd
from ortools.sat.python import cp_model
import json
import os
import random
import sys
from pathlib import Path
import ast

sys.path.append(str(Path(__file__).resolve().parent.parent))
# =============================================================================
# TASK 2.8: CONFIGUR SOLVER AND TUNING
# =============================================================================
# CONFIGURE PARAMETERS FOR SOLVER
def configure_solver(
    time_limit_sec: int = 120,          # Giới hạn thời gian chạy solver (giây) [Task 2.8: 60s - 120s]
    relative_gap_limit: float = 0.02,   # Dung sai dừng sớm tương đối [Task 2.8: MIP Gap 1% - 3%, mặc định 2%]
    num_search_workers: int = 8,        # Số luồng CPU song song 
    random_seed: Optional[int] = None, 
    log_search_progress: bool = False,  # On/Off log tìm kiếm của CP-SAT
) -> cp_model.CpSolver:
    
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(time_limit_sec)
    solver.parameters.relative_gap_limit = float(relative_gap_limit)
    solver.parameters.num_search_workers = int(num_search_workers)
    solver.parameters.log_search_progress = bool(log_search_progress)
    if random_seed is not None:
        solver.parameters.random_seed = int(random_seed)
    return solver

# SANITIZE BUSY TUPLES
def sanitize_busy_tuples(
    simulated_busy_tuples: Iterable[Tuple[str, str]],               # Tập bận ngẫu nhiên sinh từ seed
    fixed_role_assignments: Optional[Iterable[Tuple[str, str]]] = None, # Phân công Thư ký/Trưởng HĐ từ lịch gốc
    overlap_pairs: Optional[Iterable[Tuple[str, str]]] = None,      # Danh sách cặp ca thi trùng giờ
) -> Tuple[Set[Tuple[str, str]], Set[Tuple[str, str]]]:
    sim_busy = set(simulated_busy_tuples) if simulated_busy_tuples else set()
    if not fixed_role_assignments:
        return sim_busy, set(sim_busy)

    fixed_set = set(fixed_role_assignments)
    cleaned_sim_busy = sim_busy - fixed_set             # 1. Remove busy simulation nếu trùng ca trực cố định
    cbct_busy = set(cleaned_sim_busy) | set(fixed_set)  # 2. Cán bộ không được coi thi ở ca có vai trò cố định

    if overlap_pairs:
        adj: Dict[str, Set[str]] = {}
        for j1, j2 in overlap_pairs:
            adj.setdefault(str(j1), set()).add(str(j2))
            adj.setdefault(str(j2), set()).add(str(j1))

        # 3. Spreading busy sang tất cả các ca trùng giờ với ca trực cố định
        for invig_id, fixed_shift_id in fixed_set:
            for overlapping_shift in adj.get(str(fixed_shift_id), set()):
                cbct_busy.add((str(invig_id), str(overlapping_shift)))

    return cleaned_sim_busy, cbct_busy


def check_infeasibility(
    invigilator_list: List[str],                        # Danh sách ID CBCT: ['CB001', 'CB002', ...]
    shift_dict: Dict[str, dict],                        # Từ điển thông tin ca thi
    overlap_pairs: List[Tuple[str, str]],               # Danh sách cặp ca trùng giờ
    busy_tuples: Set[Tuple[str, str]],                  # Tập hợp bận tổng hợp
    fatigue_threshold_k: int = 10,                      # Threshold K (K = 10)
    fixed_role_assignments: Optional[Set[Tuple[str, str]]] = None, # Phân công vai trò cố định
) -> Dict[str, Any]:
    
    active_shifts = {
        str(j): info for j, info in shift_dict.items() if int(info.get("capacity", 0)) >= 1
    }
    num_invigs = len(invigilator_list)
    num_shifts = len(active_shifts)
    total_capacity = sum(int(info["capacity"]) for info in active_shifts.values())
    invig_set = set(invigilator_list)

    # Điểm nghẽn 1: So sánh average load với ngưỡng K
    avg_load = (total_capacity / num_invigs) if num_invigs > 0 else 0.0
    fatigue_warning = None
    if avg_load > fatigue_threshold_k:
        fatigue_warning = (
            f"Avg load L_bar = {total_capacity}/{num_invigs} = {avg_load:.2f} > K = {fatigue_threshold_k}. "
            f"Threshold bắt buộc phải là SOFT CONSTRAINT (workload_i <= K + e_i); nếu đặt cứng sẽ INFEASIBLE."
        )

    # Điểm nghẽn 2: Mật độ bận và sức chứa khả dụng từng ca
    valid_busy = {(str(i), str(j)) for (i, j) in busy_tuples if str(i) in invig_set and str(j) in active_shifts}
    total_pairs = num_invigs * num_shifts
    busy_density = (len(valid_busy) / total_pairs) if total_pairs > 0 else 0.0
    density_warning = None
    if busy_density > 0.15:
        density_warning = f"Mật độ bận ({busy_density * 100:.1f}%) quá dày (>15%). Khuyến nghị giảm busy_prob về 3% - 5%."

    under_capacity_shifts = []
    for j, s_info in active_shifts.items():
        cap = int(s_info["capacity"])
        busy_in_j = sum(1 for i in invigilator_list if (str(i), str(j)) in valid_busy)
        avail = num_invigs - busy_in_j
        if avail < cap:
            under_capacity_shifts.append({
                "shift_id": j,
                "required": cap,
                "available": avail,
                "busy": busy_in_j,
            })

    # Điểm nghẽn 2: Kiểm tra invigs rảnh hợp nhất tại các cặp ca giao thoa
    overlap_bottlenecks = []
    for j1, j2 in overlap_pairs:
        s1, s2 = str(j1), str(j2)
        if s1 in active_shifts and s2 in active_shifts:
            cap_sum = int(active_shifts[s1]["capacity"]) + int(active_shifts[s2]["capacity"])
            avail_union = sum(
                1 for i in invigilator_list
                if (str(i), s1) not in valid_busy or (str(i), s2) not in valid_busy
            )
            if avail_union < cap_sum:
                overlap_bottlenecks.append({
                    "pair": (s1, s2),
                    "combined_capacity": cap_sum,
                    "available_union": avail_union,
                })

    # Điểm nghẽn 3: Conflict giữa fixed roles và busy tuples
    fixed_conflicts = []
    if fixed_role_assignments:
        fixed_conflicts = sorted(list(set(fixed_role_assignments) & set(busy_tuples)))

    return {
        "num_invigilators": num_invigs,
        "num_active_shifts": num_shifts,
        "total_cbct_slots": total_capacity,
        "theoretical_avg_load": round(avg_load, 2),
        "fatigue_threshold_k": fatigue_threshold_k,
        "fatigue_warning": fatigue_warning,
        "busy_density": round(busy_density, 4),
        "density_warning": density_warning,
        "under_capacity_shifts": under_capacity_shifts,
        "overlap_bottlenecks": overlap_bottlenecks,
        "fixed_role_busy_conflicts": fixed_conflicts,
    }


# =============================================================================
# TASK 2.7: SOLVER IMPLEMENTATION
# =============================================================================
def get_busy_list(invigilators, shift_dict, random_generator, busy_probability=0.03):
    busy_list = set()
    # 1. Lọc và sắp xếp các ca thi có sức chứa >= 1
    shift_ids = sorted([str(s_id) for s_id, info in shift_dict.items() if int(info.get("capacity", 0)) >= 1])

    # 2. Duyệt qua từng cán bộ và từng ca thi hợp lệ
    for i in sorted(invigilators):
        for s in shift_ids:
            if random_generator.random() < busy_probability:
                busy_list.add((str(i), str(s)))

    return busy_list


def solve_invigilator_assignment(
    invigilator_list: list,             # Danh sách ID CBCT: ['CB001', 'CB002', ...]
    shift_dict: dict,                   # {shift_id: {'capacity': int, 'campus': 'CS1'/'CS2', 'is_late': bool}}
    overlap_pairs: list,                # Danh sách cặp ca trùng giờ: [('shift_1', 'shift_2'), ...]
    busy_tuples: set,                   # Tập bận: {('CB001', 'shift_1'), ...} (gồm bận mô phỏng từ seed)
    preference_dict: dict,              # Nguyện vọng: {'CB001': 'CS1', 'CB002': 'BOTH', ...}
    weights: list,                      # 3 trọng số phạt [w_loc, w_fatigue, w_late] trích từ make_seed.py
    fatigue_threshold_k: int = 10,      # threshold K (K = 10 theo parameters.md & decisions)
    time_limit_sec: int = 120,          # Giới hạn thời gian chạy (Task 2.8: 60s - 120s)
    relative_gap_limit: float = 0.02,   # Dung sai dừng sớm MIP Gap (Task 2.8: 1% - 3%, mặc định 2%)
    num_search_workers: int = 8,        # Số luồng CPU song song (Task 2.8)
    fixed_role_assignments: Optional[Set[Tuple[str, str]]] = None, # Phân công vai trò cố định (Thư ký/Trưởng HĐ)
) -> Tuple[Optional[pd.DataFrame], Optional[Dict[str, Any]], str]:

    # Filtering shifts có C_j == 0 (chỉ có Thư ký/Trưởng HĐ)
    active_shifts = {
        str(j): dict(info) for j, info in shift_dict.items() if int(info.get("capacity", 0)) >= 1
    }

    # Đồng bộ hóa tập bận, loại trừ mâu thuẫn vai trò cố định (Task 2.8)
    _, effective_busy = sanitize_busy_tuples(
        simulated_busy_tuples=busy_tuples,
        fixed_role_assignments=fixed_role_assignments,
        overlap_pairs=overlap_pairs,
    )

    model = cp_model.CpModel()

    # 1. KHAI BÁO BIẾN QUYẾT ĐỊNH (Task 2.2)
    x: Dict[Tuple[str, str], cp_model.IntVar] = {}  # x[i, j] in {0, 1}: invigilator i takes shift j
    for i in invigilator_list:
        for j in active_shifts:
            x[i, j] = model.NewBoolVar(f"x_{i}_{j}")
    #Ex: x = {
    #     ("CB01", "20260518_5"): 1,
    #     ("CB02", "20260519_3"): 0,
    #     ("CB02", "20260521_1"): 1,
    #     ("CB03", "20260522_5"): 1
    # }

    workload: Dict[str, cp_model.IntVar] = {}  # Caculating workload of each invigilator: load_i = sum_j(x_i_j) = x_i_S1 + x_i_S2 + .... = 0 + 1 + ...
    for i in invigilator_list:
        workload[i] = model.NewIntVar(0, len(active_shifts), f"load_{i}")
        model.Add(workload[i] == sum(x[i, j] for j in active_shifts))

    t = model.NewIntVar(0, len(active_shifts), "max_load_t") # variable t: Min-Max Fairness (Mức tải lớn nhất) t >= w max
    for i in invigilator_list:
        model.Add(t >= workload[i])

    # variable e_i: quantity of shifts exceed threshold K (e_i >= workload_i - K, e_i >= 0)
    # Soft constraint (Task 2.8) to avoid INFEASIBLE when L_bar > K
    e: Dict[str, cp_model.IntVar] = {}  
    for i in invigilator_list:
        e[i] = model.NewIntVar(0, len(active_shifts), f"fatigue_excess_{i}")
        model.Add(e[i] >= workload[i] - fatigue_threshold_k)


    # 2. KHAI BÁO HARD CONSTRAINT (Task 2.4)
    # Capacity constraint
    for j, s_info in active_shifts.items():
        model.Add(sum(x[i, j] for i in invigilator_list) == int(s_info["capacity"]))

    # Availability constraint
    invig_set = set(invigilator_list)
    for (i, j) in effective_busy:
        if str(i) in invig_set and str(j) in active_shifts:
            model.Add(x[str(i), str(j)] == 0)

    # Overlap constraint
    for (j1, j2) in overlap_pairs:
        s1, s2 = str(j1), str(j2)
        if s1 in active_shifts and s2 in active_shifts:
            for i in invigilator_list:
                model.Add(x[i, s1] + x[i, s2] <= 1)


    # 3. THIẾT LẬP HÀM OBJECTIVE MIN Z (Task 2.3)
    # min Z = scale_fairness * t + scale_w1 * P_loc + scale_w2 * P_fatigue + scale_w3 * P_late

    weight_location, weight_fatigue, weight_late = weights[0], weights[1], weights[2]
    # set SCALE = 1000 cho solver CP-SAT
    SCALE = 1000
    scale_fairness = 1 * SCALE
    scale_w_loc = int(round(weight_location * SCALE))
    scale_w_fatigue = int(round(weight_fatigue * SCALE))
    scale_w_late = int(round(weight_late * SCALE))

    # P_location: Tuyến tính hóa qua tổng biến x[i, j] của các ca vi phạm
    location_violation_terms = []
    for i in invigilator_list:
        pref = preference_dict.get(i, "BOTH")
        if pref != "BOTH":  # Bỏ qua không phạt nếu cán bộ chọn BOTH
            for j, s_info in active_shifts.items():
                if pref != s_info.get("campus"):
                    location_violation_terms.append(x[i, j])

    # P_late: Tổng số phân công rơi vào các ca thi tối muộn (18:15)
    late_shift_terms = []
    for j, s_info in active_shifts.items():
        if s_info.get("is_late", False):
            for i in invigilator_list:
                late_shift_terms.append(x[i, j])

    # P_fatigue: Tổng số ca vượt threshold sum(e_i)
    fatigue_penalty_terms = list(e.values())

    total_cost = (
        scale_fairness * t
        + scale_w_loc * sum(location_violation_terms)
        + scale_w_fatigue * sum(fatigue_penalty_terms)
        + scale_w_late * sum(late_shift_terms)
    )
    model.Minimize(total_cost)


    # 4. SOLVER AND TUNING (Task 2.7 & Task 2.8)
    solver = configure_solver(
        time_limit_sec=time_limit_sec,
        relative_gap_limit=relative_gap_limit,
        num_search_workers=num_search_workers,
    )
    status = solver.Solve(model)
    status_name = solver.StatusName(status)

    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        achieved_max_load = int(solver.Value(t))
        assigned_records = []
        individual_workloads: Dict[str, int] = {}

        for i in invigilator_list:
            assigned_count = 0
            for j in active_shifts:
                if solver.Value(x[i, j]) == 1:
                    assigned_count += 1
                    assigned_records.append({
                        "Session ID": j,
                        "Invigilator ID": i,
                        "Roles": "CBCT",
                    })
            individual_workloads[i] = assigned_count

        total_loc_penalty = sum(solver.Value(term) for term in location_violation_terms)
        total_fat_penalty = sum(solver.Value(term) for term in fatigue_penalty_terms)
        total_late_penalty = sum(solver.Value(term) for term in late_shift_terms)
        solver_obj_val = solver.ObjectiveValue() / SCALE

        solve_info: Dict[str, Any] = {
            "status": status_name,
            "achieved_max_load": achieved_max_load,
            "objective_value": round(solver_obj_val, 4),
            "penalties": {
                "location_violations": total_loc_penalty,
                "fatigue_excess": total_fat_penalty,
                "late_shifts": total_late_penalty,
            },
            "workloads": individual_workloads,
        }

        return pd.DataFrame(assigned_records), solve_info, status_name

    # Task 2.8: CHECK INFEASIBLE
    diag = check_infeasibility(
        invigilator_list=invigilator_list,
        shift_dict=active_shifts,
        overlap_pairs=overlap_pairs,
        busy_tuples=effective_busy,
        fatigue_threshold_k=fatigue_threshold_k,
        fixed_role_assignments=fixed_role_assignments,
    )
    print(f"[Task 2.8] Solver returned {status_name}. Diagnostic report:")
    if diag["fatigue_warning"]:
        print(f"  - [Bottleneck 1 - Fatigue K]: {diag['fatigue_warning']}")
    if diag["density_warning"]:
        print(f"  - [Bottleneck 2 - Busy Density]: {diag['density_warning']}")
    if diag["under_capacity_shifts"]:
        print(f"  - [Bottleneck 2 - Capacity Shortage]: {len(diag['under_capacity_shifts'])} shift(s) lack available staff.")
    if diag["overlap_bottlenecks"]:
        print(f"  - [Bottleneck 2 - Overlap Shortage]: {len(diag['overlap_bottlenecks'])} overlap pair(s) lack union availability.")
    if diag["fixed_role_busy_conflicts"]:
        print(f"  - [Bottleneck 3 - Fixed Role Conflicts]: {len(diag['fixed_role_busy_conflicts'])} conflict(s) detected.")

    return None, None, status_name

# DATA LOADER FOR STRUCTURED_OUTPUT
def load_structured_output(csv_path: str = "data/structured_output.csv") -> Dict[str, Any]:
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"[!] Cannot find file: {csv_path}")

    df = pd.read_csv(csv_path)
    structured_data = {}
    for _, row in df.iterrows():
        section = str(row["section"]).strip()
        val_str = str(row["value"]).strip()

        # Xử lý trường hợp tập rỗng dạng chuỗi 'set()'
        if val_str == "set()":
            structured_data[section] = set()
            continue

        try:
            structured_data[section] = ast.literal_eval(val_str)
        except Exception:
            structured_data[section] = val_str

    return structured_data

def get_soft_weights(seed_val: int) -> list:
    rng = random.Random(seed_val)
    return [round(rng.uniform(0.5, 2.0), 2) for _ in range(3)]

def main(
    seed: int,
    structured_path: str = "data/structured_output.csv",
    time_limit_sec: int = 120,
    relative_gap_limit: float = 0.02,
) -> Tuple[Optional[pd.DataFrame], Optional[Dict[str, Any]], str]:
    
    random_generator = random.Random(seed)

    weights = get_soft_weights(seed)
    print(f"[*] weights  : weight_loc={weights[0]}, weight_fatigue={weights[1]}, weight_late={weights[2]}")

    # 2. LOAD STRUCTURED_OUTPUT.CSV
    print(f"[*] Đang nạp dữ liệu từ: {structured_path}")
    structured_data = load_structured_output(structured_path)

    invigilators = [str(i) for i in structured_data.get("invigilators", [])]  #["CB001", "CB002", ...]
    shift_dict = {str(k): dict(v) for k, v in structured_data.get("shifts", {}).items()}   #{"20260518_1": {"capacity": 5,"campus": "CS1","is_late": False},"20260518_5": {"capacity": 2,"campus": "CS1","is_late": True},...}
    overlap_pairs = [tuple(pair) for pair in structured_data.get("overlap_pairs", [])]  #[("20260523_3", "20260523_4"),("20260523_3", "20260523_5"),...]
    preferences = {str(k): str(v) for k, v in structured_data.get("preferences", {}).items()}   #{"CB001": "CS1","CB002": "BOTH","CB003": "CS2",...}
    fatigue_k = 10  # Threshokd K = 10

    # 3. BUSY LIST
    # raw_busy = structured_data.get("busy_tuples", set())
    # if raw_busy and len(raw_busy) > 0:
    #     simulated_busy = set(tuple(b) for b in raw_busy)
    # else:
        # Generate busy list with safe probability (3% - 5%)
    simulated_busy = get_busy_list(
        invigilators=invigilators,
        shift_dict=shift_dict,
        random_generator=random_generator,
        busy_probability=0.03
    )

    # get fixed role assignments nếu có trong file (mặc định để rỗng nếu file không có)
    raw_fixed = structured_data.get("fixed_role_assignments", set())
    fixed_role_assignments = set(tuple(f) for f in raw_fixed) if raw_fixed else set()

    print(f"[*] Quantity of CBCT  : {len(invigilators)}")
    print(f"[*] Quantity of shifts: {len(shift_dict)}")
    print(f"[*] Quantity of overlaps   : {len(overlap_pairs)}")
    print(f"[*] Số phân công cố định  : {len(fixed_role_assignments)} (Thư ký & Trưởng HĐ)")
    print(f"[*] Số busy generated Seed: {len(simulated_busy)}")

    # -------------------------------------------------------------------------
    # 4. SOLVER
    # -------------------------------------------------------------------------
    assigned_df, solve_info, status = solve_invigilator_assignment(
        invigilator_list=invigilators,
        shift_dict=shift_dict,
        overlap_pairs=overlap_pairs,
        busy_tuples=simulated_busy, 
        preference_dict=preferences,
        weights=weights,
        fatigue_threshold_k=fatigue_k,
        time_limit_sec=time_limit_sec,
        relative_gap_limit=relative_gap_limit,
        num_search_workers=8,
        fixed_role_assignments=fixed_role_assignments,
    )

    # 5. RESULT
    print("-------------------------------------------------------------------")
    print(f"[*] RESULT : {status}")
    print("-------------------------------------------------------------------")

    if status in ("OPTIMAL", "FEASIBLE") and solve_info is not None:
        print(f" [+] Max Workload (t đạt được)      : {solve_info['achieved_max_load']} ca/người")
        print(f" [+] Objective function (Z)       : {solve_info['objective_value']}")
        print(f" [+] Số vi phạm nguyện vọng cơ sở   : {solve_info['penalties']['location_violations']} lượt")
        print(f" [+] Số ca vượt threshold (K)       : {solve_info['penalties']['fatigue_excess']} ca")
        print(f" [+] late shifts (18:15): {solve_info['penalties']['late_shifts']} lượt")
        print(f" [+] Tổng số dòng phân công CBCT    : {len(assigned_df)} dòng")

        print("\n[*] First 5 samples after processed Solver:")
        print(assigned_df.head(5).to_string(index=False))
    else:
        print("[!] INFEASIBLE OR TIMEOUT")

    return assigned_df, solve_info, status

if __name__ == "__main__":
    with open("data/seed.txt", "r", encoding="utf-8") as f:
        seed = int(f.read().strip())
    main(seed)