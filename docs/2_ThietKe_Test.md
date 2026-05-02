### 2.5. Biểu đồ Lớp (Class diagram)
Mặc dù hệ thống được viết chủ yếu bằng Python (hướng thủ tục/chức năng cho Pipeline) và React (Functional Components), chúng ta có thể mô hình hóa các thực thể chính của hệ thống qua Class Diagram sau:

```mermaid
classDiagram
    class Patient {
        +String patient_id
        +Float age
        +String gender
        +Float triage_vital_hr
        +Float triage_vital_sbp
        +Float triage_vital_dbp
        +Float triage_vital_rr
        +Float triage_vital_temp
        +Float triage_vital_o2
        +String chief_complaint
    }

    class AIModel {
        -XGBClassifier model
        -List features
        +train(data)
        +predict_esi(patient_data): Integer
        +generate_shap_explanation(): Plot
    }

    class ClinicalEngine {
        +calculate_news2(vitals): Integer
        +determine_status(esi, news2): String
        +translate_chief_complaint(cc_cols): String
    }

    class KafkaStreamer {
        +String broker_url
        +String topic
        +produce(patient_json)
        +consume(): patient_json
    }

    class ConnectionManager {
        -List active_connections
        -Dict patients_buffer
        +connect(websocket)
        +broadcast(json_data)
        +update_buffer(patient)
    }

    Patient "1" --> "1" AIModel : Được đánh giá bởi
    Patient "1" --> "1" ClinicalEngine : Tính toán rủi ro
    KafkaStreamer "1" --> "*" Patient : Truyền tải
    ConnectionManager "1" --> "*" Patient : Quản lý state
```

### 2.6. Biểu đồ luồng dữ liệu (Database / Data Schema Diagram)
Do đặc thù của hệ thống Real-time Streaming, dữ liệu không được lưu trữ tĩnh trong một RDBMS (như MySQL) mà chảy liên tục qua Kafka Topic và nằm trong RAM của Server (Buffer). Dưới đây là lược đồ dữ liệu (Data Schema) của JSON Payload truyền tải trong hệ thống:

```mermaid
erDiagram
    KAFKA_PAYLOAD ||--|| PATIENT_DEMOGRAPHICS : contains
    KAFKA_PAYLOAD ||--|| VITAL_SIGNS : contains
    KAFKA_PAYLOAD ||--|| CHIEF_COMPLAINTS : contains
    KAFKA_PAYLOAD ||--|| AI_EVALUATION : contains

    KAFKA_PAYLOAD {
        string patient_id PK
        string timestamp
    }
    
    PATIENT_DEMOGRAPHICS {
        float age
        string gender
    }
    
    VITAL_SIGNS {
        float triage_vital_hr "Nhịp tim"
        float triage_vital_sbp "Huyết áp tâm thu"
        float triage_vital_dbp "Huyết áp tâm trương"
        float triage_vital_rr "Nhịp thở"
        float triage_vital_o2 "SpO2"
        float triage_vital_temp "Nhiệt độ (C)"
    }
    
    CHIEF_COMPLAINTS {
        int cc_chestpain
        int cc_dizziness
        int cc_shortnessofbreath
        string chief_complaint "Đã dịch sang Tiếng Việt"
    }

    AI_EVALUATION {
        int esi "Mức độ 1-5"
        int news2 "Điểm 0-20"
        string status "Critical/Urgent/Stable"
        string triage_color "Red/Orange/Yellow/Green"
    }
```

### 2.7. Biểu đồ mối quan hệ giữa các dữ liệu
Mối quan hệ dữ liệu cốt lõi là việc **Dấu hiệu sinh tồn** và **Triệu chứng lâm sàng** sẽ độc lập với nhau ở đầu vào, nhưng hợp nhất tại Khối AI (AI Engine) và Khối Lâm sàng (Clinical Engine) để cho ra **Trạng thái cảnh báo**.

