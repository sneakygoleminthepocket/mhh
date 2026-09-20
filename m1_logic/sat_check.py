import os
import json

import pandas as pd
import numpy as np
import random
from random import randint
from collections import defaultdict
from typing import List, Tuple, Union


from itertools import combinations
from z3 import Solver, Bool, BoolVal, Or, Not, sat, unsat


#Data preprocess function
def data_preprocess():
    data = pd.read_csv('data/Dataset_Anonymized_Invigilator_Assignment_Problem.csv')

    data = data.drop(columns=['Ca thi'])
    data = data.rename(columns={'Ngày' : 'Date', 'GIỜ' : 'Time', 'MS Ca thi': 'Session ID', 'Nhiệm vụ' : 'Roles', 'MS của CÁN BỘ COI THI' : 'Invigilator ID', 'Thời gian' : 'Duration', 'Thứ' : 'DoW', 'Cơ sở' : 'Campus'})

    data['Date'] = data['Date'].str.split().str[0]
    data['DoW'] = data['DoW'].map({
        'Thứ 2': 'Monday',
        'Thứ 3': 'Tuesday',
        'Thứ 4': 'Wednesday',
        'Thứ 5': 'Thursday',
        'Thứ 6': 'Friday',
        'Thứ 7': 'Saturday',
        'Chủ Nhật': 'Sunday'
    }).fillna(data['DoW'])
    data['Campus'] = data['Campus'].map({
        'Cơ sở 1': 'Campus 1',
        'Cơ sở 2': 'Campus 2',
        'Cơ sở 3': 'Campus 3'
    }).fillna(data['Campus'])

    start_time = data['Time'].str.split('g', expand=True).astype(np.int64)
    start_minutes = start_time[0] * 60 + start_time[1]
    end_minutes = start_minutes + pd.to_numeric(data['Duration'])
    end_hours, end_minute_values = np.divmod(end_minutes.to_numpy(), 60)

    data['Start time'] = (
        start_time[0].astype(str).str.zfill(2) + ':' +
        start_time[1].astype(str).str.zfill(2)
    )
    data['End time'] = (
        pd.Series(end_hours, index=data.index).astype(str).str.zfill(2) + ':' +
        pd.Series(end_minute_values, index=data.index).astype(str).str.zfill(2)
    )

    data.drop(columns=['Time', 'Duration'], inplace=True)

    data.to_csv('data/processed_data.csv', index=False)
    return "data/processed_data.csv"


#see now we need tracked_constraints 
#workflow is simple : try to remove rule? -> still broken -> yes delete rules/constraints or no if still usable
def minimize_core(core, tracked_constraints):
    labels = [str(label) for label in core]

    for label in labels.copy():
        trial = []
        for current_label in labels:
            if current_label != label:
                trial.append(current_label)

        test_solver = Solver()

        for current_label in trial:
            test_solver.add(tracked_constraints[current_label])
        if test_solver.check() == unsat:
            labels = trial
    return labels

def checkSAT(shifts, invigilators, busy_list, overlaps):
    solver = Solver()
    n = len(invigilators)
    tracked_constraints = {} 
    #store label -> actual z3 constraint so we can test core constraints later  
    # constraint would mean in general context -> a condition that can be satisfied   
    

    # 1. Initialize a[i][j]
    a = {}
    for i in invigilators:
        a[i] = {}
        for s in shifts:
            a[i][s["id"]] = Bool(f"Assign({i}, {s['id']}")

    print("=======================")
    print(f"Boolean: {a}")

    # 2. Check Availability (not busy)
    for i, shift_id in busy_list:
        if i in a and shift_id in a[i]:
            label = Bool(f"busy_{i}_{shift_id}")
            constraint = Not(a[i][shift_id]) #actual logic constraints btw , basically busy -> assignment gotta be false

            tracked_constraints[str(label)] = constraint #save label → constraint in dictionary
            solver.assert_and_track(constraint, label) #enforce the formula and let z3 report this label in an unsat core
    # 3. Check Overlap (Không xếp trùng ca giao nhau)
    for s1, s2 in overlaps:
        for i in invigilators:
            if s1 in a[i] and s2 in a[i]:
                label = Bool(f"overlap_{i}_{s1}_{s2}")
                constraint = Or(Not(a[i][s1]), Not(a[i][s2])) #constraint for overlap 

                tracked_constraints[str(label)] = constraint
                solver.assert_and_track(constraint, label)

    # 4. Check Capacity
    for s in shifts:
        shift_id = s["id"]
        k = s["capacity"]
        shift_vars = [a[i][shift_id] for i in invigilators]

        # special: k = 0  => auto SAT
        if k == 0:
            for i in invigilators:
                label = Bool(f"capacity_zero_{shift_id}_{i}")
                constraint = Not(a[i][shift_id])

                tracked_constraints[str(label)] = constraint
                solver.assert_and_track(constraint, label)
            continue

        # At-least-k (Cần ít nhất k người => không thể có n - k + 1 người busy)
        if k <= n:
            for idx, combination in enumerate(combinations(shift_vars, n - k + 1)):
                label = Bool(f"capacity_min_{shift_id}_{idx}")
                constraint = Or(*combination)

                tracked_constraints[str(label)] = constraint
                solver.assert_and_track(constraint, label)
        else:
            # k > n: Số lượng yêu cầu vượt quá tổng số cán bộ hiện có -> Chắc chắn UNSAT
            label = Bool(f"capacity_impossible_{shift_id}")
            constraint = BoolVal(False) #this can never happen forcing unsat
            tracked_constraints[str(label)] = constraint #only converting the label to a python string and stores the mapping from that label to the actual z3 constraint
            solver.assert_and_track(constraint, label)

        # At-most-k (Nhiều nhất k người)
        if k < n:
            for idx, combination in enumerate(combinations(shift_vars, k + 1)):
                label = Bool(f"capacity_max_{shift_id}_{idx}")
                constraint = Or(*[Not(v) for v in combination])

                tracked_constraints[str(label)] = constraint
                solver.assert_and_track(constraint, label)

    # 5. Phân nhánh báo cáo kết quả
    # print(f"Solver: {solver}")
    status = solver.check()
    print(f"Status: {status}")

    if status == sat:
        model = solver.model()
        model = {
            f"x_{i}_{s['id']}": 1 if bool(model.eval(a[i][s["id"]])) else 0
            for s in shifts
            for i in invigilators
        }
        return "SAT", model

    elif status == unsat:
        core = solver.unsat_core()
        minimal_core = minimize_core(core, tracked_constraints) #now we have the minimize core       
        return "UNSAT", minimal_core

    return "UNKNOWN", []


