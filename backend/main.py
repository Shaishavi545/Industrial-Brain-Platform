import os
import sys
import json

from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from dotenv import load_dotenv
from google import genai
from google.genai import types
import shutil

load_dotenv()

# --- Path setup so we can import extraction_codes ---
EXTRACTION_DIR = os.path.join(os.path.dirname(__file__), "../backend/copilot/extraction_codes")
sys.path.insert(0, os.path.abspath(EXTRACTION_DIR))

from embedding import EmbeddingModel
from vector_store import VectorStore
from bm25 import BM25Retriever
from rrf import ReciprocalRankFusion
from reranker import Reranker
from graph_store import GraphStore, GeminiEntityExtractor

import database
from agent import AgenticOrchestrator
import tools

# ----------------------------------------------------------------
# Config & Database Initialization
# ----------------------------------------------------------------
STORAGE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../storage"))
CHUNKS_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "../chunks.json"))
UPLOAD_DIR  = os.path.abspath(os.path.join(os.path.dirname(__file__), "../uploads"))
os.makedirs(UPLOAD_DIR, exist_ok=True)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
NEO4J_URI      = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER     = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password")

# Initialize SQLite tables & seed data
database.init_db()

# ----------------------------------------------------------------
# Gemini Setup
# ----------------------------------------------------------------
if GEMINI_API_KEY:
    gemini_client = genai.Client(api_key=GEMINI_API_KEY)
else:
    gemini_client = None

agent_orchestrator = AgenticOrchestrator(gemini_client)

# ----------------------------------------------------------------
# RAG Components (loaded once at startup)
# ----------------------------------------------------------------
print("[STARTUP] Loading models...")
embedder = EmbeddingModel()
vector_db = VectorStore(
    vector_size=embedder.dimension,
    path=os.path.join(STORAGE_DIR, "qdrant")
)
bm25 = BM25Retriever(index_path=os.path.join(STORAGE_DIR, "bm25"))
bm25.load()
reranker = Reranker()
graph_store = GraphStore(uri=NEO4J_URI, user=NEO4J_USER, password=NEO4J_PASSWORD)
print("[STARTUP] All models loaded.")

# ----------------------------------------------------------------
# FastAPI App
# ----------------------------------------------------------------
from knowledge_base.router import router as knowledge_router

app = FastAPI(title="Industrial Brain Platform API", version="2.0.0")

app.state.embedder = embedder
app.state.vector_db = vector_db
app.state.bm25 = bm25
app.state.reranker = reranker
app.state.graph_store = graph_store

app.include_router(knowledge_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class QueryRequest(BaseModel):
    query: str
    top_k: int = 5

class AgentRequest(BaseModel):
    query: str
    max_turns: int = 5

class TicketCreateRequest(BaseModel):
    asset_id: str
    title: str
    description: Optional[str] = ""
    priority: Optional[str] = "medium"
    status: Optional[str] = "open"
    assigned_to: Optional[str] = "Unassigned"

class TicketUpdateRequest(BaseModel):
    status: Optional[str] = None
    priority: Optional[str] = None
    assigned_to: Optional[str] = None

# ----------------------------------------------------------------
# Base Endpoints
# ----------------------------------------------------------------
@app.get("/")
def root():
    return {"message": "Industrial Brain Platform API (Agentic Orchestrator)", "status": "running"}

@app.get("/health")
def health():
    return {"status": "healthy", "gemini": bool(GEMINI_API_KEY)}

# ----------------------------------------------------------------
# Agentic Endpoint
# ----------------------------------------------------------------
@app.post("/agent/chat")
def agent_chat_endpoint(request: AgentRequest):
    """
    Executes the Agentic Orchestration loop:
    1. Evaluates user query
    2. Autonomously selects & executes tools (Search Manuals, Check Maintenance, Manage Tickets, Schedule Reminders, Generate Reports)
    3. Synthesizes a structured response with complete execution trace
    """
    result = agent_orchestrator.run(
        user_query=request.query,
        app_state=app.state,
        max_turns=request.max_turns
    )
    return {
        "query": request.query,
        "answer": result["answer"],
        "tool_traces": result["tool_traces"],
        "status": result["status"]
    }

# ----------------------------------------------------------------
# Dashboard & Tool APIs for Frontend UI
# ----------------------------------------------------------------
@app.get("/api/assets")
def get_assets():
    res = tools.get_maintenance_status()
    return res.get("assets", [])

@app.get("/api/tickets")
def get_tickets():
    res = tools.manage_tickets(action="list")
    return res.get("tickets", [])

@app.post("/api/tickets")
def create_ticket(ticket: TicketCreateRequest):
    res = tools.manage_tickets(
        action="create",
        asset_id=ticket.asset_id,
        title=ticket.title,
        description=ticket.description,
        priority=ticket.priority,
        status=ticket.status,
        assigned_to=ticket.assigned_to
    )
    return res

@app.put("/api/tickets/{ticket_id}")
def update_ticket(ticket_id: str, ticket: TicketUpdateRequest):
    res = tools.manage_tickets(
        action="update",
        ticket_id=ticket_id,
        priority=ticket.priority,
        status=ticket.status,
        assigned_to=ticket.assigned_to
    )
    return res

@app.get("/api/reminders")
def get_reminders():
    res = tools.get_maintenance_status()
    return res.get("pending_reminders", [])

@app.get("/api/reports")
def get_reports():
    conn = database.get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM reports ORDER BY created_at DESC")
    reports = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return reports
