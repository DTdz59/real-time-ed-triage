import pandas as pd
import numpy as np
import xgboost as xgb
import optuna
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score, roc_curve, precision_recall_curve, auc, f1_score, brier_score_loss
import pickle
import os
import matplotlib.pyplot as plt
import shap
from sklearn.calibration import calibration_curve

def load_data():
    if os.path.exists('data/dataset.csv'):
        print("Đang load một phần dữ liệu từ dataset.csv (50,000 dòng) để tiết kiệm RAM...")
        df = pd.read_csv('data/dataset.csv', nrows=50000)
        
        df = df.dropna(subset=['disposition'])
        df = df[df['disposition'].isin(['Admit', 'Discharge'])]
        
        # Nhãn mục tiêu: High Acuity = ESI 1.0 hoặc 2.0 (Nguy kịch)
        df['target_high_acuity'] = df['esi'].isin([1.0, 2.0]).astype(int)
        
        df['esi'] = df['esi'].fillna(df['esi'].median())
        
        base_cols = ['age', 'triage_vital_hr', 'triage_vital_sbp', 'triage_vital_dbp', 'triage_vital_o2', 'triage_vital_temp']
        cc_cols = [col for col in df.columns if col.startswith('cc_')]
        
        for col in cc_cols:
            df[col] = df[col].fillna(0)
        for col in base_cols:
            df[col] = df[col].fillna(df[col].mean())
            
        # FEATURE ENGINEERING (MAP & Shock Index)
        df['map'] = (df['triage_vital_sbp'] + 2 * df['triage_vital_dbp']) / 3
        df['triage_vital_sbp_safe'] = df['triage_vital_sbp'].replace(0, 1)
        df['shock_index'] = df['triage_vital_hr'] / df['triage_vital_sbp_safe']
        
        # CLINICAL BINNING (Gắn nhãn Y khoa)
        df['is_tachycardia'] = (df['triage_vital_hr'] > 100).astype(int)
        df['is_bradycardia'] = (df['triage_vital_hr'] < 60).astype(int)
        df['is_hypotension'] = (df['triage_vital_sbp'] < 90).astype(int)
        df['is_hypoxia'] = (df['triage_vital_o2'] < 92).astype(int)
        df['is_fever'] = (df['triage_vital_temp'] > 38.0).astype(int)
        df['is_elderly'] = (df['age'] > 65).astype(int)
        
        binning_cols = ['is_tachycardia', 'is_bradycardia', 'is_hypotension', 'is_hypoxia', 'is_fever', 'is_elderly']
        
        features = base_cols + ['map', 'shock_index'] + binning_cols + cc_cols
        
        X = df[features]
        y = df['target_high_acuity']
            
        print(f"Tổng số đặc trưng (Features) sử dụng: {len(features)}")
        print(f"Tỷ lệ Nguy kịch (High Acuity ESI 1-2): {y.mean()*100:.2f}%")
        return X, y, features
    else:
        raise Exception("Không tìm thấy data/dataset.csv")

def plot_training_curves(final_model, X_test, y_test):
    os.makedirs('plots', exist_ok=True)
    results = final_model.evals_result()
    epochs = len(results['validation_0']['logloss'])
    x_axis = range(0, epochs)
    
    # 1. Vẽ Log Loss
    plt.figure(figsize=(10, 5))
    plt.plot(x_axis, results['validation_0']['logloss'], label='Train')
    plt.plot(x_axis, results['validation_1']['logloss'], label='Validation')
    plt.legend()
    plt.ylabel('Log Loss')
    plt.xlabel('Epochs')
    plt.title('XGBoost Log Loss (Triage Acuity Task)')
    plt.savefig('plots/loss_curve.png')
    plt.close()
    
    # Lấy xác suất dự đoán để vẽ ROC và PR Curve
    y_pred_proba = final_model.predict_proba(X_test)[:, 1]
    
    # 2. Vẽ ROC Curve (Theo chuẩn Nature)
    fpr, tpr, _ = roc_curve(y_test, y_pred_proba)
    roc_auc = auc(fpr, tpr)
    
    plt.figure(figsize=(8, 8))
    plt.plot(fpr, tpr, color='darkorange', lw=2, label=f'ROC curve (AUROC = {roc_auc:.3f})')
    plt.plot([0, 1], [0, 1], color='navy', lw=2, linestyle='--')
    plt.xlim([0.0, 1.0])
    plt.ylim([0.0, 1.05])
    plt.xlabel('False Positive Rate')
    plt.ylabel('True Positive Rate')
    plt.title('Receiver Operating Characteristic (ROC)')
    plt.legend(loc="lower right")
    plt.savefig('plots/roc_curve.png')
    plt.close()
    
    # 3. Vẽ Precision-Recall Curve (Theo chuẩn Nature)
    precision, recall, _ = precision_recall_curve(y_test, y_pred_proba)
    pr_auc = auc(recall, precision)
    
    plt.figure(figsize=(8, 8))
    plt.plot(recall, precision, color='blue', lw=2, label=f'PR curve (AUPRC = {pr_auc:.3f})')
    plt.xlabel('Recall')
    plt.ylabel('Precision')
    plt.title('Precision-Recall Curve')
    plt.legend(loc="lower left")
    plt.savefig('plots/pr_curve.png')
    plt.close()
    
    # 4. Vẽ Feature Importance
    plt.figure(figsize=(12, 8))
    xgb.plot_importance(final_model, max_num_features=20, importance_type='weight', title='Top 20 Đặc trưng Quyết định Mức độ Nguy kịch')
    plt.tight_layout()
    plt.savefig('plots/feature_importance.png')
    plt.close()
    
    # 5. Vẽ Calibration Curve (Biểu đồ hiệu chuẩn)
    prob_true, prob_pred = calibration_curve(y_test, y_pred_proba, n_bins=10)
    plt.figure(figsize=(8, 8))
    plt.plot(prob_pred, prob_true, marker='o', linewidth=2, label='XGBoost')
    plt.plot([0, 1], [0, 1], linestyle='--', label='Perfectly Calibrated')
    plt.xlabel('Dự đoán Xác suất (Mean Predicted Probability)')
    plt.ylabel('Xác suất Thực tế (Fraction of Positives)')
    plt.title('Calibration Curve (Triage Acuity)')
    plt.legend(loc='best')
    plt.savefig('plots/calibration_curve.png')
    plt.close()
    
    # 6. Giải thích mô hình bằng SHAP (Explainable AI)
    print("Đang tính toán SHAP values cho Explainable AI...")
    explainer = shap.TreeExplainer(final_model)
    # Rút gọn tập test để tính SHAP nhanh hơn nếu quá lớn
    X_test_shap = X_test.sample(min(2000, len(X_test)), random_state=42)
    shap_values = explainer.shap_values(X_test_shap)
    
    plt.figure(figsize=(10, 8))
    shap.summary_plot(shap_values, X_test_shap, show=False)
    plt.title('SHAP Summary Plot: Ảnh hưởng của đặc trưng đến quyết định Nguy kịch')
    plt.tight_layout()
    plt.savefig('plots/shap_summary.png')
    plt.close()
    
    print("Đã lưu các biểu đồ trực quan tại thư mục plots/")

