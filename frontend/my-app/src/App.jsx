import { useState, useEffect, useRef } from "react";
import { agentChatAPI, uploadFile, listUploads, healthCheck } from "./api/client";
import "./index.css";
import KnowledgeBase from "./pages/KnowledgeBase";
import MaintenanceDashboard from "./pages/MaintenanceDashboard";

const SAMPLE_QUERIES = [
  "Check overdue maintenance for Compressor AC-101 and open a ticket if needed",
  "Analyze error logs for Gas Turbine GT-303 and schedule a reminder",
  "Generate a shift handover maintenance report for Building A",
  "List all critical open tickets and assigned technicians",
];

function ToolTraceBadge({ trace }) {
  const [open, setOpen] = useState(false);

  const getToolIcon = (toolName) => {
    switch (toolName) {
      case "search_manuals_and_graph": return "📚";
      case "get_maintenance_status": return "⚙️";
      case "manage_tickets": return "📋";
      case "schedule_reminder": return "⏰";
      case "generate_report": return "📄";
      case "analyze_telemetry_logs": return "🔍";
      default: return "🔧";
    }
  };

  return (
    <div className="tool-trace-item">
      <div className="tool-trace-header" onClick={() => setOpen(!open)}>
        <span className="tool-icon">{getToolIcon(trace.tool)}</span>
        <span className="tool-name">Action {trace.step}: {trace.tool}</span>
        <span className="tool-chevron">{open ? "▲" : "▼"}</span>
      </div>
      {open && (
        <div className="tool-trace-body">
          <div className="tool-json-section">
            <div className="tool-json-label">INPUT ARGUMENTS:</div>
            <pre>{JSON.stringify(trace.args, null, 2)}</pre>
          </div>
          <div className="tool-json-section">
            <div className="tool-json-label">TOOL RESULT:</div>
            <pre>{JSON.stringify(trace.output, null, 2)}</pre>
          </div>
        </div>
      )}
    </div>
  );
}

function AssistantMessage({ msg }) {
  return (
    <div className="message assistant">
      <div className="bubble">
        {/* Render Tool Execution Traces if present */}
        {msg.tool_traces && msg.tool_traces.length > 0 && (
          <div className="tool-traces-container">
            <div className="tool-traces-title">
              <span>🤖</span> Agent Autonomous Execution Trace ({msg.tool_traces.length} steps)
            </div>
            <div className="tool-traces-list">
              {msg.tool_traces.map((trace, i) => (
                <ToolTraceBadge key={i} trace={trace} />
              ))}
            </div>
          </div>
        )}

        <div className="answer-text" style={{ whiteSpace: "pre-wrap" }}>{msg.answer}</div>
      </div>
    </div>
  );
}

