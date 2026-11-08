from typing import Any, Dict, List, Optional, Sequence, Tuple
from collections import deque
import itertools
import random
import sys
from pathlib import Path
import json

sys.path.append(str(Path(__file__).resolve().parent.parent))

EXPECTED_ALPHABET = ["M", "A", "N", "-"]
# ===================================
# TASK 3.2A: VALIDATE AND LOAD DFAS
# ===================================
# VALIDATE SINGLE DFA SCHEMA AND COMPLETENESS
def validate_dfa(
    dfa: Dict[str, Any],    # Cấu trúc dict của DFA đọc từ file JSON
    name: str = "DFA",  # Tên định danh DFA để báo lỗi nếu có
) -> None:
    required_keys = {"states", "alphabet", "start", "accepting", "transitions"}
    missing = required_keys - set(dfa.keys())
    if missing:
        raise ValueError(f"[{name}] Missing required keys: {missing}")

    if set(dfa["alphabet"]) != set(EXPECTED_ALPHABET) or len(dfa["alphabet"]) != 4:
        raise ValueError(f"[{name}] Alphabet mismatch {EXPECTED_ALPHABET}: {dfa['alphabet']}")

    states_set = set(dfa["states"])

    #check tính duy nhất của data
    if len(dfa["states"]) != len(states_set):
        raise ValueError(f"[{name}] Duplicate state names found in 'states'.")
    
    if dfa["start"] not in states_set:
        raise ValueError(f"[{name}] Start state '{dfa['start']}' not in states.")

    if not set(dfa["accepting"]).issubset(states_set):
        raise ValueError(f"[{name}] Accepting states contain unknown state(s).")

    # Check completeness: mọi trạng thái phải có đủ transition cho cả 4 ký hiệu {M, A, N, -}
    transitions = dfa["transitions"]
    #check tính khớp 2 chiều giữa transitions và states
    if set(transitions.keys()) != states_set:
        raise ValueError(f"[{name}] States in 'transitions' do not match 'states'.")
    
    for s in dfa["states"]:
        if s not in transitions:
            raise ValueError(f"[{name}] Missing transitions for state '{s}'.")
        for sym in EXPECTED_ALPHABET:
            if sym not in transitions[s]:
                raise ValueError(f"[{name}] State '{s}' missing transition for symbol '{sym}'.")
            target = transitions[s][sym]
            if target not in states_set:
                raise ValueError(f"[{name}] Target '{target}' from ({s}, {sym}) not in states.")


# LOAD DFA FROM JSON FILE
def load_dfa(
    path: str,                          # Đường dẫn file JSON của DFA (vd: 'm3_automata/dfa_1.json')
) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as file:
        dfa = json.load(file)
    validate_dfa(dfa, name=str(path))
    return dfa


# FORMAT TUPLE OF STATES TO STRING
def format_state_tuple(
    state_tuple: Tuple[str, ...],       # Tuple trạng thái: ('q0', 's0', 'p0')
) -> str:
    return "|".join(state_tuple)  # Return chuỗi nối: 'q0|s0|p0'


