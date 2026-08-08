import time
import os
import json

# Directory for debug logs (created if missing)
DEBUG_LOG_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../debug"))
if not os.path.isdir(DEBUG_LOG_DIR):
    os.makedirs(DEBUG_LOG_DIR, exist_ok=True)
import sqlite3
from datetime import datetime
from database import get_db_connection


def _log_retrieval(test_id: str, source: str, results: list) -> None:
    """Append a JSON line to the retrieval debug log.
    Args:
        test_id: Identifier of the benchmark test case.
        source: "vector" or "bm25" indicating which engine produced the results.
        results: List of result dicts (payload + score).
    """
    log_path = os.path.join(DEBUG_LOG_DIR, "retrieval_log.jsonl")
    entry = {
        "test_id": test_id,
        "source": source,
        "timestamp": time.time(),
        "results": results,
    }
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
def search_manuals_and_graph(app_state, query: str, equipment_name: str = "") -> dict:
    """
    Searches industrial manuals using Hybrid Vector+BM25+Reranker RAG and Neo4j Knowledge Graph.
    """
    try:
        embedder = app_state.embedder
        vector_db = app_state.vector_db
        bm25 = app_state.bm25
        reranker = app_state.reranker
        graph_store = app_state.graph_store
    except AttributeError:
        pass

    try:
        # 1. Vector Search (fallback if Qdrant locked)
        vector_results = []
        if getattr(app_state, "vector_db", None):
            try:
                query_vector = embedder.embed(query)
                vector_results = vector_db.search(query_vector, limit=10)
            except Exception as ve:
                print(f"[SEARCH WARN] Vector DB error: {ve}. Falling back to BM25 only.")
                vector_results = []
        # Log vector retrieval
        _log_retrieval(item["id"] if 'item' in locals() else 'unknown', "vector", vector_results)

        # 2. BM25 Search
        bm25_results = []
        try:
            bm25_results = bm25.search(query, top_k=10)
        except Exception as be:
            print(f"[SEARCH WARN] BM25 error: {be}")
            bm25_results = []
        # Log BM25 retrieval
        _log_retrieval(item["id"] if 'item' in locals() else 'unknown', "bm25", bm25_results)

        # 3. Fuse & Rerank (only if we have any results)
        fused = []
        if vector_results or bm25_results:
            from rrf import ReciprocalRankFusion
            rrf = ReciprocalRankFusion()
            fused = rrf.fuse([vector_results, bm25_results], top_k=10)
            reranked = reranker.rerank(query, fused, top_k=5)
        else:
            reranked = []

        # Format manuals excerpts
        manual_results = []
        for item in reranked:
            payload = item.get("payload", {})
            manual_results.append({
                "source": payload.get("source", "Manual"),
                "page": payload.get("page", 1),
                "score": round(item.get("score", 0), 4),
                "excerpt": payload.get("chunk", "")[:400]
            })

        # 4. Neo4j Graph Retrieval
        graph_data = {"sensors": [], "failures": [], "procedures": []}
        search_target = equipment_name if equipment_name else query
        
        # Simple extraction
        equip_list = [eq for eq in ["Compressor", "Pump", "Turbine", "Valve", "Sensor"] if eq.lower() in search_target.lower()]
        if not equip_list and equipment_name:
            equip_list = [equipment_name]

        for eq in equip_list:
            graph_data["sensors"].extend(graph_store.get_sensors_for_equipment(eq))
            graph_data["failures"].extend(graph_store.get_failures_for_equipment(eq))
            graph_data["procedures"].extend(graph_store.get_procedures_for_equipment(eq))

        return {
            "status": "success",
            "manuals_retrieved": manual_results,
            "knowledge_graph": graph_data
        }
    except Exception as e:
        return {"status": "error", "message": f"Failed to search manuals and graph: {str(e)}"}