export default function App() {
  const [currentView, setCurrentView] = useState("chat"); // "chat" | "kb" | "dash"
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [apiStatus, setApiStatus] = useState("checking");
  const [uploads, setUploads] = useState([]);
  const [toast, setToast] = useState(null);
  const [dragOver, setDragOver] = useState(false);
  const [uploadLoading, setUploadLoading] = useState(false);
  const [pendingFile, setPendingFile] = useState(null);
  const messagesEndRef = useRef(null);
  const fileInputRef = useRef(null);

  useEffect(() => {
    healthCheck()
      .then(() => setApiStatus("online"))
      .catch(() => setApiStatus("offline"));
    refreshUploads();
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  function showToast(msg, type = "success") {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 3000);
  }

  async function refreshUploads() {
    try {
      const data = await listUploads();
      setUploads(data.files || []);
    } catch { /* silently fail */ }
  }

  async function handleSend(queryOverride) {
    const q = queryOverride || input.trim();
    if (!q || loading) return;
    setInput("");
    setMessages(prev => [...prev, { role: "user", content: q }]);
    setLoading(true);
    try {
      const data = await agentChatAPI(q, 5);
      setMessages(prev => [
        ...prev,
        { role: "assistant", answer: data.answer, tool_traces: data.tool_traces }
      ]);
    } catch (err) {
      setMessages(prev => [
        ...prev,
        { role: "assistant", answer: `❌ Error: ${err.message}. Ensure backend is running.`, tool_traces: [] }
      ]);
    } finally {
      setLoading(false);
    }
  }

  async function handleUpload() {
    if (!pendingFile || uploadLoading) return;
    setUploadLoading(true);
    try {
      const result = await uploadFile(pendingFile);
      showToast(`✅ ${result.filename} uploaded successfully!`);
      setPendingFile(null);
      await refreshUploads();
    } catch (err) {
      showToast(`❌ Upload failed: ${err.message}`, "error");
    } finally {
      setUploadLoading(false);
    }
  }

  function handleFilePick(e) {
    const file = e.target.files?.[0];
    if (file) setPendingFile(file);
  }

  function handleDrop(e) {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files?.[0];
    if (file) setPendingFile(file);
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  if (currentView === "kb") {
    return <KnowledgeBase onBack={() => setCurrentView("chat")} />;
  }

  if (currentView === "dash") {
    return <MaintenanceDashboard onBack={() => setCurrentView("chat")} />;
  }

  return (
    <div className="app">
      {/* Header */}
      <header className="header">
        <div className="header-logo">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <polygon points="12 2 22 8.5 22 15.5 12 22 2 15.5 2 8.5 12 2" />
            <line x1="12" y1="2" x2="12" y2="22" />
            <line x1="2" y1="8.5" x2="22" y2="8.5" />
            <line x1="2" y1="15.5" x2="22" y2="15.5" />
          </svg>
          Industrial Brain Platform
        </div>
        <span style={{ fontSize: "0.75rem", color: "var(--accent)", marginLeft: "12px", fontWeight: "600" }}>
          ⚡ Agentic AI Operations Orchestrator
        </span>

        <div className="header-nav-btns" style={{ marginLeft: "auto", display: "flex", gap: "10px", alignItems: "center" }}>
          <button className="nav-header-btn" onClick={() => setCurrentView("dash")}>
            📊 Operations & Tickets Dashboard
          </button>
          <div className="header-badge">
            <div className={`status-dot ${apiStatus}`} />
            <span className="status-label">API {apiStatus}</span>
          </div>
        </div>
      </header>

      {/* Sidebar */}
      <aside className="sidebar">
        <div className="sidebar-section">
          <div className="sidebar-title">Upload Manuals / Specs</div>
          <div
            className={`upload-area ${dragOver ? "drag-over" : ""}`}
            onClick={() => fileInputRef.current?.click()}
            onDragOver={e => { e.preventDefault(); setDragOver(true); }}
            onDragLeave={() => setDragOver(false)}
            onDrop={handleDrop}
          >
            <input ref={fileInputRef} type="file" accept=".pdf,.docx" onChange={handleFilePick} />
            <div className="upload-icon">📁</div>
            {pendingFile ? (
              <div className="upload-text" style={{ color: "var(--accent)" }}>
                {pendingFile.name}
              </div>
            ) : (
              <>
                <div className="upload-text">Click or drag files here</div>
                <div className="upload-hint">Supports PDF and DOCX</div>
              </>
            )}
          </div>
          <button
            className="upload-btn"
            onClick={handleUpload}
            disabled={!pendingFile || uploadLoading}
          >
            {uploadLoading ? "Uploading..." : "Upload & Ingest"}
          </button>
        </div>

        <div style={{ padding: "12px 16px 4px" }}>
          <div className="sidebar-title">Knowledge Base ({uploads.length} files)</div>
        </div>
        <div style={{ padding: "0 16px 12px", display: "flex", flexDirection: "column", gap: "8px" }}>
          <button className="nav-btn" onClick={() => setCurrentView("kb")}>
            🕸️ View Neo4j Knowledge Graph
          </button>
          <button className="nav-btn" onClick={() => setCurrentView("dash")}>
            📊 Operations & Tickets Dashboard
          </button>
        </div>

        <div className="file-list">
          {uploads.length === 0 && (
            <div style={{ fontSize: "0.78rem", color: "var(--text-muted)", textAlign: "center", marginTop: "12px" }}>
              No manuals uploaded yet
            </div>
          )}
          {uploads.map((f, i) => (
            <div key={i} className="file-item">
              <span className="file-item-icon">
                {f.filename.endsWith(".pdf") ? "📄" : "📝"}
              </span>
              <span className="file-item-name" title={f.filename}>{f.filename}</span>
              <span className="file-item-size">{f.size_kb}KB</span>
            </div>
          ))}
        </div>
      </aside>

      {/* Main */}
      <main className="main">
        <div className="messages">
          {messages.length === 0 && !loading && (
            <div className="welcome">
              <div className="welcome-icon">⚡</div>
              <h2>Agentic Maintenance Orchestrator</h2>
              <p>
                Give instructions to your AI Agent — check equipment maintenance, automatically dispatch tickets, schedule reminders, or generate shift handover reports.
              </p>
              <div className="welcome-chips">
                {SAMPLE_QUERIES.map((q, i) => (
                  <button key={i} className="chip" onClick={() => handleSend(q)}>
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((msg, i) =>
            msg.role === "user" ? (
              <div key={i} className="message user">
                <div className="bubble">{msg.content}</div>
              </div>
            ) : (
              <AssistantMessage key={i} msg={msg} />
            )
          )}

          {loading && (
            <div className="message assistant">
              <div className="typing">
                <div className="dots">
                  <div className="dot" />
                  <div className="dot" />
                  <div className="dot" />
                </div>
                Agent reasoning & executing tools...
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        <div className="input-area">
          <div className="input-row">
            <textarea
              className="input-box"
              placeholder="Ask the Agent to check maintenance, create tickets, search manuals, or write reports..."
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              rows={1}
              disabled={loading}
            />
            <button
              className="send-btn"
              onClick={() => handleSend()}
              disabled={!input.trim() || loading}
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <line x1="22" y1="2" x2="11" y2="13" />
                <polygon points="22 2 15 22 11 13 2 9 22 2" />
              </svg>
            </button>
          </div>
          <div className="input-hint">Press Enter to send · Autonomous tool execution enabled</div>
        </div>
      </main>

      {toast && <div className={`toast ${toast.type}`}>{toast.msg}</div>}
    </div>
  );
}