# =====================================================
# TASK 3.2A: PRODUCT DFA CONSTRUCTION AND VERIFICATION
# =====================================================
# BUILD INTERSECTION / PRODUCT OF THREE DFAS
def build_product_dfa(
    dfas: Sequence[Dict[str, Any]],     # Danh sách 3 DFA: [dfa_1, dfa_2, dfa_3]
    reachable_only: bool = False,       # False: lấy toàn bộ Q1 x Q2 x Q3 | True: chỉ lấy trạng thái reachable từ start
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    if len(dfas) < 2:
        raise ValueError("Require at least 2 DFAs to build Product DFA.")

    for idx, dfa in enumerate(dfas, start=1):
        validate_dfa(dfa, name=f"DFA_{idx}")

    alphabet = list(EXPECTED_ALPHABET)
    start_tuple = tuple(dfa["start"] for dfa in dfas)
    accepting_sets = [set(dfa["accepting"]) for dfa in dfas]

    # 1. Duyệt BFS từ start_tuple để xác định các trạng thái reachable
    reachable_tuples: List[Tuple[str, ...]] = []
    visited = {start_tuple}
    queue = deque([start_tuple])

    while queue:
        curr = queue.popleft()
        reachable_tuples.append(curr)

        for sym in alphabet:
            nxt = tuple(dfas[k]["transitions"][curr[k]][sym] for k in range(len(dfas)))
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)

    # 2. Sinh toàn bộ tích Đề-các Q1 x Q2 x Q3
    all_state_lists = [dfa["states"] for dfa in dfas]
    full_tuples = list(itertools.product(*all_state_lists))

    # 3. Chọn tập trạng thái để xuất ra cấu trúc Product DFA
    selected_tuples = reachable_tuples if reachable_only else full_tuples

    states_out: List[str] = []
    accepting_out: List[str] = []
    transitions_out: Dict[str, Dict[str, str]] = {}

    for st_tuple in selected_tuples:
        st_name = format_state_tuple(st_tuple)
        states_out.append(st_name)

        # Trạng thái tích được chấp nhận <=> cả 3 thành phần đều thuộc tập accepting của từng DFA
        if all(st_tuple[k] in accepting_sets[k] for k in range(len(dfas))):
            accepting_out.append(st_name)

        transitions_out[st_name] = {}
        for sym in alphabet:
            nxt_tuple = tuple(dfas[k]["transitions"][st_tuple[k]][sym] for k in range(len(dfas)))
            transitions_out[st_name][sym] = format_state_tuple(nxt_tuple)

    product_dfa: Dict[str, Any] = {
        "states": states_out,
        "alphabet": alphabet,
        "start": format_state_tuple(start_tuple),
        "accepting": accepting_out,
        "transitions": transitions_out,
    }

    # 4. Thống kê số lượng trạng thái phục vụ Task 3.2A & Task 3.2B
    individual_counts = [len(dfa["states"]) for dfa in dfas]
    stats: Dict[str, Any] = {
        "individual_state_counts": individual_counts,
        "product_states": len(full_tuples),             # |Q1| * |Q2| * |Q3|
        "reachable_product_states": len(reachable_tuples),
        "unreachable_product_states": len(full_tuples) - len(reachable_tuples),
        "accepting_full_states": sum(
            1 for t in full_tuples if all(t[k] in accepting_sets[k] for k in range(len(dfas)))
        ),
        "accepting_reachable_states": sum(
            1 for t in reachable_tuples if all(t[k] in accepting_sets[k] for k in range(len(dfas)))
        ),
    }

    validate_dfa(product_dfa, name="Product_DFA")
    return product_dfa, stats


# SIMULATE A SCHEDULE STRING ON A DFA
def dfa_accepts(
    dfa: Dict[str, Any],                # Dict cấu trúc của DFA cần kiểm tra
    schedule_str: str,                  # Chuỗi lịch trình trên alphabet {M, A, N, -}
    accepting_set: set = None
) -> bool:
    curr = dfa["start"]
    transitions = dfa["transitions"]
    accept = accepting_set if accepting_set is not None else set(dfa["accepting"])
    for ch in schedule_str:
        if ch not in transitions[curr]:
            raise ValueError(f"Invalid symbol '{ch}' in schedule string.")
        curr = transitions[curr][ch]
    return curr in  accept  #return True or False


