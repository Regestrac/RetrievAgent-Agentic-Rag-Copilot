from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException, Header
from pydantic import BaseModel, Field
from src.retrievagent_agentic_rag_copilot.core.config import get_settings
from src.retrievagent_agentic_rag_copilot.rag.workflow import ask
from src.retrievagent_agentic_rag_copilot.rag.vectorstore import add_documents
from src.retrievagent_agentic_rag_copilot.services.ingestion import (
    load_file,
    chunk_document,
    SUPPORTED,
)
from src.retrievagent_agentic_rag_copilot.services.audit import write_audit

router = APIRouter(prefix="/api")
settings = get_settings()


class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=3000)


@router.get("/health")
def health():
    """Report that the API is up, and which chat provider and model it uses."""
    model = (
        settings.openrouter_model
        if settings.llm_provider.lower() == "openrouter"
        else settings.openai_model
    )
    return {
        "status": "ok",
        "service": settings.app_name,
        "llm_provider": settings.llm_provider,
        "llm_model": model,
    }


@router.post("/chat")
def chat(payload: ChatRequest):
    try:
        result = ask(payload.question)
        write_audit(payload.question, result["source_used"], result.get("trace", []))

        return {
            "answer": result["answer"],
            "source_used": result["source_used"],
            "trace": result.get("trace", []),
            "citations": result.get("citations", []),
            "rewritten_query": result.get("current_query", payload.question),
        }

    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/ingest")
async def ingest(file: UploadFile = File(...), x_admin_key: str = Header(default="")):
    if x_admin_key != settings.admin_api_key:
        raise HTTPException(status_code=401, detail="Invalid admin key")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in SUPPORTED:
        raise HTTPException(
            status_code=400, detail=f"Supported: {', '.join(sorted(SUPPORTED))}"
        )
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    dest = upload_dir / Path(file.filename).name
    dest.write_bytes(await file.read())
    docs = load_file(dest)
    chunks = chunk_document(docs)
    ids = add_documents(chunks)
    return {
        "message": "Document indexed",
        "file": dest.name,
        "chunks": len(chunks),
        "ids_created": len(ids),
    }
