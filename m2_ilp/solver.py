from typing import Dict, Iterable, List, Optional, Set, Tuple
import pandas as pd
from ortools.sat.python import cp_model


def _normalize_campus(campus_val: str) -> str:
    """Chuẩn hóa tên cơ sở về 'CS1', 'CS2', hoặc 'BOTH' để so sánh nhất quán."""
    if not campus_val:
        return "BOTH"
    val = str(campus_val).strip().upper()
    if val in ("CS1", "CƠ SỞ 1", "CO SO 1", "CAMPUS 1", "LTK"):
        return "CS1"
    if val in ("CS2", "CƠ SỞ 2", "CO SO 2", "CAMPUS 2", "DIAN", "DĨ AN", "DI AN"):
        return "CS2"
    if val == "BOTH":
        return "BOTH"
    return val


def configure_solver(
    time_limit_sec: int = 120,
    relative_gap_limit: float = 0.02,
    num_search_workers: int = 8,
    random_seed: Optional[int] = None,
    log_search_progress: bool = False,
) -> cp_model.CpSolver:
    """
    Task 2.8.1: Cấu hình bộ giải CP-SAT với giới hạn thời gian chạy (Time Limit = 60s..120s),
    dung sai dừng sớm tương đối (Relative MIP Gap = 1%..3%, mặc định 2%), và đa luồng CPU.
    """
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(time_limit_sec)
    solver.parameters.relative_gap_limit = float(relative_gap_limit)
    solver.parameters.num_search_workers = int(num_search_workers)
    solver.parameters.log_search_progress = bool(log_search_progress)
    if random_seed is not None:
        solver.parameters.random_seed = int(random_seed)
    return solver


def sanitize_busy_tuples(
    simulated_busy_tuples: Iterable[Tuple[str, str]],
    fixed_role_assignments: Optional[Iterable[Tuple[str, str]]] = None,
    overlap_pairs: Optional[Iterable[Tuple[str, str]]] = None,
) -> Tuple[Set[Tuple[str, str]], Set[Tuple[str, str]]]:

    sim_busy: Set[Tuple[str, str]] = set(simulated_busy_tuples) if simulated_busy_tuples else set()
    if not fixed_role_assignments:
        return sim_busy, set(sim_busy)

    fixed_set: Set[Tuple[str, str]] = set(fixed_role_assignments)

    # 1. Loại bỏ trạng thái bận mô phỏng ngẫu nhiên trùng với ca trực cố định
    cleaned_sim_busy = sim_busy - fixed_set

    # 2. Tạo tập bận dành cho biến quyết định CBCT (gồm bận mô phỏng + ca cố định + ca giao thoa)
    cbct_busy = set(cleaned_sim_busy) | set(fixed_set)
    if overlap_pairs:
        adj: Dict[str, Set[str]] = {}
        for j1, j2 in overlap_pairs:
            adj.setdefault(j1, set()).add(j2)
            adj.setdefault(j2, set()).add(j1)

        for invig_id, fixed_shift_id in fixed_set:
            for overlapping_shift in adj.get(fixed_shift_id, set()):
                cbct_busy.add((invig_id, overlapping_shift))

    return cleaned_sim_busy, cbct_busy


