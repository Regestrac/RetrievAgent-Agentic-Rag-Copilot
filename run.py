from src.retrievagent_agentic_rag_copilot.services.ingestion import (
    load_file,
    chunk_document,
)
from pathlib import Path
from src.retrievagent_agentic_rag_copilot.rag.vectorstore import add_documents

docs = load_file(Path("data/sample_kb/company_it_handbook.md"))

chunks = chunk_document(docs)

add_documents(chunks)
