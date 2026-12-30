"""Deterministic engine orchestrator (architecture.md §5). Pure: no DB, network, or LLM."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from app.engine.config import load_rules
from app.engine.filters import run_filter_pipeline
from app.engine.hydrate import hydrate_profile
from app.engine.map_resolver import resolve_atmosphere_and_compatibility
from app.engine.models import Catalog, EngineRequest, EngineResult, PriorityWeights, SafetyFlag
from app.engine.safety import is_cold_chain_broken
from app.engine.scoring import score_and_rank_candidates, select_primary_and_alternatives
from app.engine.safety import evaluate_candidate_safety_flags
from app.engine.models import MapConfiguration, ShelfLifeResult


def _request_id(request: EngineRequest, rules: dict[str, Any]) -> str:
    payload = json.dumps(
        {"request": json.loads(request.model_dump_json()), "versions": rules["versions"]},
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def run_engine(
    request: EngineRequest,
    catalog: Catalog,
    rules: dict[str, Any] | None = None,
) -> EngineResult:
    if rules is None:
        rules = load_rules()
    request_id = _request_id(request, rules)
    versions = {k: str(v) for k, v in rules["versions"].items()}
    profile = hydrate_profile(request, catalog, rules)

    if (
        profile.req_otr_max is None
        and profile.req_otr_min is None
        and profile.req_wvtr_max is None
    ):
        return EngineResult(
            request_id=request_id,
            status="insufficient_data",
            versions=versions,
            effective_profile=profile,
            warnings=[
                "Insufficient data: no OTR/WVTR requirement is available (preset or derivable "
                "from sensitivities); provide req_otr_max / req_wvtr_max or sensitivity levels"
            ],
        )

    survivors, rejections, warnings = run_filter_pipeline(
        profile, catalog.structures, catalog.compatibility, rules,
    )
    cold_chain_broken = is_cold_chain_broken(profile, rules["safety_flags"])
    resolved, map_warnings = resolve_atmosphere_and_compatibility(
        profile, survivors, catalog.compatibility, cold_chain_broken,
    )
    warnings = list(warnings)
    for w in map_warnings:
        if w not in warnings:
            warnings.append(w)

    pr = request.priorities
    if pr is None:
        d = rules["defaults"]["priorities"]
        pr = PriorityWeights(
            protection=d["protection"], cost=d["cost"], sustainability=d["sustainability"],
        )
    ranked = score_and_rank_candidates(profile, resolved, pr, rules)
    primary, alternatives, alt_note = select_primary_and_alternatives(ranked)

    flags: list[SafetyFlag] = []
    seen: set[str] = set()
    source_flags = list(primary.safety_flags) if primary is not None else []
    if primary is None:
        # Never suppress profile-level safety warnings when nothing is recommended.
        for c in ranked:
            source_flags.extend(c.safety_flags)
        if not source_flags:
            source_flags = evaluate_candidate_safety_flags(
                profile,
                MapConfiguration(mode="ambient_air"),
                ShelfLifeResult(target_days=profile.target_shelf_life_days, status="unverified"),
                rules,
            )
            # only profile-level flags are meaningful here
            source_flags = [f for f in source_flags if f.flag != "ANAEROBIC_PATHOGEN_RISK"]
    for f in source_flags:
        if f.flag not in seen:
            seen.add(f.flag)
            flags.append(f)

    return EngineResult(
        request_id=request_id,
        status="ok" if primary is not None else "no_feasible_solution",
        versions=versions,
        effective_profile=profile,
        recommendation=primary,
        alternatives=alternatives,
        ranked_candidates=ranked,
        rejected=rejections,
        safety_flags=flags,
        warnings=warnings,
        alternatives_note=alt_note,
    )
