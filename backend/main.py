import os
import sys
import json

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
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

# ----------------------------------------------------------------
# Config
# ----------------------------------------------------------------
STORAGE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../storage"))
CHUNKS_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "../chunks.json"))
UPLOAD_DIR  = os.path.abspath(os.path.join(os.path.dirname(__file__), "../uploads"))
os.makedirs(UPLOAD_DIR, exist_ok=True)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
NEO4J_URI      = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER     = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password")

# ----------------------------------------------------------------
# Gemini Setup
# ----------------------------------------------------------------
if GEMINI_API_KEY:
    gemini_client = genai.Client(api_key=GEMINI_API_KEY)
else:
    gemini_client = None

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

app = FastAPI(title="Industrial Brain Platform API", version="1.0.0")

app.state.embedder = embedder
app.state.vector_db = vector_db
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


# ----------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------
def extract_equipment_from_query(query: str) -> list[str]:
    """Simple keyword-based equipment extraction from query."""
    equipment_keywords = {
        "compressor": "Compressor",
        "pump": "Pump",
        "turbine": "Turbine",
        "valve": "Valve",
        "sensor": "Sensor",
    }
    found = []
    q_lower = query.lower()
    for kw, label in equipment_keywords.items():
        if kw in q_lower:
            found.append(label)
    return found


def build_gemini_prompt(query: str, chunks: list, graph_context: dict) -> str:
    """Build a structured prompt for Gemini with RAG + Graph context."""
    chunks_text = ""
    for i, c in enumerate(chunks, 1):
        payload = c["payload"]
        chunks_text += (
            f"\n[Source {i}: {payload.get('source', 'N/A')}, "
            f"Page {payload.get('page', 'N/A')}]\n"
            f"{payload.get('chunk', '')[:600]}\n"
        )

    graph_text = ""
    if graph_context.get("sensors"):
        graph_text += f"\n- Sensors: {', '.join(s['name'] for s in graph_context['sensors'])}"
    if graph_context.get("failures"):
        graph_text += f"\n- Known Failure Modes: {', '.join(f['name'] for f in graph_context['failures'])}"
    if graph_context.get("procedures"):
        graph_text += f"\n- Related Procedures: {', '.join(p['name'] for p in graph_context['procedures'])}"

    prompt = f"""You are an expert Industrial Knowledge AI assistant for heavy industry operations.
You have access to retrieved document chunks and a Knowledge Graph.

USER QUERY:
{query}

RETRIEVED DOCUMENT CONTEXT:
{chunks_text}

KNOWLEDGE GRAPH CONTEXT (Neo4j):
{graph_text if graph_text else "No graph entities found for this query."}

INSTRUCTIONS:
- Answer the user query precisely using the document context and graph context above.
- Cite source documents by their source name and page number.
- If graph context is available, use it to enrich your response.
- If you are unsure, say so clearly. Do not hallucinate.
- Keep the response concise, structured, and actionable for an industrial professional.

ANSWER:"""
    return prompt


# ----------------------------------------------------------------
# Endpoints
# ----------------------------------------------------------------
@app.get("/")
def root():
    return {"message": "Industrial Brain Platform API", "status": "running"}


@app.get("/health")
def health():
    return {"status": "healthy", "gemini": bool(GEMINI_API_KEY)}


@app.post("/query")
def query_endpoint(request: QueryRequest):
    """
    Full RAG + GraphRAG pipeline:
    1. Embed query
    2. Vector search (Qdrant)
    3. Lexical search (BM25)
    4. Fuse (RRF)
    5. Rerank (Cross-Encoder)
    6. Graph retrieval (Neo4j)
    7. Generate response (Gemini)
    """
    query = request.query
    top_k = request.top_k

    # 1 & 2: Embed + Vector Search
    query_vector = embedder.embed(query)
    vector_results = vector_db.search(query_vector, limit=20)

    # 3: BM25 Search
    bm25_results = bm25.search(query, top_k=20)

    # 4: RRF Fusion
    rrf = ReciprocalRankFusion()
    fused = rrf.fuse([vector_results, bm25_results], top_k=20)

    # 5: Rerank
    reranked = reranker.rerank(query, fused, top_k=top_k)

    # 6: Graph Retrieval
    extracted_equipment = extract_equipment_from_query(query)
    graph_context = {
        "equipment": extracted_equipment,
        "sensors": [],
        "failures": [],
        "procedures": [],
        "connections": [],
    }
    for eq in extracted_equipment:
        graph_context["sensors"].extend(graph_store.get_sensors_for_equipment(eq))
        graph_context["failures"].extend(graph_store.get_failures_for_equipment(eq))
        graph_context["procedures"].extend(graph_store.get_procedures_for_equipment(eq))
    graph_context["connections"] = graph_store.get_connected_equipment()

    # 7: Gemini Response
    ai_answer = None
    if gemini_client:
        prompt = build_gemini_prompt(query, reranked, graph_context)
        response = gemini_client.models.generate_content(
            model="gemini-3.5-flash",
            contents=prompt
        )
        ai_answer = response.text
    else:
        ai_answer = "Gemini API key not configured. Please set GEMINI_API_KEY in .env file."

    # Build source citations
    sources = []
    for chunk in reranked:
        payload = chunk["payload"]
        sources.append({
            "source": payload.get("source", ""),
            "page": payload.get("page", ""),
            "score": round(chunk["score"], 4),
            "excerpt": payload.get("chunk", "")[:300],
        })

    return {
        "query": query,
        "answer": ai_answer,
        "sources": sources,
        "graph_context": graph_context,
    }

