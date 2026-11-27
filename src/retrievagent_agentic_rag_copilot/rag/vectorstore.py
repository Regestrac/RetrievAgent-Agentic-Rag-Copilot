import time
from typing import Iterable

from openai import OpenAI
from pinecone import Pinecone, ServerlessSpec
from langchain_core.embeddings import Embeddings
from langchain_openai import OpenAIEmbeddings
from langchain_pinecone import PineconeVectorStore
from src.retrievagent_agentic_rag_copilot.core.config import get_settings

settings = get_settings()

_embeddings = None
_vectorstore = None

EMBEDDING_DIMENSIONS = {
    "text-embedding-3-small": 1536,
    "text-embedding-3-large": 3072,
    "text-embedding-ada-002": 1536,
    "all-minilm-16-v2": 384,
    "nvidia/nemotron-3.5-embed-1b:free": 1536,
    "nvidia/nemotron-3.5-embed-8b:free": 3072,
}


def get_embedding_model_name() -> str:
    """Return the embedding model for the configured provider.

    With OpenRouter, ``EMBEDDING_SIZE`` picks the small or the large model.
    """
    provider = (settings.embedding_provider or "openrouter").strip().lower()
    if provider == "openrouter":
        if (settings.embedding_size or "small").strip().lower() == "large":
            return settings.openrouter_embedding_model_large
        return settings.openrouter_embedding_model
    return settings.embedding_model


def get_embedding_dimension(model_name: str | None = None) -> int:
    """Return the vector size that the embedding model makes."""
    name = (model_name or get_embedding_model_name() or "").strip()
    if not name:
        raise RuntimeError("Embedding model is not configured")

    normalized = name.lower()
    if normalized in EMBEDDING_DIMENSIONS:
        return EMBEDDING_DIMENSIONS[normalized]
    if "text-embedding-3-small" in normalized:
        return 1536
    if "text-embedding-3-large" in normalized:
        return 3072
    if "text-embedding-ada-002" in normalized:
        return 1536
    if "all-minilm" in normalized:
        return 384
    if "nemotron-3.5-embed-1b" in normalized:
        return 1536
    if "nemotron-3.5-embed-8b" in normalized:
        return 3072

    raise ValueError(
        f"Unsupported embedding model '{name}' for Pinecone. "
        "Add the matching dimension to EMBEDDING_DIMENSIONS."
    )


class OpenRouterEmbeddings(Embeddings):
    """Embedding client for the OpenRouter API.

    OpenRouter serves an OpenAI-compatible embeddings endpoint, so this uses
    the OpenAI SDK with the OpenRouter base URL and batches the input texts.
    """

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str | None = None,
        batch_size: int = 64,
    ) -> None:
        if not api_key:
            raise RuntimeError("OPENROUTER_API_KEY is missing")
        self.model = model
        self.batch_size = batch_size
        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url or settings.openrouter_base_url,
        )

    def _embed(self, texts: list[str]) -> list[list[float]]:
        """Send the texts in batches and return one vector for each text."""
        cleaned = [t.replace("\n", " ") or " " for t in texts]
        vectors: list[list[float]] = []
        for start in range(0, len(cleaned), self.batch_size):
            batch = cleaned[start : start + self.batch_size]
            dimentions = get_embedding_dimension()
            response = self.client.embeddings.create(
                model=self.model, input=batch, dimensions=dimentions
            )
            rows = sorted(response.data, key=lambda d: d.index)
            vectors.extend(row.embedding for row in rows)
        return vectors

    def embed_documents(self, texts: Iterable[str]) -> list[list[float]]:
        """Embed a list of documents."""
        return self._embed(list(texts))

    def embed_query(self, text: str) -> list[float]:
        """Embed one search query."""
        return self._embed([text])[0]


def get_embeddings():
    """Return one shared embedding client for the configured provider."""
    global _embeddings
    if _embeddings is None:
        provider = (settings.embedding_provider or "openrouter").strip().lower()
        name = get_embedding_model_name()

        if provider == "openrouter":
            _embeddings = OpenRouterEmbeddings(
                api_key=settings.openrouter_api_key,
                model=name,
            )
        elif provider == "openai":
            if not settings.openai_api_key:
                raise RuntimeError("OPENAI_API_KEY is missing")
            _embeddings = OpenAIEmbeddings(
                model=name,
                api_key=settings.openai_api_key,
            )
        else:
            raise RuntimeError(
                f"Unknown EMBEDDING_PROVIDER '{settings.embedding_provider}'. "
                "Use 'openrouter' or 'openai'."
            )
    return _embeddings


def ensure_index():
    if not settings.pinecone_api_key:
        raise RuntimeError("PINECONE_API_KEY is missing")

    desired_dimension = get_embedding_dimension()
    pc = Pinecone(api_key=settings.pinecone_api_key)
    names = [x["name"] for x in pc.list_indexes()]

    if settings.pinecone_index_name in names:
        index_info = pc.describe_index(settings.pinecone_index_name)
        current_dimension = getattr(index_info, "dimension", None)
        if current_dimension is None and isinstance(index_info, dict):
            current_dimension = index_info.get("dimension")

        if current_dimension is not None and current_dimension != desired_dimension:
            pc.delete_index(name=settings.pinecone_index_name)
            while settings.pinecone_index_name in [
                x["name"] for x in pc.list_indexes()
            ]:
                time.sleep(1)

    if settings.pinecone_index_name not in [x["name"] for x in pc.list_indexes()]:
        pc.create_index(
            name=settings.pinecone_index_name,
            dimension=desired_dimension,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region="us-east-1"),
        )
        while not pc.describe_index(settings.pinecone_index_name).status["ready"]:
            time.sleep(1)

    return pc.Index(settings.pinecone_index_name)


def get_vectorstore():
    global _vectorstore
    if _vectorstore is None:
        index = ensure_index()
        _vectorstore = PineconeVectorStore(
            index=index,
            embedding=get_embeddings(),
            namespace=settings.pinecone_namespace,
        )
    return _vectorstore


def get_retriever():
    return get_vectorstore().as_retriever(search_kwargs={"k": settings.top_k})


def add_documents(chunks):
    store = get_vectorstore()
    return store.add_documents(chunks)
