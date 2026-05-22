import asyncio
import json
import logging
import os
import pickle
import random
import time
from datetime import datetime
from typing import Dict, List, Optional

import pandas as pd
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from kafka import KafkaConsumer


KAFKA_TOPIC = "ed-patient-admissions"
KAFKA_BROKER = "localhost:9092"
MODEL_PATH = "models/acuity_xgb_tuned.pkl"
FEATURES_PATH = "models/features_list.pkl"
SIM_DATA_PATH = "data/sample_dataset.csv"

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
    "Allergicreaction": "Dị ứng",
}

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="ED Triage Dashboard API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AcuityPredictor:
    def __init__(self, model_path: str, features_path: str):
        self.model = None
        self.features: List[str] = []
        self.load_error: Optional[str] = None
        self.prediction_count = 0
        self.fallback_count = 0
        self.total_latency_ms = 0.0
        self.high_risk_count = 0

        try:
            if not os.path.exists(model_path) or not os.path.exists(features_path):
                raise FileNotFoundError("Missing model or feature list")
            with open(model_path, "rb") as model_file:
                self.model = pickle.load(model_file)
            with open(features_path, "rb") as feature_file:
                self.features = pickle.load(feature_file)
            logger.info("Loaded XGBoost acuity model with %s features", len(self.features))
        except Exception as exc:
            self.load_error = str(exc)
            logger.warning("AI model is unavailable: %s", exc)

    @property
    def available(self) -> bool:
        return self.model is not None and bool(self.features)

    def predict(self, patient: dict) -> dict:
        start = time.perf_counter()
        if not self.available:
            self.fallback_count += 1
            esi = float(patient.get("esi", 3) or 3)
            fallback_score = 0.85 if esi <= 2 else 0.25
            result = {
                "ai_available": False,
                "ai_risk_score": fallback_score,
                "ai_high_acuity": esi <= 2,
                "ai_confidence": "Fallback",
                "ai_explanation": ["Model chưa sẵn sàng, đang dùng ESI từ dữ liệu mô phỏng."],
            }
            self._record_metrics(result, start)
            return result

        feature_dict = self._build_features(patient)
        features_df = pd.DataFrame([feature_dict])
        probability = float(self.model.predict_proba(features_df)[0][1])

        if probability >= 0.75:
            confidence = "High"
        elif probability >= 0.45:
            confidence = "Medium"
        else:
            confidence = "Low"

        result = {
            "ai_available": True,
            "ai_risk_score": probability,
            "ai_high_acuity": probability >= 0.5,
            "ai_confidence": confidence,
            "ai_explanation": self._explain(patient, probability),
        }
        self._record_metrics(result, start)
        return result

    def metrics(self) -> dict:
        avg_latency = self.total_latency_ms / self.prediction_count if self.prediction_count else 0
        return {
            "ai_available": self.available,
            "prediction_count": self.prediction_count,
            "fallback_count": self.fallback_count,
            "high_risk_count": self.high_risk_count,
            "avg_latency_ms": round(avg_latency, 2),
            "feature_count": len(self.features),
            "load_error": self.load_error,
        }

    def _record_metrics(self, result: dict, start: float):
        self.prediction_count += 1
        self.total_latency_ms += (time.perf_counter() - start) * 1000
        if result.get("ai_high_acuity"):
            self.high_risk_count += 1

    def _build_features(self, patient: dict) -> dict:
        sbp = float(patient.get("triage_vital_sbp", 0) or 0)
        dbp = float(patient.get("triage_vital_dbp", 0) or 0)
        hr = float(patient.get("triage_vital_hr", 0) or 0)
        spo2 = float(patient.get("triage_vital_o2", 100) or 100)
        temp = float(patient.get("triage_vital_temp", 37.0) or 37.0)
        age = float(patient.get("age", 50) or 50)

        patient["map"] = (sbp + 2 * dbp) / 3 if sbp and dbp else 0
        patient["shock_index"] = hr / (sbp if sbp else 1)
        patient["is_tachycardia"] = 1 if hr > 100 else 0
        patient["is_bradycardia"] = 1 if hr < 60 else 0
        patient["is_hypotension"] = 1 if sbp < 90 else 0
        patient["is_hypoxia"] = 1 if spo2 < 92 else 0
        patient["is_fever"] = 1 if temp > 38.0 else 0
        patient["is_elderly"] = 1 if age > 65 else 0

        return {feature: patient.get(feature, 0) for feature in self.features}

    def _explain(self, patient: dict, probability: float) -> List[str]:
        reasons = []
        if float(patient.get("triage_vital_o2", 100) or 100) < 92:
            reasons.append("SpO2 thấp làm tăng nguy cơ suy hô hấp.")
        if float(patient.get("triage_vital_hr", 80) or 80) > 110:
            reasons.append("Nhịp tim cao là dấu hiệu mất ổn định.")
        if float(patient.get("triage_vital_sbp", 120) or 120) < 100:
            reasons.append("Huyết áp tâm thu thấp làm tăng ưu tiên xử trí.")
        if float(patient.get("triage_vital_rr", 16) or 16) >= 22:
            reasons.append("Nhịp thở cao làm tăng điểm cảnh báo.")
        if float(patient.get("age", 50) or 50) > 65:
            reasons.append("Tuổi cao làm tăng rủi ro lâm sàng.")
        if not reasons:
            if probability >= 0.5:
                reasons.append("Tổ hợp sinh hiệu và triệu chứng cho thấy nguy cơ cao.")
            else:
                reasons.append("Sinh hiệu hiện tại chưa vượt nhiều ngưỡng nguy kịch.")
        return reasons[:3]


