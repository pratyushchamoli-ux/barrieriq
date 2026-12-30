"""initial schema (architecture.md §4.2 + §4.4 verbatim)

Revision ID: 0001
"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

UPGRADE_SQL = [
    "CREATE TYPE storage_type AS ENUM ('ambient', 'chilled', 'frozen')",
    "CREATE TYPE suitability  AS ENUM ('optimal', 'acceptable', 'conditional', 'unsuitable')",
    "CREATE TYPE atmosphere   AS ENUM ('ambient_air', 'vacuum', 'map_gas_flush', 'emap_breathable', 'aseptic')",
    "CREATE TYPE physical_state AS ENUM ('solid', 'liquid', 'powder', 'semi_solid')",
    "CREATE TYPE format_type    AS ENUM ('flexible_pouch', 'lidding_film', 'rigid_bottle', 'rigid_tray', 'aseptic_carton')",
    """
CREATE TABLE food_commodities (
  id               SERIAL PRIMARY KEY,
  slug             TEXT NOT NULL UNIQUE,
  name             TEXT NOT NULL,
  category         TEXT NOT NULL,
  physical_state   physical_state NOT NULL,
  moisture_pct     NUMERIC CHECK (moisture_pct BETWEEN 0 AND 100),
  water_activity   NUMERIC CHECK (water_activity BETWEEN 0 AND 1),
  fat_pct          NUMERIC CHECK (fat_pct BETWEEN 0 AND 100),
  ph_min           NUMERIC CHECK (ph_min BETWEEN 0 AND 14),
  ph_max           NUMERIC CHECK (ph_max BETWEEN 0 AND 14),
  respiration_rate NUMERIC,
  respiration_ref_temp_c NUMERIC,
  sensitivities    JSONB NOT NULL,
  default_storage  JSONB NOT NULL,
  spoilage_modes   JSONB NOT NULL DEFAULT '[]',
  req_otr_min      NUMERIC,
  req_otr_max      NUMERIC,
  req_wvtr_max     NUMERIC,
  source           TEXT NOT NULL,
  CHECK (ph_min <= ph_max),
  CHECK (COALESCE(jsonb_typeof(sensitivities->'crush_sensitive') = 'boolean', FALSE))
)""",
    """
CREATE TABLE packaging_structures (
  id                  SERIAL PRIMARY KEY,
  code                TEXT NOT NULL UNIQUE,
  name                TEXT NOT NULL,
  format_type         format_type NOT NULL,
  compatible_states   physical_state[] NOT NULL,
  layers              JSONB NOT NULL CHECK (jsonb_typeof(layers) = 'array'),
  total_thickness_um  NUMERIC NOT NULL CHECK (total_thickness_um > 0),
  otr_dry             NUMERIC NOT NULL CHECK (otr_dry >= 0),
  otr_wet             NUMERIC CHECK (otr_wet >= 0),
  humidity_sensitive  BOOLEAN NOT NULL DEFAULT FALSE,
  wvtr                NUMERIC NOT NULL CHECK (wvtr >= 0),
  temp_min_c          NUMERIC NOT NULL,
  temp_max_c          NUMERIC NOT NULL,
  fat_acid_safe       BOOLEAN NOT NULL,
  light_barrier       TEXT NOT NULL CHECK (light_barrier IN ('none','partial','full')),
  sealability         TEXT NOT NULL CHECK (sealability IN ('poor','fair','good','excellent')),
  puncture_strength_n NUMERIC,
  compliance          TEXT[] NOT NULL DEFAULT '{}',
  atmosphere_modes    atmosphere[] NOT NULL,
  cost_tier           SMALLINT NOT NULL CHECK (cost_tier BETWEEN 1 AND 5),
  sustainability_score SMALLINT NOT NULL CHECK (sustainability_score BETWEEN 0 AND 100),
  recyclability_note  TEXT,
  source              TEXT NOT NULL,
  CHECK (temp_min_c < temp_max_c),
  CHECK (cardinality(compatible_states) > 0),
  CHECK (format_type <> 'rigid_bottle' OR NOT ('solid' = ANY (compatible_states))),
  CHECK (NOT humidity_sensitive OR otr_wet IS NOT NULL)
)""",
    """
CREATE TABLE food_packaging_compatibility (
  id                 SERIAL PRIMARY KEY,
  food_id            INT NOT NULL REFERENCES food_commodities(id),
  packaging_id       INT NOT NULL REFERENCES packaging_structures(id),
  storage_type       storage_type NOT NULL,
  suitability_rating suitability NOT NULL,
  atmosphere_mode    atmosphere NOT NULL,
  o2_pct             NUMERIC CHECK (o2_pct BETWEEN 0 AND 100),
  co2_pct            NUMERIC CHECK (co2_pct BETWEEN 0 AND 100),
  n2_pct             NUMERIC CHECK (n2_pct BETWEEN 0 AND 100),
  reference_temp_c   NUMERIC,
  expected_shelf_life_days INT CHECK (expected_shelf_life_days > 0),
  known_failure_modes JSONB NOT NULL DEFAULT '[]',
  literature_source  TEXT NOT NULL,
  UNIQUE (food_id, packaging_id, storage_type, atmosphere_mode),
  CHECK (
    suitability_rating = 'unsuitable'
    OR atmosphere_mode <> 'map_gas_flush'
    OR (o2_pct IS NOT NULL AND co2_pct IS NOT NULL AND n2_pct IS NOT NULL)
  ),
  CHECK (
    num_nulls(o2_pct, co2_pct, n2_pct) = 3
    OR (num_nulls(o2_pct, co2_pct, n2_pct) = 0
        AND o2_pct + co2_pct + n2_pct = 100)
  )
)""",
    "CREATE INDEX ix_compat_lookup ON food_packaging_compatibility (food_id, storage_type)",
    "CREATE INDEX ix_compat_pack   ON food_packaging_compatibility (packaging_id)",
    "CREATE INDEX ix_pack_temp     ON packaging_structures (temp_min_c, temp_max_c)",
    "CREATE INDEX ix_pack_comp     ON packaging_structures USING GIN (compliance)",
    "CREATE INDEX ix_pack_layers   ON packaging_structures USING GIN (layers jsonb_path_ops)",
]


def upgrade() -> None:
    for stmt in UPGRADE_SQL:
        op.execute(stmt)


def downgrade() -> None:
    op.execute("DROP TABLE food_packaging_compatibility")
    op.execute("DROP TABLE packaging_structures")
    op.execute("DROP TABLE food_commodities")
    for t in ("format_type", "physical_state", "atmosphere", "suitability", "storage_type"):
        op.execute(f"DROP TYPE {t}")
