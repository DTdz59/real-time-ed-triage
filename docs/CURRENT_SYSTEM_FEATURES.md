# Mo ta he thong hien tai va cac tinh nang moi

Tai lieu nay giup thanh vien nhom doc nhanh va hieu ban cap nhat moi cua project **Real-time ED Triage Dashboard**. He thong hien tai khong chi hien thi du lieu realtime, ma da co them AI prediction truc tiep, dieu khien mo phong, canh bao van hanh, hang doi cap cuu va AI what-if sandbox.

## 1. Muc tieu cua he thong

Project mo phong mot he thong ho tro phan luong benh nhan tai khoa cap cuu. He thong nhan du lieu sinh hieu va trieu chung, tinh diem canh bao y khoa, dung model AI de danh gia nguy co, sau do hien thi realtime len dashboard cho bac si/y ta triage.

Muc tieu chinh:

- Phat hien nhanh ca benh nguy kich.
- Uu tien benh nhan theo muc do rui ro.
- Ho tro bac si giai thich vi sao mot ca duoc canh bao.
- Mo phong cac tinh huong cap cuu de demo realtime.
- Giam phu thuoc vao terminal khi demo bang cach them Simulation Control Center tren web.

## 2. Kien truc tong quan

Luong chay hien tai co 2 che do.

### Che do demo nhanh khong can Kafka

Day la che do nen dung khi thuyet trinh:

```text
Frontend React
    |
    | WebSocket / REST API
    v
FastAPI Backend
    |
    | Built-in Simulation Controller
    | XGBoost AI Predictor
    | NEWS2 Clinical Scoring
    | Alert + Queue + Bed State
    v
Dashboard realtime
```

Chi can chay backend va frontend, sau do bam `Start` hoac `Code Red Drill` tren dashboard.

### Che do day du voi Kafka

Che do nay van duoc giu lai de the hien cong nghe streaming:

```text
simulator.py -> Kafka topic -> FastAPI consumer -> WebSocket -> React Dashboard
```

Backend van consume topic `ed-patient-admissions` neu Kafka dang chay.

## 3. Cac file quan trong

| File | Vai tro |
|---|---|
| `src/dashboard/fastapi_server.py` | Backend chinh: WebSocket, API, AI prediction, simulation, alert, queue |
| `frontend/app.jsx` | Giao dien React dashboard |
| `frontend/style.css` | Giao dien dashboard, card, modal, control center |
| `frontend/index.html` | Trang frontend, dung vendor JS local |
| `frontend/vendor/` | React, ReactDOM, Babel local de demo khong can internet |
| `models/acuity_xgb_tuned.pkl` | Model XGBoost du doan nguy co high-acuity |
| `models/features_list.pkl` | Danh sach feature dung cho model |
| `data/sample_dataset.csv` | Du lieu mau cho built-in simulator |
| `src/data_simulator/simulator.py` | Kafka producer cu, dung khi demo day du voi Kafka |
| `docker-compose.yml` | Kafka, Zookeeper, Postgres |

## 4. Cac tinh nang moi da them

### 4.1 AI prediction realtime trong FastAPI

Truoc day dashboard chu yeu dung cot `esi` co san tu du lieu mo phong. Ban hien tai da load model XGBoost truc tiep trong backend va chay prediction moi khi co benh nhan moi.

Backend tra them cac truong:

- `ai_risk_score`: xac suat benh nhan thuoc nhom nguy kich.
- `ai_high_acuity`: true/false neu AI danh gia nguy co cao.
- `ai_confidence`: muc do tin cay `High`, `Medium`, `Low`.
- `ai_explanation`: cac ly do giai thich ngan gon.

Muc dich:

- Bien dashboard tu demo hien thi thanh he thong AI realtime.
- Giai thich duoc tai sao canh bao xuat hien.
- Lam phan bao ve thuyet phuc hon vi AI that su nam trong luong backend.

### 4.2 NEWS2 clinical scoring

Backend tinh diem NEWS2 dua tren cac sinh hieu:

- Nhip tho.
- SpO2.
- Nhiet do.
- Huyet ap tam thu.
- Nhip tim.

Muc dich:

