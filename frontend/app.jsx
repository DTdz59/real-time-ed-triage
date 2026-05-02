const { useState, useEffect, useRef } = React;

const App = () => {
  const [patients, setPatients] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [connected, setConnected] = useState(false);
  const [selectedPatient, setSelectedPatient] = useState(null);

  useEffect(() => {
    const ws = new WebSocket('ws://localhost:8000/ws');
    
    ws.onopen = () => {
      console.log('Connected to ED Stream');
      setConnected(true);
    };

    ws.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      if (msg.type === 'INITIAL_STATE') {
        setPatients(msg.data);
      } else if (msg.type === 'NEW_PATIENT') {
        const newPatient = msg.data;
        setPatients(prev => {
          // If patient exists, update, else prepend
          const exists = prev.find(p => p.patient_id === newPatient.patient_id);
          if (exists) {
            return prev.map(p => p.patient_id === newPatient.patient_id ? newPatient : p);
          }
          return [newPatient, ...prev].slice(0, 100);
        });

        if (newPatient.status === 'Critical') {
          triggerAlert(newPatient);
        }
      }
    };

    ws.onclose = () => setConnected(false);
    return () => ws.close();
  }, []);

  const triggerAlert = (patient) => {
    const id = Date.now();
    setAlerts(prev => [...prev, { id, patient }]);
    // Auto remove alert after 5s
    setTimeout(() => {
      setAlerts(prev => prev.filter(a => a.id !== id));
    }, 5000);
  };

  const getTriageStats = () => {
    let red = 0, orange = 0, yellow = 0, green = 0;
    patients.forEach(p => {
      if (p.triage_color === 'red') red++;
      else if (p.triage_color === 'orange') orange++;
      else if (p.triage_color === 'yellow') yellow++;
      else green++;
    });
    return [
      { name: 'ESI 1 (Nguy kịch)', value: red, color: '#ef4444' },
      { name: 'ESI 2 (Cấp cứu)', value: orange, color: '#f97316' },
      { name: 'ESI 3 (Khẩn cấp)', value: yellow, color: '#eab308' },
      { name: 'ESI 4-5 (Ổn định)', value: green, color: '#22c55e' },
    ];
  };

  const pieData = getTriageStats();
  const criticalCount = pieData[0].value + pieData[1].value;

  return (
    <div className="dashboard-container">
      {/* Alert Center */}
      <div className="alert-container">
        {alerts.map(alert => (
          <div key={alert.id} className="alert-toast">
            <div>
              <h4 style={{ margin: 0 }}>🚨 RED ALERT: Bệnh nhân {alert.patient.patient_id.substring(0,8)}</h4>
              <p style={{ margin: 0, fontSize: '14px', marginTop: '4px' }}>
                HR: {Math.round(alert.patient.triage_vital_hr)} | SpO2: {Math.round(alert.patient.triage_vital_o2)}% | BP: {Math.round(alert.patient.triage_vital_sbp)}/{Math.round(alert.patient.triage_vital_dbp)}
              </p>
            </div>
          </div>
        ))}
      </div>

      {/* Header */}
      <header>
        <h1>🚑 ED Triage Command Center</h1>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <div style={{ width: '10px', height: '10px', borderRadius: '50%', background: connected ? '#22c55e' : '#ef4444' }}></div>
          <span style={{ color: 'var(--text-muted)' }}>{connected ? 'LIVE STREAMING' : 'DISCONNECTED'}</span>
        </div>
      </header>

      {/* Left Col: Vital Signs Monitor */}
      <div className="patient-grid">
        {patients.map(p => (
          <div key={p.patient_id} className={`glass-panel patient-card ${p.status === 'Critical' ? 'critical' : ''}`}>
            <div className="patient-header">
              <span className="patient-id clickable-id" onClick={() => setSelectedPatient(p)} title="Click để xem chi tiết bệnh án">
                ID: {p.patient_id.substring(0,6).toUpperCase()}
              </span>
              <span className={`esi-badge esi-${p.triage_color}`}>ESI {p.esi}</span>
            </div>
            
            <div style={{ fontSize: '12px', color: 'var(--text-muted)', lineHeight: '1.4' }}>
              <div><strong style={{ color: '#fff' }}>Tuổi/Giới tính:</strong> {Math.round(p.age || 0)}T / {p.gender === 'M' ? 'Nam' : (p.gender === 'F' ? 'Nữ' : 'Không rõ')}</div>
              <div style={{ whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }} title={p.chief_complaint}>
                <strong style={{ color: '#fff' }}>CC:</strong> {p.chief_complaint || 'N/A'}
              </div>
            </div>
            
            <div className={`ecg-line ${p.status === 'Critical' ? 'danger' : ''}`}></div>

            <div className="vitals-grid">
              <div className="vital-box">
                <span className="vital-label">Nhịp tim</span>
                <span className={`vital-value ${p.triage_vital_hr > 100 || p.triage_vital_hr < 50 ? 'vital-danger' : ''}`}>
                  {p.triage_vital_hr ? Math.round(p.triage_vital_hr) : '--'} <span className="vital-unit">bpm</span>
                </span>
              </div>
              <div className="vital-box">
                <span className="vital-label">Huyết áp</span>
                <span className="vital-value">
                  {p.triage_vital_sbp ? Math.round(p.triage_vital_sbp) : '--'}/{p.triage_vital_dbp ? Math.round(p.triage_vital_dbp) : '--'}
                </span>
              </div>
              <div className="vital-box">
                <span className="vital-label">SpO2 (Oxy)</span>
                <span className={`vital-value ${p.triage_vital_o2 < 92 ? 'vital-danger' : ''}`}>
                  {p.triage_vital_o2 ? Math.round(p.triage_vital_o2) : '--'} <span className="vital-unit">%</span>
                </span>
              </div>
              <div className="vital-box">
                <span className="vital-label">Nhiệt độ</span>
                <span className={`vital-value ${p.triage_vital_temp > 38 || p.triage_vital_temp < 36 ? 'vital-danger' : ''}`}>
                  {p.triage_vital_temp ? p.triage_vital_temp.toFixed(1) : '--'} <span className="vital-unit">°C</span>
                </span>
              </div>
              <div className="vital-box">
                <span className="vital-label">Nhịp thở</span>
                <span className={`vital-value ${p.triage_vital_rr > 22 || p.triage_vital_rr < 12 ? 'vital-danger' : ''}`}>
                  {p.triage_vital_rr ? Math.round(p.triage_vital_rr) : '--'} <span className="vital-unit">/min</span>
                </span>
              </div>
              <div className="vital-box">
                <span className="vital-label">NEWS2</span>
                <span className={`vital-value ${p.news2 >= 5 ? 'vital-danger' : ''}`}>
                  {p.news2 || '0'} <span className="vital-unit">điểm</span>
                </span>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Right Col: Analytics */}
      <div className="analytics-section">
        <div className="stats-row">
          <div className="glass-panel stat-card">
            <div style={{ color: 'var(--text-muted)', fontSize: '14px' }}>Tổng bệnh nhân (Live)</div>
            <div className="stat-value">{patients.length}</div>
          </div>
          <div className="glass-panel stat-card" style={{ borderBottom: '2px solid var(--triage-red)' }}>
            <div style={{ color: 'var(--text-muted)', fontSize: '14px' }}>Ca Nguy Kịch (ESI 1-2)</div>
            <div className="stat-value" style={{ color: 'var(--triage-red)' }}>{criticalCount}</div>
          </div>
        </div>

        <div className="glass-panel chart-container">
          <h3 style={{ fontSize: '16px', marginBottom: '16px' }}>Phân loại Triage (Hiện tại)</h3>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginTop: '16px' }}>
            {pieData.map(entry => (
              <div key={entry.name} style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', background: 'rgba(255,255,255,0.05)', padding: '10px 16px', borderRadius: '8px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                  <div style={{ width: '12px', height: '12px', backgroundColor: entry.color, borderRadius: '50%', boxShadow: `0 0 8px ${entry.color}` }}></div>
                  <span style={{ fontWeight: 600 }}>{entry.name}</span>
                </div>
                <span style={{ fontSize: '18px', fontWeight: 700 }}>{entry.value}</span>
              </div>
            ))}
          </div>
        </div>
        
        <div className="glass-panel chart-container" style={{ flexGrow: 1 }}>
            <h3 style={{ fontSize: '16px', marginBottom: '16px', color: 'var(--text-muted)' }}>
              * Data Streamed via Apache Kafka & FastAPI WebSockets
            </h3>
            <p style={{ fontSize: '14px', color: 'var(--text-muted)' }}>
              - Bệnh nhân được cập nhật thời gian thực từ phòng Triage.<br/><br/>
              - Bấm vào ID bệnh nhân để xem bệnh án chi tiết.<br/><br/>
              - <span style={{ color: 'var(--triage-red)' }}>RED ALERT</span> sẽ tự động xuất hiện khi AI dự báo ESI 1-2 hoặc NEWS2 {'>='} 5.
            </p>
        </div>
      </div>

      {/* Patient Detail Modal */}
      {selectedPatient && (
        <div className="modal-overlay" onClick={() => setSelectedPatient(null)}>
          <div className="modal-content" onClick={e => e.stopPropagation()}>
            <div className="modal-header">
              <h2 style={{ fontSize: '20px', margin: 0 }}>
                Hồ sơ Bệnh nhân: <span style={{ color: '#60a5fa' }}>{selectedPatient.patient_id.split('-')[0].toUpperCase()}</span>
              </h2>
              <button className="modal-close" onClick={() => setSelectedPatient(null)}>&times;</button>
            </div>
            
            <div className="modal-body">
              <div className="detail-section">
                <div className="detail-title">Nhân khẩu học (Demographics)</div>
                <div className="detail-grid">
                  <div><strong>Tuổi:</strong> {Math.round(selectedPatient.age || 0)}</div>
                  <div><strong>Giới tính:</strong> {selectedPatient.gender === 'M' ? 'Nam' : (selectedPatient.gender === 'F' ? 'Nữ' : 'Không rõ')}</div>
                </div>
              </div>

              <div className="detail-section">
                <div className="detail-title">Lý do nhập viện (Chief Complaint)</div>
                <p style={{ margin: 0, fontSize: '16px', fontWeight: 600, color: '#eab308' }}>
                  {selectedPatient.chief_complaint || 'Không rõ'}
                </p>
              </div>

              <div className="detail-section">
                <div className="detail-title">Sinh hiệu Triage (Vital Signs)</div>
                <div className="detail-grid">
                  <div><strong>Nhịp tim:</strong> {selectedPatient.triage_vital_hr ? Math.round(selectedPatient.triage_vital_hr) : '--'} bpm</div>
                  <div><strong>Huyết áp:</strong> {selectedPatient.triage_vital_sbp ? Math.round(selectedPatient.triage_vital_sbp) : '--'}/{selectedPatient.triage_vital_dbp ? Math.round(selectedPatient.triage_vital_dbp) : '--'} mmHg</div>
                  <div><strong>SpO2:</strong> {selectedPatient.triage_vital_o2 ? Math.round(selectedPatient.triage_vital_o2) : '--'} %</div>
                  <div><strong>Nhiệt độ:</strong> {selectedPatient.triage_vital_temp ? selectedPatient.triage_vital_temp.toFixed(1) : '--'} °C</div>
                  <div><strong>Nhịp thở:</strong> {selectedPatient.triage_vital_rr ? Math.round(selectedPatient.triage_vital_rr) : '--'} /min</div>
                </div>
              </div>

              <div className="detail-section" style={{ borderLeft: `4px solid var(--triage-${selectedPatient.triage_color})` }}>
                <div className="detail-title">Đánh giá Trí tuệ Nhân tạo (AI Assessment)</div>
                <div className="detail-grid">
                  <div><strong>Mức độ Acuity:</strong> <span className={`esi-badge esi-${selectedPatient.triage_color}`}>ESI {selectedPatient.esi}</span></div>
                  <div><strong>Điểm cảnh báo (NEWS2):</strong> {selectedPatient.news2} pts</div>
                  <div><strong>Trạng thái:</strong> {selectedPatient.status === 'Critical' ? '🚨 NGUY KỊCH (Cấp cứu ngay)' : '✅ Ổn định'}</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

const root = ReactDOM.createRoot(document.getElementById('root'));
root.render(<App />);