### 2.8. Thiết kế giao diện (Các giao diện chính)
Hệ thống sử dụng nguyên lý thiết kế **Dark Mode & Glassmorphism**, tối ưu hóa cho môi trường thiếu sáng tại bệnh viện và giúp làm nổi bật các cảnh báo màu sắc y tế.
1. **Giao diện Giám sát (Main Dashboard):**
   - Phân cấp thông tin: Danh sách bệnh nhân dạng Grid (lưới).
   - Card bệnh nhân hiển thị: ID, ESI Badge, Tuổi, Giới tính, Biểu đồ điện tâm đồ giả lập (ECG line), và 6 chỉ số sinh tồn.
2. **Hệ thống Cảnh báo (Alert Center):**
   - Nằm ở góc phải màn hình, dạng Pop-up Toast.
   - Bật sáng đỏ (RED ALERT) kèm tiếng bíp (tùy chọn) khi nhận được ca bệnh có ESI 1-2.
3. **Cửa sổ Bệnh án điện tử (EMR Modal):**
   - Click vào ID bệnh nhân sẽ làm mờ nền (Blur backdrop).
   - Hiển thị chi tiết toàn bộ hồ sơ, triệu chứng, đánh giá AI.

### 2.9. Thiết kế giải thuật
Dự án áp dụng 2 luồng giải thuật chính: Giải thuật Học máy (Machine Learning) và Giải thuật Y khoa (Heuristic).

**1. Giải thuật Học máy (XGBoost - Extreme Gradient Boosting):**
- **Nhiệm vụ:** Phân loại nhị phân (Binary Classification) xác định ca bệnh "Nguy kịch" (High Acuity: ESI 1-2) hay "Ổn định" (ESI 3-5).
- **Lý do chọn:** XGBoost cực kỳ mạnh mẽ với dữ liệu dạng bảng (tabular data) có chứa các giá trị NaN/khuyết thiếu (rất phổ biến trong y tế). Tốc độ dự đoán tính bằng mili-giây, đáp ứng được yêu cầu Real-time.
- **Giải thuật giải thích (SHAP):** Sử dụng `TreeExplainer` của SHAP (SHapley Additive exPlanations) để chứng minh cho bác sĩ biết *tại sao* AI lại ra quyết định đó (Feature Importance).

**2. Giải thuật Lâm sàng (NEWS2 Scoring System):**
- Xây dựng bằng hệ thống Rule-based `If-Else`.
- Đầu vào: 5 chỉ số sinh tồn cơ bản.
- Logic: Sử dụng các toán tử bất phương trình (`<`, `<=`, `>=`, `>`) để chấm điểm từ 0-3 cho mỗi chỉ số theo chuẩn của Đại học Y khoa Hoàng gia Anh. Tổng điểm >= 5 sẽ kích hoạt `Status = Critical`.

### 2.10. Thiết kế các bộ Test
Hệ thống được kiểm thử theo chuẩn QA với các Test Case tiêu biểu:

| Test Case ID | Mục tiêu Test (Objective) | Các bước thực hiện (Steps) | Kết quả mong đợi (Expected Result) | Trạng thái |
|---|---|---|---|---|
| TC-01 | Kiểm tra luồng Kafka Streaming | Chạy `simulator.py`, kiểm tra terminal Consumer | Dữ liệu nhận liên tục mỗi 8 giây, không đứt gãy. | Pass |
| TC-02 | Tính toán điểm NEWS2 | Bơm data: RR=23, SpO2=90, Temp=39.5, SysBP=80, HR=135 | Trả về tổng điểm NEWS2 = 13 (Mức báo động đỏ tối đa). | Pass |
| TC-03 | Chuyển đổi nhiệt độ F sang C | Truyền Temp = 98.6 (F) từ Kafka | Server FastAPI chuyển thành 37.0 (°C) và hiển thị. | Pass |
| TC-04 | Kích hoạt RED ALERT | Bơm ca bệnh có `esi = 2.0` | UI lập tức hiện Toast đỏ "🚨 RED ALERT" trong vòng < 1s. | Pass |
| TC-05 | Giao diện Click-to-view | Click vào ID bệnh nhân bất kỳ trên UI | Mở Modal chi tiết, hiển thị đúng ID và các chỉ số. | Pass |
| TC-06 | Dịch thuật Chief Complaint | Truyền `cc_chestpain = 1.0` | Hiển thị chữ "Đau ngực" tại phần Lý do nhập viện. | Pass |
