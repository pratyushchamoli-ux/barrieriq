"""PDF & manifest ingestion into ChromaDB (`data/chroma/`, architecture.md §6.1–§6.4).

Usage:
    python -m app.rag.ingest
"""
from __future__ import annotations

import hashlib
import json
import logging
import pathlib
import re
from typing import Any

from app.rag.models import ChunkRecord, IngestionSummary
from app.rag.store import COLLECTION_NAME, REPO_ROOT, open_collection, resolve_chroma_dir

log = logging.getLogger("app.rag.ingest")

DEFAULT_MANIFEST = REPO_ROOT / "data" / "sources" / "manifest.json"

_DOC_TITLES: dict[str, str] = {
    "Linde_MAPAX_Brochure_EN.pdf": "Linde MAPAX Modified Atmosphere Packaging Guide",
    "FAO_Food_Packaging_Manual.pdf": "FAO Manual on Food Packaging for Small & Medium Enterprises",
    "Food_Packaging_Technology.pdf": "Food Packaging Technology (Coles, McDowell & Kirwan)",
    "FSSAI_Packaging_Regulations_2018.pdf": "FSSAI Food Safety and Standards (Packaging) Regulations, 2018",
    "CIRCULABILITY_Pocas_2023.pdf": "CIRCULABILITY Food Protection, Shelf-Life & Barrier Properties (Poças 2023)",
    "VT_FST-485.pdf": "Virginia Tech FST-485 Water Activity and pH in Food Safety",
    "KState_pH_chart.pdf": "Kansas State University Food pH Reference Chart",
    "Toray_Barrialox_TDS.pdf": "Toray Barrialox Barrier Film Technical Datasheet",
    "Cosmo_BOPP_1714717362.pdf": "Cosmo Films BOPP Packaging Film Technical Datasheet",
    "Cosmo_BOPP_89931184255.pdf": "Cosmo Films Heat-Sealable BOPP Film Technical Datasheet",
}

_MATERIAL_PATTERNS: dict[str, re.Pattern[str]] = {
    "mat_pe": re.compile(r"\b(?:LDPE|LLDPE|HDPE|polyethylene|\bPE\b)\b", re.I),
    "mat_pp": re.compile(r"\b(?:CPP|RCPP|polypropylene|\bPP\b)\b", re.I),
    "mat_bopp": re.compile(r"\b(?:BOPP|OPP|oriented\s+polypropylene)\b", re.I),
    "mat_pet": re.compile(r"\b(?:APET|CPET|RPET|polyester|polyethylene\s+terephthalate|\bPET\b)\b", re.I),
    "mat_metpet": re.compile(r"\b(?:MetPET|metallised|metallized)\b", re.I),
    "mat_alox": re.compile(r"\b(?:Barrialox|AlOx|SiOx|ceramic\s+coat|oxide\s+coat)\b", re.I),
    "mat_pvdc": re.compile(r"\b(?:PVDC|PVdC|Saran|vinylidene)\b", re.I),
    "mat_evoh": re.compile(r"\b(?:EVOH|EVAL|ethylene\s+vinyl\s+alcohol)\b", re.I),
    "mat_pa": re.compile(r"\b(?:OPA|BOPA|ONY|nylon|polyamide|\bPA\b)\b", re.I),
    "mat_al": re.compile(r"\b(?:aluminium\s+foil|aluminum\s+foil|foil\s+laminate|aseptic\s+carton)\b", re.I),
    "mat_board": re.compile(r"\b(?:paperboard|carton|Tetra|aseptic\s+brick)\b", re.I),
}

