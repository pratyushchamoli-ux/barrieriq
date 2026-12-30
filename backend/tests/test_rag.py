"""Phase 4 RAG tests: chunking, metadata validation, idempotent ingestion, and grounded retrieval."""
from __future__ import annotations

import pathlib

import pytest

from app.db.repositories import load_catalog_from_csv
from app.engine import EngineRequest, run_engine
from app.rag import (
    DEFAULT_CHROMA_DIR,
    build_chunk_record,
    chunk_page_text,
    ingest_manifest,
    open_collection,
    retrieve_citations,
)


@pytest.fixture(scope="module")
def csv_catalog():
    return load_catalog_from_csv()


@pytest.fixture(scope="module")
def chroma_collection():
    _, col = open_collection(DEFAULT_CHROMA_DIR, create_if_missing=False)
    assert col is not None, "Expected built Chroma index in data/chroma/ (run python -m app.rag.ingest)"
    return col


# ---------------------------------------------------------------- chunking & metadata validation
def test_chunk_record_rejects_missing_provenance_or_empty_text():
    with pytest.raises(ValueError):
        build_chunk_record(
            source_file="", page_number=1, chunk_index=0, doc_type="pdf_map", title="T", body_text="Valid text here."
        )
    with pytest.raises(ValueError):
        build_chunk_record(
            source_file="doc.pdf", page_number=0, chunk_index=0, doc_type="pdf_map", title="T", body_text="Valid text."
        )
    with pytest.raises(ValueError):
        build_chunk_record(
            source_file="doc.pdf", page_number=1, chunk_index=0, doc_type="pdf_map", title="T", body_text="   \n  "
        )


def test_chunk_page_text_overlap_and_determinism():
    para1 = " ".join([f"barrier_word_{i}" for i in range(160)])
    para2 = " ".join([f"nitrogen_word_{i}" for i in range(160)])
    chunks = chunk_page_text(f"{para1}\n\n{para2}", doc_type="pdf_book", target_words=180, overlap_words=35)
    assert len(chunks) >= 2
    # Tail words of chunk 0 overlap into chunk 1
    c0_words = set(chunks[0].split()[-35:])
    c1_words = set(chunks[1].split()[:45])
    assert len(c0_words & c1_words) >= 20

    r1 = build_chunk_record(
        source_file="Linde_MAPAX_Brochure_EN.pdf", page_number=55, chunk_index=0,
        doc_type="pdf_map", title="Dry foods", body_text=chunks[0],
    )
    r2 = build_chunk_record(
        source_file="Linde_MAPAX_Brochure_EN.pdf", page_number=55, chunk_index=0,
        doc_type="pdf_map", title="Dry foods", body_text=chunks[0],
    )
    assert r1.chunk_id == r2.chunk_id


def test_indexed_corpus_every_chunk_has_complete_valid_metadata(chroma_collection):
    total = chroma_collection.count()
    assert total >= 1000
    dump = chroma_collection.get(include=["documents", "metadatas"])
    ids = dump["ids"]
    docs = dump["documents"]
    metas = dump["metadatas"]
    assert len(ids) == len(docs) == len(metas) == total
    assert len(set(ids)) == total

    sources_seen: set[str] = set()
    for cid, doc, meta in zip(ids, docs, metas):
        assert doc and doc.strip(), f"Empty document for {cid}"
        sf = meta.get("source_file")
        pnum = meta.get("page_number")
        dtype = meta.get("doc_type")
        title = meta.get("title")
        assert isinstance(sf, str) and sf.endswith(".pdf"), f"Bad source_file on {cid}: {sf!r}"
        assert isinstance(pnum, int) and pnum >= 1, f"Bad page_number on {cid}: {pnum!r}"
        assert isinstance(dtype, str) and dtype.strip()
        assert isinstance(title, str) and title.strip()
        sources_seen.add(sf)

    expected_pdfs = {
        "Linde_MAPAX_Brochure_EN.pdf",
        "FAO_Food_Packaging_Manual.pdf",
        "Food_Packaging_Technology.pdf",
        "FSSAI_Packaging_Regulations_2018.pdf",
        "CIRCULABILITY_Pocas_2023.pdf",
        "VT_FST-485.pdf",
        "KState_pH_chart.pdf",
        "Toray_Barrialox_TDS.pdf",
        "Cosmo_BOPP_1714717362.pdf",
    }
    assert expected_pdfs <= sources_seen


