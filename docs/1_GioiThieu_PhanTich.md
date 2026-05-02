# BÁO CÁO ĐỒ ÁN: HỆ THỐNG PHÂN LUỒNG CẤP CỨU THỜI GIAN THỰC (REAL-TIME ED TRIAGE)

## 1. Giới thiệu và mô tả bài toán
**Tên dự án:** Hệ thống Phân luồng Cấp cứu (Emergency Department Triage) tích hợp Trí tuệ Nhân tạo và Công nghệ Xử lý Dữ liệu Thời gian thực (Data Streaming).

**Mô tả bài toán:** 
Tại khoa Cấp cứu (ED) của các bệnh viện lớn, tình trạng quá tải diễn ra thường xuyên. Khi bệnh nhân ồ ạt nhập viện, việc đánh giá thủ công của điều dưỡng Triage thường gặp độ trễ lớn, dẫn đến nguy cơ bỏ sót các ca bệnh nguy kịch ẩn (như suy hô hấp, nhiễm trùng máu, nhồi máu cơ tim) khiến bệnh nhân tử vong trong phòng chờ. Bài toán đặt ra là: Làm thế nào để phân luồng bệnh nhân tự động ngay từ cửa, kết hợp cả "Dấu hiệu sinh tồn" và "Lý do nhập viện" để hỗ trợ bác sĩ nhận diện ngay lập tức ai cần được cứu trước?

**Mục tiêu dự án:**
Xây dựng một hệ thống phần mềm áp dụng các "Công nghệ mới" (Machine Learning và Data Streaming) để:
- Nhận luồng dữ liệu sinh hiệu thời gian thực từ các máy Monitor.
- Dùng mô hình học máy (XGBoost) dự đoán xác suất bệnh nhân thuộc nhóm nguy kịch (ESI cấp 1 & 2).
- Tích hợp thang điểm cảnh báo sớm y khoa (NEWS2) để chẩn đoán.
- Cảnh báo đỏ (RED ALERT) tức thì trên Dashboard cho bác sĩ trực thông qua WebSockets.

---

## 2. Phân tích - Thiết kế

*Quy trình thiết kế hệ thống được thực hiện theo mô hình Agile/Scrum. Hệ thống áp dụng kiến trúc Microservices cơ bản, tách biệt giữa Data Pipeline (Kafka), Model AI (XGBoost), Backend (FastAPI) và Frontend (React).*

### 2.1. Sơ đồ chức năng tổng quát
Hệ thống bao gồm 3 phân hệ chức năng chính:
1. **Phân hệ Thu thập & Streaming (Kafka):** Giả lập luồng dữ liệu sinh hiệu (Vitals) và lý do nhập viện (Chief Complaint), truyền qua Broker.
2. **Phân hệ Xử lý & AI (FastAPI Server):** Tiêu thụ dữ liệu từ Kafka, tính toán điểm NEWS2, dịch thuật triệu chứng (Reverse Engineering), và chạy mô hình XGBoost để phân loại ESI.
3. **Phân hệ Giám sát (React Dashboard):** Nhận luồng dữ liệu qua WebSockets, hiển thị danh sách bệnh nhân trực quan, chi tiết bệnh án điện tử (EMR) và hiển thị cảnh báo Pop-up.

### 2.2. Biểu đồ trường hợp sử dụng (Use Case Diagram)
```mermaid
usecaseDiagram
    actor Bác_sĩ as "Bác sĩ / Y tá Triage"
    actor Hệ_thống as "Hệ thống Monitor"

    package "Real-time ED Triage System" {
        usecase UC1 as "Xem Dashboard thời gian thực"
        usecase UC2 as "Xem chi tiết Hồ sơ Bệnh án"
        usecase UC3 as "Nhận Cảnh báo Đỏ (Nguy kịch)"
        usecase UC4 as "Truyền dữ liệu Sinh hiệu"
        usecase UC5 as "Phân loại Acuity (ESI)"
        usecase UC6 as "Tính điểm NEWS2"
    }

    Bác_sĩ --> UC1
    Bác_sĩ --> UC2
    Bác_sĩ --> UC3
    Hệ_thống --> UC4
    UC4 ..> UC5 : <<include>>
    UC4 ..> UC6 : <<include>>
    UC5 ..> UC3 : <<extend>> (Nếu ESI 1-2)
    UC6 ..> UC3 : <<extend>> (Nếu NEWS2 >= 5)
```

### 2.3. Biểu đồ hoạt động (Activity Diagram)
Mô tả luồng hoạt động xử lý một ca bệnh mới nhập viện:
```mermaid
flowchart TD
    Start((Bệnh nhân nhập viện)) --> Measure[Đo Sinh hiệu & Lấy Lý do nhập viện]
    Measure --> Kafka[Đẩy dữ liệu vào Kafka Topic]
    Kafka --> Consume[FastAPI Consumer nhận dữ liệu]
    
    Consume --> Calc[Hệ thống Tính điểm NEWS2]
    Consume --> Predict[Mô hình AI dự đoán mức độ ESI]
    
    Calc --> Merge{Tổng hợp dữ liệu}
    Predict --> Merge
    
    Merge --> Format[Dịch thuật tiếng Anh -> Việt (CC_Translation)]
    Format --> Push[Đẩy dữ liệu qua WebSockets]
    
    Push --> UI[Cập nhật UI Dashboard]
    
    UI --> CheckAlert{ESI 1-2 hoặc NEWS2 >= 5?}
    CheckAlert -- Có --> ShowAlert[Bật RED ALERT Pop-up]
    CheckAlert -- Không --> NormalView[Hiển thị trạng thái Ổn định]
    
    ShowAlert --> End((Kết thúc quy trình ca bệnh))
    NormalView --> End
```

### 2.4. Biểu đồ trình tự (Sequence Diagram)
Biểu đồ trình bày giao tiếp giữa các thành phần công nghệ khi có một dữ liệu bệnh nhân mới xuất hiện.
```mermaid
sequenceDiagram
    participant Monitor as Kafka Producer (Simulator)
    participant Broker as Kafka Broker (Zookeeper)
    participant BE as FastAPI Backend
    participant AI as XGBoost Model
    participant FE as React Dashboard (Client)

    FE->>BE: Kết nối WebSocket (ws://localhost:8000)
    BE-->>FE: Chấp nhận kết nối & Gửi Initial State
    
    loop Real-time Data Stream (Mỗi 8 giây)
        Monitor->>Broker: Produce message (JSON Patient Data)
        Broker->>BE: Consume message (Consumer Loop)
        
        BE->>AI: Gửi Features (HR, BP, SpO2, Temp...)
        AI-->>BE: Trả về mức độ ưu tiên (ESI 1-5)
        
        BE->>BE: Tính điểm NEWS2
        BE->>BE: Giải mã & Dịch Lý do nhập viện (Chief Complaint)
        
        BE->>FE: Broadcast WebSocket (NEW_PATIENT)
        FE->>FE: Cập nhật lưới bệnh nhân (Grid)
        
        opt Nếu ESI <= 2 hoặc NEWS2 >= 5
            FE->>FE: Kích hoạt Toast Cảnh báo đỏ (Red Alert)
        end
    end
```