def objective(trial, X_train, y_train, X_val, y_val):
    param = {
        'objective': 'binary:logistic',
        'eval_metric': 'auc',
        'max_depth': trial.suggest_int('max_depth', 3, 9),
        'learning_rate': trial.suggest_float('learning_rate', 0.01, 0.3, log=True),
        'n_estimators': 300,
        'subsample': trial.suggest_float('subsample', 0.6, 1.0),
        'colsample_bytree': trial.suggest_float('colsample_bytree', 0.6, 1.0),
        'scale_pos_weight': len(y_train[y_train == 0]) / len(y_train[y_train == 1]) # Xử lý Imbalance tự nhiên
    }
    
    model = xgb.XGBClassifier(**param, early_stopping_rounds=15)
    model.fit(
        X_train, y_train,
        eval_set=[(X_val, y_val)],
        verbose=False
    )
    
    preds_proba = model.predict_proba(X_val)[:, 1]
    auc_score = roc_auc_score(y_val, preds_proba)
    return auc_score

def main():
    X, y, feature_names = load_data()
    
    X_train_full, X_test, y_train_full, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    X_train, X_val, y_train, y_val = train_test_split(X_train_full, y_train_full, test_size=0.2, random_state=42, stratify=y_train_full)
    
    print("Bắt đầu Hyperparameter Tuning bằng Optuna cho XGBoost (Tối ưu hóa AUROC)...")
    study = optuna.create_study(direction='maximize')
    study.optimize(lambda trial: objective(trial, X_train, y_train, X_val, y_val), n_trials=10)
    
    print('Tham số tốt nhất:', study.best_trial.params)
    
    best_params = study.best_trial.params
    best_params['objective'] = 'binary:logistic'
    best_params['n_estimators'] = 500
    best_params['eval_metric'] = ['logloss', 'auc']
    best_params['scale_pos_weight'] = len(y_train[y_train == 0]) / len(y_train[y_train == 1])
    
    print("Huấn luyện mô hình XGBoost dự đoán Mức độ Nguy kịch (Acuity) cuối cùng...")
    final_model = xgb.XGBClassifier(**best_params, early_stopping_rounds=20)
    final_model.fit(
        X_train, y_train,
        eval_set=[(X_train, y_train), (X_val, y_val)],
        verbose=10
    )
    
    plot_training_curves(final_model, X_test, y_test)
    
    print("\nĐánh giá mô hình trên tập Test:")
    y_pred = final_model.predict(X_test)
    y_pred_proba = final_model.predict_proba(X_test)[:, 1]
    
    print(classification_report(y_test, y_pred, target_names=['Low Acuity (0)', 'High Acuity (1)']))
    print(f"AUROC Đạt được: {roc_auc_score(y_test, y_pred_proba):.4f}")
    print(f"F1-Macro Đạt được: {f1_score(y_test, y_pred, average='macro'):.4f}")
    print(f"Brier Score (Độ hiệu chuẩn): {brier_score_loss(y_test, y_pred_proba):.4f}")
    
    os.makedirs('models', exist_ok=True)
    model_path = 'models/acuity_xgb_tuned.pkl'
    with open(model_path, 'wb') as f:
        pickle.dump(final_model, f)
        
    features_path = 'models/features_list.pkl'
    with open(features_path, 'wb') as f:
        pickle.dump(feature_names, f)
        
    print(f"Đã lưu mô hình tại: {model_path}")

if __name__ == "__main__":
    import warnings
    warnings.filterwarnings('ignore')
    main()
