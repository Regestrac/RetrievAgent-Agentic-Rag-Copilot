from pathlib import Path
from src.retrievagent_agentic_rag_copilot.core.config import get_settings
from src.retrievagent_agentic_rag_copilot.services.ingestion import (
    load_file,
    chunk_document,
)
from src.retrievagent_agentic_rag_copilot.rag.vectorstore import add_documents

settings = get_settings()

folder = Path(settings.sample_kb_dir)
files = [p for p in folder.iterdir() if p.is_file()]

all_docs = []

for path in files:
    all_docs.extend(load_file(path))

chunks = chunk_document(all_docs)
ids = add_documents(chunks)
print(
    f"Indexed {len(files)} files -> {len(chunks)} chunks -> {len(ids)} Pinecone vectors"
)
