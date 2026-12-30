"""ChromaDB persistent store & lightweight ONNX embedding wrapper (`data/chroma/`)."""
from __future__ import annotations

import logging
import pathlib
from functools import lru_cache
from typing import Any

log = logging.getLogger("app.rag")

REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
DEFAULT_CHROMA_DIR = REPO_ROOT / "data" / "chroma"
COLLECTION_NAME = "packaging_knowledge_v1"


def resolve_chroma_dir(chroma_path: str | pathlib.Path | None = None) -> pathlib.Path:
    if chroma_path is None:
        return DEFAULT_CHROMA_DIR
    p = pathlib.Path(chroma_path)
    return p if p.is_absolute() else (REPO_ROOT / p).resolve()


@lru_cache(maxsize=1)
def get_embedding_function() -> Any:
    """Singleton ONNX `all-MiniLM-L6-v2` embedding function (no PyTorch dependency)."""
    from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

    return ONNXMiniLM_L6_V2()


def warmup_embedding_function(collection: Any | None = None) -> None:
    """Run a single lightweight dummy embedding at startup to initialize ONNX Runtime."""
    ef = getattr(collection, "_embedding_function", None) if collection is not None else None
    if ef is None:
        ef = get_embedding_function()
    ef(["packaging barrier warmup"])


def open_collection(
    chroma_path: str | pathlib.Path | None = None,
    *,
    create_if_missing: bool = False,
    collection_name: str = COLLECTION_NAME,
    embedding_function: Any | None = None,
) -> tuple[Any | None, Any | None]:
    """Return `(client, collection)`.

    When `create_if_missing=False` (read path), returns `(None, None)` cleanly if the
    Chroma directory or collection has not been built yet, or if the collection is empty.
    """
    import chromadb

    target = resolve_chroma_dir(chroma_path)
    if not create_if_missing:
        if not target.exists() or not any(target.iterdir()):
            log.warning("Chroma index directory %s not found or empty; citations disabled", target)
            return None, None

    target.mkdir(parents=True, exist_ok=True)
    ef = embedding_function if embedding_function is not None else get_embedding_function()
    client = chromadb.PersistentClient(path=str(target))

    if create_if_missing:
        col = client.get_or_create_collection(
            name=collection_name,
            embedding_function=ef,
            metadata={"hnsw:space": "cosine"},
        )
        return client, col

    existing = {c.name if hasattr(c, "name") else str(c) for c in client.list_collections()}
    if collection_name not in existing:
        log.warning("Chroma collection %r not found in %s; citations disabled", collection_name, target)
        return client, None

    col = client.get_collection(name=collection_name, embedding_function=ef)
    if col.count() == 0:
        log.warning("Chroma collection %r in %s is empty; citations disabled", collection_name, target)
        return client, None
    return client, col