class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self.patients_buffer: Dict[str, dict] = {}
        self.alerts_buffer: Dict[str, dict] = {}
        self.max_patients = 100
        self.num_doctors = 5
        self.num_beds = 20
        self.active_patient_ids: set[str] = set()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info("Client connected. Total: %s", len(self.active_connections))
        await websocket.send_text(json.dumps(self.snapshot("INITIAL_STATE")))

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            logger.info("Client disconnected. Total: %s", len(self.active_connections))

    async def broadcast_payload(self, payload: dict):
        message = json.dumps(payload)
        stale_connections = []
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except Exception as exc:
                logger.error("Error sending websocket message: %s", exc)
                stale_connections.append(connection)
        for connection in stale_connections:
            self.disconnect(connection)

    def snapshot(self, event_type: str = "STATE_UPDATE") -> dict:
        return {
            "type": event_type,
            "data": list(self.patients_buffer.values()),
            "alerts": list(self.alerts_buffer.values()),
            "capacity": self.capacity_status(),
            "model_metrics": predictor.metrics(),
            "simulation": simulator.status() if "simulator" in globals() else None,
        }

    def capacity_status(self) -> dict:
        waiting = [p for p in self.patients_buffer.values() if p.get("care_state") == "Waiting"]
        treating = [p for p in self.patients_buffer.values() if p.get("care_state") == "In Treatment"]
        return {
            "doctors_total": self.num_doctors,
            "beds_total": self.num_beds,
            "waiting": len(waiting),
            "treating": len(treating),
            "available_beds": max(self.num_beds - len(treating), 0),
            "critical_waiting": sum(1 for p in waiting if p.get("status") == "Critical"),
            "load_percent": round((len(treating) / self.num_beds) * 100, 1) if self.num_beds else 0,
        }

    def update_patient(self, patient: dict) -> dict:
        patient = patient.copy()
        patient["received_at"] = datetime.now().isoformat(timespec="seconds")

        model_patient = patient.copy()
        prediction = predictor.predict(model_patient)
        self._normalize_temperature(patient)
        patient["news2"] = self._calculate_news2(patient)
        patient["chief_complaint"] = self._chief_complaint(patient)

        patient.update(prediction)
        self._assign_status(patient)
        self._assign_queue_state(patient)

        pid = patient.get("patient_id")
        if pid:
            self.patients_buffer[pid] = patient
            if len(self.patients_buffer) > self.max_patients:
                oldest_key = next(iter(self.patients_buffer))
                self.active_patient_ids.discard(oldest_key)
                del self.patients_buffer[oldest_key]

        if patient.get("status") == "Critical":
            self._upsert_alert(patient)

        self._refresh_queue_positions()
        return patient

    def acknowledge_alert(self, alert_id: str) -> Optional[dict]:
        alert = self.alerts_buffer.get(alert_id)
        if not alert:
            return None
        alert["acknowledged"] = True
        alert["acknowledged_at"] = datetime.now().isoformat(timespec="seconds")
        return alert

    def escalate_open_alerts(self):
        now = time.time()
        for alert in self.alerts_buffer.values():
            if alert.get("acknowledged"):
                continue
            age_seconds = now - alert.get("created_ts", now)
            alert["age_seconds"] = int(age_seconds)
            alert["escalated"] = age_seconds >= 60

    def _normalize_temperature(self, patient: dict):
        temp = float(patient.get("triage_vital_temp", 98.6) or 98.6)
        if temp > 60:
            temp = (temp - 32) * 5.0 / 9.0
        patient["triage_vital_temp"] = temp

    def _calculate_news2(self, patient: dict) -> int:
        news2 = 0
        rr = float(patient.get("triage_vital_rr", 16) or 16)
        spo2 = float(patient.get("triage_vital_o2", 98) or 98)
        temp = float(patient.get("triage_vital_temp", 37) or 37)
        sbp = float(patient.get("triage_vital_sbp", 120) or 120)
        hr = float(patient.get("triage_vital_hr", 80) or 80)

        if rr <= 8 or rr >= 25:
            news2 += 3
        elif 21 <= rr <= 24:
            news2 += 2
        elif 9 <= rr <= 11:
            news2 += 1

        if spo2 <= 91:
            news2 += 3
        elif 92 <= spo2 <= 93:
            news2 += 2
        elif 94 <= spo2 <= 95:
            news2 += 1

        if temp <= 35.0:
            news2 += 3
        elif temp >= 39.1:
            news2 += 2
        elif 35.1 <= temp <= 36.0 or 38.1 <= temp <= 39.0:
            news2 += 1

        if sbp <= 90 or sbp >= 220:
            news2 += 3
        elif 91 <= sbp <= 100:
            news2 += 2
        elif 101 <= sbp <= 110:
            news2 += 1

        if hr <= 40 or hr >= 131:
            news2 += 3
        elif 111 <= hr <= 130:
            news2 += 2
        elif 41 <= hr <= 50 or 91 <= hr <= 110:
            news2 += 1

        return news2

    def _chief_complaint(self, patient: dict) -> str:
        complaints = []
        for key, value in patient.items():
            if key.startswith("cc_") and float(value or 0) == 1.0:
                cc_name = key.replace("cc_", "").replace("_", " ").title().replace(" ", "")
                complaints.append(CC_TRANSLATIONS.get(cc_name, cc_name))
        return ", ".join(complaints) if complaints else "Không rõ"

    def _assign_status(self, patient: dict):
        esi = float(patient.get("esi", 3) or 3)
        ai_high = bool(patient.get("ai_high_acuity"))
        news2 = int(patient.get("news2", 0))

        if esi == 1 or news2 >= 7 or (ai_high and news2 >= 5):
            patient["status"] = "Critical"
            patient["triage_color"] = "red"
            patient["recommended_action"] = "Cấp cứu ngay"
        elif esi == 2 or ai_high or news2 >= 5:
            patient["status"] = "Critical"
            patient["triage_color"] = "orange"
            patient["recommended_action"] = "Ưu tiên xử trí trong vài phút"
        elif esi == 3 or news2 >= 3:
            patient["status"] = "Urgent"
            patient["triage_color"] = "yellow"
            patient["recommended_action"] = "Theo dõi sát và gọi bác sĩ khi xấu đi"
        else:
            patient["status"] = "Stable"
            patient["triage_color"] = "green"
            patient["recommended_action"] = "Theo dõi thường quy"

        patient["risk_level"] = patient["status"]

    def _assign_queue_state(self, patient: dict):
        pid = patient.get("patient_id")
        if not pid:
            return

        active_count = len(self.active_patient_ids)
        should_treat_now = patient.get("status") == "Critical" and active_count < self.num_beds

        if should_treat_now:
            self.active_patient_ids.add(pid)
            patient["care_state"] = "In Treatment"
            patient["bed_assignment"] = f"BED-{len(self.active_patient_ids):02d}"
        else:
            patient["care_state"] = "Waiting"
            patient["bed_assignment"] = None

        patient["wait_time"] = 0
        patient["queue_priority"] = self._priority(patient)

    def _priority(self, patient: dict) -> float:
        esi = float(patient.get("esi", 3) or 3)
        news2 = float(patient.get("news2", 0) or 0)
        risk = float(patient.get("ai_risk_score", 0) or 0)
        return esi - (news2 * 0.08) - risk

    def _refresh_queue_positions(self):
        waiting = [p for p in self.patients_buffer.values() if p.get("care_state") == "Waiting"]
        waiting.sort(key=lambda p: (p.get("queue_priority", 9), p.get("received_at", "")))
        for idx, patient in enumerate(waiting, start=1):
            patient["queue_position"] = idx
        for patient in self.patients_buffer.values():
            if patient.get("care_state") == "In Treatment":
                patient["queue_position"] = 0

    def _upsert_alert(self, patient: dict):
        patient_id = patient.get("patient_id")
        alert_id = f"alert-{patient_id}"
        previous = self.alerts_buffer.get(alert_id, {})
        self.alerts_buffer[alert_id] = {
            "id": alert_id,
            "patient_id": patient_id,
            "short_id": str(patient_id)[:8].upper(),
            "created_at": previous.get("created_at") or datetime.now().isoformat(timespec="seconds"),
            "created_ts": previous.get("created_ts") or time.time(),
            "acknowledged": previous.get("acknowledged", False),
            "acknowledged_at": previous.get("acknowledged_at"),
            "escalated": previous.get("escalated", False),
            "age_seconds": previous.get("age_seconds", 0),
            "risk_score": patient.get("ai_risk_score"),
            "news2": patient.get("news2"),
            "reason": patient.get("recommended_action"),
            "vitals": {
                "hr": patient.get("triage_vital_hr"),
                "spo2": patient.get("triage_vital_o2"),
                "sbp": patient.get("triage_vital_sbp"),
                "dbp": patient.get("triage_vital_dbp"),
            },
        }