- Ket hop AI voi rule y khoa de tang do tin cay.
- Neu AI risk cao va NEWS2 cao, he thong uu tien canh bao.
- Neu NEWS2 rat cao, he thong van canh bao ngay ca khi AI chua chac chan.

### 4.3 Triage status va mau canh bao

Moi benh nhan duoc gan:

- `Critical`
- `Urgent`
- `Stable`

Va mau triage:

- Do: nguy kich.
- Cam: cap cuu.
- Vang: khan cap.
- Xanh: on dinh.

Muc dich:

- Giup bac si nhin dashboard la biet ca nao can xu ly truoc.
- Lam giao dien truc quan va de demo.

### 4.4 Queue va bed assignment

Backend quan ly trang thai khoa cap cuu trong RAM:

- So giuong tong.
- So giuong con trong.
- So benh nhan dang xu tri.
- So benh nhan dang cho.
- Vi tri hang doi.

Benh nhan Critical se duoc dua vao `In Treatment` neu con giuong. Benh nhan khac se vao `Waiting` va co `queue_position`.

Muc dich:

- He thong khong chi canh bao ma con ho tro dieu phoi.
- The hien bai toan qua tai khoa cap cuu ro hon.

### 4.5 Alert Center va acknowledge

Khi co ca Critical, backend tao alert. Frontend hien alert o goc phai va trong panel `Alert Center`.

Nguoi dung co the bam `Xac nhan` de acknowledge alert.

Muc dich:

- Mo phong quy trinh van hanh that: canh bao phai duoc xac nhan.
- Giam rui ro alert bien mat sau vai giay ma chua ai xu ly.

### 4.6 Alert escalation

Alert chua duoc acknowledge se duoc tinh tuoi canh bao. Neu qua 60 giay chua xac nhan, alert chuyen sang trang thai escalated.

Muc dich:

- The hien he thong co quan ly vong doi canh bao.
- Rat phu hop khi demo tinh huong cap cuu bi tre xu ly.

### 4.7 Simulation Control Center

Day la panel moi tren dashboard cho phep dieu khien du lieu mo phong ngay tren web.

Chuc nang:

- `Start`: bat dau stream benh nhan.
- `Pause`: tam dung stream.
- Chon toc do: `1x`, `2x`, `5x`, `10x`.
- Chon scenario:
  - `Normal ED Flow`
  - `Mass Casualty`
  - `Respiratory Crisis`
  - `Cardiac Alert`
- `Code Red Drill`: bom nhanh nhieu ca nguy kich.

Muc dich:

- Demo khong can mo terminal simulator rieng.
- Tao duoc kich ban cuc ky truc quan khi thuyet trinh.
- Giu he thong chay nhe hon vi khong bat buoc Kafka.

### 4.8 Mass Casualty / Code Red Drill

Khi bam `Code Red Drill`, backend tao nhieu benh nhan nguy kich trong thoi gian ngan.

He thong se:

- Chay AI prediction.
- Tinh NEWS2.
- Tao alert.
- Tang ED load.
- Gan giuong neu con.
- Day cac ca len dashboard realtime.

Muc dich:

- Mo phong tai nan hang loat / qua tai cap cuu.
- Tao diem nhan manh khi demo cuoi ky.

### 4.9 Realtime AI / MLOps Monitor

Panel nay hien cac chi so:

- So luot prediction.
- Latency trung binh cua model.
- So ca high-risk.
- Ty le tai giuong cap cuu.
- Trang thai model online/fallback.

Muc dich:

- The hien he thong AI co kha nang giam sat van hanh.
- Tao cam giac production AI / MLOps.
- Giup giai thich model dang chay that tren backend.

### 4.10 AI What-if Sandbox

Trong modal chi tiet benh nhan, nguoi dung co the keo cac slider:

- HR
- SBP
- RR
- SpO2
- Temp

Sau do bam `Chay mo phong what-if`. Backend se tinh lai:

- AI Risk.
- NEWS2.
- Status.
- Khuyen nghi xu tri.

Muc dich:

- Cho thay AI ho tro ra quyet dinh, khong chi hien ket qua mot chieu.
- Bac si co the gia lap neu sinh hieu xau di thi nguy co thay doi the nao.
- Day la tinh nang rat tot de bao ve vi co tinh tuong tac cao.

