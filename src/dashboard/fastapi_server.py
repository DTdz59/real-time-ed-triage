import asyncio
import json
import logging
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from kafka import KafkaConsumer
from typing import List, Dict

CC_TRANSLATIONS = {
    "Chestpain": "Đau ngực",
    "Shortnessofbreath": "Khó thở",
    "Dizziness": "Chóng mặt",
    "Abdominalpain": "Đau bụng",
    "Fever": "Sốt",
    "Cough": "Ho",
    "Vomiting": "Nôn mửa",
    "Nausea": "Buồn nôn",
    "Headache": "Đau đầu",
    "Backpain": "Đau lưng",
    "Weakness": "Yếu mệt",
    "Syncope": "Ngất xỉu",
    "Fall": "Té ngã",
    "Alteredmentalstatus": "Lú lẫn / Lơ mơ",
    "Fatigue": "Mệt mỏi",
    "Palpitations": "Đánh trống ngực",
    "Confusion": "Lú lẫn",
    "Wristpain": "Đau cổ tay",
    "Abdominalcramping": "Đau quặn bụng",
    "Legpain": "Đau chân",
    "Armpain": "Đau tay",
    "Motorvehiclecrash": "Tai nạn giao thông",
    "Laceration": "Vết rách da",
    "Malaise": "Khó chịu",
    "Diarrhea": "Tiêu chảy",
    "Bleeding": "Chảy máu",
    "Assault": "Bị hành hung",
    "Seizure": "Co giật",
    "Allergicreaction": "Dị ứng"
}

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="ED Triage Dashboard API")

# Allow CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        # In-memory buffer to keep the latest patients state
        self.patients_buffer: Dict[str, dict] = {}
        self.max_patients = 100

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"Client connected. Total: {len(self.active_connections)}")
        
        # Send initial state
        initial_data = {
            "type": "INITIAL_STATE",
            "data": list(self.patients_buffer.values())
        }
        await websocket.send_text(json.dumps(initial_data))

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            logger.info(f"Client disconnected. Total: {len(self.active_connections)}")

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except Exception as e:
                logger.error(f"Error sending message: {e}")
                self.disconnect(connection)

    def update_buffer(self, patient: dict):
        # Calculate NEWS2 Score
        # Simplified NEWS2 calculation for demo based on vitals
        news2 = 0
        rr = patient.get('triage_vital_rr', 16)
        spo2 = patient.get('triage_vital_o2', 98)
        
        # Convert Fahrenheit to Celsius
        temp_f = patient.get('triage_vital_temp', 98.6)
        temp = (temp_f - 32) * 5.0 / 9.0
        patient['triage_vital_temp'] = temp
        
        sbp = patient.get('triage_vital_sbp', 120)
        hr = patient.get('triage_vital_hr', 80)
        
        if rr <= 8 or rr >= 25: news2 += 3
        elif 21 <= rr <= 24: news2 += 2
        elif 9 <= rr <= 11: news2 += 1
        
        if spo2 <= 91: news2 += 3
        elif 92 <= spo2 <= 93: news2 += 2
        elif 94 <= spo2 <= 95: news2 += 1
        
        if temp <= 35.0: news2 += 3
        elif temp >= 39.1: news2 += 2
        elif (35.1 <= temp <= 36.0) or (38.1 <= temp <= 39.0): news2 += 1
        
        if sbp <= 90 or sbp >= 220: news2 += 3
        elif 91 <= sbp <= 100: news2 += 2
        elif 101 <= sbp <= 110: news2 += 1
        
        if hr <= 40 or hr >= 131: news2 += 3
        elif 111 <= hr <= 130: news2 += 2
        elif (41 <= hr <= 50) or (91 <= hr <= 110): news2 += 1

        patient['news2'] = news2
        
        # Extract Chief Complaint
        cc_list = []
        for key, val in patient.items():
            if key.startswith('cc_') and val == 1.0:
                cc_name = key.replace('cc_', '').replace('_', ' ').title()
                cc_vi = CC_TRANSLATIONS.get(cc_name, cc_name)
                cc_list.append(cc_vi)
        
        patient['chief_complaint'] = ", ".join(cc_list) if cc_list else "Không rõ"
        
        # Calculate wait time mock (starts at 0)
        patient['wait_time'] = 0
        
        # Determine status based on ESI / Acuity
        esi = patient.get('esi', 3)
        if esi in [1.0, 2.0]:
            patient['status'] = 'Critical'
            patient['triage_color'] = 'red' if esi == 1.0 else 'orange'
        elif esi == 3.0:
            patient['status'] = 'Urgent'
            patient['triage_color'] = 'yellow'
        else:
            patient['status'] = 'Stable'
            patient['triage_color'] = 'green'

        pid = patient.get('patient_id')
        if pid:
            self.patients_buffer[pid] = patient
            if len(self.patients_buffer) > self.max_patients:
                # remove oldest
                oldest_key = list(self.patients_buffer.keys())[0]
                del self.patients_buffer[oldest_key]
        
        return patient

manager = ConnectionManager()

async def kafka_consumer_task():
    """Background task to consume Kafka messages and broadcast them."""
    logger.info("Starting Kafka Consumer background task...")
    
    # We use aiokafka or regular kafka-python in an executor if needed.
    # For simplicity and given standard kafka-python is blocking, we'll run it in a thread
    # or use a non-blocking poll approach.
    try:
        consumer = KafkaConsumer(
            'ed-patient-admissions',
            bootstrap_servers='localhost:9092',
            auto_offset_reset='latest',
            value_deserializer=lambda x: json.loads(x.decode('utf-8')),
            consumer_timeout_ms=1000 # non-blocking wait
        )
        
        while True:
            # yield to event loop
            await asyncio.sleep(0.5)
            
            try:
                # Poll for new messages
                records = consumer.poll(timeout_ms=100)
                for topic_partition, messages in records.items():
                    for msg in messages:
                        patient_data = msg.value
                        
                        # Update buffer with NEWS2 and status logic
                        enriched_patient = manager.update_buffer(patient_data)
                        
                        # Broadcast NEW_PATIENT event
                        broadcast_data = {
                            "type": "NEW_PATIENT",
                            "data": enriched_patient
                        }
                        await manager.broadcast(json.dumps(broadcast_data))
                        logger.info(f"Broadcasted patient {enriched_patient.get('patient_id')}")
            except Exception as e:
                logger.error(f"Error consuming kafka message: {e}")
                
    except Exception as e:
        logger.error(f"Kafka consumer failed to start: {e}")

@app.on_event("startup")
async def startup_event():
    # Start the Kafka consumer background task
    asyncio.create_task(kafka_consumer_task())

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Keep connection alive, listen for ping/pong if needed
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        manager.disconnect(websocket)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("fastapi_server:app", host="0.0.0.0", port=8000, reload=True)
