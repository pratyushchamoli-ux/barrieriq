"""Grounded multi-aspect citation retriever driven by `EngineResult` (architecture.md §6.5).

Embeds all generated aspect queries in a single batched ONNX pass and groups ChromaDB
HNSW queries sharing the same `where` filter.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

from app.engine.models import EngineResult
from app.rag.models import Citation, CitationTopic
from app.rag.store import get_embedding_function

log = logging.getLogger("app.rag.retriever")

MAX_EXCERPT_CHARS = 520

_POLYMER_EXPANSIONS: dict[str, str] = {
    "BOPP": "BOPP oriented polypropylene",
    "OPP": "OPP oriented polypropylene",
    "CPP": "CPP cast polypropylene",
    "RCPP": "retort cast polypropylene",
    "PP": "polypropylene",
    "LDPE": "LDPE low density polyethylene",
    "HDPE": "HDPE high density polyethylene",
    "PET": "PET polyester polyethylene terephthalate",
    "APET": "APET amorphous polyester",
    "MetPET": "metallised PET metallized polyester barrier",
    "Barrialox-AlOx-PET": "Barrialox AlOx aluminum oxide coated PET high barrier",
    "PVDC": "PVDC polyvinylidene chloride barrier",
    "OPA": "OPA oriented polyamide nylon",
    "ONY": "oriented nylon polyamide",
    "Al": "aluminium foil laminate",
    "BOARD": "paperboard liquid packaging carton",
}

_TOPIC_CAPS: dict[CitationTopic, int] = {
    "map_atmosphere": 3,
    "respiration_produce": 3,
    "material_barrier": 3,
    "food_safety": 2,
    "regulation": 2,
    "shelf_life_compatibility": 3,
}


@dataclass(frozen=True)
class QuerySpec:
    topic: CitationTopic
    query_text: str
    where: dict[str, Any] | None
    allow_relax: bool = True


def _strip_context_header(doc_text: str) -> str:
    txt = doc_text.strip()
    if txt.startswith("[") and "]\n" in txt:
        txt = txt.split("]\n", 1)[1].strip()
    return txt


def _trim_excerpt(text: str, max_chars: int = MAX_EXCERPT_CHARS) -> str:
    collapsed = " ".join(text.split())
    if len(collapsed) <= max_chars:
        return collapsed
    cut = collapsed[: max_chars - 1].rsplit(" ", 1)[0]
    return f"{cut}…"


def _format_gas_phrase(o2: float | None, co2: float | None, n2: float | None) -> str:
    parts: list[str] = []
    if o2 is not None and o2 > 0:
        parts.append(f"{o2:g}% O2 oxygen")
    if co2 is not None and co2 > 0:
        parts.append(f"{co2:g}% CO2 carbon dioxide")
    if n2 is not None and n2 > 0:
        parts.append(f"{n2:g}% N2 nitrogen")
    return " ".join(parts)


def _expand_materials(layers: list[Any]) -> str:
    seen: list[str] = []
    for lyr in layers:
        mat = str(lyr.material)
        exp = _POLYMER_EXPANSIONS.get(mat, mat)
        if exp not in seen:
            seen.append(exp)
    return " ".join(seen)


def build_retrieval_queries(result: EngineResult) -> list[QuerySpec]:
    """Construct targeted queries directly from deterministic `EngineResult` (§6.5)."""
    p = result.effective_profile
    rec = result.recommendation
    specs: list[QuerySpec] = []

    food_terms = f"{p.name} {(p.category or '').replace('_', ' ')}".strip()
    materials = _expand_materials(rec.layers) if rec else ""
    format_words = rec.format_type.replace("_", " ") if rec else p.physical_state

    respires = (
        (p.respiration_rate is not None and p.respiration_rate > 0)
        or (p.req_otr_min is not None and p.req_otr_min > 0)
        or (rec is not None and rec.map.mode == "emap_breathable")
    )

    # 1. Atmosphere / MAP / produce respiration query
    if respires:
        gas = _format_gas_phrase(rec.map.o2_pct, rec.map.co2_pct, rec.map.n2_pct) if rec else ""
        specs.append(
            QuerySpec(
                topic="respiration_produce",
                query_text=(
                    f"{food_terms} fresh fruits vegetables leafy produce respiration rate "
                    f"equilibrium modified atmosphere breathable film oxygen carbon dioxide permeability {gas}"
                ).strip(),
                where={"topic_respiration": True},
            )
        )
    elif rec is not None and rec.map.mode == "map_gas_flush":
        gas = _format_gas_phrase(rec.map.o2_pct, rec.map.co2_pct, rec.map.n2_pct)
        dry_hint = "dried snacks crisps water vapour rancidity" if (p.water_activity is not None and p.water_activity < 0.6) else ""
        specs.append(
            QuerySpec(
                topic="map_atmosphere",
                query_text=(
                    f"Recommended gas mixtures {food_terms} {dry_hint} modified atmosphere packaging "
                    f"MAP {gas} typical shelf life"
                ).strip(),
                where={"topic_map": True},
            )
        )
    elif rec is not None and rec.map.mode == "aseptic":
        specs.append(
            QuerySpec(
                topic="map_atmosphere",
                query_text=(
                    f"{food_terms} UHT aseptic liquid packaging carton aluminium foil paperboard "
                    f"polyethylene ambient storage light oxygen barrier shelf life"
                ),
                where={"topic_safety": True},
            )
        )
    else:
        specs.append(
            QuerySpec(
                topic="shelf_life_compatibility",
                query_text=f"{food_terms} {p.storage_type} food packaging shelf life spoilage protection",
                where={"topic_shelf_life": True},
            )
        )

    # 2. Material & barrier query
    otr_desc = f"oxygen transmission rate OTR {p.req_otr_max:g}" if p.req_otr_max is not None else "oxygen transmission rate OTR"
    wvtr_desc = f"water vapour transmission rate WVTR {p.req_wvtr_max:g}" if p.req_wvtr_max is not None else "water vapour transmission rate WVTR"
    specs.append(
        QuerySpec(
            topic="material_barrier",
            query_text=(
                f"{materials} {format_words} {food_terms} {otr_desc} {wvtr_desc} "
                f"barrier properties laminate film"
            ).strip(),
            where={"topic_barrier": True},
        )
    )

    # 3. Active food-safety flags query
    flag_names = {f.flag for f in result.safety_flags}
    if flag_names:
        safety_parts: list[str] = []
        if "LOW_ACID_AMBIENT" in flag_names:
            safety_parts.append(
                "low-acid food pH 4.6 water activity aw 0.85 ambient storage Clostridium botulinum UHT aseptic thermal sterilization"
            )
        if "ANAEROBIC_PATHOGEN_RISK" in flag_names:
            safety_parts.append(
                "psychrotrophic Clostridium botulinum chilled vacuum anoxic modified atmosphere water activity 0.94 pH 4.6"
            )
        if "COLD_CHAIN_BREAK" in flag_names:
            safety_parts.append("chilled refrigerated cold chain temperature abuse microbial growth shelf life")
        specs.append(
            QuerySpec(
                topic="food_safety",
                query_text=f"{food_terms} {' '.join(safety_parts)}",
                where={"topic_safety": True},
            )
        )

    # 4. Regulatory compliance query (never relax jurisdiction filter per §6.5)
    if p.jurisdiction in ("FSSAI", "FDA"):
        if p.jurisdiction == "FSSAI":
            q_reg = (
                f"plastic multi-layer food contact packaging material Schedule specific migration limit "
                f"polyethylene polypropylene polyester aluminium paperboard {format_words}"
            )
            where_reg: dict[str, Any] = {"jurisdiction": {"$in": ["FSSAI", "BOTH"]}}
        else:
            q_reg = f"21 CFR food contact polymers packaging regulation migration compliance {materials or format_words}"
            where_reg = {"jurisdiction": {"$in": ["FDA", "BOTH"]}}
        specs.append(
            QuerySpec(
                topic="regulation",
                query_text=q_reg,
                where=where_reg,
                allow_relax=False,
            )
        )

    return specs


def _parse_hits_row(
    ids_row: list[Any],
    docs_row: list[Any],
    metas_row: list[Any],
    dists_row: list[Any],
    topic: CitationTopic,
) -> list[Citation]:
    hits: list[Citation] = []
    for cid, doc, meta, dist in zip(ids_row, docs_row, metas_row, dists_row):
        if not meta or not doc:
            continue
        sf = str(meta.get("source_file", "")).strip()
        pnum = int(meta.get("page_number") or 0)
        if not sf or pnum < 1:
            continue
        body = _strip_context_header(str(doc))
        if not body or len(body) < 35:
            continue
        score = round(max(0.0, min(1.0, 1.0 - float(dist))), 4)
        hits.append(
            Citation(
                chunk_id=str(meta.get("chunk_id") or cid),
                source_file=sf,
                page_number=pnum,
                doc_type=str(meta.get("doc_type") or "pdf"),
                title=str(meta.get("title") or sf),
                excerpt=_trim_excerpt(body),
                relevance_score=score,
                topic=topic,
            )
        )
    return hits


def _where_key(where: dict[str, Any] | None) -> str:
    if where is None:
        return "__NONE__"
    return json.dumps(where, sort_keys=True)


def _execute_batched_queries(
    collection: Any,
    specs: list[QuerySpec],
    per_query_k: int,
) -> list[list[Citation]]:
    """Embed all `specs` in a single ONNX pass and batch Chroma queries by `where` filter."""
    if not specs:
        return []

    ef = getattr(collection, "_embedding_function", None) or get_embedding_function()
    all_embeddings = ef([s.query_text for s in specs])

    results_by_idx: list[list[Citation]] = [[] for _ in specs]

    # Group aspect indices sharing identical `where` filter (e.g., unfiltered or shared topic_safety)
    groups: dict[str, tuple[dict[str, Any] | None, list[int]]] = {}
    for idx, spec in enumerate(specs):
        wkey = _where_key(spec.where)
        if wkey not in groups:
            groups[wkey] = (spec.where, [idx])
        else:
            groups[wkey][1].append(idx)

    for where_filter, indices in groups.values():
        group_embs = [all_embeddings[i] for i in indices]
        kwargs: dict[str, Any] = {
            "query_embeddings": group_embs,
            "n_results": per_query_k,
            "include": ["documents", "metadatas", "distances"],
        }
        if where_filter is not None:
            kwargs["where"] = where_filter
        try:
            raw = collection.query(**kwargs)
            all_ids = raw.get("ids") or []
            all_docs = raw.get("documents") or []
            all_metas = raw.get("metadatas") or []
            all_dists = raw.get("distances") or []
            for pos, spec_idx in enumerate(indices):
                if pos < len(all_ids):
                    results_by_idx[spec_idx] = _parse_hits_row(
                        all_ids[pos],
                        all_docs[pos] if pos < len(all_docs) else [],
                        all_metas[pos] if pos < len(all_metas) else [],
                        all_dists[pos] if pos < len(all_dists) else [],
                        specs[spec_idx].topic,
                    )
        except Exception:  # noqa: BLE001
            for spec_idx in indices:
                results_by_idx[spec_idx] = []

    # §6.5 filter relaxation: batch all weak/empty relaxable specs in one unfiltered query using precomputed embeddings
    relax_indices = [
        idx
        for idx, spec in enumerate(specs)
        if spec.allow_relax
        and spec.where is not None
        and (not results_by_idx[idx] or results_by_idx[idx][0].relevance_score < 0.25)
    ]
    if relax_indices:
        relax_embs = [all_embeddings[i] for i in relax_indices]
        raw_unfiltered = collection.query(
            query_embeddings=relax_embs,
            n_results=per_query_k,
            include=["documents", "metadatas", "distances"],
        )
        u_ids = raw_unfiltered.get("ids") or []
        u_docs = raw_unfiltered.get("documents") or []
        u_metas = raw_unfiltered.get("metadatas") or []
        u_dists = raw_unfiltered.get("distances") or []
        for pos, spec_idx in enumerate(relax_indices):
            if pos >= len(u_ids):
                continue
            unfiltered_hits = _parse_hits_row(
                u_ids[pos],
                u_docs[pos] if pos < len(u_docs) else [],
                u_metas[pos] if pos < len(u_metas) else [],
                u_dists[pos] if pos < len(u_dists) else [],
                specs[spec_idx].topic,
            )
            by_id = {h.chunk_id: h for h in results_by_idx[spec_idx]}
            for u in unfiltered_hits:
                if u.chunk_id not in by_id:
                    by_id[u.chunk_id] = u
            results_by_idx[spec_idx] = sorted(by_id.values(), key=lambda c: (-c.relevance_score, c.chunk_id))

    return results_by_idx


def retrieve_citations(
    result: EngineResult,
    collection: Any | None,
    *,
    per_query_k: int = 8,
    max_total: int = 8,
    min_score: float = 0.15,
    raise_on_error: bool = False,
) -> list[Citation]:
    """Retrieve, deduplicate, and balance grounded citations across aspects (§6.5).

    Gracefully returns `[]` if `collection` is `None` or unavailable (unless `raise_on_error=True`).
    """
    if collection is None:
        log.warning("Vector store collection is unavailable; returning citations=[]")
        return []

    try:
        specs = build_retrieval_queries(result)
        raw_buckets = _execute_batched_queries(collection, specs, per_query_k)
        buckets = [[h for h in hits if h.relevance_score >= min_score] for hits in raw_buckets]
    except Exception as exc:  # noqa: BLE001
        if raise_on_error:
            raise
        log.warning("Citation retrieval failed (%s); returning citations=[]", type(exc).__name__)
        return []

    selected: list[Citation] = []
    seen_chunks: set[str] = set()
    page_counts: dict[tuple[str, int], int] = {}
    topic_counts: dict[CitationTopic, int] = {}

    def _try_add(c: Citation, *, enforce_topic_cap: bool = True) -> bool:
        if c.chunk_id in seen_chunks:
            return False
        if enforce_topic_cap and topic_counts.get(c.topic, 0) >= _TOPIC_CAPS.get(c.topic, 3):
            return False
        pk = (c.source_file, c.page_number)
        if page_counts.get(pk, 0) >= 2:
            return False
        seen_chunks.add(c.chunk_id)
        page_counts[pk] = page_counts.get(pk, 0) + 1
        topic_counts[c.topic] = topic_counts.get(c.topic, 0) + 1
        selected.append(c)
        return True

    # Round-robin across aspect buckets so MAP/respiration, barrier, safety, and regulation all appear
    max_rounds = max((len(b) for b in buckets), default=0)
    for rnd in range(max_rounds):
        if len(selected) >= max_total:
            break
        for hits in buckets:
            if len(selected) >= max_total:
                break
            for h in hits[rnd:]:
                if _try_add(h, enforce_topic_cap=True):
                    break

    # Backfill if still below max_total and candidates remain
    if len(selected) < max_total:
        remaining = sorted(
            (h for hits in buckets for h in hits if h.chunk_id not in seen_chunks),
            key=lambda c: (-c.relevance_score, c.chunk_id),
        )
        for h in remaining:
            if len(selected) >= max_total:
                break
            _try_add(h, enforce_topic_cap=False)

    selected.sort(key=lambda c: (-c.relevance_score, c.chunk_id))
    return selected