predictor = AcuityPredictor(MODEL_PATH, FEATURES_PATH)
manager = ConnectionManager()


class SimulationController:
    def __init__(self, data_path: str):
        self.data_path = data_path
        self.rows: List[dict] = []
        self.running = False
        self.speed = 1.0
        self.scenario = "normal"
        self.events_sent = 0
        self.last_event_at: Optional[str] = None
        self._row_idx = 0
        self._load_rows()

    def _load_rows(self):
        if not os.path.exists(self.data_path):
            logger.warning("Simulation data not found: %s", self.data_path)
            return

        df = pd.read_csv(self.data_path, nrows=3000)
        df = df.dropna(subset=["esi"])
        base_cols = [
            "age",
            "gender",
            "triage_vital_hr",
            "triage_vital_sbp",
            "triage_vital_dbp",
            "triage_vital_rr",
            "triage_vital_o2",
            "triage_vital_temp",
            "esi",
            "disposition",
        ]
        cc_cols = [col for col in df.columns if col.startswith("cc_")]
        keep_cols = [col for col in base_cols + cc_cols if col in df.columns]
        for col in keep_cols:
            if df[col].dtype.kind in "biufc":
                df[col] = df[col].fillna(0)
            else:
                df[col] = df[col].fillna("Unknown")
        self.rows = df[keep_cols].to_dict("records")
        logger.info("Loaded %s rows for built-in simulation", len(self.rows))

    def status(self) -> dict:
        return {
            "running": self.running,
            "speed": self.speed,
            "scenario": self.scenario,
            "events_sent": self.events_sent,
            "last_event_at": self.last_event_at,
            "rows_loaded": len(self.rows),
        }

    def configure(self, running: Optional[bool] = None, speed: Optional[float] = None, scenario: Optional[str] = None) -> dict:
        if running is not None:
            self.running = bool(running)
        if speed is not None:
            self.speed = max(0.25, min(float(speed), 10.0))
        if scenario:
            self.scenario = scenario
        return self.status()

    async def run(self):
        while True:
            if not self.running:
                await asyncio.sleep(0.4)
                continue

            burst = 8 if self.scenario == "mass_casualty" else 1
            for _ in range(burst):
                patient = self.next_patient()
                if not patient:
                    break
                enriched = manager.update_patient(patient)
                self.events_sent += 1
                self.last_event_at = datetime.now().isoformat(timespec="seconds")
                await manager.broadcast_payload(
                    {
                        "type": "NEW_PATIENT",
                        "data": enriched,
                        "alerts": list(manager.alerts_buffer.values()),
                        "capacity": manager.capacity_status(),
                        "model_metrics": predictor.metrics(),
                        "simulation": self.status(),
                    }
                )

            await asyncio.sleep(max(0.2, 3.0 / self.speed))

    def next_patient(self, scenario: Optional[str] = None) -> Optional[dict]:
        if not self.rows:
            return None

        active_scenario = scenario or self.scenario
        if active_scenario == "mass_casualty":
            candidates = [row for row in self.rows if float(row.get("esi", 3) or 3) <= 3]
            row = random.choice(candidates or self.rows).copy()
            row = self._force_instability(row)
        elif active_scenario == "respiratory":
            row = random.choice(self.rows).copy()
            row["triage_vital_o2"] = random.randint(84, 92)
            row["triage_vital_rr"] = random.randint(22, 32)
            row["cc_shortnessofbreath"] = 1.0
        elif active_scenario == "cardiac":
            row = random.choice(self.rows).copy()
            row["triage_vital_hr"] = random.randint(115, 155)
            row["triage_vital_sbp"] = random.randint(80, 105)
            row["cc_chestpain"] = 1.0
        else:
            row = self.rows[self._row_idx % len(self.rows)].copy()
            self._row_idx += 1

        row["patient_id"] = f"SIM-{int(time.time() * 1000)}-{random.randint(100, 999)}"
        row["timestamp"] = datetime.now().isoformat(timespec="seconds")
        row["scenario"] = active_scenario
        return row

    def _force_instability(self, row: dict) -> dict:
        row["esi"] = random.choice([1.0, 2.0, 2.0, 3.0])
        row["triage_vital_hr"] = random.randint(105, 155)
        row["triage_vital_sbp"] = random.randint(75, 105)
        row["triage_vital_rr"] = random.randint(22, 34)
        row["triage_vital_o2"] = random.randint(86, 94)
        row["triage_vital_temp"] = random.choice([98.6, 101.8, 102.6])
        return row


