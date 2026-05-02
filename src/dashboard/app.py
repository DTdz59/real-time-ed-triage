import streamlit as st
import pandas as pd
import random
import time

st.set_page_config(page_title="ED Real-time Analytics", layout="wide")

st.title("Phân tích Dữ liệu Phòng Cấp cứu (ED) Real-time")
st.markdown("Giám sát bệnh nhân, dự đoán ESI và phân luồng tự động.")

# Dummy function to simulate getting data from the database/processor
# In a real app, this would query PostgreSQL or read from a Kafka topic
def get_latest_patients():
    """Giả lập lấy danh sách bệnh nhân mới nhất từ hệ thống."""
    patients = []
    for i in range(5):
        esi = random.choices([1, 2, 3, 4, 5], weights=[0.05, 0.15, 0.4, 0.3, 0.1])[0]
        patients.append({
            "Patient ID": f"PT-{random.randint(1000, 9999)}",
            "Age": random.randint(18, 80),
            "Complaint": random.choice(["Chest Pain", "Fever", "Cough", "Abdominal Pain", "Headache"]),
            "Predicted ESI": esi,
            "Wait Time (mins)": random.randint(0, 60),
            "Status": "Waiting" if esi > 2 else "In Treatment"
        })
    return pd.DataFrame(patients)

# Layout
col1, col2, col3 = st.columns(3)
col1.metric("Bệnh nhân đang chờ", f"{random.randint(10, 30)}")
col2.metric("Thời gian chờ trung bình", f"{random.randint(15, 45)} phút")
col3.metric("Bác sĩ trực", "5")

st.subheader("Hàng đợi Triage hiện tại")

# Placeholder for real-time updates
placeholder = st.empty()

# For demo purposes, we do a loop to update the dashboard
# In production, Streamlit can use st_autorefresh or connect to a DB
if st.button("Bắt đầu / Cập nhật Real-time"):
    with st.spinner("Đang kết nối hệ thống Streaming..."):
        for i in range(10): # Update 10 times for demo
            df = get_latest_patients()
            
            # Tô màu theo mức độ ESI
            def color_esi(val):
                color = 'green'
                if val == 1: color = 'red'
                elif val == 2: color = 'orange'
                elif val == 3: color = 'yellow'
                return f'background-color: {color}'
            
            styled_df = df.style.applymap(color_esi, subset=['Predicted ESI'])
            
            with placeholder.container():
                st.dataframe(styled_df, use_container_width=True)
            
            time.sleep(2)
        st.success("Hoàn tất demo real-time.")
else:
    df = get_latest_patients()
    st.dataframe(df, use_container_width=True)

st.markdown("---")
st.markdown("Kiến trúc: **Mô phỏng Data -> Apache Kafka -> XGBoost (AI) -> Giao diện Streamlit**")
