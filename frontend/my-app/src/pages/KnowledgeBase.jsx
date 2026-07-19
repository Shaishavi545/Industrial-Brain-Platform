import React, { useState, useEffect, useRef } from 'react';
import ForceGraph2D from 'react-force-graph-2d';

const API_BASE = "http://localhost:8000";

export default function KnowledgeBase({ onBack }) {
  const [stats, setStats] = useState({ documents: 0, entities: 0, relationships: 0, chunks: 0 });
  const [graphData, setGraphData] = useState({ nodes: [], links: [] });
  const [documents, setDocuments] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [toast, setToast] = useState(null);
  const fileInputRef = useRef(null);
  const containerRef = useRef(null);
  const [dimensions, setDimensions] = useState({ width: 0, height: 400 });

  useEffect(() => {
    fetchStats();
    fetchGraph();
    fetchDocuments();
    
    // Auto-resize graph to container
    const updateDimensions = () => {
      if (containerRef.current) {
        setDimensions({
          width: containerRef.current.clientWidth,
          height: 500
        });
      }
    };
    
    window.addEventListener('resize', updateDimensions);
    // Initial size
    setTimeout(updateDimensions, 100);
    
    return () => window.removeEventListener('resize', updateDimensions);
  }, []);

  const fetchStats = async () => {
    try {
      const res = await fetch(`${API_BASE}/knowledge/stats`);
      if (res.ok) setStats(await res.json());
    } catch (err) {
      console.error(err);
    }
  };

  const fetchGraph = async () => {
    try {
      const res = await fetch(`${API_BASE}/knowledge/graph`);
      if (res.ok) setGraphData(await res.json());
    } catch (err) {
      console.error(err);
    }
  };

  const fetchDocuments = async () => {
    try {
      const res = await fetch(`${API_BASE}/knowledge/documents`);
      if (res.ok) {
        const data = await res.json();
        setDocuments(data.documents || []);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const showToast = (msg, type = "success") => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 3000);
  };

  const handleUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploading(true);
    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch(`${API_BASE}/knowledge/upload`, {
        method: "POST",
        body: formData,
      });

      if (!res.ok) throw new Error(`Upload failed: ${res.statusText}`);

      const result = await res.json();
      showToast(`✅ ${result.filename} uploaded and indexed!`);
      
      // Refresh data
      fetchStats();
      fetchGraph();
      fetchDocuments();
    } catch (err) {
      showToast(`❌ ${err.message}`, "error");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const getNodeColor = (node) => {
    switch (node.label) {
      case 'Equipment': return '#3b82f6';
      case 'FailureMode': return '#ef4444';
      case 'Procedure': return '#10b981';
      case 'Instrument': return '#8b5cf6';
      default: return '#f59e0b';
    }
  };

  return (
    <div className="kb-page">
      <header className="header">
        <div className="header-logo" style={{ cursor: 'pointer' }} onClick={onBack}>
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <polygon points="12 2 22 8.5 22 15.5 12 22 2 15.5 2 8.5 12 2" />
            <line x1="12" y1="2" x2="12" y2="22" />
            <line x1="2" y1="8.5" x2="22" y2="8.5" />
            <line x1="2" y1="15.5" x2="22" y2="15.5" />
          </svg>
          Industrial Knowledge Base
        </div>
        
        <div style={{ marginLeft: "auto", display: 'flex', gap: '12px' }}>
          <button className="nav-btn" onClick={onBack}>← Back to Chat</button>
          <button className="upload-btn-main" onClick={() => fileInputRef.current?.click()} disabled={uploading}>
            {uploading ? "Indexing..." : "Upload Document"}
          </button>
          <input type="file" ref={fileInputRef} onChange={handleUpload} style={{ display: 'none' }} accept=".pdf,.docx" />
        </div>
      </header>

      <main className="kb-main">
        {/* Top Stats Card */}
        <div className="stats-row">
          <div className="stat-card">
            <div className="stat-label">Total Documents</div>
            <div className="stat-value">{stats.documents}</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Extracted Entities</div>
            <div className="stat-value">{stats.entities}</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Relationships</div>
            <div className="stat-value">{stats.relationships}</div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Vector Chunks</div>
            <div className="stat-value">{stats.chunks}</div>
          </div>
        </div>

        {/* Middle Interactive Knowledge Graph */}
        <div className="graph-container">
          <div className="graph-header">Interactive Knowledge Graph</div>
          <div ref={containerRef} style={{ height: "500px", background: "var(--surface)", borderRadius: "var(--radius-sm)", border: "1px solid var(--border)", overflow: "hidden" }}>
             {graphData.nodes.length > 0 ? (
                <ForceGraph2D
                  width={dimensions.width}
                  height={dimensions.height}
                  graphData={graphData}
                  nodeAutoColorBy="label"
                  nodeCanvasObject={(node, ctx, globalScale) => {
                    const label = node.name;
                    const fontSize = 14/globalScale;
                    ctx.font = `${fontSize}px Sans-Serif`;
                    const textWidth = ctx.measureText(label).width;
                    const bckgDimensions = [textWidth, fontSize].map(n => n + fontSize * 0.2);
                    
                    ctx.fillStyle = 'rgba(22, 27, 34, 0.9)'; // Dark bg for label
                    ctx.fillRect(node.x - bckgDimensions[0] / 2, node.y - bckgDimensions[1] / 2, ...bckgDimensions);
                    
                    ctx.textAlign = 'center';
                    ctx.textBaseline = 'middle';
                    ctx.fillStyle = getNodeColor(node);
                    ctx.fillText(label, node.x, node.y);
                    
                    node.__bckgDimensions = bckgDimensions;
                  }}
                  nodePointerAreaPaint={(node, color, ctx) => {
                    ctx.fillStyle = color;
                    const bckgDimensions = node.__bckgDimensions;
                    bckgDimensions && ctx.fillRect(node.x - bckgDimensions[0] / 2, node.y - bckgDimensions[1] / 2, ...bckgDimensions);
                  }}
                  linkColor={() => 'rgba(255,255,255,0.15)'}
                  linkDirectionalArrowLength={3.5}
                  linkDirectionalArrowRelPos={1}
                />
             ) : (
                 <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%', color: 'var(--text-muted)' }}>
                     No graph data available. Upload a document to start extracting entities.
                 </div>
             )}
          </div>
        </div>

        {/* Bottom Uploaded Documents Table */}
        <div className="documents-container">
          <div className="graph-header">Uploaded Documents</div>
          <table className="docs-table">
            <thead>
              <tr>
                <th>Filename</th>
                <th>Size (KB)</th>
              </tr>
            </thead>
            <tbody>
              {documents.length > 0 ? documents.map((doc, i) => (
                <tr key={i}>
                  <td>{doc.filename}</td>
                  <td>{doc.size_kb}</td>
                </tr>
              )) : (
                <tr>
                  <td colSpan="2" style={{ textAlign: "center", color: "var(--text-muted)" }}>No documents found</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </main>
      
      {toast && <div className={`toast ${toast.type}`}>{toast.msg}</div>}
    </div>
  );
}
