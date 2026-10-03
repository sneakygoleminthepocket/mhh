import pandas as pd
import numpy as np  
import random


def synthetic_fabricator(seed: int, invigilators=None):
    """Create a deterministic synthetic campus preference map.

    The synthetic preference is encoded as an integer in {0, 1, 2}:
    0 = no preference, 1 = prefers Campus 1, 2 = prefers Campus 2.
    This follows the Module 2 design described in
    ``soft_constraints_and_objective_function.md``.
    """
    if invigilators is None:
        try:
            data = pd.read_csv('data/processed_data.csv')
        except FileNotFoundError:
            return {}
        invigilators = data['Invigilator ID'].dropna().astype(str).unique().tolist()

    rng = random.Random(seed)
    return {str(invigilator_id): rng.randrange(3) for invigilator_id in invigilators}


def _normalize_preference(preference_value):
    """Convert synthetic preference codes or raw strings to a canonical campus label."""
    if preference_value in (0, '0', 'balanced', 'BOTH', 'Both', 'none', 'None', 'NO_PREFERENCE'):
        return 'BOTH'
    if preference_value in (1, '1', 'CS1', 'Campus 1', 'Cơ sở 1', 'Campus1'):
        return 'CS1'
    if preference_value in (2, '2', 'CS2', 'Campus 2', 'Cơ sở 2', 'Campus2'):
        return 'CS2'
    if isinstance(preference_value, str):
        normalized = preference_value.strip().lower()
        if normalized in {'cs1', 'campus 1', 'cơ sở 1'}:
            return 'CS1'
        if normalized in {'cs2', 'campus 2', 'cơ sở 2'}:
            return 'CS2'
        if normalized in {'both', 'none', 'no preference', 'no_preference'}:
            return 'BOTH'
    return str(preference_value)

def fill(row: pd.Series) -> pd.Series:
    """Update a parsed pandas row and return the edited row.

    Example: ``data.apply(fill, axis=1, Campus='Campus 1')``.
    """
    row['DoW'] = pd.to_datetime(row['Date']).day_name()
    if('LTK' in row['Roles']):
        row['Campus'] = 'Campus 1'
    elif ('DiAn' in row['Roles']):
        row['Campus'] = 'Campus 2'
    
    return row

def data_encode():
    """Encode processed assignment data as scheduling inputs.

    Returns ``(invigilator_list, shift_dict, overlap_pairs, busy_tuples,
    preference_dict)``. A preference cannot be inferred from assignments
    alone, so invigilators are assigned ``BOTH`` unless a preference column
    exists in the processed data.
    """
    data = pd.read_csv('data/processed_data.csv')

    invigilator_list = data['Invigilator ID'].dropna().astype(str).unique().tolist()
    shift_columns = ['Session ID', 'Date', 'Start time', 'End time', 'Campus']
    shifts = data[shift_columns].drop_duplicates(subset=['Session ID']).copy()

    shift_dict = {}
    for _, shift in shifts.iterrows():
        shift_id = str(shift['Session ID'])
        campus = shift['Campus']
        campus_map = {'Campus 1': 'CS1', 'Campus 2': 'CS2', 'Campus 3': 'CS2'}
        start = pd.to_datetime(str(shift['Date']) + ' ' + str(shift['Start time']))
        end = pd.to_datetime(str(shift['Date']) + ' ' + str(shift['End time']))
        shift_dict[shift_id] = {
            'capacity': int(data['Session ID'].astype(str).eq(shift_id).sum()),
            'campus': campus_map.get(campus, campus),
            'is_late': end.hour >= 17,
            '_start': start,
            '_end': end,
        }

    overlap_pairs = []
    shift_ids = list(shift_dict)
    for index, first_id in enumerate(shift_ids):
        first = shift_dict[first_id]
        for second_id in shift_ids[index + 1:]:
            second = shift_dict[second_id]
            if first['_start'].date() == second['_start'].date() and (
                first['_start'] < second['_end'] and second['_start'] < first['_end']
            ):
                overlap_pairs.append((first_id, second_id))

    busy_tuples = set()
    for _, row in data.iterrows():
        if pd.notna(row['Invigilator ID']) and pd.notna(row['Session ID']):
            busy_tuples.add((str(row['Invigilator ID']), str(row['Session ID'])))

    preference_columns = ['Preference', 'Campus Preference', 'Preferred Campus']
    preference_column = next((column for column in preference_columns if column in data.columns), None)
    preference_dict = {}
    try:
        with open('data/seed.txt', 'r', encoding='utf-8') as seed_file:
            seed = int(seed_file.read().strip())
    except FileNotFoundError:
        seed = 0

    synthetic_preferences = synthetic_fabricator(seed, invigilator_list)

    for invigilator_id in invigilator_list:
        if preference_column:
            values = data.loc[
                data['Invigilator ID'].astype(str).eq(invigilator_id), preference_column
            ].dropna().astype(str)
            preference = values.iloc[0] if not values.empty else 'BOTH'
            preference_dict[invigilator_id] = _normalize_preference(preference)
        else:
            preference_dict[invigilator_id] = _normalize_preference(synthetic_preferences.get(invigilator_id, 0))

    # Keep the public shift records limited to the requested fields.
    for shift in shift_dict.values():
        shift.pop('_start')
        shift.pop('_end')

    return invigilator_list, shift_dict, overlap_pairs, busy_tuples, preference_dict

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

    missing_campus_or_dow = (
        data['Campus'].isna() | data['Campus'].astype(str).str.strip().eq('') |
        data['DoW'].isna() | data['DoW'].astype(str).str.strip().eq('')
    )
    data.loc[missing_campus_or_dow] = data.loc[missing_campus_or_dow].apply(fill, axis=1)
    
    data.to_csv('data/processed_data.csv', index=False)
    return "data/processed_data.csv"

if __name__ == '__main__':
    data_preprocess()
    encoded = data_encode()
    structured = {
        'invigilators': encoded[0],
        'shifts': encoded[1],
        'overlap_pairs': encoded[2],
        'busy_tuples': encoded[3],
        'preferences': encoded[4],
    }

    export_rows = []
    for key, value in structured.items():
        export_rows.append({
            'section': key,
            'value': str(value),
        })

    pd.DataFrame(export_rows).to_csv('data/structured_output.csv', index=False)
    print('Saved structured output to data/structured_output.csv')   