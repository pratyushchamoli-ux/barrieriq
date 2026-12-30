"""Phase 4 RAG package: PDF ingestion & grounded citation retrieval."""
from app.rag.ingest import DEFAULT_MANIFEST, build_chunk_record, chunk_page_text, extract_chunks_from_pdf, ingest_manifest
from app.rag.models import ChunkRecord, Citation, CitationTopic, IngestionSummary
from app.rag.retriever import build_retrieval_queries, retrieve_citations
from app.rag.store import COLLECTION_NAME, DEFAULT_CHROMA_DIR, open_collection, resolve_chroma_dir

__all__ = [
    "COLLECTION_NAME",
    "ChunkRecord",
    "Citation",
    "CitationTopic",
    "DEFAULT_CHROMA_DIR",
    "DEFAULT_MANIFEST",
    "IngestionSummary",
    "build_chunk_record",
    "build_retrieval_queries",
    "chunk_page_text",
    "extract_chunks_from_pdf",
    "ingest_manifest",
    "open_collection",
    "resolve_chroma_dir",
    "retrieve_citations",
]