# ---------------------------------------------------------------- idempotency
def test_ingestion_idempotency_on_temp_chroma(tmp_path: pathlib.Path):
    subset = {"VT_FST-485.pdf", "Toray_Barrialox_TDS.pdf"}
    chroma_dir = tmp_path / "chroma_idem"

    s1 = ingest_manifest(chroma_path=chroma_dir, only_files=subset)
    assert s1.total_chunks > 0

    _, col1 = open_collection(chroma_dir, create_if_missing=False)
    ids1 = set(col1.get(include=[])["ids"])

    s2 = ingest_manifest(chroma_path=chroma_dir, only_files=subset)
    _, col2 = open_collection(chroma_dir, create_if_missing=False)
    ids2 = set(col2.get(include=[])["ids"])

    assert s2.total_chunks == s1.total_chunks == len(ids1)
    assert ids1 == ids2


# ---------------------------------------------------------------- retrieval relevance smoke tests
def test_retrieve_potato_chips_n2_flush_and_barrier(csv_catalog, chroma_collection):
    res = run_engine(EngineRequest(commodity_slug="potato-chips"), csv_catalog)
    citations = retrieve_citations(res, chroma_collection)
    assert 3 <= len(citations) <= 10
    assert len({c.chunk_id for c in citations}) == len(citations)

    topics = {c.topic for c in citations}
    sources = {c.source_file for c in citations}
    combined_text = " ".join(c.excerpt.lower() for c in citations)

    assert "map_atmosphere" in topics and "material_barrier" in topics
    assert sources & {"Linde_MAPAX_Brochure_EN.pdf", "Food_Packaging_Technology.pdf", "FAO_Food_Packaging_Manual.pdf"}
    assert any(kw in combined_text for kw in ("nitrogen", "n2", "n₂", "modified atmosphere", "barrier", "moisture"))


def test_retrieve_baby_spinach_breathable_produce_respiration(csv_catalog, chroma_collection):
    res = run_engine(EngineRequest(commodity_slug="baby-spinach"), csv_catalog)
    citations = retrieve_citations(res, chroma_collection)
    assert len(citations) >= 3

    resp_hits = [c for c in citations if c.topic == "respiration_produce"]
    assert resp_hits, "Expected respiration_produce citations for baby-spinach"
    resp_text = " ".join(c.excerpt.lower() for c in resp_hits)
    assert any(kw in resp_text for kw in ("respirat", "vegetable", "produce", "anaerob", "permeab"))


def test_retrieve_fssai_regulatory_compliance_strict_jurisdiction(csv_catalog, chroma_collection):
    res = run_engine(EngineRequest(commodity_slug="potato-chips", jurisdiction="FSSAI"), csv_catalog)
    citations = retrieve_citations(res, chroma_collection)
    reg_hits = [c for c in citations if c.topic == "regulation"]
    assert reg_hits, "Expected FSSAI regulatory citations"
    assert any(c.source_file == "FSSAI_Packaging_Regulations_2018.pdf" for c in reg_hits)


def test_retrieve_whole_milk_uht_includes_food_safety_and_carton(csv_catalog, chroma_collection):
    res = run_engine(EngineRequest(commodity_slug="whole-milk-uht"), csv_catalog)
    citations = retrieve_citations(res, chroma_collection)
    topics = {c.topic for c in citations}
    assert "food_safety" in topics and "map_atmosphere" in topics
    combined = " ".join(c.excerpt.lower() for c in citations)
    assert any(kw in combined for kw in ("botulinum", "spores", "aseptic", "carton", "liquid"))


def test_retriever_graceful_degradation_when_unindexed(csv_catalog, tmp_path: pathlib.Path):
    res = run_engine(EngineRequest(commodity_slug="potato-chips"), csv_catalog)
    _, col = open_collection(tmp_path / "does_not_exist", create_if_missing=False)
    assert col is None
    assert retrieve_citations(res, col) == []
