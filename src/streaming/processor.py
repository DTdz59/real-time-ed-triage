import json
import pickle
import os
import pandas as pd
import xgboost as xgb
from kafka import KafkaConsumer

KAFKA_BROKER = 'localhost:9092'
TOPIC_NAME = 'ed-patient-admissions'
MODEL_PATH = 'models/acuity_xgb_tuned.pkl'
FEATURES_PATH = 'models/features_list.pkl'

retrain_buffer = []
RETRAIN_THRESHOLD = 200 # Tăng lên 200 để việc update ổn định hơn

def load_system():
    if not os.path.exists(MODEL_PATH) or not os.path.exists(FEATURES_PATH):
        print("Lỗi: Không tìm thấy model hoặc danh sách features. Vui lòng chạy train_model.py trước.")
        return None, None
    with open(MODEL_PATH, 'rb') as f:
        model = pickle.load(f)
    with open(FEATURES_PATH, 'rb') as f:
        features = pickle.load(f)
    return model, features

def save_model(model):
    with open(MODEL_PATH, 'wb') as f:
        pickle.dump(model, f)
    print(f"[ONLINE LEARNING] Đã lưu mô hình cập nhật tại {MODEL_PATH}")

def update_model(model, features_list, buffer):
    df = pd.DataFrame(buffer)
    X_new = df[features_list]
    y_new = df['actual_high_acuity']
    
    params = model.get_params()
    new_model = xgb.XGBClassifier(**params)
    new_model.fit(X_new, y_new, xgb_model=model.get_booster())
    return new_model

def process_stream():
    model, features_list = load_system()
    if not model:
        return

    print(f"Đang kết nối Kafka Consumer tới {KAFKA_BROKER}...")
    try:
        consumer = KafkaConsumer(
            TOPIC_NAME,
            bootstrap_servers=KAFKA_BROKER,
            auto_offset_reset='latest',
            value_deserializer=lambda x: json.loads(x.decode('utf-8'))
        )
    except Exception as e:
        print(f"Lỗi kết nối Kafka: {e}")
        return

    print("-" * 105)
    print(f"{'Patient ID':<40} | {'Vitals & ESI':<25} | {'High Acuity Probability'}")
    print("-" * 105)

    global retrain_buffer
    
    for message in consumer:
        patient = message.value
        
        # Calculate derived features
        sbp = patient.get('triage_vital_sbp', 0)
        dbp = patient.get('triage_vital_dbp', 0)
        hr = patient.get('triage_vital_hr', 0)
        
        map_val = (sbp + 2 * dbp) / 3 if sbp != 0 and dbp != 0 else 0
        safe_sbp = sbp if sbp != 0 else 1
        shock_index = hr / safe_sbp
        
        patient['map'] = map_val
        patient['shock_index'] = shock_index
        
        # V5: Clinical Binning
        patient['is_tachycardia'] = 1 if hr > 100 else 0
        patient['is_bradycardia'] = 1 if hr < 60 else 0
        patient['is_hypotension'] = 1 if sbp < 90 else 0
        patient['is_hypoxia'] = 1 if patient.get('triage_vital_o2', 100) < 92 else 0
        patient['is_fever'] = 1 if patient.get('triage_vital_temp', 37.0) > 38.0 else 0
        patient['is_elderly'] = 1 if patient.get('age', 50) > 65 else 0
        
        # Tạo dataframe 1 dòng chuẩn cấu trúc model yêu cầu
        feature_dict = {}
        for f in features_list:
            feature_dict[f] = patient.get(f, 0) # Nếu thiếu thì điền 0
            
        features_df = pd.DataFrame([feature_dict])
        
        proba = model.predict_proba(features_df)[0][1]
        pred_label = "🚨 RED ALERT (Cấp cứu)" if proba > 0.5 else "✅ Ổn định"
        
        esi = patient.get('esi', 'N/A')
        actual_disposition = patient.get('disposition', 'N/A')
        
        vitals_str = f"HR:{hr} BP:{sbp}/{dbp}"
        print(f"{patient['patient_id']:<40} | {vitals_str:<25} | {proba*100:5.1f}% -> {pred_label} (Act ESI: {esi})")
        
        if str(esi) != 'N/A':
            patient_row = feature_dict.copy()
            patient_row['actual_high_acuity'] = 1 if float(esi) in [1.0, 2.0] else 0
            retrain_buffer.append(patient_row)
            
            if len(retrain_buffer) >= RETRAIN_THRESHOLD:
                print(f"\n--- [ONLINE LEARNING] Kích hoạt Retrain với {RETRAIN_THRESHOLD} mẫu mới ---")
                model = update_model(model, features_list, retrain_buffer)
                save_model(model)
                retrain_buffer = []

if __name__ == "__main__":
    process_stream()
