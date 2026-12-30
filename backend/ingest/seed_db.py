"""Idempotent seed loader: data/seed/*.csv -> Pydantic validation -> PostgreSQL upsert.

Usage:  python -m ingest.seed_db [--validate-only]
Nothing is written unless EVERY row in EVERY file validates.
"""
from __future__ import annotations

import csv
import os
import pathlib
import sys

from ingest.schemas import (
    COMMODITY_ARRAY, COMMODITY_JSON, COMPAT_ARRAY, STRUCTURE_ARRAY, STRUCTURE_BOOL, STRUCTURE_JSON,
    CompatibilityIn, FoodCommodityIn, PackagingStructureIn, parse_row,
)

SEED_DIR = pathlib.Path(__file__).resolve().parents[2] / "data" / "seed"


def _read(path: pathlib.Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def load_and_validate(seed_dir: pathlib.Path = SEED_DIR):
    errors: list[str] = []
    foods, packs, compats = [], [], []
    for fname, model, kw, sink, key in (
        ("commodities.csv", FoodCommodityIn, dict(json_cols=COMMODITY_JSON, array_cols=COMMODITY_ARRAY, bool_cols=set()), foods, "slug"),
        ("structures.csv", PackagingStructureIn, dict(json_cols=STRUCTURE_JSON, array_cols=STRUCTURE_ARRAY, bool_cols=STRUCTURE_BOOL), packs, "code"),
        ("compatibility.csv", CompatibilityIn, dict(json_cols=set(), array_cols=COMPAT_ARRAY, bool_cols=set()), compats, None),
    ):
        for i, row in enumerate(_read(seed_dir / fname), start=2):  # line 1 = header
            try:
                sink.append(model(**parse_row(row, **kw)))
            except Exception as e:  # noqa: BLE001
                errors.append(f"{fname} line {i} ({row.get(key) if key else row.get('food_slug')}): {e}")
    slugs = {f.slug for f in foods}
    codes = {p.code for p in packs}
    for dup_label, items, attr in (("slug", foods, "slug"), ("code", packs, "code")):
        seen = [getattr(x, attr) for x in items]
        for d in {s for s in seen if seen.count(s) > 1}:
            errors.append(f"duplicate {dup_label}: {d}")
    for c in compats:
        if c.food_slug not in slugs:
            errors.append(f"compatibility.csv: unknown food_slug {c.food_slug}")
        if c.packaging_code not in codes:
            errors.append(f"compatibility.csv: unknown packaging_code {c.packaging_code}")
    return foods, packs, compats, errors


def seed(database_url: str, seed_dir: pathlib.Path = SEED_DIR) -> dict[str, int]:
    from sqlalchemy import select
    from sqlalchemy.dialects.postgresql import insert
    from sqlalchemy.orm import Session

    from app.db.models import FoodCommodity, FoodPackagingCompatibility, PackagingStructure

    foods, packs, compats, errors = load_and_validate(seed_dir)
    if errors:
        raise SystemExit("Seed validation failed; nothing loaded:\n  " + "\n  ".join(errors))

    from app.db.session import make_engine
    engine = make_engine(database_url)
    with Session(engine) as s, s.begin():
        for model, items, conflict in (
            (FoodCommodity, foods, "slug"), (PackagingStructure, packs, "code"),
        ):
            for it in items:
                vals = it.model_dump()
                stmt = insert(model).values(**vals)
                upd = {k: stmt.excluded[k] for k in vals if k != conflict}
                s.execute(stmt.on_conflict_do_update(index_elements=[conflict], set_=upd))
        food_ids = dict(s.execute(select(FoodCommodity.slug, FoodCommodity.id)).all())
        pack_ids = dict(s.execute(select(PackagingStructure.code, PackagingStructure.id)).all())
        for c in compats:
            vals = c.model_dump(exclude={"food_slug", "packaging_code"})
            vals["food_id"] = food_ids[c.food_slug]
            vals["packaging_id"] = pack_ids[c.packaging_code]
            stmt = insert(FoodPackagingCompatibility).values(**vals)
            keys = ["food_id", "packaging_id", "storage_type", "atmosphere_mode"]
            upd = {k: stmt.excluded[k] for k in vals if k not in keys}
            s.execute(stmt.on_conflict_do_update(index_elements=keys, set_=upd))
    with Session(engine) as s:
        from sqlalchemy import func
        return {
            "food_commodities": s.scalar(select(func.count()).select_from(FoodCommodity)),
            "packaging_structures": s.scalar(select(func.count()).select_from(PackagingStructure)),
            "food_packaging_compatibility": s.scalar(select(func.count()).select_from(FoodPackagingCompatibility)),
        }


if __name__ == "__main__":
    if "--validate-only" in sys.argv:
        f, p, c, errs = load_and_validate()
        print(f"validated: {len(f)} commodities, {len(p)} structures, {len(c)} compatibility rows")
        if errs:
            print("\n".join(errs))
            sys.exit(1)
    else:
        from dotenv import load_dotenv
        load_dotenv(pathlib.Path(__file__).resolve().parents[2] / ".env")
        url = os.environ.get("DATABASE_URL")
        if not url:
            sys.exit("DATABASE_URL is not set (see .env.example)")
        print(seed(url))