simulator = SimulationController(SIM_DATA_PATH)


async def kafka_consumer_task():
    logger.info("Starting Kafka consumer background task")
    while True:
        try:
            consumer = KafkaConsumer(
                KAFKA_TOPIC,
                bootstrap_servers=KAFKA_BROKER,
                auto_offset_reset="latest",
                value_deserializer=lambda x: json.loads(x.decode("utf-8")),
                consumer_timeout_ms=1000,
            )

            while True:
                await asyncio.sleep(0.5)
                records = consumer.poll(timeout_ms=100)
                for messages in records.values():
                    for msg in messages:
                        enriched_patient = manager.update_patient(msg.value)
                        await manager.broadcast_payload(
                            {
                                "type": "NEW_PATIENT",
                                "data": enriched_patient,
                                "alerts": list(manager.alerts_buffer.values()),
                                "capacity": manager.capacity_status(),
                            }
                        )
                        logger.info("Broadcasted patient %s", enriched_patient.get("patient_id"))
        except Exception as exc:
            logger.error("Kafka consumer unavailable, retrying in 3s: %s", exc)
            await asyncio.sleep(3)


async def alert_escalation_task():
    while True:
        manager.escalate_open_alerts()
        await manager.broadcast_payload(manager.snapshot("ALERT_TICK"))
        await asyncio.sleep(5)


