const { useMemo, useState, useEffect } = React;

const API_BASE = 'http://localhost:8000';

const formatPercent = (value) => {
  if (value === undefined || value === null) return '--';
  return `${Math.round(value * 100)}%`;
};

const shortId = (id) => (id || 'UNKNOWN').substring(0, 8).toUpperCase();

const App = () => {
  const [patients, setPatients] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [capacity, setCapacity] = useState(null);
  const [modelMetrics, setModelMetrics] = useState(null);
  const [simulation, setSimulation] = useState(null);
  const [connected, setConnected] = useState(false);
  const [selectedPatient, setSelectedPatient] = useState(null);
  const [filter, setFilter] = useState('all');
  const [query, setQuery] = useState('');
  const [sortBy, setSortBy] = useState('priority');

  useEffect(() => {
    const ws = new WebSocket('ws://localhost:8000/ws');

    ws.onopen = () => setConnected(true);

    ws.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      if (Array.isArray(msg.data)) {
        setPatients(msg.data || []);
        setAlerts(msg.alerts || []);
        setCapacity(msg.capacity || null);
        setModelMetrics(msg.model_metrics || null);
        setSimulation(msg.simulation || null);
      }

      if (msg.type === 'NEW_PATIENT') {
        const newPatient = msg.data;
        setPatients((prev) => {
          const exists = prev.find((p) => p.patient_id === newPatient.patient_id);
          if (exists) {
            return prev.map((p) => (p.patient_id === newPatient.patient_id ? newPatient : p));
          }
          return [newPatient, ...prev].slice(0, 100);
        });
        setAlerts(msg.alerts || []);
        setCapacity(msg.capacity || null);
        setModelMetrics(msg.model_metrics || null);
        setSimulation(msg.simulation || null);
      }
    };

    ws.onclose = () => setConnected(false);
    ws.onerror = () => setConnected(false);
    return () => ws.close();
  }, []);

  const visiblePatients = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return patients
      .filter((patient) => {
        const matchesQuery =
          !needle ||
          String(patient.patient_id || '').toLowerCase().includes(needle) ||
          String(patient.chief_complaint || '').toLowerCase().includes(needle);

        if (!matchesQuery) return false;
        if (filter === 'all') return true;
        if (filter === 'critical') return patient.status === 'Critical';
        if (filter === 'waiting') return patient.care_state === 'Waiting';
        if (filter === 'treating') return patient.care_state === 'In Treatment';
        return String(patient.esi) === filter;
      })
      .sort((a, b) => {
        if (sortBy === 'risk') return (b.ai_risk_score || 0) - (a.ai_risk_score || 0);
        if (sortBy === 'news2') return (b.news2 || 0) - (a.news2 || 0);
        if (sortBy === 'esi') return Number(a.esi || 9) - Number(b.esi || 9);
        return (a.queue_position || 999) - (b.queue_position || 999);
      });
  }, [patients, filter, query, sortBy]);

  const triageStats = useMemo(() => {
    const stats = { red: 0, orange: 0, yellow: 0, green: 0 };
    patients.forEach((p) => {
      stats[p.triage_color] = (stats[p.triage_color] || 0) + 1;
    });
    return [
      { key: 'red', name: 'ESI 1 / nguy kịch', value: stats.red, color: '#ef4444' },
      { key: 'orange', name: 'ESI 2 / cấp cứu', value: stats.orange, color: '#f97316' },
      { key: 'yellow', name: 'ESI 3 / khẩn cấp', value: stats.yellow, color: '#eab308' },
      { key: 'green', name: 'ESI 4-5 / ổn định', value: stats.green, color: '#22c55e' },
    ];
  }, [patients]);

  const activeAlerts = alerts.filter((alert) => !alert.acknowledged);
  const criticalCount = triageStats[0].value + triageStats[1].value;

  const acknowledgeAlert = async (alertId) => {
    try {
      const response = await fetch(`${API_BASE}/api/alerts/${alertId}/ack`, { method: 'POST' });
      const result = await response.json();
      if (result.ok) {
        setAlerts((prev) =>
          prev.map((alert) =>
            alert.id === alertId
              ? { ...alert, acknowledged: true, acknowledged_at: result.alert.acknowledged_at }
              : alert
          )
        );
      }
    } catch (error) {
      console.error('Cannot acknowledge alert', error);
    }
  };

  const controlSimulation = async (action, payload = {}) => {
    try {
      const response = await fetch(`${API_BASE}/api/simulation/${action}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const result = await response.json();
      if (result.simulation) setSimulation(result.simulation);
    } catch (error) {
      console.error('Simulation control failed', error);
    }
  };

  return (
    <div className="dashboard-container">
      <div className="alert-container">
        {activeAlerts.slice(0, 3).map((alert) => (
          <div key={alert.id} className={`alert-toast ${alert.escalated ? 'escalated' : ''}`}>
            <div>
              <h4>{alert.escalated ? 'ESCALATED' : 'RED ALERT'}: Bệnh nhân {alert.short_id}</h4>
              <p>
                Risk {formatPercent(alert.risk_score)} | NEWS2 {alert.news2} | {alert.reason}
              </p>
            </div>
            <button className="ack-button" onClick={() => acknowledgeAlert(alert.id)}>
              Xác nhận
            </button>
          </div>
        ))}
      </div>

      <header>
        <h1>ED Triage Command Center</h1>
        <div className="stream-status">
          <div className={`status-dot ${connected ? 'online' : 'offline'}`}></div>
          <span>{connected ? 'LIVE STREAMING' : 'DISCONNECTED'}</span>
        </div>
      </header>

      <section className="topbar glass-panel">
        <div className="control-group search-box">
          <label>Tìm kiếm</label>
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Patient ID hoặc triệu chứng"
          />
        </div>
        <div className="control-group">
          <label>Bộ lọc</label>
          <select value={filter} onChange={(event) => setFilter(event.target.value)}>
            <option value="all">Tất cả</option>
            <option value="critical">Critical</option>
            <option value="waiting">Đang chờ</option>
            <option value="treating">Đang xử trí</option>
            <option value="1">ESI 1</option>
            <option value="2">ESI 2</option>
            <option value="3">ESI 3</option>
            <option value="4">ESI 4</option>
            <option value="5">ESI 5</option>
          </select>
        </div>
        <div className="control-group">
          <label>Sắp xếp</label>
          <select value={sortBy} onChange={(event) => setSortBy(event.target.value)}>
            <option value="priority">Ưu tiên hàng đợi</option>
            <option value="risk">AI risk cao nhất</option>
            <option value="news2">NEWS2 cao nhất</option>
            <option value="esi">ESI ưu tiên</option>
          </select>
        </div>
        <div className="control-summary">
          Hiển thị <strong>{visiblePatients.length}</strong>/<strong>{patients.length}</strong> ca
        </div>
      </section>

      <section className="command-strip">
        <SimulationPanel simulation={simulation} onControl={controlSimulation} />
        <ModelPanel metrics={modelMetrics} capacity={capacity} />
      </section>

      <main className="patient-grid">
        {visiblePatients.map((p) => (
          <div key={p.patient_id} className={`glass-panel patient-card ${p.status === 'Critical' ? 'critical' : ''}`}>
            <div className="patient-header">
              <span className="patient-id clickable-id" onClick={() => setSelectedPatient(p)}>
                ID: {shortId(p.patient_id)}
              </span>
              <span className={`esi-badge esi-${p.triage_color}`}>ESI {p.esi}</span>
            </div>

            <div className="patient-meta">
              <div>
                <strong>Tuổi/Giới:</strong> {Math.round(p.age || 0)}T /{' '}
                {p.gender === 'M' ? 'Nam' : p.gender === 'F' ? 'Nữ' : 'Không rõ'}
              </div>
              <div title={p.chief_complaint} className="truncate">
                <strong>CC:</strong> {p.chief_complaint || 'N/A'}
              </div>
            </div>

            <div className={`ecg-line ${p.status === 'Critical' ? 'danger' : ''}`}></div>

            <div className="risk-strip">
              <div>
                <span>AI Risk</span>
                <strong>{formatPercent(p.ai_risk_score)}</strong>
              </div>
              <div>
                <span>NEWS2</span>
                <strong>{p.news2 || 0}</strong>
              </div>
              <div>
                <span>Queue</span>
                <strong>{p.care_state === 'In Treatment' ? 'BED' : `#${p.queue_position || '-'}`}</strong>
              </div>
            </div>

            <div className="vitals-grid">
              <Vital label="Nhịp tim" value={p.triage_vital_hr && Math.round(p.triage_vital_hr)} unit="bpm" danger={p.triage_vital_hr > 100 || p.triage_vital_hr < 50} />
              <Vital label="Huyết áp" value={`${p.triage_vital_sbp ? Math.round(p.triage_vital_sbp) : '--'}/${p.triage_vital_dbp ? Math.round(p.triage_vital_dbp) : '--'}`} />
              <Vital label="SpO2" value={p.triage_vital_o2 && Math.round(p.triage_vital_o2)} unit="%" danger={p.triage_vital_o2 < 92} />
              <Vital label="Nhiệt độ" value={p.triage_vital_temp && p.triage_vital_temp.toFixed(1)} unit="°C" danger={p.triage_vital_temp > 38 || p.triage_vital_temp < 36} />
              <Vital label="Nhịp thở" value={p.triage_vital_rr && Math.round(p.triage_vital_rr)} unit="/min" danger={p.triage_vital_rr > 22 || p.triage_vital_rr < 12} />
              <Vital label="Trạng thái" value={p.care_state === 'In Treatment' ? p.bed_assignment : 'Waiting'} small />
            </div>
          </div>
        ))}
      </main>

      <aside className="analytics-section">
        <div className="stats-row">
          <StatCard label="Tổng bệnh nhân" value={patients.length} />
          <StatCard label="Critical" value={criticalCount} danger />
          <StatCard label="Đang chờ" value={capacity?.waiting || 0} />
          <StatCard label="Giường trống" value={capacity?.available_beds ?? '--'} />
        </div>

        <div className="glass-panel chart-container">
          <h3>Phân loại Triage</h3>
          <div className="triage-list">
            {triageStats.map((entry) => (
              <div key={entry.key} className="triage-row">
                <div>
                  <span className="color-dot" style={{ backgroundColor: entry.color }}></span>
                  <span>{entry.name}</span>
                </div>
                <strong>{entry.value}</strong>
              </div>
            ))}
          </div>
        </div>

        <div className="glass-panel chart-container">
          <h3>Alert Center</h3>
          <div className="alert-list">
            {alerts.length === 0 && <p className="muted">Chưa có cảnh báo.</p>}
            {alerts.slice(0, 8).map((alert) => (
              <div key={alert.id} className={`alert-row ${alert.acknowledged ? 'acknowledged' : ''} ${alert.escalated ? 'escalated' : ''}`}>
                <div>
                  <strong>{alert.short_id}</strong>
                  <span>Risk {formatPercent(alert.risk_score)} | NEWS2 {alert.news2} | {alert.age_seconds || 0}s</span>
                </div>
                {alert.acknowledged ? (
                  <span className="ack-label">Đã xác nhận</span>
                ) : (
                  <button className="mini-button" onClick={() => acknowledgeAlert(alert.id)}>
                    Xác nhận
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="glass-panel chart-container compact">
          <h3>Năng lực khoa</h3>
          <p className="muted">
            Bác sĩ: {capacity?.doctors_total || 5} | Giường: {capacity?.beds_total || 20} | Đang xử trí:{' '}
            {capacity?.treating || 0}
          </p>
          <p className="muted">AI model: bệnh nhân mới được chấm risk realtime từ XGBoost trước khi hiển thị.</p>
        </div>
      </aside>

      {selectedPatient && <PatientModal patient={selectedPatient} onClose={() => setSelectedPatient(null)} />}
    </div>
  );
};

const SimulationPanel = ({ simulation, onControl }) => {
  const [scenario, setScenario] = useState('normal');
  const [speed, setSpeed] = useState(1);

  return (
    <div className="glass-panel sim-panel">
      <div className="panel-heading">
        <div>
          <h3>Simulation Control Center</h3>
          <p>Điều khiển luồng bệnh nhân realtime không cần mở terminal simulator.</p>
        </div>
        <span className={`pill ${simulation?.running ? 'live' : ''}`}>
          {simulation?.running ? 'RUNNING' : 'PAUSED'}
        </span>
      </div>

      <div className="sim-controls">
        <select value={scenario} onChange={(event) => setScenario(event.target.value)}>
          <option value="normal">Normal ED Flow</option>
          <option value="mass_casualty">Mass Casualty</option>
          <option value="respiratory">Respiratory Crisis</option>
          <option value="cardiac">Cardiac Alert</option>
        </select>
        <select value={speed} onChange={(event) => setSpeed(Number(event.target.value))}>
          <option value={1}>1x</option>
          <option value={2}>2x</option>
          <option value={5}>5x</option>
          <option value={10}>10x</option>
        </select>
        <button onClick={() => onControl('start', { scenario, speed })}>Start</button>
        <button onClick={() => onControl('pause')}>Pause</button>
        <button className="danger-action" onClick={() => onControl('inject', { scenario: 'mass_casualty', count: 10 })}>
          Code Red Drill
        </button>
      </div>

      <div className="sim-stats">
        <span>Scenario: <strong>{simulation?.scenario || scenario}</strong></span>
        <span>Events: <strong>{simulation?.events_sent || 0}</strong></span>
        <span>Rows: <strong>{simulation?.rows_loaded || 0}</strong></span>
      </div>
    </div>
  );
};

const ModelPanel = ({ metrics, capacity }) => (
  <div className="glass-panel model-panel">
    <div className="panel-heading">
      <div>
        <h3>Realtime AI / MLOps Monitor</h3>
        <p>Theo dõi model, latency và tải khoa cấp cứu trong lúc demo.</p>
      </div>
      <span className={`pill ${metrics?.ai_available ? 'live' : ''}`}>
        {metrics?.ai_available ? 'MODEL ONLINE' : 'FALLBACK'}
      </span>
    </div>
    <div className="ops-grid">
      <Metric label="Predictions" value={metrics?.prediction_count || 0} />
      <Metric label="Avg latency" value={`${metrics?.avg_latency_ms || 0} ms`} />
      <Metric label="High risk" value={metrics?.high_risk_count || 0} />
      <Metric label="ED load" value={`${capacity?.load_percent || 0}%`} />
    </div>
  </div>
);

const Metric = ({ label, value }) => (
  <div className="metric-box">
    <span>{label}</span>
    <strong>{value}</strong>
  </div>
);

const Vital = ({ label, value, unit, danger, small }) => (
  <div className="vital-box">
    <span className="vital-label">{label}</span>
    <span className={`vital-value ${danger ? 'vital-danger' : ''} ${small ? 'small' : ''}`}>
      {value || '--'} {unit && <span className="vital-unit">{unit}</span>}
    </span>
  </div>
);

const StatCard = ({ label, value, danger }) => (
  <div className="glass-panel stat-card">
    <div>{label}</div>
    <div className="stat-value" style={{ color: danger ? 'var(--triage-red)' : undefined }}>
      {value}
    </div>
  </div>
);

const PatientModal = ({ patient, onClose }) => {
  const [whatIf, setWhatIf] = useState(null);
  const [overrides, setOverrides] = useState({
    triage_vital_hr: Math.round(patient.triage_vital_hr || 80),
    triage_vital_sbp: Math.round(patient.triage_vital_sbp || 120),
    triage_vital_rr: Math.round(patient.triage_vital_rr || 16),
    triage_vital_o2: Math.round(patient.triage_vital_o2 || 98),
    triage_vital_temp: Number(patient.triage_vital_temp || 37).toFixed(1),
  });

  const runWhatIf = async () => {
    const response = await fetch(`${API_BASE}/api/what-if`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ patient, overrides }),
    });
    const result = await response.json();
    setWhatIf(result.preview);
  };

  const updateOverride = (key, value) => {
    setOverrides((prev) => ({ ...prev, [key]: Number(value) }));
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(event) => event.stopPropagation()}>
      <div className="modal-header">
        <h2>Hồ sơ bệnh nhân: <span>{shortId(patient.patient_id)}</span></h2>
        <button className="modal-close" onClick={onClose}>&times;</button>
      </div>

      <div className="modal-body">
        <div className="detail-section whatif-section">
          <div className="detail-title">AI What-if Sandbox</div>
          <div className="slider-grid">
            <Slider label="HR" min="35" max="170" value={overrides.triage_vital_hr} onChange={(value) => updateOverride('triage_vital_hr', value)} unit="bpm" />
            <Slider label="SBP" min="60" max="230" value={overrides.triage_vital_sbp} onChange={(value) => updateOverride('triage_vital_sbp', value)} unit="mmHg" />
            <Slider label="RR" min="6" max="40" value={overrides.triage_vital_rr} onChange={(value) => updateOverride('triage_vital_rr', value)} unit="/min" />
            <Slider label="SpO2" min="75" max="100" value={overrides.triage_vital_o2} onChange={(value) => updateOverride('triage_vital_o2', value)} unit="%" />
            <Slider label="Temp" min="34" max="41" step="0.1" value={overrides.triage_vital_temp} onChange={(value) => updateOverride('triage_vital_temp', value)} unit="°C" />
          </div>
          <button className="whatif-button" onClick={runWhatIf}>Chạy mô phỏng what-if</button>
          {whatIf && (
            <div className={`whatif-result esi-${whatIf.triage_color}`}>
              <strong>{whatIf.status}</strong>
              <span>AI Risk {formatPercent(whatIf.ai_risk_score)} | NEWS2 {whatIf.news2} | {whatIf.recommended_action}</span>
            </div>
          )}
        </div>

        <div className="detail-section">
          <div className="detail-title">Tổng quan xử trí</div>
          <div className="detail-grid">
            <div><strong>Trạng thái:</strong> {patient.status}</div>
            <div><strong>Care state:</strong> {patient.care_state}</div>
            <div><strong>Giường:</strong> {patient.bed_assignment || 'Chưa phân'}</div>
            <div><strong>Ưu tiên hàng đợi:</strong> {patient.queue_position || 0}</div>
          </div>
        </div>

        <div className="detail-section">
          <div className="detail-title">AI Assessment</div>
          <div className="detail-grid">
            <div><strong>AI Risk:</strong> {formatPercent(patient.ai_risk_score)}</div>
            <div><strong>Confidence:</strong> {patient.ai_confidence}</div>
            <div><strong>NEWS2:</strong> {patient.news2} điểm</div>
            <div><strong>Khuyến nghị:</strong> {patient.recommended_action}</div>
          </div>
          <ul className="explain-list">
            {(patient.ai_explanation || []).map((item, index) => <li key={index}>{item}</li>)}
          </ul>
        </div>

        <div className="detail-section">
          <div className="detail-title">Lý do nhập viện</div>
          <p className="complaint-text">{patient.chief_complaint || 'Không rõ'}</p>
        </div>

        <div className="detail-section">
          <div className="detail-title">Sinh hiệu</div>
          <div className="detail-grid">
            <div><strong>Nhịp tim:</strong> {patient.triage_vital_hr ? Math.round(patient.triage_vital_hr) : '--'} bpm</div>
            <div><strong>Huyết áp:</strong> {patient.triage_vital_sbp ? Math.round(patient.triage_vital_sbp) : '--'}/{patient.triage_vital_dbp ? Math.round(patient.triage_vital_dbp) : '--'} mmHg</div>
            <div><strong>SpO2:</strong> {patient.triage_vital_o2 ? Math.round(patient.triage_vital_o2) : '--'}%</div>
            <div><strong>Nhiệt độ:</strong> {patient.triage_vital_temp ? patient.triage_vital_temp.toFixed(1) : '--'} °C</div>
            <div><strong>Nhịp thở:</strong> {patient.triage_vital_rr ? Math.round(patient.triage_vital_rr) : '--'} /min</div>
            <div><strong>ESI dữ liệu:</strong> ESI {patient.esi}</div>
          </div>
        </div>
      </div>
      </div>
    </div>
  );
};

const Slider = ({ label, min, max, step = 1, value, onChange, unit }) => (
  <label className="slider-row">
    <span>{label}</span>
    <input type="range" min={min} max={max} step={step} value={value} onChange={(event) => onChange(event.target.value)} />
    <strong>{value}{unit}</strong>
  </label>
);

const root = ReactDOM.createRoot(document.getElementById('root'));
root.render(<App />);
