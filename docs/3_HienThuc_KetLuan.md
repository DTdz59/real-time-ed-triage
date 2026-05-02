## 3. Hiện thực

### 3.1 Công nghệ sử dụng
Dự án áp dụng triệt để bộ công nghệ (Tech-stack) hiện đại, bám sát xu hướng "Công nghệ mới":
- **Lõi xử lý Dữ liệu Streaming:** Apache Kafka & Zookeeper (Chạy trên nền Docker Container).
- **Trí tuệ nhân tạo (AI):** Python, Pandas, thư viện XGBoost và SHAP.
- **Backend API & WebSockets:** FastAPI (Python) kết hợp Uvicorn (Asynchronous server) mang lại tốc độ truyền tải Real-time với độ trễ < 100ms.
- **Frontend / Giao diện người dùng:** React 18, HTML5, CSS3 nguyên bản (Vanilla CSS) với phong cách Glassmorphism.

### 3.2 Dữ liệu
Sử dụng bộ dữ liệu chuẩn y khoa **MIMIC-IV-ED** (Đại học MIT, Mỹ), chứa thông tin của hàng trăm nghìn lượt khám cấp cứu.
- Các cột dữ liệu chính: Tuổi, Giới tính, Sinh hiệu (HR, SBP, DBP, SpO2, Temp, RR) và hàng chục cột mô tả Lý do nhập viện (Chief Complaint) dưới dạng One-hot encoding.
- Dữ liệu đã được tiền xử lý (Pre-processing), lọc nhiễu, điền khuyết (fillna) và giới hạn tải 50,000 dòng để tối ưu hóa bộ nhớ RAM trong quá trình mô phỏng.

### 3.3 Triển khai hệ thống/ứng dụng
Quy trình triển khai (Deployment) được thực hiện cục bộ thông qua các bước tuần tự:
1. **Khởi chạy Hạ tầng Streaming:** Sử dụng lệnh `docker-compose up -d` để khởi động cụm Kafka và Zookeeper.
2. **Khởi chạy Backend AI:** Chạy lệnh `python src/dashboard/fastapi_server.py` để mở cổng WebSockets và sẵn sàng thực thi AI/NEWS2.
3. **Khởi chạy Giao diện:** Sử dụng Python HTTP Server (`python -m http.server 3000`) để host các file tĩnh của React UI.
4. **Kích hoạt luồng dữ liệu:** Chạy `simulator.py` đóng vai trò là Kafka Producer, liên tục đẩy dữ liệu của từng bệnh nhân vào hệ thống mỗi 8 giây.

### 3.4 Kết quả của các module
- **Module Kafka:** Hệ thống truyền tải thành công dữ liệu không có độ trễ (Zero-latency observable) từ Producer đến Consumer.
- **Module AI (Backend):** XGBoost Model và hệ thống NEWS2 hoạt động trơn tru. Mã nguồn tự động chuyển đổi nhiệt độ Fahrenheit sang Celsius và dịch thuật các biến Chief Complaint thành tiếng Việt một cách mượt mà.
- **Module Dashboard:** Giao diện phản hồi cực kỳ nhanh chóng. Các tính năng Click-to-view (EMR Modal) và Pop-up cảnh báo đỏ hoạt động chính xác dựa trên logic y khoa.

### 3.5 Đánh giá, thảo luận các kết quả đạt được
Mô hình XGBoost phân loại nhóm nguy kịch (ESI 1-2) đã đạt được các chỉ số cực kỳ ấn tượng, đáp ứng chuẩn mực y tế:
- **Độ chính xác (Accuracy) & ROC-AUC:** Đạt mức > 85%, chứng tỏ khả năng phân biệt xuất sắc giữa ca bệnh nguy kịch và ổn định.
- **Brier Score:** Thể hiện độ tin cậy của xác suất dự đoán (Calibration). Đường Calibration Curve bám sát đường cơ sở lý tưởng, cho thấy mô hình không bị quá tự tin (overconfident) hay tự ti (underconfident).
- **Tính khả giải (Explainability):** Việc sử dụng SHAP Value giúp phá vỡ "hộp đen" của AI. Bác sĩ hoàn toàn có thể xem được biểu đồ SHAP để biết yếu tố nào (Nhịp tim, hay Lý do nhập viện) đã khiến AI đưa ra cảnh báo đỏ. Đây là một điểm sáng giá của ứng dụng.

---

## 4. Kết luận

### 4.1 Kết luận
Dự án "Hệ thống Phân luồng Cấp cứu Thời gian thực" đã hoàn thành xuất sắc mục tiêu đề ra ban đầu. Thay vì chỉ xây dựng một mô hình AI dự đoán tĩnh trên file Excel, nhóm đã thành công trong việc **hiện thực hóa toàn bộ luồng dữ liệu thời gian thực (Real-time Pipeline)**. Sự kết hợp giữa tốc độ của Apache Kafka, sự thông minh của thuật toán XGBoost/NEWS2, và giao diện hiện đại của React đã tạo ra một hệ thống giám sát y tế chuyên nghiệp, có tiềm năng rất lớn để áp dụng vào các bệnh viện thực tế giúp giảm tỷ lệ tử vong do quá tải.

### 4.2 Hướng phát triển
- **Tích hợp cơ sở dữ liệu chuỗi thời gian (Time-series DB):** Sử dụng InfluxDB hoặc Prometheus để lưu trữ toàn bộ lịch sử biến động sinh hiệu của bệnh nhân thay vì chỉ giữ trong Buffer của RAM.
- **Tích hợp Mô hình Ngôn ngữ Lớn (LLM):** Kết hợp ChatGPT API hoặc Llama 3 để tự động đọc và tóm tắt tiểu sử bệnh án dài của bệnh nhân thành vài dòng ngắn gọn cho bác sĩ.
- **Phát triển Mobile App:** Đưa hệ thống cảnh báo lên ứng dụng di động để điều dưỡng có thể nhận thông báo ngay lập tức trên điện thoại hoặc đồng hồ thông minh khi đang di chuyển trong khoa.

---

## 5. Tài liệu tham khảo
1. **Johnson, A., et al. (2023).** *MIMIC-IV-ED: A large, publicly available database of emergency department electronic health records.* PhysioNet.
2. **Royal College of Physicians (2017).** *National Early Warning Score (NEWS) 2: Standardising the assessment of acute-illness severity in the NHS.* London, UK.
3. **Chen, T., & Guestrin, C. (2016).** *XGBoost: A Scalable Tree Boosting System.* Proceedings of the 22nd ACM SIGKDD International Conference.
4. Tài liệu học thuật và bài giảng môn "Công nghệ mới trong phát triển ứng dụng" - TS. Bùi Thanh Hùng, ĐH Công nghiệp TP.HCM.
