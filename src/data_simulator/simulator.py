import json
import time
import uuid
import os
import pandas as pd
from datetime import datetime
from kafka import KafkaProducer

KAFKA_BROKER = 'localhost:9092'
TOPIC_NAME = 'ed-patient-admissions'
MIMIC_DATA_PATH = 'data/dataset.csv'

def load_data():
    data_path = MIMIC_DATA_PATH
    if not os.path.exists(data_path):
        data_path = 'data/sample_dataset.csv'
        print(f"\n[INFO] Không tìm thấy file gốc. Đang dùng {data_path} để mô phỏng cho nhóm...\n")

    if os.path.exists(data_path):
        print(f"Phát hiện dữ liệu tại {data_path}. Đang tải...")
        df = pd.read_csv(data_path, nrows=50000)
        df = df.dropna(subset=['disposition', 'esi'])
        df = df[df['disposition'].isin(['Admit', 'Discharge'])]
        
        base_cols = ['age', 'gender', 'triage_vital_hr', 'triage_vital_sbp', 'triage_vital_dbp', 'triage_vital_rr', 'triage_vital_o2', 'triage_vital_temp']
        cc_cols = [col for col in df.columns if col.startswith('cc_')]
        features = base_cols + cc_cols
        
        # Fill missing values to avoid sending NaNs through JSON
        for col in cc_cols:
            df[col] = df[col].fillna(0)
        for col in base_cols:
            # Non-numeric fallback
            if df[col].dtype.kind in 'biufc':
                df[col] = df[col].fillna(df[col].mean())
            else:
                df[col] = df[col].fillna('Unknown')
            
        # Giữ lại cột disposition làm nhãn, và esi làm input feature
        keep_cols = features + ['esi', 'disposition']
        return df[keep_cols]
    else:
        raise Exception("Vui lòng tải data/dataset.csv")

def main():
    print(f"Bắt đầu khởi tạo Kafka Producer tới {KAFKA_BROKER}...")
    try:
        producer = KafkaProducer(
            bootstrap_servers=KAFKA_BROKER,
            value_serializer=lambda v: json.dumps(v).encode('utf-8')
        )
    except Exception as e:
        print(f"Lỗi kết nối Kafka: {e}")
        producer = None

    df = load_data()
    row_idx = 0

    try:
        while True:
            if row_idx < len(df):
                row = df.iloc[row_idx].to_dict()
                
                # Tạo payload gửi đi
                patient = row.copy()
                patient["patient_id"] = str(uuid.uuid4())
                patient["timestamp"] = datetime.now().isoformat()
                
                row_idx += 1
                
                if producer:
                    producer.send(TOPIC_NAME, patient)
                    producer.flush()
                    print(f"[SENT] Patient: {patient['patient_id']} - ESI: {patient['esi']} - Disp: {patient['disposition']}")
                else:
                    print(f"[DEMO] Patient: {patient['patient_id']} - ESI: {patient['esi']} - Disp: {patient['disposition']}")
                
                # Mô phỏng thời gian chờ giữa các bệnh nhân (8 giây)
                time.sleep(8.0)
            else:
                print("Đã phát hết dữ liệu. Restarting...")
                row_idx = 0
            
    except KeyboardInterrupt:
        print("\nĐã dừng bộ mô phỏng.")

if __name__ == "__main__":
    main()