@app.on_event("startup")
async def startup_event():
    asyncio.create_task(kafka_consumer_task())
    asyncio.create_task(simulator.run())
    asyncio.create_task(alert_escalation_task())


@app.get("/api/status")
async def api_status():
    return {
        "server_time": datetime.now().isoformat(timespec="seconds"),
        "ai_available": predictor.available,
        "ai_error": predictor.load_error,
        "patients": len(manager.patients_buffer),
        "capacity": manager.capacity_status(),
        "model_metrics": predictor.metrics(),
        "simulation": simulator.status(),
    }


@app.get("/api/state")
async def api_state():
    return manager.snapshot("STATE_UPDATE")


@app.post("/api/simulation/start")
async def simulation_start(payload: dict):
    status = simulator.configure(
        running=True,
        speed=payload.get("speed"),
        scenario=payload.get("scenario"),
    )
    await manager.broadcast_payload(manager.snapshot("SIMULATION_UPDATE"))
    return {"ok": True, "simulation": status}


@app.post("/api/simulation/pause")
async def simulation_pause():
    status = simulator.configure(running=False)
    await manager.broadcast_payload(manager.snapshot("SIMULATION_UPDATE"))
    return {"ok": True, "simulation": status}


@app.post("/api/simulation/inject")
async def simulation_inject(payload: dict):
    scenario = payload.get("scenario", simulator.scenario)
    count = int(payload.get("count", 1))
    created = []
    for _ in range(max(1, min(count, 20))):
        patient = simulator.next_patient(scenario=scenario)
        if patient:
            created.append(manager.update_patient(patient))
            simulator.events_sent += 1
            simulator.last_event_at = datetime.now().isoformat(timespec="seconds")

    await manager.broadcast_payload(manager.snapshot("SIMULATION_INJECT"))
    return {"ok": True, "created": len(created), "patients": created}