def create_toy_instance(df_preprocessed, session_config, seed, output_path=None):
    if df_preprocessed is None or df_preprocessed.empty:
        raise ValueError("Input data does not exist!")

    cols = df_preprocessed.columns.tolist()
    col_shift = next((c for c in cols if str(c).strip().lower() in ["session id"]), None)

    if not col_shift:
        raise ValueError(f"Cannot fine shift column: {cols}")

    sample_df = []
    for ssid, count in session_config:
        if ssid:
            sub_df = df_preprocessed[df_preprocessed[col_shift] == str(ssid)]   # Extract a sub df containing only rows that has Session ID (ssid) from df_preprocessed
        
        n_samples = min(count, len(sub_df)) #In case: if count = 4 but df of this Session ID has only 3 rows -> take n_samples = 3
        if len(sub_df) < count:
            print(f"Warn: shift {ssid} only has {len(sub_df)} rows (require: {count}).")
            
        if n_samples > 0:
            sampled_sub = sub_df.sample(n=n_samples, random_state=seed)
            sample_df.append(sampled_sub)

    toy_df = pd.concat(sample_df, ignore_index=True) if sample_df else pd.DataFrame(columns=df_preprocessed.columns)

    if output_path:
        toy_df.to_csv(output_path, index=False)
        print(f"Export toy_instance file: {output_path}")

    return toy_df

def load_processing(df):
    # df = pd.read_csv(csv_path)
    
    df.columns = [str(c).strip().lower() for c in df.columns]

    cols = df.columns.tolist()
    col_date = next((c for c in cols if any(k in c for k in ["date"])), None)
    col_shift = next((c for c in cols if any(k in c for k in ["shift_id", "session id"])), None)
    col_invig = next((c for c in cols if any(k in c for k in ["invigilator_id", "invigilator id"])), None)
    col_role = next((c for c in cols if any(k in c for k in ["roles"])), None)
    col_start = next((c for c in cols if any(k in c for k in ["start time"])), None)
    col_end = next((c for c in cols if any(k in c for k in ["end time"])), None)


    if not col_shift or not col_invig:
        raise ValueError(f"Cannot find column: {cols}")

    shift_capacities = defaultdict(int)
    shift_times = defaultdict(lambda: ("","",""))  #Có dạng tuple: mặc định là (date, start, end)
    invigilator_set = set()

    for index, row in df.iterrows():
        shift_id = str(row[col_shift]).strip()
        invigilator_id = str(row[col_invig]).strip()
        role = str(row[col_role]).strip() if col_role else "CBCT"   #nếu có role thì thì append role đó vào, còn không thì mặc định là CBCT

        print(f"shift_id: {shift_id}")
        print(f"invigilator_id: {invigilator_id}")
        print(f"role: {role}")
        print("==========================")

        # Skip null value / NaN
        if not shift_id or not invigilator_id or shift_id.lower() == "nan" or invigilator_id.lower() == "nan":
            continue

        # Only accept role là CBCT (bỏ Thư ký, Trưởng HĐ)
        # but also we should make sure the shift does not disappear when there are no CBCT rows so like shift gotta be atleast 0
        shift_capacities[shift_id] += 0

        if shift_id not in shift_times:
            date_val = str(row[col_date]).strip().split(" ")[0] if col_date else ""
            start_val = str(row[col_start]).strip() if col_start else ""
            end_val = str(row[col_end]).strip() if col_end else ""
            shift_times[shift_id] = (date_val, start_val, end_val)

        if not role.endswith("CBCT"):
            continue

        shift_capacities[shift_id] += 1 
        invigilator_set.add(invigilator_id)

    print(f"Shifts capacity: {dict(shift_capacities)}")
    print(f"Shift times: {dict(shift_times)}")

    shifts = [{
                "id": shift_id, 
                "capacity": cap,
                "date": shift_times[shift_id][0], 
                "start time": shift_times[shift_id][1],
                "end time": shift_times[shift_id][2]
                } for shift_id, cap in shift_capacities.items()]
    
    invigs = sorted(list(invigilator_set))

    # print(f"Shift list: {shifts}")
    # print(f"invigilator list: {invigs}")
    return shifts, invigs

