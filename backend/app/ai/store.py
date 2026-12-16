"""
Everything that touches the Chroma vector database lives here.

The store is created lazily (on first use) so that importing the app
does not need a Google API key — this keeps startup and tests simple.
"""
import random
from functools import lru_cache

from app.config import (
    CHROMA_DIR,
    EMBEDDING_DIMENSIONS,
    EMBEDDING_MODEL,
    GOOGLE_API_KEY,
)


@lru_cache(maxsize=1)
def get_vector_store():
    from langchain_chroma import Chroma
    from langchain_google_genai import GoogleGenerativeAIEmbeddings

    embeddings = GoogleGenerativeAIEmbeddings(
        model=EMBEDDING_MODEL,
        google_api_key=GOOGLE_API_KEY,
        vertexai=False,
        # Must match the vectors already saved in chroma_db (3072 numbers each).
        output_dimensionality=EMBEDDING_DIMENSIONS,
    )
    return Chroma(
        collection_name="documents",
        embedding_function=embeddings,
        persist_directory=str(CHROMA_DIR),
    )


def add_chunks(chunks, ids):
    get_vector_store().add_documents(documents=chunks, ids=ids)


def delete_chunks(ids):
    if ids:
        get_vector_store().delete(ids=ids)


def search(question, document_id, k=5):
    """Find the chunks of ONE document that best match the question."""
    retriever = get_vector_store().as_retriever(
        search_type="mmr",
        search_kwargs={"k": k, "fetch_k": k * 2, "filter": {"document_id": document_id}},
    )
    return retriever.invoke(question)


def get_document_chunks(document_id):
    """All chunks of a document, in reading order, as (text, metadata) pairs."""
    result = get_vector_store().get(
        where={"document_id": document_id},
        include=["documents", "metadatas"],
    )
    pairs = list(zip(result.get("documents") or [], result.get("metadatas") or []))
    pairs.sort(key=lambda p: (p[1].get("page", 0) or 0, p[1].get("start_index", 0) or 0))
    return pairs


def pick_text(pairs, max_chars=24000, shuffle=False):
    """
    Pick chunks so the total stays under max_chars (so big PDFs don't blow
    past the model's limit).
    shuffle=False -> evenly spread across the document (good for summaries)
    shuffle=True  -> a random selection (gives quizzes/flashcards variety)
    The chosen chunks are always returned in reading order.
    """
    if not pairs:
        return ""
    total = sum(len(text) for text, _ in pairs)
    if total <= max_chars:
        chosen = list(range(len(pairs)))
    else:
        avg = total / len(pairs)
        count = max(1, int(max_chars // avg))
        if shuffle:
            chosen = sorted(random.sample(range(len(pairs)), min(count, len(pairs))))
        else:
            step = len(pairs) / count
            chosen = sorted({int(i * step) for i in range(count)})
    parts = []
    for i in chosen:
        text, meta = pairs[i]
        page = meta.get("page")
        label = f"[Page {page + 1}]\n" if isinstance(page, int) else ""
        parts.append(label + text)
    return "\n\n".join(parts)
