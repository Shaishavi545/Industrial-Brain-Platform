# Industrial Brain Platform

Industrial Brain Platform is an AI-powered knowledge management platform for industrial documents. It enables users to upload technical PDFs, build a searchable knowledge base, and interact with the information using a RAG-based AI copilot.

## Features

- PDF document upload
- OCR and text extraction
- Automatic document chunking
- Vector embedding generation
- Knowledge graph generation using Neo4j
- Agentic AI Orchestrator (Autonomous tool execution)
- LLM Guardrails (Prompt injection, output sanitization, HITL gates)
- Hybrid RAG chatbot
- Knowledge Base dashboard
- Knowledge Graph visualization
- Automated LLM Evaluation Suite

---

## Agentic AI Workflow

The platform now features an autonomous Agentic AI Orchestrator powered by Gemini. The workflow includes:

1.  **Input Guardrails**: All user queries are structurally framed and checked for prompt injections, jailbreaks, and context flooding before processing.
2.  **Autonomous Orchestration**: The agent dynamically breaks down complex requests and executes real-time industrial tools (e.g., `search_manuals_and_graph`, `manage_tickets`, `analyze_telemetry_logs`).
3.  **Human-In-The-Loop (HITL)**: High-risk operations (such as creating/updating critical work orders) are flagged by safety gates and require explicit technician approval before execution.
4.  **Output Guardrails**: Agent responses are sanitized for sensitive data and evaluated for groundedness (verifying overlap with tool execution traces) to prevent hallucinations.
5.  **Automated Evals**: The system is benchmarked against a golden dataset to measure tool precision, injection catch rates, and latency.

---

## Architecture

```
                React Frontend
                      |
                FastAPI Backend
                      |
        -------------------------------
        |              |              |
        |              |              |
  Knowledge Base   AI Copilot   Knowledge Graph
        |              |              |
        |              |              |
     Qdrant       Gemini + RAG      Neo4j
```

---

## Tech Stack

### Frontend

- React

### Backend

- FastAPI
- Python

### AI

- Google Gemini
- Sentence Transformers
- BM25

### Database

- Qdrant
- Neo4j

---

## Setup

### 1. Clone the repository

```bash
git clone <repository-url>
cd Industrial-Brain-Platform
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate the environment.

Windows

```bash
.venv\Scripts\activate
```

Linux / macOS

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file inside the `backend` folder.

```env
GOOGLE_API_KEY=your_api_key

NEO4J_URI=bolt://localhost:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_password

QDRANT_URL=http://localhost:6333
```

### 5. Start Qdrant

```bash
docker run -p 6333:6333 qdrant/qdrant
```

### 6. Start Neo4j

Start the Neo4j database and ensure the Bolt server is running.

### 7. Run the backend

```bash
cd backend
uvicorn main:app --reload
```

### 8. Run the frontend

```bash
cd frontend
npm install
npm start
```