_TOPIC_PATTERNS: dict[str, re.Pattern[str]] = {
    "topic_map": re.compile(
        r"\b(?:MAP|MAPAX|modified\s+atmosphere|gas\s+mixture|gas\s+flush|nitrogen|carbon\s+dioxide|"
        r"100%\s*N|O2|CO2|N2|vacuum\s+pack|equilibrium\s+modified)\b",
        re.I,
    ),
    "topic_barrier": re.compile(
        r"\b(?:OTR|WVTR|MVTR|oxygen\s+transmission|water\s+vapou?r\s+transmission|permeab|barrier)\b",
        re.I,
    ),
    "topic_regulation": re.compile(
        r"\b(?:FSSAI|21\s*CFR|Food\s+Safety\s+and\s+Standards|Schedule\s+[I|V]|migration\s+limit|"
        r"food\s+contact|IS\s+\d{4}|compliant|regulation)\b",
        re.I,
    ),
    "topic_safety": re.compile(
        r"\b(?:botulinum|anaerobic|pathogen|water\s+activity|\ba_?w\b|low[- ]acid|pH\s*[<>]|"
        r"aseptic|UHT|sterili[sz]|cold\s+chain|Clostridium)\b",
        re.I,
    ),
    "topic_respiration": re.compile(
        r"\b(?:respirat|transpirat|produce|spinach|lettuce|fruit|vegetable|microperforat|breathab)\b",
        re.I,
    ),
    "topic_shelf_life": re.compile(
        r"\b(?:shelf[- ]life|rancid|crispness|spoilage|staling|oxidation)\b",
        re.I,
    ),
}

_PAGE_NUMBER_RE = re.compile(r"^\s*(?:Page\s+\d+\s+of\s+\d+|\d{1,4})\s*$", re.I)
_CLAUSE_SPLIT_RE = re.compile(
    r"\n(?=(?:SCHEDULE\s+[IVX]+|Schedule\s+[IVX]+|CHAPTER\s+[IVX]+|"
    r"\d+\.\s+[A-Z][A-Za-z ,()-]{3,}|\(\d+\)\s+[A-Z]))"
)
_HEADING_LINE_RE = re.compile(
    r"^(?:(?:Chapter|CHAPTER|Section|SECTION|Schedule|SCHEDULE|Table|TABLE)\s+[\w.-]+[:.\s].{0,90}|"
    r"\d+(?:\.\d+){0,2}\s+[A-Z][A-Za-z0-9 ,/&()-]{3,85}|"
    r"[A-Z][A-Za-z0-9 ,/&()-]{4,70})$"
)


def _slugify_filename(source_file: str) -> str:
    stem = pathlib.Path(source_file).stem.lower()
    return re.sub(r"[^a-z0-9]+", "_", stem).strip("_")[:36]


def _clean_page_text(raw: str) -> str:
    txt = raw.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    # Rejoin hyphenated words broken across lines
    txt = re.sub(r"([A-Za-z])-\n([a-z])", r"\1\2", txt)
    lines: list[str] = []
    for line in txt.split("\n"):
        s = re.sub(r"[ \t\f\v]+", " ", line).strip()
        if _PAGE_NUMBER_RE.match(s):
            continue
        lines.append(s)
    joined = "\n".join(lines)
    joined = re.sub(r"\n{3,}", "\n\n", joined).strip()
    return joined


def _extract_page_text_ordered(page: Any) -> str:
    """Extract text blocks in top-to-bottom, left-to-right reading order."""
    blocks = page.get_text("blocks")
    text_blocks = [
        (round(b[1] / 6.0) * 6.0, b[0], str(b[4]).strip())
        for b in blocks
        if len(b) >= 7 and b[6] == 0 and str(b[4]).strip()
    ]
    if not text_blocks:
        return ""
    text_blocks.sort(key=lambda t: (t[0], t[1]))
    return _clean_page_text("\n\n".join(t[2] for t in text_blocks))


def _detect_heading(page_text: str, fallback: str) -> str:
    for line in page_text.split("\n")[:10]:
        s = line.strip()
        if not s or len(s) < 5 or len(s) > 95:
            continue
        if s.endswith(".") and not s.lower().startswith("table"):
            continue
        # Must contain letters and not be mostly digits/symbols
        alpha = sum(ch.isalpha() for ch in s)
        if alpha >= 4 and _HEADING_LINE_RE.match(s):
            return s
    return fallback


def _detect_jurisdiction(source_file: str, doc_type: str, text: str) -> str:
    has_fssai = ("fssai" in source_file.lower()) or bool(
        re.search(r"\b(?:FSSAI|Food\s+Safety\s+and\s+Standards|IS\s+10146|IS\s+10142|IS\s+10151)\b", text, re.I)
    )
    has_fda = bool(re.search(r"\b(?:21\s*CFR|\bFDA\b|Code\s+of\s+Federal\s+Regulations)\b", text))
    if has_fssai and has_fda:
        return "BOTH"
    if has_fssai:
        return "FSSAI"
    if has_fda:
        return "FDA"
    return "none"