# POST-CONSTRUCTION VALIDATOR: Kiểm chứng Product DFA nhận đúng Language intersection của 3 DFA
def verify_product_equivalence(
    dfas: Sequence[Dict[str, Any]],     # Danh sách 3 DFA thành phần
    product_dfa: Dict[str, Any],        # Product DFA vừa xây dựng
    schedules_path: Optional[str] = "m3_automata/baseline_strings.json", # File chuỗi lịch thực tế 27 ngày từ Task 3.1A
    seed: int = None,                     # Seed sinh chuỗi kiểm thử ngẫu nhiên
) -> Dict[str, Any]:
    random_generator = random.Random(seed)
    test_strings = set()

    # Chuẩn bị sẵn tập accepting dạng set để tra cứu O(1)
    prod_accepting_set = set(product_dfa["accepting"])
    individual_accepting_sets = [set(d["accepting"]) for d in dfas]

    # 1.brute force các chuỗi ngắn độ dài 0..5 trên {M, A, N, -} (1365 chuỗi)
    for length in range(0, 6):
        for comb in itertools.product(EXPECTED_ALPHABET, repeat=length):
            test_strings.add("".join(comb))

     # 2. Bổ sung các chuỗi biên từ các file test cases của từng quy tắc
    for test_file in ["m3_automata/dfa1_test_cases.json", "m3_automata/dfa2_test_cases.json", "m3_automata/dfa3_test_cases.json"]:
        file_path = Path(test_file)
        if file_path.exists():
            try:
                cases_data = json.loads(file_path.read_text(encoding="utf-8")).get("cases", [])
                for c in cases_data:
                    if "string" in c:
                        test_strings.add(c["string"])
            except Exception:
                pass

    # 2.Sinh 2000 chuỗi ngẫu nhiên độ dài 27 ngày (May 18 - June 13, 2026)
    for _ in range(2000):
        test_strings.add("".join(random_generator.choices(EXPECTED_ALPHABET, k=27)))

    # 3.Đọc và kiểm tra trên tập chuỗi thực tế 27 ngày từ Task 3.1A (nếu đã có file)
    real_checked = 0
    real_accepted = 0
    schedules_file = Path(schedules_path) if schedules_path else None

    if schedules_path and Path(schedules_path).exists():
        with open(schedules_path, "r", encoding="utf-8") as file:
            data_3_1a = json.load(file)
        schedules_map = data_3_1a.get("schedules", data_3_1a)
        if isinstance(schedules_map, dict):
            for individual_id, sched_str in schedules_map.items():
                if not isinstance(sched_str, str):
                    continue
                test_strings.add(sched_str)
                real_checked += 1
                prod_ok = dfa_accepts(product_dfa, sched_str, prod_accepting_set)
                indiv_ok = [dfa_accepts(dfa, sched_str, accepting_set) for dfa, accepting_set in zip(dfas, individual_accepting_sets)]
                if prod_ok != all(indiv_ok):
                    raise AssertionError(
                        f"Mismatch on invigilator {individual_id}: Product={prod_ok}, Individual={indiv_ok}"
                    )
                if prod_ok:
                    real_accepted += 1

    # 4. Đối chiếu kết quả chấp nhận trên toàn bộ tập chuỗi
    mismatches: List[str] = []
    accepted_count = 0
    for word in test_strings:
        prod_acc = dfa_accepts(product_dfa, word)
        indiv_acc = all(dfa_accepts(dfa, word, accepting_set) for dfa, accepting_set in zip(dfas, individual_accepting_sets))
        if prod_acc:
            accepted_count += 1
        if prod_acc != indiv_acc:
            mismatches.append(word)

    #Count real qualified schedules from test result
    if schedules_file and schedules_file.exists() and isinstance(schedules_map, dict):
        real_accepted = sum(
            1 for s in schedules_map.values()
            if isinstance(s, str) and dfa_accepts(product_dfa, s, prod_accepting_set)
        )

    return {
        "valid": len(mismatches) == 0,
        "total_tested_strings": len(test_strings),
        "accepted_strings": accepted_count,
        "rejected_strings": len(test_strings) - accepted_count,
        "mismatches": mismatches,
        "real_schedules_checked": real_checked,
        "real_schedules_accepted": real_accepted,
    }