def diagnose_infeasibility(
    invigilator_list: List[str],
    shift_dict: Dict[str, dict],
    overlap_pairs: List[Tuple[str, str]],
    busy_tuples: Set[Tuple[str, str]],
    fatigue_threshold_k: int = 3,
    fixed_role_assignments: Optional[Set[Tuple[str, str]]] = None,
) -> Dict[str, object]:

    active_shifts = {
        j: info for j, info in shift_dict.items() if int(info.get("capacity", 0)) >= 1
    }
    num_invigs = len(invigilator_list)
    num_shifts = len(active_shifts)
    total_capacity = sum(int(info["capacity"]) for info in active_shifts.values())
    invig_set = set(invigilator_list)

    # Điểm nghẽn 1: Tải trung bình lý thuyết so với ngưỡng K
    avg_load = (total_capacity / num_invigs) if num_invigs > 0 else 0.0
    fatigue_warning = None
    if avg_load > fatigue_threshold_k:
        fatigue_warning = (
            f"Tải trung bình lý thuyết L_bar = {total_capacity}/{num_invigs} = {avg_load:.2f} "
            f"> ngưỡng K = {fatigue_threshold_k}. Giới hạn mệt mỏi BẮT BUỘC phải là "
            f"ràng buộc mềm (workload_i <= K + e_i, e_i >= 0); nếu đặt cứng sẽ INFEASIBLE."
        )

    # Điểm nghẽn 2: Mật độ Busy Matrix & Kiểm tra sức chứa khả dụng từng ca
    valid_busy = {
        (i, j) for (i, j) in busy_tuples if i in invig_set and j in active_shifts
    }
    total_pairs = num_invigs * num_shifts
    busy_density = (len(valid_busy) / total_pairs) if total_pairs > 0 else 0.0
    density_warning = None
    if busy_density > 0.15:
        density_warning = (
            f"Mật độ ma trận bận quá dày ({busy_density * 100:.1f}% > 15%). "
            f"Khuyến nghị hiệu chỉnh busy_prob về mức 3% - 5%."
        )

    under_capacity_shifts = []
    for j, s_info in active_shifts.items():
        cap = int(s_info["capacity"])
        busy_in_j = sum(1 for i in invigilator_list if (i, j) in valid_busy)
        avail_in_j = num_invigs - busy_in_j
        if avail_in_j < cap:
            under_capacity_shifts.append(
                {
                    "shift_id": j,
                    "required_capacity": cap,
                    "available_invigilators": avail_in_j,
                    "busy_invigilators": busy_in_j,
                }
            )

    # Kiểm tra các cặp ca giao thoa (Overlap) có tổng sức chứa vượt số người rảnh hợp nhất
    overlap_bottlenecks = []
    for j1, j2 in overlap_pairs:
        if j1 in active_shifts and j2 in active_shifts:
            cap_sum = int(active_shifts[j1]["capacity"]) + int(active_shifts[j2]["capacity"])
            avail_union = sum(
                1
                for i in invigilator_list
                if (i, j1) not in valid_busy or (i, j2) not in valid_busy
            )
            if avail_union < cap_sum:
                overlap_bottlenecks.append(
                    {
                        "shift_pair": (j1, j2),
                        "combined_capacity": cap_sum,
                        "available_union": avail_union,
                    }
                )

    # Điểm nghẽn 3: Mâu thuẫn giữa bận mô phỏng và vai trò cố định (Thư ký/Trưởng HĐ)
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


