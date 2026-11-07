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

def data_preprocess(output_path='data/processed_data.csv'):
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
    
    data.to_csv(output_path, index=False)
    return str(output_path)

if __name__ == '__main__':
    print(f'Preprocessed data saved to {data_preprocess()}')
