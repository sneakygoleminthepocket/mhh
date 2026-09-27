import pandas as pd
import numpy as np  
import random

def synthetic_fabricator(seed : int):
    rng = random.Random(seed)
    #todo: await rules for making synthetic preferences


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

if __name__ == '__main__':
    data_preprocess()