def solve_invigilator_assignment(
    invigilator_list: list,       # Danh sách ID CBCT: ['CB001', 'CB002', ...]
    shift_dict: dict,             # {shift_id: {'capacity': int, 'campus': 'CS1'/'CS2', 'is_late': bool}}
    overlap_pairs: list,          # [('shift_1', 'shift_2'), ...]
    busy_tuples: set,             # {('CB001', 'shift_1'), ...} (gồm cả bận do trực Thư ký/Trưởng HĐ)
    preference_dict: dict,        # {'CB001': 'CS1', 'CB002': 'BOTH', ...}
    weights: list,                # [w_loc, w_fatigue, w_late] trích từ make_seed.py
    fatigue_threshold_k: int = 3, # Ngưỡng mệt mỏi K
    time_limit_sec: int = 120,    # Giới hạn thời gian chạy (Task 2.8: 60s - 120s)
    relative_gap_limit: float = 0.02, # Dung sai dừng sớm MIP Gap (Task 2.8: 1% - 3%)
    num_search_workers: int = 8,  # Số luồng CPU song song (Task 2.8)
    fixed_role_assignments: Optional[Set[Tuple[str, str]]] = None,
):

    # Loại bỏ các ca có C_j == 0 (chỉ có Thư ký/Trưởng HĐ) theo Quy tắc 2.1
    active_shifts = {
        j: info for j, info in shift_dict.items() if int(info.get("capacity", 0)) >= 1
    }

    # Chuẩn hóa tập bận cho biến CBCT (nếu có truyền fixed_role_assignments)
    _, effective_busy = sanitize_busy_tuples(
        simulated_busy_tuples=busy_tuples,
        fixed_role_assignments=fixed_role_assignments,
        overlap_pairs=overlap_pairs,
    )

    model = cp_model.CpModel()

    # 1. KHAI BÁO BIẾN QUYẾT ĐỊNH (Task 2.2)
    x = {}
    for i in invigilator_list:
        for j in active_shifts:
            x[i, j] = model.NewBoolVar(f"x_{i}_{j}")

    # Biến tính tổng tải của từng cán bộ: load_i = sum_j x_ij
    workload = {}
    for i in invigilator_list:
        workload[i] = model.NewIntVar(0, len(active_shifts), f"load_{i}")
        model.Add(workload[i] == sum(x[i, j] for j in active_shifts))

    # Biến t: Tải đỉnh lớn nhất (phục vụ mục tiêu Min-Max Fairness)
    t = model.NewIntVar(0, len(active_shifts), "max_load_t")
    for i in invigilator_list:
        model.Add(t >= workload[i])

    # Biến e_i: Số ca vượt ngưỡng mệt mỏi K (e_i >= workload_i - K, e_i >= 0)
    # Luôn đặt làm ràng buộc mềm (Task 2.8.2 - Điểm nghẽn 1) để tránh INFEASIBLE khi L_bar > K
    e = {}
    for i in invigilator_list:
        e[i] = model.NewIntVar(0, len(active_shifts), f"fatigue_excess_{i}")
        model.Add(e[i] >= workload[i] - fatigue_threshold_k)

    # Biến y_loc: Phạt phân công trái nguyện vọng cơ sở
    y_loc = {}
    for i in invigilator_list:
        pref = _normalize_campus(preference_dict.get(i, "BOTH"))
        for j, s_info in active_shifts.items():
            shift_campus = _normalize_campus(s_info.get("campus", "BOTH"))
            if pref != "BOTH" and shift_campus != "BOTH" and pref != shift_campus:
                y_loc[i, j] = model.NewBoolVar(f"yloc_{i}_{j}")
                model.Add(y_loc[i, j] >= x[i, j])

    # 2. KHAI BÁO RÀNG BUỘC CỨNG (Task 2.4)
    # Ràng buộc sức chứa chính xác từng ca (chỉ xét lượng CBCT cần)
    for j, s_info in active_shifts.items():
        model.Add(sum(x[i, j] for i in invigilator_list) == int(s_info["capacity"]))

    # Ràng buộc khả dụng (Availability)
    invig_set = set(invigilator_list)
    for (i, j) in effective_busy:
        if i in invig_set and j in active_shifts:
            model.Add(x[i, j] == 0)

    # Ràng buộc cấm trùng giờ (No Double-Booking)
    for (j1, j2) in overlap_pairs:
        if j1 in active_shifts and j2 in active_shifts:
            for i in invigilator_list:
                model.Add(x[i, j1] + x[i, j2] <= 1)

    # 3. THIẾT LẬP HÀM MỤC TIÊU TUYẾN TÍNH CÓ TRỌNG SỐ (Task 2.3)
    w_loc, w_fatigue, w_late = weights
    # Nhân hệ số SCALE = 100 để quy đổi trọng số thực sang số nguyên cho solver CP-SAT
    SCALE = 100
    scale_w_loc = int(round(w_loc * SCALE))
    scale_w_fatigue = int(round(w_fatigue * SCALE))
    scale_w_late = int(round(w_late * SCALE))
    scale_fairness = 1 * SCALE

    penalty_location = sum(y_loc.values()) if y_loc else 0
    penalty_fatigue = sum(e.values())
    penalty_late = sum(
        x[i, j]
        for i in invigilator_list
        for j, s_info in active_shifts.items()
        if s_info.get("is_late", False)
    )

    total_cost = (
        scale_fairness * t
        + scale_w_loc * penalty_location
        + scale_w_fatigue * penalty_fatigue
        + scale_w_late * penalty_late
    )
    model.Minimize(total_cost)

    # 4. THỰC THI SOLVER & TUNING (Task 2.7 & Task 2.8)
    solver = configure_solver(
        time_limit_sec=time_limit_sec,
        relative_gap_limit=relative_gap_limit,
        num_search_workers=num_search_workers,
    )

    status = solver.Solve(model)
    status_name = solver.StatusName(status)

    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        achieved_max_load = int(solver.Value(t))
        assigned_list = []
        for j in active_shifts:
            for i in invigilator_list:
                if solver.Value(x[i, j]) == 1:
                    assigned_list.append(
                        {
                            "Session ID": j,
                            "Invigilator ID": i,
                            "Roles": "CBCT",
                        }
                    )
        return pd.DataFrame(assigned_list), achieved_max_load, status_name
    else:
        # Task 2.8.2: Khi bài toán báo INFEASIBLE, tự động chẩn đoán 3 điểm nghẽn
        diag = diagnose_infeasibility(
            invigilator_list=invigilator_list,
            shift_dict=active_shifts,
            overlap_pairs=overlap_pairs,
            busy_tuples=effective_busy,
            fatigue_threshold_k=fatigue_threshold_k,
            fixed_role_assignments=fixed_role_assignments,
        )
        print(f"[m2_ilp.solver] Solver returned {status_name}. Diagnostic report:")
        if diag["fatigue_warning"]:
            print(f"  - [Bottleneck 1 - Fatigue K]: {diag['fatigue_warning']}")
        if diag["density_warning"]:
            print(f"  - [Bottleneck 2 - Busy Density]: {diag['density_warning']}")
        if diag["under_capacity_shifts"]:
            print(
                f"  - [Bottleneck 2 - Capacity Shortage]: "
                f"{len(diag['under_capacity_shifts'])} shift(s) lack available invigilators: "
                f"{diag['under_capacity_shifts'][:5]}"
            )
        if diag["overlap_bottlenecks"]:
            print(
                f"  - [Bottleneck 2 - Overlap Shortage]: "
                f"{len(diag['overlap_bottlenecks'])} overlapping shift pair(s) lack union availability: "
                f"{diag['overlap_bottlenecks'][:5]}"
            )
        if diag["fixed_role_busy_conflicts"]:
            print(
                f"  - [Bottleneck 3 - Fixed Role Conflicts]: "
                f"{len(diag['fixed_role_busy_conflicts'])} conflict(s) detected."
            )
        return None, None, status_name