def _detect_tags(doc_type: str, text: str) -> dict[str, bool]:
    tags: dict[str, bool] = {}
    for k, pat in _MATERIAL_PATTERNS.items():
        tags[k] = bool(pat.search(text))
    for k, pat in _TOPIC_PATTERNS.items():
        tags[k] = bool(pat.search(text))
    if doc_type == "pdf_regulation":
        tags["topic_regulation"] = True
    elif doc_type == "pdf_map":
        tags["topic_map"] = True
    elif doc_type in ("tds_pdf", "pdf_barrier_req"):
        tags["topic_barrier"] = True
    elif doc_type in ("pdf_aw_ph", "pdf_ph"):
        tags["topic_safety"] = True
    return tags


def _split_words_with_overlap(text: str, target_words: int, overlap_words: int) -> list[str]:
    words = text.split()
    if len(words) <= target_words:
        return [text.strip()]
    step = max(1, target_words - overlap_words)
    out: list[str] = []
    start = 0
    while start < len(words):
        piece = " ".join(words[start : start + target_words]).strip()
        if piece:
            out.append(piece)
        if start + target_words >= len(words):
            break
        start += step
    return out


def chunk_page_text(
    page_text: str,
    *,
    doc_type: str = "pdf_prose",
    target_words: int = 230,
    overlap_words: int = 40,
) -> list[str]:
    """Split cleaned single-page text into overlapping semantic/clause chunks (§6.3)."""
    cleaned = _clean_page_text(page_text)
    if len(cleaned) < 25:
        return []

    if doc_type == "tds_pdf" and len(cleaned.split()) <= target_words + 60:
        return [cleaned]

    if doc_type == "pdf_regulation":
        raw_units = [u.strip() for u in _CLAUSE_SPLIT_RE.split(cleaned) if u.strip()]
    else:
        raw_units = [u.strip() for u in cleaned.split("\n\n") if u.strip()]

    chunks: list[str] = []
    buf: list[str] = []
    buf_words = 0

    def flush() -> None:
        nonlocal buf, buf_words
        if not buf:
            return
        merged = "\n\n".join(buf).strip()
        for sub in _split_words_with_overlap(merged, target_words, overlap_words):
            if len(sub) >= 20:
                chunks.append(sub)
        # Carry tail overlap into next buffer when splitting mid-page
        tail_words = merged.split()[-overlap_words:] if overlap_words > 0 else []
        buf = [" ".join(tail_words)] if tail_words else []
        buf_words = len(tail_words)

    for unit in raw_units:
        u_words = len(unit.split())
        if buf_words > 0 and buf_words + u_words > target_words:
            flush()
        buf.append(unit)
        buf_words += u_words

    if buf and not (len(chunks) > 0 and len(buf) == 1):
        merged = "\n\n".join(buf).strip()
        for sub in _split_words_with_overlap(merged, target_words, overlap_words):
            if len(sub) >= 20 and (not chunks or sub != chunks[-1]):
                chunks.append(sub)
    return chunks


def build_chunk_record(
    *,
    source_file: str,
    page_number: int,
    chunk_index: int,
    doc_type: str,
    title: str,
    body_text: str,
) -> ChunkRecord:
    """Validate and construct a `ChunkRecord` with deterministic `chunk_id`."""
    if not source_file or not source_file.strip():
        raise ValueError("Chunk rejected: missing source_file")
    if not isinstance(page_number, int) or page_number < 1:
        raise ValueError(f"Chunk rejected: invalid page_number={page_number!r}")
    body = body_text.strip()
    if not body:
        raise ValueError("Chunk rejected: empty text")

    doc_title = _DOC_TITLES.get(source_file, pathlib.Path(source_file).stem.replace("_", " "))
    sec = title.strip() or doc_title
    header = f"[{doc_title} — {sec}]" if sec != doc_title else f"[{doc_title}]"
    full_text = f"{header}\n{body}" if not body.startswith("[") else body

    digest = hashlib.sha1(
        f"{source_file}|{page_number}|{chunk_index}|{body}".encode("utf-8")
    ).hexdigest()[:10]
    slug = _slugify_filename(source_file)
    chunk_id = f"{slug}_p{page_number:03d}_c{chunk_index:02d}_{digest}"

    jurisdiction = _detect_jurisdiction(source_file, doc_type, full_text)
    tags = _detect_tags(doc_type, full_text)
    return ChunkRecord(
        chunk_id=chunk_id,
        text=full_text,
        source_file=source_file.strip(),
        page_number=page_number,
        doc_type=doc_type.strip(),
        title=sec,
        jurisdiction=jurisdiction,  # type: ignore[arg-type]
        tags=tags,
    )