def get_maintenance_status(asset_id: str = "", status_filter: str = "") -> dict:
    """
    Fetches equipment health, due maintenance dates, and overdue items from database.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        query = "SELECT * FROM assets WHERE 1=1"
        params = []

        if asset_id:
            query += " AND (id LIKE ? OR name LIKE ?)"
            params.extend([f"%{asset_id}%", f"%{asset_id}%"])
        if status_filter:
            query += " AND status LIKE ?"
            params.append(f"%{status_filter}%")

        cursor.execute(query, params)
        assets = [dict(row) for row in cursor.fetchall()]

        # Also get pending reminders
        cursor.execute("SELECT * FROM reminders WHERE status='pending'")
        reminders = [dict(row) for row in cursor.fetchall()]

        conn.close()
        return {
            "status": "success",
            "assets": assets,
            "pending_reminders": reminders
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


def manage_tickets(action: str, ticket_id: str = "", asset_id: str = "", title: str = "", description: str = "", priority: str = "medium", status: str = "open", assigned_to: str = "Unassigned") -> dict:
    """
    Manages work order tickets: 'list', 'create', or 'update'.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        if action == "list":
            query = "SELECT t.*, a.name as asset_name FROM tickets t LEFT JOIN assets a ON t.asset_id = a.id"
            cursor.execute(query)
            tickets = [dict(row) for row in cursor.fetchall()]
            conn.close()
            return {"status": "success", "tickets": tickets}

        elif action == "create":
            if not asset_id or not title:
                conn.close()
                return {"status": "error", "message": "asset_id and title are required to create a ticket"}
            
            new_id = f"TICK-{int(datetime.now().timestamp() % 10000):04d}"
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
            cursor.execute(
                "INSERT INTO tickets (id, asset_id, title, description, priority, status, assigned_to, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (new_id, asset_id, title, description, priority, status, assigned_to, now_str)
            )
            conn.commit()
            conn.close()
            return {"status": "success", "message": f"Created ticket {new_id}", "ticket_id": new_id}

        elif action == "update":
            if not ticket_id:
                conn.close()
                return {"status": "error", "message": "ticket_id required for update"}
            
            updates = []
            params = []
            if status:
                updates.append("status = ?")
                params.append(status)
            if priority:
                updates.append("priority = ?")
                params.append(priority)
            if assigned_to:
                updates.append("assigned_to = ?")
                params.append(assigned_to)

            if not updates:
                conn.close()
                return {"status": "error", "message": "No fields to update"}

            params.append(ticket_id)
            cursor.execute(f"UPDATE tickets SET {', '.join(updates)} WHERE id = ?", params)
            conn.commit()
            conn.close()
            return {"status": "success", "message": f"Updated ticket {ticket_id}"}

        else:
            conn.close()
            return {"status": "error", "message": f"Unknown action: {action}"}

    except Exception as e:
        return {"status": "error", "message": str(e)}


def schedule_reminder(asset_id: str, title: str, description: str, due_date: str) -> dict:
    """
    Schedules a maintenance reminder or inspection alert in the database.
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        rem_id = f"REM-{int(datetime.now().timestamp() % 10000):04d}"
        cursor.execute(
            "INSERT INTO reminders (id, asset_id, title, description, due_date, status) VALUES (?, ?, ?, ?, ?, 'pending')",
            (rem_id, asset_id, title, description, due_date)
        )
        conn.commit()
        conn.close()
        return {"status": "success", "message": f"Scheduled reminder {rem_id} for asset {asset_id}", "reminder_id": rem_id}
    except Exception as e:
        return {"status": "error", "message": str(e)}


def generate_report(title: str, report_type: str, content: str) -> dict:
    """
    Generates and saves a maintenance report (e.g. shift handover, root cause, log summary).
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        rep_id = f"REP-{int(datetime.now().timestamp() % 10000):04d}"
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        cursor.execute(
            "INSERT INTO reports (id, title, report_type, content, created_at) VALUES (?, ?, ?, ?, ?)",
            (rep_id, title, report_type, content, now_str)
        )
        conn.commit()
        conn.close()
        return {"status": "success", "message": f"Generated report '{title}' ({rep_id})", "report_id": rep_id, "content": content}
    except Exception as e:
        return {"status": "error", "message": str(e)}


def analyze_telemetry_logs(log_text: str, severity_filter: str = "ALL") -> dict:
    """
    Segments diagnostic/telemetry log entries by timestamp & severity, extracting failure patterns.
    """
    lines = log_text.strip().split("\n")
    critical_entries = []
    warning_entries = []
    info_entries = []

    for line in lines:
        l_upper = line.upper()
        if "CRITICAL" in l_upper or "ERROR" in l_upper or "FATAL" in l_upper or "FAIL" in l_upper:
            critical_entries.append(line)
        elif "WARN" in l_upper or "ALERT" in l_upper or "TEMP HIGH" in l_upper:
            warning_entries.append(line)
        else:
            info_entries.append(line)

    summary = {
        "total_lines": len(lines),
        "critical_count": len(critical_entries),
        "warning_count": len(warning_entries),
        "info_count": len(info_entries),
        "critical_highlights": critical_entries[:5],
        "warning_highlights": warning_entries[:5]
    }
    return {"status": "success", "segmentation": summary}
