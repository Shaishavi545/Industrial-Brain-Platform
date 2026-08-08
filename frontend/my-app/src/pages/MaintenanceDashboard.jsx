import { useState, useEffect } from "react";
import { fetchAssets, fetchTickets, fetchReminders, fetchReports, createTicket, updateTicket } from "../api/client";

export default function MaintenanceDashboard({ onBack }) {
  const [activeTab, setActiveTab] = useState("assets");
  const [assets, setAssets] = useState([]);
  const [tickets, setTickets] = useState([]);
  const [reminders, setReminders] = useState([]);
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedReport, setSelectedReport] = useState(null);

  // New Ticket Form State
  const [showModal, setShowModal] = useState(false);
  const [newTicket, setNewTicket] = useState({
    asset_id: "ASSET-101",
    title: "",
    description: "",
    priority: "medium",
    assigned_to: "Unassigned"
  });

  useEffect(() => {
    loadData();
  }, []);

  async function loadData() {
    setLoading(true);
    try {
      const [aData, tData, remData, repData] = await Promise.all([
        fetchAssets(),
        fetchTickets(),
        fetchReminders(),
        fetchReports()
      ]);
      setAssets(aData);
      setTickets(tData);
      setReminders(remData);
      setReports(repData);
    } catch (err) {
      console.error("Failed to load dashboard data:", err);
    } finally {
      setLoading(false);
    }
  }

  async function handleCreateTicket(e) {
    e.preventDefault();
    try {
      await createTicket(newTicket);
      setShowModal(false);
      setNewTicket({ asset_id: "ASSET-101", title: "", description: "", priority: "medium", assigned_to: "Unassigned" });
      loadData();
    } catch (err) {
      alert("Error creating ticket: " + err.message);
    }
  }

  async function handleStatusChange(ticketId, newStatus) {
    try {
      await updateTicket(ticketId, { status: newStatus });
      loadData();
    } catch (err) {
      alert("Failed to update status: " + err.message);
    }
  }

  return (
    <div className="dash-container">
      {/* Top Bar */}
      <div className="dash-header">
        <div className="dash-title-group">
          <button className="dash-back-btn" onClick={onBack}>← Back to Chat Assistant</button>
          <h2>Industrial Operations & Maintenance Orchestrator</h2>
        </div>
        <div className="dash-tabs">
          <button className={`dash-tab ${activeTab === 'assets' ? 'active' : ''}`} onClick={() => setActiveTab('assets')}>
            ⚙️ Asset Matrix ({assets.length})
          </button>
          <button className={`dash-tab ${activeTab === 'tickets' ? 'active' : ''}`} onClick={() => setActiveTab('tickets')}>
            📋 Work Orders & Tickets ({tickets.length})
          </button>
          <button className={`dash-tab ${activeTab === 'reminders' ? 'active' : ''}`} onClick={() => setActiveTab('reminders')}>
            ⏰ Pending Reminders ({reminders.length})
          </button>
          <button className={`dash-tab ${activeTab === 'reports' ? 'active' : ''}`} onClick={() => setActiveTab('reports')}>
            📄 Generated Reports ({reports.length})
          </button>
        </div>
      </div>

      {loading ? (
        <div className="dash-loading">Loading maintenance telemetry...</div>
      ) : (
        <div className="dash-content">

          {/* TAB 1: ASSETS MATRIX */}
          {activeTab === "assets" && (
            <div className="assets-grid">
              {assets.map((a) => (
                <div key={a.id} className="asset-card">
                  <div className="asset-card-header">
                    <span className="asset-id">{a.id}</span>
                    <span className={`asset-status ${a.status.toLowerCase().replace(/\s+/g, '-')}`}>
                      {a.status}
                    </span>
                  </div>
                  <h3 className="asset-name">{a.name}</h3>
                  <div className="asset-meta">📍 {a.location} · {a.category}</div>
                  
                  {/* Health Bar */}
                  <div className="health-section">
                    <div className="health-label">
                      <span>Health Score</span>
                      <span className="health-val">{a.health_score}%</span>
                    </div>
                    <div className="health-bar-bg">
                      <div 
                        className="health-bar-fill" 
                        style={{ 
                          width: `${a.health_score}%`,
                          backgroundColor: a.health_score > 80 ? '#10b981' : a.health_score > 60 ? '#f59e0b' : '#ef4444' 
                        }}
                      />
                    </div>
                  </div>

                  <div className="asset-dates">
                    <div>
                      <span className="date-lbl">Last Serviced:</span> {a.last_serviced}
                    </div>
                    <div>
                      <span className="date-lbl">Next Due:</span> <strong style={{ color: a.health_score < 75 ? '#ef4444' : 'var(--text-main)' }}>{a.next_due}</strong>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* TAB 2: TICKETS KANBAN / TABLE */}
          {activeTab === "tickets" && (
            <div className="tickets-section">
              <div className="tickets-toolbar">
                <h3>Active Work Orders</h3>
                <button className="create-btn" onClick={() => setShowModal(true)}>+ New Work Order</button>
              </div>

              <div className="tickets-table-container">
                <table className="tickets-table">
                  <thead>
                    <tr>
                      <th>Ticket ID</th>
                      <th>Asset</th>
                      <th>Title & Description</th>
                      <th>Priority</th>
                      <th>Status</th>
                      <th>Assigned To</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tickets.map((t) => (
                      <tr key={t.id}>
                        <td className="ticket-id-cell">{t.id}</td>
                        <td>{t.asset_id}</td>
                        <td>
                          <div className="t-title">{t.title}</div>
                          <div className="t-desc">{t.description}</div>
                        </td>
                        <td>
                          <span className={`prio-badge ${t.priority}`}>
                            {t.priority}
                          </span>
                        </td>
                        <td>
                          <span className={`status-badge ${t.status}`}>
                            {t.status}
                          </span>
                        </td>
                        <td>{t.assigned_to}</td>
                        <td>
                          <select 
                            className="status-select"
                            value={t.status}
                            onChange={(e) => handleStatusChange(t.id, e.target.value)}
                          >
                            <option value="open">Open</option>
                            <option value="in_progress">In Progress</option>
                            <option value="resolved">Resolved</option>
                            <option value="closed">Closed</option>
                          </select>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* TAB 3: REMINDERS */}
          {activeTab === "reminders" && (
            <div className="reminders-list">
              {reminders.map((r) => (
                <div key={r.id} className="reminder-card">
                  <div className="rem-icon">⏰</div>
                  <div className="rem-details">
                    <h4>{r.title}</h4>
                    <p>{r.description}</p>
                    <div className="rem-meta">Asset: {r.asset_id} · Due Date: <strong>{r.due_date}</strong></div>
                  </div>
                  <div className="rem-tag">{r.status}</div>
                </div>
              ))}
            </div>
          )}

          {/* TAB 4: REPORTS */}
          {activeTab === "reports" && (
            <div className="reports-grid">
              {reports.map((rep) => (
                <div key={rep.id} className="report-card">
                  <div className="rep-meta">
                    <span className="rep-type">{rep.report_type.replace('_', ' ').toUpperCase()}</span>
                    <span className="rep-date">{rep.created_at}</span>
                  </div>
                  <h3>{rep.title}</h3>
                  <p className="rep-excerpt">{rep.content.slice(0, 180)}...</p>
                  <button className="view-rep-btn" onClick={() => setSelectedReport(rep)}>View Full Report</button>
                </div>
              ))}
            </div>
          )}

        </div>
      )}

      {/* CREATE TICKET MODAL */}
      {showModal && (
        <div className="modal-backdrop">
          <div className="modal-box">
            <h3>Open Maintenance Ticket</h3>
            <form onSubmit={handleCreateTicket}>
              <label>Target Asset</label>
              <select value={newTicket.asset_id} onChange={e => setNewTicket({...newTicket, asset_id: e.target.value})}>
                {assets.map(a => <option key={a.id} value={a.id}>{a.id} - {a.name}</option>)}
              </select>

              <label>Issue Title</label>
              <input required type="text" value={newTicket.title} onChange={e => setNewTicket({...newTicket, title: e.target.value})} placeholder="e.g. High bearing temperature detected" />

              <label>Description & Notes</label>
              <textarea rows={3} value={newTicket.description} onChange={e => setNewTicket({...newTicket, description: e.target.value})} placeholder="Detailed symptoms or diagnostic codes..." />

              <div style={{ display: 'flex', gap: '12px' }}>
                <div style={{ flex: 1 }}>
                  <label>Priority</label>
                  <select value={newTicket.priority} onChange={e => setNewTicket({...newTicket, priority: e.target.value})}>
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                    <option value="critical">Critical</option>
                  </select>
                </div>
                <div style={{ flex: 1 }}>
                  <label>Assignee</label>
                  <input type="text" value={newTicket.assigned_to} onChange={e => setNewTicket({...newTicket, assigned_to: e.target.value})} placeholder="Technician name" />
                </div>
              </div>

              <div className="modal-actions">
                <button type="button" className="cancel-btn" onClick={() => setShowModal(false)}>Cancel</button>
                <button type="submit" className="submit-btn">Submit Ticket</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* VIEW REPORT MODAL */}
      {selectedReport && (
        <div className="modal-backdrop" onClick={() => setSelectedReport(null)}>
          <div className="modal-box report-modal" onClick={e => e.stopPropagation()}>
            <div className="rep-modal-header">
              <h3>{selectedReport.title}</h3>
              <button className="close-btn" onClick={() => setSelectedReport(null)}>✕</button>
            </div>
            <div className="rep-modal-meta">
              <span>Type: {selectedReport.report_type}</span> · <span>Date: {selectedReport.created_at}</span>
            </div>
            <pre className="rep-content-body">{selectedReport.content}</pre>
          </div>
        </div>
      )}
    </div>
  );
}
