import { useState, useEffect, useRef } from "react";
import { queryAPI, uploadFile, listUploads, healthCheck } from "./api/client";
import "./index.css";
import KnowledgeBase from "./pages/KnowledgeBase";

const SAMPLE_QUERIES = [
  "What causes compressor vibration?",
  "Explain the startup procedure for the compressor",
  "What are the failure modes for pressure sensors?",
  "List maintenance tasks for turbines",
];

function SourceCard({ source }) {
  return (
    <div className="source-card">
      <div className="source-meta">
        <span className="source-tag">📄 {source.source}</span>
        <span style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>Page {source.page}</span>
        <span className="source-score">Score: {source.score}</span>
      </div>
      <div className="source-excerpt">{source.excerpt}...</div>
    </div>
  );
}

function GraphPanel({ context }) {
  const hasData =
    context?.sensors?.length ||
    context?.failures?.length ||
    context?.procedures?.length;

  return (
    <div className="graph-panel">
      <div className="graph-panel-title">
        <span>🔗</span> Knowledge Graph Context (Neo4j)
      </div>
      {hasData ? (
        <>
          {context.equipment?.length > 0 && (
            <div style={{ marginBottom: "8px" }}>
              <div style={{ fontSize: "0.7rem", color: "var(--text-muted)", marginBottom: "4px" }}>EQUIPMENT</div>
              <div className="graph-items">
                {context.equipment.map((e, i) => <span key={i} className="graph-tag">⚙️ {e}</span>)}
              </div>
            </div>
          )}
          {context.sensors?.length > 0 && (
            <div style={{ marginBottom: "8px" }}>
              <div style={{ fontSize: "0.7rem", color: "var(--text-muted)", marginBottom: "4px" }}>SENSORS</div>
              <div className="graph-items">
                {context.sensors.map((s, i) => <span key={i} className="graph-tag">📡 {s.name}</span>)}
              </div>
            </div>
          )}
          {context.failures?.length > 0 && (
            <div style={{ marginBottom: "8px" }}>
              <div style={{ fontSize: "0.7rem", color: "var(--text-muted)", marginBottom: "4px" }}>FAILURE MODES</div>
              <div className="graph-items">
                {context.failures.map((f, i) => <span key={i} className="graph-tag">⚠️ {f.name}</span>)}
              </div>
            </div>
          )}
          {context.procedures?.length > 0 && (
            <div style={{ marginBottom: "8px" }}>
              <div style={{ fontSize: "0.7rem", color: "var(--text-muted)", marginBottom: "4px" }}>PROCEDURES</div>
              <div className="graph-items">
                {context.procedures.map((p, i) => <span key={i} className="graph-tag">📋 {p.name}</span>)}
              </div>
            </div>
          )}
        </>
      ) : (
        <div className="graph-empty">No graph entities found for this query.</div>
      )}
    </div>
  );
}

function AssistantMessage({ msg }) {
  const [showSources, setShowSources] = useState(false);

  return (
    <div className="message assistant">
      <div className="bubble">
        <div className="answer-text">{msg.answer}</div>
        {msg.graph_context && <GraphPanel context={msg.graph_context} />}
      </div>
      {msg.sources?.length > 0 && (
        <div className="sources" style={{ width: "100%", maxWidth: "100%" }}>
          <div className="sources-header" onClick={() => setShowSources(v => !v)}>
            <span>📚</span>
            <span>Sources ({msg.sources.length})</span>
            <span style={{ marginLeft: "auto" }}>{showSources ? "▲" : "▼"}</span>
          </div>
          {showSources && (
            <div className="sources-body">
              {msg.sources.map((s, i) => <SourceCard key={i} source={s} />)}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function App() {
  const [currentView, setCurrentView] = useState("chat");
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
      const data = await queryAPI(q, 5);
      setMessages(prev => [
        ...prev,
        { role: "assistant", answer: data.answer, sources: data.sources, graph_context: data.graph_context }
      ]);
    } catch (err) {
      setMessages(prev => [
        ...prev,
        { role: "assistant", answer: `❌ Error: ${err.message}. Please check that the backend is running.`, sources: [], graph_context: null }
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
        <span style={{ fontSize: "0.75rem", color: "var(--text-muted)", marginLeft: "12px" }}>
          RAG + Graph AI · Module 1
        </span>
        <div className="header-badge">
          <div className={`status-dot ${apiStatus}`} />
          <span className="status-label">API {apiStatus}</span>
        </div>
      </header>

      {/* Sidebar */}
      <aside className="sidebar">
        <div className="sidebar-section">
          <div className="sidebar-title">Upload Documents</div>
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
            {uploadLoading ? "Uploading..." : "Upload & Save"}
          </button>
        </div>

        <div style={{ padding: "12px 16px 4px", }}>
          <div className="sidebar-title">Knowledge Base ({uploads.length} files)</div>
        </div>
        <div style={{ padding: "0 16px 12px" }}>
          <button className="nav-btn" style={{ width: "100%", justifyContent: "center" }} onClick={() => setCurrentView("kb")}>
            📊 View Knowledge Graph
          </button>
        </div>
        <div className="file-list">
          {uploads.length === 0 && (
            <div style={{ fontSize: "0.78rem", color: "var(--text-muted)", textAlign: "center", marginTop: "12px" }}>
              No files uploaded yet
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
              <div className="welcome-icon">🧠</div>
              <h2>Industrial Knowledge AI</h2>
              <p>
                Ask anything about your industrial documents — equipment failures, maintenance procedures, operating specifications, or safety protocols.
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
                Searching knowledge base...
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        <div className="input-area">
          <div className="input-row">
            <textarea
              className="input-box"
              placeholder="Ask about equipment, procedures, failure modes, maintenance tasks..."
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
          <div className="input-hint">Press Enter to send · Shift+Enter for new line</div>
        </div>
      </main>

      {toast && <div className={`toast ${toast.type}`}>{toast.msg}</div>}
    </div>
  );
}