def extract_chunks_from_pdf(
    pdf_path: pathlib.Path,
    *,
    source_file: str,
    doc_type: str,
    target_words: int = 230,
    overlap_words: int = 40,
) -> list[ChunkRecord]:
    """Extract page-by-page validated chunks from a single PDF."""
    import pymupdf

    doc_title = _DOC_TITLES.get(source_file, pdf_path.stem.replace("_", " "))
    records: list[ChunkRecord] = []
    rolling_heading = doc_title

    with pymupdf.open(pdf_path) as doc:
        for page_idx in range(len(doc)):
            page_num = page_idx + 1  # 1-indexed
            page_text = _extract_page_text_ordered(doc[page_idx])
            if len(page_text) < 25:
                continue
            rolling_heading = _detect_heading(page_text, rolling_heading)
            pieces = chunk_page_text(
                page_text,
                doc_type=doc_type,
                target_words=target_words,
                overlap_words=overlap_words,
            )
            for c_idx, piece in enumerate(pieces):
                records.append(
                    build_chunk_record(
                        source_file=source_file,
                        page_number=page_num,
                        chunk_index=c_idx,
                        doc_type=doc_type,
                        title=rolling_heading,
                        body_text=piece,
                    )
                )
    return records


def ingest_manifest(
    *,
    manifest_path: pathlib.Path = DEFAULT_MANIFEST,
    chroma_path: str | pathlib.Path | None = None,
    collection_name: str = COLLECTION_NAME,
    only_files: set[str] | None = None,
    batch_size: int = 128,
) -> IngestionSummary:
    """Read `manifest.json`, extract & validate PDF chunks, and idempotently upsert into ChromaDB."""
    with open(manifest_path, encoding="utf-8") as f:
        entries: list[dict[str, Any]] = json.load(f)

    persist_target = resolve_chroma_dir(chroma_path)
    _, collection = open_collection(
        persist_target, create_if_missing=True, collection_name=collection_name,
    )
    assert collection is not None

    per_source: dict[str, int] = {}
    skipped: dict[str, str] = {}
    all_chunks: list[ChunkRecord] = []

    for entry in entries:
        fname = str(entry.get("filename", "")).strip()
        rel_path = str(entry.get("local_path", "")).strip()
        status = str(entry.get("status", "")).strip()
        doc_type = str(entry.get("doc_type", "pdf")).strip()

        if not rel_path.lower().endswith(".pdf") or not rel_path.startswith("data/sources/"):
            continue
        if only_files is not None and fname not in only_files:
            continue
        if status != "ok":
            skipped[fname] = f"manifest status={status}"
            continue

        pdf_path = (REPO_ROOT / rel_path).resolve()
        if not pdf_path.exists():
            skipped[fname] = "file missing on disk"
            continue

        chunks = extract_chunks_from_pdf(pdf_path, source_file=fname, doc_type=doc_type)
        if not chunks:
            skipped[fname] = "no extractable text (vector-outlined or image-only PDF)"
            per_source[fname] = 0
            continue

        per_source[fname] = len(chunks)
        all_chunks.extend(chunks)

        # Prune any stale IDs from previous chunking versions for this source_file
        existing = collection.get(where={"source_file": fname}, include=[])
        existing_ids = set(existing.get("ids") or [])
        new_ids = {c.chunk_id for c in chunks}
        stale = list(existing_ids - new_ids)
        if stale:
            collection.delete(ids=stale)

    for start in range(0, len(all_chunks), batch_size):
        batch = all_chunks[start : start + batch_size]
        collection.upsert(
            ids=[c.chunk_id for c in batch],
            documents=[c.text for c in batch],
            metadatas=[c.to_chroma_metadata() for c in batch],
        )

    return IngestionSummary(
        collection_name=collection_name,
        persist_dir=str(persist_target),
        total_chunks=collection.count(),
        per_source=per_source,
        skipped_sources=skipped,
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    summary = ingest_manifest()
    print(json.dumps(summary.model_dump(), indent=2))