### 4.11 Filter, search, sort

Dashboard co:

- Tim theo Patient ID hoac trieu chung.
- Loc theo Critical, Waiting, In Treatment, ESI.
- Sap xep theo queue priority, AI risk, NEWS2, ESI.

Muc dich:

- Lam dashboard dung duoc khi co nhieu ca.
- Ho tro bac si tim va uu tien nhanh.

### 4.12 Vendor frontend local

React, ReactDOM va Babel da duoc luu trong `frontend/vendor/`.

Muc dich:

- Demo khong bi loi neu mat internet.
- Trang frontend khong con phu thuoc CDN `unpkg`.

## 5. Cac API backend chinh

| API | Phuong thuc | Cong dung |
|---|---|---|
| `/api/status` | GET | Kiem tra backend, AI model, capacity, simulation |
| `/api/state` | GET | Lay toan bo state hien tai: patients, alerts, capacity |
| `/api/simulation/start` | POST | Bat dau built-in simulator |
| `/api/simulation/pause` | POST | Tam dung built-in simulator |
| `/api/simulation/inject` | POST | Bom thu cong mot hoac nhieu benh nhan theo scenario |
| `/api/what-if` | POST | Tinh thu AI risk/NEWS2 voi sinh hieu gia lap |
| `/api/alerts/{alert_id}/ack` | POST | Xac nhan da nhan alert |
| `/ws` | WebSocket | Day du lieu realtime sang frontend |

## 6. Cach chay he thong

### Cach nen dung de demo nhanh

Terminal 1:

```powershell
cd d:\hk2-2526\cnm\real-time
venv\Scripts\activate
python -m uvicorn fastapi_server:app --host 0.0.0.0 --port 8000 --app-dir src/dashboard
```

Terminal 2:

```powershell
cd d:\hk2-2526\cnm\real-time
python -m http.server 3000 --directory frontend
```

Mo trinh duyet:

```text
http://localhost:3000
```

Sau do bam `Start` hoac `Code Red Drill`.

### Cach chay day du voi Kafka

Terminal 1:

```powershell
docker-compose up -d
```

Terminal 2:

```powershell
venv\Scripts\activate
python -m uvicorn fastapi_server:app --host 0.0.0.0 --port 8000 --app-dir src/dashboard
```

Terminal 3:

```powershell
python -m http.server 3000 --directory frontend
```

Terminal 4:

```powershell
venv\Scripts\activate
python src\data_simulator\simulator.py
```

## 7. Luong demo de thuyet trinh

Nen demo theo thu tu:

1. Mo dashboard tai `http://localhost:3000`.
2. Chi vao `MODEL ONLINE` de noi AI model da duoc load trong backend.
3. Bam `Start` voi scenario `Normal ED Flow`.
4. Giai thich benh nhan realtime xuat hien qua WebSocket.
5. Bam `Code Red Drill`.
6. Chi ra alert do, Critical count, ED load, bed assignment.
7. Bam vao mot Patient ID.
8. Mo `AI What-if Sandbox`.
9. Keo SpO2 xuong, HR tang, SBP giam.
10. Bam `Chay mo phong what-if`.
11. Giai thich AI Risk va NEWS2 tang, he thong khuyen nghi cap cuu ngay.

## 8. Diem nhan khi bao ve

Co the noi ngan gon:

> He thong da mo phong duoc mot pipeline ung dung cong nghe moi trong y te: realtime streaming, AI prediction, clinical rule NEWS2, WebSocket dashboard, simulation control, alert lifecycle, MLOps monitoring va what-if decision support. Ban moi khong chi la dashboard hien thi ma la mot prototype ho tro van hanh khoa cap cuu.

## 9. Luu y hien tai

- Du lieu dang la mo phong tu MIMIC/sample dataset, chua ket noi thiet bi monitor that.
- Queue/alert/bed state dang luu trong RAM, restart backend se mat state.
- Postgres co trong `docker-compose.yml` nhung chua duoc dung cho persistence.
- What-if sandbox chi la preview, khong ghi de du lieu benh nhan that.
- Day la he thong ho tro quyet dinh, khong thay the bac si.
