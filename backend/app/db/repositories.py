"""Catalogue data access (all SQL lives here) producing pure engine records.

`load_catalog_from_csv` supports offline tests; `load_catalog_snapshot(session)` powers the API TTL cache.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.engine.models import Catalog, CommodityRecord, CompatibilityRecord, StructureRecord


@dataclass(frozen=True)
class CatalogSnapshot:
    """Immutable in-memory snapshot of all 3 catalog tables + pre-indexed lookups & ETag."""
    catalog: Catalog
    commodities_by_id_order: tuple[tuple[int, CommodityRecord], ...]
    commodity_by_id: dict[int, tuple[int, CommodityRecord]]
    commodity_by_slug: dict[str, tuple[int, CommodityRecord]]
    structures_by_code_order: tuple[tuple[int, StructureRecord], ...]
    structure_by_code: dict[str, tuple[int, StructureRecord]]
    data_version: str
    digest: str

    def etag_for(self, scope: str = "catalog") -> str:
        scoped = hashlib.sha256(f"{self.data_version}:{self.digest}:{scope}".encode("utf-8")).hexdigest()[:16]
        return f'"{self.data_version}-{scoped}"'

    def list_commodities_dicts(self) -> list[dict[str, Any]]:
        return [
            dict(
                id=cid,
                slug=rec.slug,
                name=rec.name,
                category=rec.category,
                physical_state=rec.physical_state,
            )
            for cid, rec in self.commodities_by_id_order
        ]

    def get_commodity_by_key(self, key: str) -> tuple[int, CommodityRecord] | None:
        if key.isdigit():
            return self.commodity_by_id.get(int(key))
        return self.commodity_by_slug.get(key)

    def filter_structures(
        self,
        format_type: str | None = None,
        physical_state: str | None = None,
    ) -> list[tuple[int, StructureRecord]]:
        out = list(self.structures_by_code_order)
        if format_type:
            out = [(i, s) for i, s in out if s.format_type == format_type]
        if physical_state:
            out = [(i, s) for i, s in out if physical_state in s.compatible_states]
        return out


def _plain(v: Any) -> Any:
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    return v


def _pick(model: type, data: dict[str, Any]) -> Any:
    return model.model_validate({k: _plain(data[k]) for k in model.model_fields if k in data})


def _compat_key(r: CompatibilityRecord) -> tuple[str, str, str, str]:
    return (r.food_slug, r.packaging_code, r.storage_type, r.atmosphere_mode)


def load_catalog_from_csv(seed_dir: pathlib.Path | None = None) -> Catalog:
    from ingest.seed_db import SEED_DIR, load_and_validate

    foods, packs, compats, errors = load_and_validate(seed_dir or SEED_DIR)
    if errors:
        raise ValueError("Seed validation failed:\n" + "\n".join(errors))
    return Catalog(
        commodities=tuple(sorted((_pick(CommodityRecord, f.model_dump()) for f in foods), key=lambda r: r.slug)),
        structures=tuple(sorted((_pick(StructureRecord, p.model_dump()) for p in packs), key=lambda r: r.code)),
        compatibility=tuple(sorted((_pick(CompatibilityRecord, c.model_dump()) for c in compats), key=_compat_key)),
    )


# ---------------------------------------------------------------- session-based (DB) access
def _row_dict(obj: Any) -> dict[str, Any]:
    return {c.key: getattr(obj, c.key) for c in obj.__mapper__.column_attrs}


def ping(session: Any) -> None:
    from sqlalchemy import text
    session.execute(text("SELECT 1"))


def load_catalog_snapshot(session: Any, *, data_version: str = "d1.0") -> CatalogSnapshot:
    from sqlalchemy import select

    from app.db.models import FoodCommodity, FoodPackagingCompatibility, PackagingStructure

    food_rows = [_row_dict(o) for o in session.scalars(select(FoodCommodity).order_by(FoodCommodity.id))]
    pack_rows = [_row_dict(o) for o in session.scalars(select(PackagingStructure).order_by(PackagingStructure.code))]

    slug_by_id = {o["id"]: o["slug"] for o in food_rows}
    code_by_id = {o["id"]: o["code"] for o in pack_rows}

    compat_rows = []
    for o in session.scalars(select(FoodPackagingCompatibility)):
        d = _row_dict(o)
        d["food_slug"] = slug_by_id[d["food_id"]]
        d["packaging_code"] = code_by_id[d["packaging_id"]]
        compat_rows.append(d)

    commodities_with_id = tuple((int(f["id"]), _pick(CommodityRecord, f)) for f in food_rows)
    structures_with_id = tuple((int(p["id"]), _pick(StructureRecord, p)) for p in pack_rows)

    catalog = Catalog(
        commodities=tuple(sorted((rec for _, rec in commodities_with_id), key=lambda r: r.slug)),
        structures=tuple(rec for _, rec in structures_with_id),
        compatibility=tuple(sorted((_pick(CompatibilityRecord, c) for c in compat_rows), key=_compat_key)),
    )

    digest_payload = json.dumps(
        {
            "v": data_version,
            "c": [[cid, rec.slug] for cid, rec in commodities_with_id],
            "s": [[sid, rec.code] for sid, rec in structures_with_id],
            "n_compat": len(catalog.compatibility),
            "cat": json.loads(catalog.model_dump_json()),
        },
        sort_keys=True,
    )
    digest = hashlib.sha256(digest_payload.encode("utf-8")).hexdigest()[:16]

    return CatalogSnapshot(
        catalog=catalog,
        commodities_by_id_order=commodities_with_id,
        commodity_by_id={cid: (cid, rec) for cid, rec in commodities_with_id},
        commodity_by_slug={rec.slug: (cid, rec) for cid, rec in commodities_with_id},
        structures_by_code_order=structures_with_id,
        structure_by_code={rec.code: (sid, rec) for sid, rec in structures_with_id},
        data_version=data_version,
        digest=digest,
    )


def load_catalog(session: Any) -> Catalog:
    return load_catalog_snapshot(session).catalog


def load_catalog_from_db(database_url: str) -> Catalog:
    from sqlalchemy.orm import Session

    from app.db.session import make_engine

    engine = make_engine(database_url)
    try:
        with Session(engine) as s:
            return load_catalog(s)
    finally:
        engine.dispose()


def list_commodities(session: Any) -> list[dict[str, Any]]:
    from sqlalchemy import select

    from app.db.models import FoodCommodity as F

    rows = session.execute(select(F.id, F.slug, F.name, F.category, F.physical_state).order_by(F.id)).all()
    return [dict(id=r.id, slug=r.slug, name=r.name, category=r.category, physical_state=r.physical_state) for r in rows]


def get_commodity(session: Any, key: str) -> tuple[int, CommodityRecord] | None:
    """`key` is a numeric id or a slug."""
    from sqlalchemy import select

    from app.db.models import FoodCommodity as F

    stmt = select(F).where(F.id == int(key)) if key.isdigit() else select(F).where(F.slug == key)
    obj = session.scalars(stmt).first()
    return None if obj is None else (obj.id, _pick(CommodityRecord, _row_dict(obj)))


def commodity_slug_for_id(session: Any, commodity_id: int) -> str | None:
    from sqlalchemy import select

    from app.db.models import FoodCommodity as F

    return session.scalar(select(F.slug).where(F.id == commodity_id))


def list_structures(
    session: Any, format_type: str | None = None, physical_state: str | None = None,
) -> list[tuple[int, StructureRecord]]:
    from sqlalchemy import select

    from app.db.models import PackagingStructure as P

    stmt = select(P).order_by(P.code)
    if format_type:
        stmt = stmt.where(P.format_type == format_type)
    out = [(o.id, _pick(StructureRecord, _row_dict(o))) for o in session.scalars(stmt)]
    if physical_state:
        out = [(i, s) for i, s in out if physical_state in s.compatible_states]
    return out


def get_structure(session: Any, code: str) -> tuple[int, StructureRecord] | None:
    from sqlalchemy import select

    from app.db.models import PackagingStructure as P

    obj = session.scalars(select(P).where(P.code == code)).first()
    return None if obj is None else (obj.id, _pick(StructureRecord, _row_dict(obj)))
