from fastapi import APIRouter, UploadFile, File, HTTPException, Request
import os
import shutil
from .service import KnowledgeBaseService

router = APIRouter(prefix="/knowledge", tags=["Knowledge Base"])

UPLOAD_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../uploads"))
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/upload")
async def upload_document(request: Request, file: UploadFile = File(...)):
    """Upload new document and update Knowledge Base incrementally."""
    allowed_types = ["application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"]
    if file.content_type not in allowed_types and not file.filename.endswith((".pdf", ".docx")):
        raise HTTPException(status_code=400, detail="Only PDF and DOCX files are accepted.")

    save_path = os.path.join(UPLOAD_DIR, file.filename)
    with open(save_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    try:
        service = KnowledgeBaseService(
            embedder=request.app.state.embedder,
            vector_db=request.app.state.vector_db,
            graph_store=request.app.state.graph_store
        )
        result = service.process_new_document(file.filename)
        return {
            "status": "success",
            "filename": file.filename,
            "message": "File uploaded and indexed successfully.",
            "details": result
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/documents")
def get_documents():
    """Return all indexed documents."""
    files = []
    if os.path.exists(UPLOAD_DIR):
        for fname in os.listdir(UPLOAD_DIR):
            fpath = os.path.join(UPLOAD_DIR, fname)
            files.append({
                "filename": fname,
                "size_kb": round(os.path.getsize(fpath) / 1024, 1),
            })
    return {"documents": files}

@router.get("/stats")
def get_stats(request: Request):
    """Return total documents, entities, relationships and chunks."""
    service = KnowledgeBaseService(
        embedder=request.app.state.embedder,
        vector_db=request.app.state.vector_db,
        graph_store=request.app.state.graph_store
    )
    return service.get_stats()

@router.get("/graph")
def get_graph(request: Request):
    """Return Neo4j nodes and relationships as JSON for frontend visualization."""
    service = KnowledgeBaseService(
        embedder=request.app.state.embedder,
        vector_db=request.app.state.vector_db,
        graph_store=request.app.state.graph_store
    )
    return service.get_graph_data()
