# 🏥 Hệ Thống Phân Luồng Cấp Cứu Thời Gian Thực (Real-time ED Triage Dashboard)

Dự án ứng dụng **Công nghệ Data Streaming (Apache Kafka)** kết hợp **Trí tuệ Nhân tạo (Machine Learning - XGBoost)** để xây dựng hệ thống giám sát và cảnh báo sớm bệnh nhân nguy kịch tại Khoa Cấp Cứu (Emergency Department). Hệ thống dự đoán mức độ khẩn cấp (Acuity/ESI) theo thời gian thực để hỗ trợ bác sĩ cứu người trong khung "Thời gian vàng".

![Mô hình dự án](docs/dashboard_preview.png) *(Giao diện chính của hệ thống)*

---

## 🌟 1. Các Tính Năng Nổi Bật
- **Real-time Streaming:** Xử lý và truyền tải dữ liệu sinh hiệu ngay lập tức qua **Apache Kafka** và **WebSockets**.
- **AI Đánh giá Rủi ro:** Sử dụng **XGBoost** để dự đoán nhóm bệnh nhân nguy kịch (ESI 1 & 2) với độ chính xác ROC-AUC > 85%.
- **Explainable AI (SHAP):** Hệ thống không chỉ cảnh báo mà còn giải thích *tại sao* bệnh nhân lại nguy hiểm (Tính khả giải y khoa).
- **Quy tắc Y khoa NEWS2:** Tích hợp tự động tính điểm Cảnh báo Sớm (National Early Warning Score 2) chuẩn Hoàng gia Anh.
- **Dashboard Hiện đại:** Giao diện Dark Mode, hiển thị trực quan Sinh hiệu, tự động dịch thuật Lý do nhập viện sang tiếng Việt và báo động đỏ (RED ALERT) tức thì.

---

## 🏗️ 2. Kiến Trúc Công Nghệ (Tech Stack)
Hệ thống được thiết kế theo mô hình Microservices phân tán:
- **Streaming Pipeline:** `Apache Kafka`, `Zookeeper` (chạy qua Docker).
- **Backend & AI Server:** `Python`, `FastAPI`, `Uvicorn`, `XGBoost`.
- **Giao diện Frontend:** `React 18`, `HTML5/CSS3` (Vanilla CSS, Glassmorphism).
- **Dữ liệu:** Bộ dữ liệu chuẩn quốc tế `MIMIC-IV-ED` (Đại học MIT).

---

## ⚙️ 3. Hướng Dẫn Cài Đặt (Installation)

### Bước 1: Yêu cầu môi trường
- Đã cài đặt **Python 3.10+**.
- Đã cài đặt **Docker** và **Docker Compose**.

### Bước 2: Khởi tạo môi trường Python
Mở Terminal tại thư mục gốc của dự án và chạy:
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

---

## 🚀 4. Hướng Dẫn Khởi Chạy Hệ Thống

Để hệ thống hoạt động chính xác, bạn **BẮT BUỘC** phải mở 4 cửa sổ Terminal riêng biệt và chạy lần lượt theo trình tự dưới đây:

### Terminal 1: Khởi động Hạ tầng Kafka (Broker)
Đây là "trái tim" truyền tải dữ liệu của hệ thống.
```bash
docker-compose up -d
```
*(Đợi khoảng 15 giây để Kafka và Zookeeper khởi động hoàn tất).*

### Terminal 2: Khởi động Backend AI (FastAPI & WebSockets)
Đóng vai trò là Não bộ tính toán điểm NEWS2, phân loại AI và truyền WebSockets.
```bash
venv\Scripts\activate
python src\dashboard\fastapi_server.py
```
*(Server sẽ chạy tại địa chỉ: `http://localhost:8000`)*

### Terminal 3: Khởi động Giao diện Bác sĩ (React UI)
Đóng vai trò là màn hình giám sát tại phòng Triage.
```bash
python -m http.server 3000 --directory frontend
```
👉 **Mở trình duyệt truy cập:** `http://localhost:3000`

### Terminal 4: Khởi động Bộ mô phỏng Bệnh nhân (Kafka Producer)
Đóng vai trò là các máy đo Monitor liên tục đẩy dữ liệu sinh hiệu mới vào hệ thống (mỗi 8 giây 1 ca bệnh).
```bash
venv\Scripts\activate
python src\data_simulator\simulator.py
```

🎉 **Hoàn tất!** Bây giờ hãy quay lại trình duyệt, bạn sẽ thấy các ca bệnh liên tục xuất hiện trên Dashboard. Nếu có ca bệnh nguy kịch, hệ thống sẽ chớp đỏ!

---

## 🛑 5. Cách Tắt Hệ Thống Bằng Lệnh
Sau khi test xong, để giải phóng RAM và đóng các cổng kết nối:
1. Mở lại **Terminal 4 (Simulator)** và bấm `Ctrl + C`.
2. Mở lại **Terminal 2 (FastAPI)** và bấm `Ctrl + C`.
3. Mở lại **Terminal 3 (UI)** và bấm `Ctrl + C`.
4. Mở lại **Terminal 1** và chạy lệnh tắt Docker:
```bash
docker-compose down
```

---
*Dự án là minh chứng cho sự kết hợp hoàn hảo giữa Kiến thức Y Khoa (Domain Knowledge) và Kỹ nghệ Dữ liệu (Data Engineering) hiện đại.*
> Tai lieu cap nhat moi cho nhom: xem `docs/CURRENT_SYSTEM_FEATURES.md` de nam cac tinh nang da nang cap, cach chay, API, va luong demo hien tai.