@app.post("/api/what-if")
async def what_if(payload: dict):
    patient = payload.get("patient", {}).copy()
    overrides = payload.get("overrides", {})
    patient.update(overrides)
    model_patient = patient.copy()
    prediction = predictor.predict(model_patient)
    manager._normalize_temperature(patient)
    news2 = manager._calculate_news2(patient)
    preview = patient.copy()
    preview.update(prediction)
    preview["news2"] = news2
    manager._assign_status(preview)
    return {
        "ok": True,
        "preview": {
            "ai_risk_score": preview.get("ai_risk_score"),
            "ai_confidence": preview.get("ai_confidence"),
            "ai_explanation": preview.get("ai_explanation"),
            "news2": preview.get("news2"),
            "status": preview.get("status"),
            "triage_color": preview.get("triage_color"),
            "recommended_action": preview.get("recommended_action"),
        },
    }


@app.post("/api/alerts/{alert_id}/ack")
async def acknowledge_alert(alert_id: str):
    alert = manager.acknowledge_alert(alert_id)
    payload = manager.snapshot("ALERT_ACK")
    await manager.broadcast_payload(payload)
    return {"ok": alert is not None, "alert": alert}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as exc:
        logger.error("WebSocket error: %s", exc)
        manager.disconnect(websocket)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("fastapi_server:app", host="0.0.0.0", port=8000, reload=True)