def overlap(shifts):
    # Xác định các ca thi trùng thời gian (Overlap)
    overlaps = []
    for s1, s2 in combinations(shifts, 2):
        id1, id2 = s1["id"], s2["id"]
        d1, d2 = s1.get("date"), s2.get("date")
        t1, t2 = s1.get("start time"), s2.get("start time")
        e1, e2 = s1.get("end time"), s2.get("end time")
        if d1 and d2 and d1 == d2 and t1 and t2 and e1 and e2: #only date should be check if the same, other than that we checking time range
            if t1 < e2 and t2 < e1: #checking for time overlap
                overlaps.append((id1, id2))
    return overlaps

def get_busy_list(invigilators, shifts, random_generator, busy_probability):
    busy_list = []
    shift_ids = sorted([s["id"] for s in shifts if s["capacity"] >= 1])
    print(f"shift IDs: {shift_ids}")

    for i in sorted(invigilators):
        for s in shift_ids:
            if random_generator.random() < busy_probability:
                busy_list.append((i, s ))
            
    return busy_list


def main(seed: int):
    # 1. Read data/seed.txt
    # seed_path = "data/seed.txt"
    # if not os.path.exists(seed_path):
    #     raise FileNotFoundError(f"Cannot find {seed_path}!")

    # with open(seed_path, "r", encoding="utf-8") as f:
    #     seed = int(f.read().strip())

    random_generator = random.Random(seed)

    # 2. Read Toy Instance
    preprocessed_csv_file = data_preprocess() 
    if not os.path.exists(preprocessed_csv_file):
        preprocessed_csv_file = "data/processed_toy_instance_2.csv"

    session_config = [('20260529_1', 4), ('20260528_3', 1), ('20260601_2', 2), ('20260603_3', 5), ('20260603_4',2)]
    csv_file = pd.read_csv(preprocessed_csv_file)
    # 4. Gọi hàm tạo Toy Instance
    toy_instance_df = create_toy_instance(
        df_preprocessed= csv_file,
        session_config=session_config,
        seed=seed,
        output_path="data/toy_instance.csv"
    )

    shifts, invigs = load_processing(toy_instance_df)
    print(f"shifts: {shifts}")
    print(f"invigs: {invigs}")

    overlaps = overlap(shifts)

    print(f"[*] Instance loaded: {len(shifts)} shifts, {len(invigs)} invigilators, {len(overlaps)} overlaps.")

    output_path = "m1_logic/sat_result.json"

    # 3.SAT Case
    busy_list_sat = get_busy_list(invigs, shifts, random_generator, 0.03)
    print(f"Busy: {busy_list_sat}")
    status_sat, model_result = checkSAT(shifts, invigs, busy_list_sat, overlaps)
    print(f"Test 1 (SAT Check): {status_sat}")

    out_sat = {
                "satisfiable": True,
                "model": model_result,
                "unsat_core": None
            }
    
    with open(output_path, "w", encoding="utf-8") as f:
            json.dump(out_sat, f, indent=2, ensure_ascii=False)
    print(f"Save results at: {output_path}")

    #4.UNSAT CASE
    print("=======================")
    busy_list_unsat = get_busy_list(invigs, shifts, random_generator, 0.7)
    print(f"Busy: {busy_list_unsat}")
    status_unsat, core_result = checkSAT(shifts, invigs,busy_list_unsat, overlaps)
    print(f"Test 2 (UNSAT Check): {status_unsat}")

    out_unsat = {
                "satisfiable": False,
                "model": None,
                "unsat_core": core_result
            }
    
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(out_unsat, f, indent=2, ensure_ascii=False)

    print(f"Save results at: {output_path}")
    


if __name__ == "__main__":
    #allow independent execution without runnning run_all.py
    with open("data/seed.txt", "r", encoding="utf-8") as f:
        seed = int(f.read().strip())

    main(seed)