# GET PACKAGED OUTPUT FOR TASK 3.2B (MINIMIZATION)
def get_product_dfa(
    dfa_1_path: str = "m3_automata/dfa_1.json",
    dfa_2_path: str = "m3_automata/dfa_night_rest.json",
    dfa_3_path: str = "m3_automata/dfa_max_5_workdays_7day_window.json",
    schedules_path: str = "m3_automata/schedule_encoding.json",
    reachable_only: bool = False,
    run_tests: bool = True,
    seed: int = None
) -> Dict[str, Any]:
    # 1. Load 3 DFA từ Task 3.1B, 3.1C, 3.1D
    dfas = [
        load_dfa(dfa_1_path),
        load_dfa(dfa_2_path),
        load_dfa(dfa_3_path),
    ]

    # 2. Build Product DFA
    product_dfa, stats = build_product_dfa(dfas, reachable_only=reachable_only)

    # 3. Verify equivalence giữa Product DFA và 3 DFA thành phần
    verification = {}
    if run_tests:
        verification = verify_product_equivalence(
            dfas=dfas,
            product_dfa=product_dfa,
            schedules_path=schedules_path,
            seed=seed,
        )

    return {
        "product_dfa": product_dfa,
        "product_states": stats["product_states"],
        "reachable_product_states": stats["reachable_product_states"],
        "stats": stats,
        "verification": verification,
    }


def main(
    seed: int,
    dfa_1_path: str = "m3_automata/dfa_1.json",
    dfa_2_path: str = "m3_automata/dfa_night_rest.json",
    dfa_3_path: str = "m3_automata/dfa_max_5_workdays_7day_window.json",
    schedules_path: str = "m3_automata/schedule_encoding.json",
    reachable_only: bool = False,
    output_path: Optional[str] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    # 1. LOAD 3 DFAS AND BUILD PRODUCT DFA
    print(f"Loading 3 DFAs from: {dfa_1_path}, {dfa_2_path}, {dfa_3_path}")
    result = get_product_dfa(
        dfa_1_path,
        dfa_2_path,
        dfa_3_path,
        schedules_path,
        reachable_only,
        run_tests=True,
        seed=seed,
    )

    product_dfa = result["product_dfa"]
    stats = result["stats"]
    verification = result["verification"]

    # 2. RESULT
    print("------------------------------")
    print(f"RESULT PRODUCT DFA: {'VALID' if verification.get('valid') else 'INVALID'}")
    print("------------------------------")
    print(f"Số trạng thái từng DFA đơn lẻ : {stats['individual_state_counts']}")
    print(f"Tổng trạng thái tích (Full)   : {stats['product_states']}")
    print(f"Số trạng thái tới được (BFS)  : {stats['reachable_product_states']}")
    print(f"Số trạng thái không tới được  : {stats['unreachable_product_states']}")
    print(f"Số trạng thái Accepting (Full): {stats['accepting_full_states']}")
    print(f"Số trạng thái Accepting (BFS) : {stats['accepting_reachable_states']}")
    print(f"Tổng số chuỗi đã kiểm thử     : {verification['total_tested_strings']}")
    print(f"Số chuỗi được chấp nhận       : {verification['accepted_strings']}")
    print(f"Số chuỗi bị từ chối           : {verification['rejected_strings']}")
    print(f"Số chuỗi sai lệch (Mismatches): {len(verification['mismatches'])}")

    if verification["real_schedules_checked"] > 0:
        print(
            f"Valid schedule: "
            f"{verification['real_schedules_accepted']}/{verification['real_schedules_checked']} invigilators"
        )

    if output_path:
        with open(output_path, "w", encoding="utf-8") as file:
            json.dump(product_dfa, file, indent=2, ensure_ascii=False)
        print(f"Saving Product DFA to: {output_path}")

    return product_dfa, stats, verification


if __name__ == "__main__":
    with open("data/seed.txt", "r", encoding="utf-8") as f:
        seed = int(f.read().strip())
    main(seed)