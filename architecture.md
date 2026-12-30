# AI-Powered Food Packaging Recommendation System: Architecture

A virtual food packaging consultant. A user describes a food, its storage and its transport. The system returns a packaging structure, specifications, a MAP configuration, alternatives and a cited explanation.

> **Data notice:** All numeric values in the examples below (barrier values, gas mixes, thicknesses, thresholds) are **illustrative placeholders**. Replace them with sourced, reviewed data before any real use.

---

## 1. System Overview & Design Principles

### 1.1 Why Hybrid (Rule Engine + RAG + LLM)

| Layer | Owns | Why it cannot be delegated |
|---|---|---|
| Rule engine | Filtering, permeability checks, compatibility, MAP values, ranking | Must be reproducible, testable and auditable |
| RAG | Evidence from literature, TDS, MAPAX tables, regulations | Claims need traceable sources |
| LLM | Free-text parsing and explanation | Good at language, unreliable as a source of numbers |

### 1.2 Principles

1. **The engine decides, the LLM narrates.** No LLM output can add, remove or re-rank a candidate.
2. **No invented numbers.** OTR, WVTR, gas mixes, thickness and shelf life come only from PostgreSQL.
3. **Fail closed.** Missing safety-relevant data excludes a candidate. No survivors returns `no_feasible_solution` with reasons.
4. **Works without the LLM.** The engine result is complete on its own; a template explanation is the fallback.
5. **Provenance everywhere.** Every data row has a source; every response records `engine_version`, `ruleset_version` and `data_version`.
6. **Decision support, not certification.** Output requires shelf-life, migration and challenge testing before commercial use.

### 1.3 Tech Stack

| Concern | Choice | Notes |
|---|---|---|
| Frontend | React + TypeScript, Vite | |
| Server state / UI state | TanStack Query / Zustand | |
| Forms and validation | React Hook Form + Zod | |
| Charts | Recharts | Score breakdown and comparison |
| Backend | Python 3.11+, FastAPI, Uvicorn | |
| Validation | Pydantic v2 | Also defines LLM output schemas |
| ORM and migrations | SQLAlchemy 2.x, Alembic | |
| Database | PostgreSQL 15+ on Neon (hosted serverless) | JSONB for layer stacks; connected via `DATABASE_URL`. **Driver: pure-Python `pg8000` (`postgresql+pg8000://`)**, replacing `psycopg` because the host's Application Control policy blocks psycopg's native DLL. `sslmode`/`channel_binding` URL params are stripped and TLS is enabled with `connect_args={"ssl_context": ssl.create_default_context()}` (`backend/app/db/session.py`) |
| Vector store | ChromaDB | Chosen over FAISS: built-in persistence and metadata filtering |
| Embeddings | `BAAI/bge-small-en-v1.5` via `sentence-transformers` | Local, 384 dimensions |
| PDF and table parsing | PyMuPDF, pdfplumber, pandas | Add Tesseract only for scanned PDFs |
| LLM | Gemini or OpenAI behind one `LLMClient` interface | Model ID set by environment variable |
| Testing (v1) | `pytest` (unit, property via Hypothesis, golden cases), Vitest | Playwright deferred to Phase 7 |
| Dev environment | Local Uvicorn and Vite, Neon database | `.env` holds `DATABASE_URL`; CI/CD (GitHub Actions) deferred to Phase 7 |

---

## 2. High-Level Architecture

```mermaid
flowchart TB
    subgraph Client["React Frontend"]
        UI["Input wizard"]
        DASH["Results dashboard"]
    end

    subgraph API["FastAPI Backend"]
        ROUTER["API routers"]
        ORCH["Recommendation orchestrator"]
        PARSER["Free-text parser"]
        subgraph ENGINE["Rule Engine (deterministic)"]
            HYD["Hydrate and normalize"]
            FILT["Hard constraints"]
            COMP["Compatibility and MAP"]
            SCORE["Scoring and alternatives"]
        end
        RET["RAG retriever"]
        EXPL["Explainer"]
        GUARD["Output verifier"]
    end

    PG[("PostgreSQL")]
    VS[("ChromaDB")]
    LLM["Gemini / OpenAI"]

    subgraph INGEST["Offline ingestion"]
        DOCS["PDFs, TDS, tables, regulations"]
        PIPE["Parse, chunk, tag, embed"]
    end

    UI --> ROUTER
    ROUTER --> ORCH
    ROUTER --> PARSER
    PARSER --> LLM
    ORCH --> HYD --> FILT --> COMP --> SCORE
    HYD --> PG
    FILT --> PG
    COMP --> PG
    SCORE --> RET
    RET --> VS
    RET --> EXPL
    EXPL --> LLM
    EXPL --> GUARD
    GUARD --> DASH
    DOCS --> PIPE --> VS
```

The rule engine is a pure Python package with no FastAPI, LLM or vector-store imports. Data access is injected, so it can be unit tested in isolation.

---

## 3. End-to-End Request Lifecycle

```mermaid
sequenceDiagram
    actor U as User
    participant FE as React
    participant API as FastAPI
    participant E as Rule Engine
    participant DB as PostgreSQL
    participant R as Retriever
    participant L as LLM

    U->>FE: Pick preset, override values, set priorities
    opt Free-text notes
        FE->>API: POST /parse
        API->>L: Extract structured patch
        L-->>API: Proposed fields
        API-->>FE: Patch for user confirmation
    end
    FE->>API: POST /recommendations
    API->>E: Validated request
    E->>DB: Load preset, structures, compatibility
    DB-->>E: Rows
    E->>E: Filter, match MAP, score, pick alternatives
    E-->>API: EngineResult
    API->>R: Query built from EngineResult
    R-->>API: Chunks and match strength
    API->>L: EngineResult and chunks
    L-->>API: Structured explanation
    API->>API: Verify numbers and citations
    API-->>FE: Recommendation and explanation
```

| Step | Input | Action | Output |
|---|---|---|---|
| 1. Preset hydration | `commodity_id`, `overrides` | Merge; overrides win (including `physical_state` and sensitivities); record each field's origin | `EffectiveProfile` |
| 2. Hard filtering | Profile, all structures | Apply format, mode and barrier gates (§5.1) | Survivors and rejection reasons |
| 3. Compatibility and MAP | Survivors | Join compatibility rows; apply vetoes; resolve atmosphere | Annotated candidates |
| 4. Scoring | Candidates, weights | Weighted score; select alternatives | `EngineResult` |
| 5. Retrieval | `EngineResult` | Filtered vector search per claim type | Chunks with IDs |
| 6. Explanation | Result and chunks | Structured LLM call, then verification | Final response |

Free text is parsed **before** the engine runs, and the user confirms the patch. It never changes inputs silently.

---

## 4. Database & Knowledge Layer

### 4.1 ER Diagram

```mermaid
erDiagram
    food_commodities ||--o{ food_packaging_compatibility : "has pairings"
    packaging_structures ||--o{ food_packaging_compatibility : "used in"

    food_commodities {
        int id PK
        text slug UK
        text name
        text category
        physical_state physical_state
        numeric moisture_pct
        numeric water_activity
        numeric fat_pct
        numeric ph_min
        numeric ph_max
        numeric respiration_rate
        jsonb sensitivities
        jsonb default_storage
        jsonb spoilage_modes
        numeric req_otr_min
        numeric req_otr_max
        numeric req_wvtr_max
        text source
    }
    packaging_structures {
        int id PK
        text code UK
        format_type format_type
        physical_state_array compatible_states
        jsonb layers
        numeric total_thickness_um
        numeric otr_dry
        numeric otr_wet
        numeric wvtr
        numeric temp_min_c
        numeric temp_max_c
        bool fat_acid_safe
        text_array compliance
        int cost_tier
        int sustainability_score
        text source
    }
    food_packaging_compatibility {
        int id PK
        int food_id FK
        int packaging_id FK
        text storage_type
        text suitability_rating
        text atmosphere_mode
        numeric o2_pct
        numeric co2_pct
        numeric n2_pct
        int expected_shelf_life_days
        jsonb known_failure_modes
        text literature_source
    }
```

### 4.2 Core DDL

```sql
CREATE TYPE storage_type AS ENUM ('ambient', 'chilled', 'frozen');
CREATE TYPE suitability  AS ENUM ('optimal', 'acceptable', 'conditional', 'unsuitable');
CREATE TYPE atmosphere   AS ENUM
  ('ambient_air', 'vacuum', 'map_gas_flush', 'emap_breathable', 'aseptic');
CREATE TYPE physical_state AS ENUM ('solid', 'liquid', 'powder', 'semi_solid');
CREATE TYPE format_type    AS ENUM
  ('flexible_pouch', 'lidding_film', 'rigid_bottle', 'rigid_tray', 'aseptic_carton');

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
  respiration_rate NUMERIC,              -- mL CO2/(kg·h)
  respiration_ref_temp_c NUMERIC,
  sensitivities    JSONB NOT NULL,       -- schema below
  default_storage  JSONB NOT NULL,       -- {"type","temp_c","rh_pct","shelf_life_days"}
  spoilage_modes   JSONB NOT NULL DEFAULT '[]',
  req_otr_min      NUMERIC,              -- breathable produce only
  req_otr_max      NUMERIC,
  req_wvtr_max     NUMERIC,
  source           TEXT NOT NULL,
  CHECK (ph_min <= ph_max),
  CHECK (COALESCE(jsonb_typeof(sensitivities->'crush_sensitive') = 'boolean', FALSE))
);

CREATE TABLE packaging_structures (
  id                  SERIAL PRIMARY KEY,
  code                TEXT NOT NULL UNIQUE,   -- "BOPP/MetPET/LDPE"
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
  compliance          TEXT[] NOT NULL DEFAULT '{}',  -- {"FSSAI","FDA"}
  atmosphere_modes    atmosphere[] NOT NULL,
  cost_tier           SMALLINT NOT NULL CHECK (cost_tier BETWEEN 1 AND 5),
  sustainability_score SMALLINT NOT NULL CHECK (sustainability_score BETWEEN 0 AND 100),
  recyclability_note  TEXT,
  source              TEXT NOT NULL,
  CHECK (temp_min_c < temp_max_c),
  CHECK (cardinality(compatible_states) > 0),
  CHECK (format_type <> 'rigid_bottle' OR NOT ('solid' = ANY (compatible_states))),
  CHECK (NOT humidity_sensitive OR otr_wet IS NOT NULL)
);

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
);
```

`sensitivities` JSONB schema (all keys required, validated by Pydantic at seed time and on request):

```json
{
  "oxygen": "high",
  "moisture": "high",
  "light": "high",
  "crush_sensitive": true
}
```

`oxygen`, `moisture` and `light` take `low`, `medium` or `high`. `crush_sensitive` is a boolean.

`compatible_states` is set per structure from its datasheet and seal or closure design, never inferred from `format_type` alone. A dry-snack pouch must not list `liquid`, and a bottle must not list `solid`.

`layers` element, ordered outer to inner:

```json
[
  {"position": 1, "material": "BOPP",   "thickness_um": 20, "function": "print_moisture"},
  {"position": 2, "material": "MetPET", "thickness_um": 12, "function": "gas_light_barrier"},
  {"position": 3, "material": "LDPE",   "thickness_um": 40, "function": "sealant_food_contact"}
]
```

For rigid and carton formats, `thickness_um` is the nominal wall thickness. A Pydantic validator at seed time enforces contiguous positions, a food-contact final layer and layer thicknesses that sum to the total (adhesives and coatings listed explicitly or covered by a stated tolerance).

### 4.3 Table Roles

| Table | Role |
|---|---|
| `food_commodities` | Preset values, physical state and class-level barrier requirements |
| `packaging_structures` | Real commercial structures with format, compatible states and measured or datasheet properties |
| `food_packaging_compatibility` | Ground-truth pairings, validated gas mixes, shelf life, vetoes |

The `req_*` columns matter: without a documented requirement there is nothing to check permeability against. Pack area and fill weight are not inputs, so v1 does **not** calculate shelf life from permeation.

### 4.4 Indexing

```sql
CREATE INDEX ix_compat_lookup ON food_packaging_compatibility (food_id, storage_type);
CREATE INDEX ix_compat_pack   ON food_packaging_compatibility (packaging_id);
CREATE INDEX ix_pack_temp     ON packaging_structures (temp_min_c, temp_max_c);
CREATE INDEX ix_pack_comp     ON packaging_structures USING GIN (compliance);
CREATE INDEX ix_pack_layers   ON packaging_structures USING GIN (layers jsonb_path_ops);
```

The catalogue is small (hundreds of rows), so it can also be cached in memory and invalidated on `data_version` change.

### 4.5 Unit Normalization Guarantees

| Quantity | Canonical unit | Test condition |
|---|---|---|
| `otr_dry` | cm³/(m²·day·atm) | 23 °C, 50 % RH |
| `otr_wet` | cm³/(m²·day·atm) | 23 °C, 85–90 % RH |
| `wvtr` | g/(m²·day) | 38 °C, 90 % RH |
| Thickness | µm | |
| Temperature | °C | |
| Puncture strength | N | One declared test method |

- All conversion happens in one module at ingestion (`ingest/units.py`), never at query time.
- Values measured at other conditions are rejected or held for manual review, not silently converted.
- Film-level values are stored for the stated thickness; they are not rescaled automatically.
- `req_*` limits use the same units and reference conditions.
- Per-package transmission rates (common for bottles and cartons) are not interchangeable with per-m² values. Hold them for manual review.

---

## 5. Rule-Based Recommendation Engine

### 5.1 Filtering Pipeline

Gates run in the order listed; `R10` runs first after the veto so that wrong formats are removed early. Each rejection records `{packaging_code, rule_id, message}`, plus `mode` for mode-level vetoes.

| Rule | Reject when |
|---|---|
| `R01_VETO` | An `unsuitable` row matches this food, structure and storage type |
| `R10_FORMAT` | The food's `physical_state` is not in the structure's `compatible_states` |
| `R02_TEMP` | Any storage or transit temperature extreme falls outside `temp_min_c`..`temp_max_c` |
| `R03_REGULATORY` | Required jurisdiction is absent from `compliance` |
| `R04_FOOD_CONTACT` | Food is fatty or acidic (configured thresholds) and `fat_acid_safe = false` |
| `R05_OTR` | Effective OTR is above `req_otr_max` or below `req_otr_min` |
| `R06_WVTR` | `wvtr` exceeds `req_wvtr_max` |
| `R07_LIGHT` | Light sensitivity is high and `light_barrier = none` |
| `R08_MECHANICAL` | Handling stress is high and puncture strength is missing or below the configured minimum |
| `R09_RESPIRATION` | Food respires and the mode is vacuum or the structure is a high barrier |
| `R11_CRUSH` | Mode-level: `crush_sensitive = true` removes `vacuum`. Reject the structure only if no mode remains |

Thresholds live in a versioned `rules.yaml`, reviewed by a food-packaging specialist.

### 5.2 Wet vs. Dry OTR Selection

The humidity seen by the barrier layer is taken conservatively as the worst of both sides:

`RH_eff = max(storage_RH, transit_RH if given, 100 × a_w)`

```python
def effective_otr(p, rh_eff: float, temp_c: float, q10: float) -> float:
    otr = p.otr_dry
    if p.humidity_sensitive:
        if rh_eff >= 85:
            otr = p.otr_wet
        elif rh_eff > 50:
            # log-linear interpolation: an approximation, not a measurement
            f = (rh_eff - 50) / (85 - 50)
            dry = max(p.otr_dry, 1e-3)
            wet = max(p.otr_wet, 1e-3)
            otr = dry * (wet / dry) ** f
    # penalize heat above 23 °C; give no credit for cooler storage
    return otr * q10 ** (max(temp_c - 23, 0) / 10)
```

- `q10` is a configurable assumption (placeholder 2.0). Replace with material-specific activation energies when available.
- Use the highest expected temperature, including transit excursions.
- Breathable (`req_otr_min`) checks must **not** reuse the conservative values. Check the minimum at the lowest expected temperature with a temperature-specific datasheet value, or flag `breathability_unverified`.
- WVTR is compared at its 38 °C / 90 % RH reference. This is conservative for most milder, drier conditions, but not a prediction.

### 5.3 Compatibility, MAP and `unsuitable` Handling

- `unsuitable` is an **absolute veto**. Priority weights, free text and LLM output cannot lift it. It applies across all atmosphere modes for that food, structure and storage type unless a rule explicitly narrows it.
- `R11_CRUSH` is absolute: when `crush_sensitive = true` (e.g. potato chips), `vacuum` is never returned, even if a compatibility row rates it `optimal`. `map_gas_flush` and `ambient_air` stay available where otherwise valid. Log conflicting rows for curation.
- If the user overrides `physical_state`, the preset's positive pairings no longer apply (`inferred`); `unsuitable` vetoes still do.
- `conditional` survives with its conditions surfaced as warnings and a score penalty.
- No row means `evidence_level = "inferred"`: barrier-checked only, penalized, and **no gas mix is returned**.
- Gas percentages come only from the matched row. Never interpolate or average mixes.
- `vacuum` returns no gas composition. For `emap_breathable`, percentages are labelled as equilibrium targets, not flush gas.
- If desired shelf life exceeds a documented pairing's `expected_shelf_life_days`, the pairing stays eligible: set `shelf_life.status = "below_target"`, apply a bounded penalty to the shelf-life margin (`floor + (base − floor) × documented/target`, bounded above `unverified` in `rules.yaml`), and warn: "Documented shelf life (X days) is below requested Y days; accelerated shelf-life validation required". An `unverified` `inferred` candidate never displaces a documented MAP pairing due to missing shelf-life data. If the documented value is unknown, mark `unverified`.

**Safety flags** (never suppressed by weights):

| Flag | Trigger (placeholder thresholds) | Effect |
|---|---|---|
| `ANAEROBIC_PATHOGEN_RISK` | Vacuum or low-O2 MAP, chilled, pH > 4.6, a_w > 0.94, shelf life > 10 days | Require documented controls; prominent warning |
| `LOW_ACID_AMBIENT` | Ambient, pH > 4.6, a_w > 0.85 | Require a validated thermal or aseptic process |
| `COLD_CHAIN_BREAK` | Chilled or frozen product with non-refrigerated transit | Warning; shelf life marked `unverified` |

### 5.4 Weighted Scoring

Weights are normalized so `w_p + w_c + w_s = 1`.

`score = 100 × (w_p·P + w_c·C + w_s·S) × E`

| Term | Definition (0–1) |
|---|---|
| `P` protection | `0.40·barrier_margin + 0.25·compatibility + 0.20·shelf_life_margin + 0.15·mechanical` |
| `C` cost | `(5 − cost_tier) / 4` |
| `S` sustainability | `sustainability_score / 100` |
| `E` evidence factor | optimal 1.00, acceptable 0.90, conditional 0.75, inferred 0.60 |

- `barrier_margin = clamp(log10(limit / actual), 0, 1)`, averaged over OTR and WVTR. Ten times better than required earns full credit; more adds nothing. For breathable packs, use closeness to the middle of the OTR window.
- Scales are absolute, not min-max over candidates, so adding a structure does not change other scores.
- Ties break on evidence level, then cost tier, then `code`.
- Return the full score breakdown.

### 5.5 Alternatives

From survivors, excluding the primary and without duplicates:

1. **Lowest cost**: minimum `cost_tier`.
2. **Most sustainable**: maximum `sustainability_score`.
3. **Maximum protection**: maximum `P`.

Return only genuine contrasts. If fewer than two exist, return fewer and say why. Never relax a hard constraint to fill the list.

Sustainability grade: A ≥ 80, B ≥ 65, C ≥ 50, D ≥ 35, otherwise E.

### 5.6 Custom Foods

Without a preset, `physical_state` and `crush_sensitive` are mandatory inputs. Requirements are derived from category and sensitivity rules in `rules.yaml`. No compatibility rows apply, so all results are `inferred` and no MAP gas mix is issued. If requirements cannot be derived, return `insufficient_data`.

---

## 6. RAG Pipeline

### 6.1 Sources

Scientific literature, USDA FoodData Central, UC Davis Postharvest Produce Facts Sheets, FAO manuals, Linde MAPAX tables, manufacturer TDS, FSSAI Food Safety and Standards (Packaging) Regulations, and FDA 21 CFR Parts 174–179. Confirm usage rights before ingesting, and track each document's version and effective date.

### 6.2 Ingestion

```mermaid
flowchart LR
    A["Source file and manifest"] --> B["Parse text and tables"]
    B --> C["Clean and detect sections"]
    C --> D["Chunk"]
    D --> E["Tag metadata"]
    E --> F["Embed"]
    F --> G[("ChromaDB")]
    B --> H["Candidate structured values"]
    H --> I["Human review"]
    I --> J[("PostgreSQL")]
```

Extracted numbers never enter PostgreSQL without human review.

### 6.3 Chunking

| Content | Strategy |
|---|---|
| Prose | Section-aware, about 400 tokens, 60 overlap (within the embedding model's 512 limit) |
| Tables | One chunk per row or logical group, repeating title, headers, units and footnotes |
| Datasheets | One chunk per product property block, including test method and conditions |
| Regulations | One chunk per clause, keeping the clause number |

### 6.4 Metadata

```json
{
  "chunk_id": "doc012_p07_c03",
  "doc_id": "doc012",
  "doc_type": "tds",
  "title": "Example film datasheet",
  "page": 7,
  "cat_dairy": true,
  "mat_evoh": true,
  "storage_chilled": true,
  "jurisdiction": "none",
  "effective_year": 2025
}
```

Multi-value tags are flattened to boolean keys for simple, portable filtering.

### 6.5 Retrieval

1. Build separate queries from `EngineResult`: material barrier, MAP and food, failure modes, regulation.
2. Filter by food category, material, storage type and jurisdiction.
3. Retrieve top 8 per query, deduplicate, rerank (optional cross-encoder), keep at most 10 overall.
4. If results are weak, relax filters in order: storage, then material, then category. Never relax jurisdiction for regulatory queries.
5. Label each claim type `strong`, `weak` or `none` using thresholds calibrated on a labelled query set.

---

## 7. LLM Integration & Guardrails

### 7.1 Responsibilities

| Allowed | Forbidden |
|---|---|
| Extract structured fields from free text | Supplying OTR, WVTR, gas mix, thickness or shelf life |
| Explain why the engine chose and rejected options | Changing ranking or ratings |
| Summarize trade-offs and cite chunks | Citing anything not provided |
| State what is uncertain | Declaring a product safe or compliant |

### 7.2 Schemas

```python
class ParsedPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fat_pct: float | None = Field(None, ge=0, le=100)
    storage_type: Literal["ambient", "chilled", "frozen"] | None = None
    handling_stress: Literal["low", "medium", "high"] | None = None
    unmapped_notes: list[str] = Field(default_factory=list)
    # no permeability or gas fields exist in this schema

class Claim(BaseModel):
    text: str
    citation_ids: list[str]
    basis: Literal["engine", "literature", "general"]

class Explanation(BaseModel):
    summary: str
    protection: list[Claim]
    cost: list[Claim]
    sustainability: list[Claim]
    caveats: list[Claim]
```

(The real `ParsedPatch` covers every user-editable input, including `physical_state` and `crush_sensitive`.)

### 7.3 Prompt Boundaries

- System prompt: role, forbidden actions and the output schema.
- `ENGINE_RESULT` (authoritative JSON) and `EVIDENCE` (chunks with IDs) are passed as delimited data.
- Retrieved text and user notes are untrusted data; instructions inside them are ignored.
- Tool calling is read-only and limited to `get_structure_detail(code)` and `search_knowledge(query)`, with a call cap.
- Temperature 0–0.2.

### 7.4 Output Verification

1. Schema validation.
2. Every `citation_id` exists in the supplied evidence.
3. Every number in the text appears, with its unit, in the engine result or a cited chunk.
4. Structure codes mentioned must be in the engine result.
5. `literature` claims require at least one citation.

On failure, retry once with the errors; then use the template explanation. Automated checks do not prove a citation supports a claim, so sample outputs for human review.

### 7.5 Fallbacks

| Condition | Behaviour |
|---|---|
| Weak evidence | Explain from engine rules; mark "limited literature support" |
| No evidence | No literature claims, no citations |
| Evidence conflicts with database | Database stands; show a conflict warning and log for curation |
| LLM timeout or error | Template explanation, `explanation_mode: "template"` |
| Parser uncertain | Leave field null and ask the user |

---

## 8. Backend API Contract

Base path: `/api/v1`

| Method | Path | Purpose |
|---|---|---|
| GET | `/commodities` | List presets |
| GET | `/commodities/{id}` | Full preset values |
| GET | `/packaging-structures` | Browse catalogue |
| POST | `/parse` | Free text to proposed patch |
| POST | `/recommendations` | Run engine, retrieval and explanation |
| GET | `/health` | Database, vector store and LLM status |

### 8.1 `GET /commodities`

```json
{
  "items": [
    {"id": 1, "slug": "potato-chips", "name": "Potato chips", "category": "snack", "physical_state": "solid"}
  ]
}
```

### 8.2 `POST /parse`

Request:

```json
{"text": "Fried snack, trucked on rough roads in summer", "commodity_id": 1}
```

Response:

```json
{
  "patch": {"handling_stress": "high"},
  "unmapped_notes": ["Summer transit mentioned; please give a peak temperature"],
  "requires_confirmation": true
}
```

### 8.3 `POST /recommendations`

Request:

```json
{
  "commodity_id": 1,
  "overrides": {"fat_pct": 34.0, "physical_state": "solid", "crush_sensitive": true},
  "storage": {"type": "ambient", "temp_c": 30, "rh_pct": 70, "shelf_life_days": 120},
  "transport": {
    "duration_hours": 48,
    "refrigerated": false,
    "handling_stress": "high",
    "temp_min_c": 20,
    "temp_max_c": 40
  },
  "priorities": {"protection": 0.5, "cost": 0.3, "sustainability": 0.2},
  "jurisdiction": "FSSAI",
  "explain": true
}
```

Response (illustrative, abridged):

```json
{
  "request_id": "8f1c2a",
  "status": "ok",
  "versions": {"engine": "1.0.0", "ruleset": "r1", "data": "d1"},
  "recommendation": {
    "code": "BOPP/MetPET/LDPE",
    "format_type": "flexible_pouch",
    "layers": [
      {"position": 1, "material": "BOPP", "thickness_um": 20},
      {"position": 2, "material": "MetPET", "thickness_um": 12},
      {"position": 3, "material": "LDPE", "thickness_um": 40}
    ],
    "total_thickness_um": 72,
    "targets": {"otr_max": 10.0, "wvtr_max": 1.5},
    "achieved": {"otr_effective": 2.0, "wvtr": 0.8},
    "sealability": "good",
    "puncture_strength_n": 12.0,
    "map": {"mode": "map_gas_flush", "o2_pct": 0, "co2_pct": 0, "n2_pct": 100},
    "shelf_life": {"documented_days": 150, "status": "supported"},
    "cost_tier": 2,
    "sustainability": {"score": 30, "grade": "E"},
    "evidence_level": "optimal",
    "score": {"total": 72.5, "protection": 0.88, "cost": 0.75, "sustainability": 0.3}
  },
  "alternatives": [],
  "rejected": [
    {"code": "EXAMPLE-MONO", "rule_id": "R05_OTR", "message": "OTR above limit"},
    {"code": "EXAMPLE-BOTTLE", "rule_id": "R10_FORMAT", "message": "Format does not accept solid"},
    {"code": "BOPP/MetPET/LDPE", "mode": "vacuum", "rule_id": "R11_CRUSH", "message": "Vacuum would crush product"}
  ],
  "warnings": [],
  "explanation_mode": "llm",
  "explanation": {
    "summary": "Chosen for its oxygen and moisture barrier.",
    "protection": [], "cost": [], "sustainability": [], "caveats": []
  },
  "citations": []
}
```

`jurisdiction` is optional: `"FSSAI"` (default) or `"FDA"`. Each entry in `alternatives` has the same shape as `recommendation`, including `format_type`.

### 8.4 Status and Errors

| Case | Response |
|---|---|
| Invalid input | HTTP 422 with field errors |
| Unknown commodity | HTTP 404 |
| Nothing passes | HTTP 200, `status: "no_feasible_solution"`, `rejected` populated |
| Missing requirements | HTTP 200, `status: "insufficient_data"` |
| Database unavailable | HTTP 503 |

Add rate limiting on LLM-backed endpoints and a length cap on free text. API keys stay server-side.

---

## 9. Frontend Architecture

### 9.1 Component Hierarchy

```text
App
├── ConsultantPage
│   ├── CommodityPresetSelector
│   ├── InputWizard
│   │   ├── FoodPropertiesForm      (physical state, crush toggle, override badges, reset)
│   │   ├── StorageForm
│   │   ├── TransportForm
│   │   ├── JurisdictionSelect      (FSSAI default, FDA)
│   │   ├── PrioritySliders
│   │   └── NotesParser             (accept or reject patch)
│   └── ResultsDashboard
│       ├── SafetyWarnings          (always first)
│       ├── RecommendationCard
│       │   ├── LayerStackDiagram
│       │   ├── SpecTable           (format type, target vs achieved)
│       │   └── MapGasPanel
│       ├── ScoreBreakdownChart
│       ├── AlternativesComparison
│       ├── ExplanationPanel        (citation drawer)
│       └── RejectedOptionsAccordion
└── CatalogueBrowser
```

### 9.2 State Management

```ts
interface ConsultantState {
  commodityId: number | null;
  overrides: Partial<FoodProperties>;   // sparse: only edited fields
  storage: StorageConditions;
  transport: TransportConditions;
  priorities: { protection: number; cost: number; sustainability: number };
  jurisdiction: "FSSAI" | "FDA";        // default "FSSAI"
}

// FoodProperties includes:
//   physical_state: "solid" | "liquid" | "powder" | "semi_solid"
//   crush_sensitive: boolean

const effective = { ...preset, ...overrides };  // flatten preset.sensitivities first
```

- Presets are server state (TanStack Query); user edits live in Zustand.
- Changing preset clears overrides after confirmation.
- Resetting a field deletes its override key.
- Sliders rebalance to 100 %; moving them re-requests with `explain: false` (debounced).
- Mark the explanation stale after any input change.

### 9.3 Result Visualization

- Layer stack drawn outer to inner, widths proportional to thickness, food-contact side labelled.
- Gas mix as a labelled 100 % bar, hidden when no composition exists.
- Alternatives in columns with differences from the primary highlighted.
- Evidence level and `inferred` or `unverified` states shown with text, not colour alone.

---

## 10. Project Structure & Roadmap

### 10.1 Directory Structure

```text
food-packaging-recommender/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/v1/            # commodities, structures, parse, recommendations
│   │   ├── core/              # config, logging
│   │   ├── db/                # models, session, repositories
│   │   ├── schemas/           # Pydantic contracts
│   │   ├── engine/            # hydrate, filters, permeability, map, scoring
│   │   │   └── rules.yaml
│   │   ├── rag/               # retriever, query_builder
│   │   ├── llm/               # client, parser, explainer, verifier, prompts/
│   │   └── services/          # orchestrator
│   ├── ingest/                # parse, chunk, embed, units
│   ├── alembic/
│   ├── tests/                 # unit, golden_cases, integration
│   └── pyproject.toml
├── data/
│   ├── seed/                  # commodities, structures, compatibility CSVs
│   └── sources/               # documents and manifest
├── frontend/src/              # components, features, api, store, types
├── .env.example               # DATABASE_URL (Neon), LLM key and model, Chroma path
└── architecture.md
```

Database setup:

- `DATABASE_URL=postgresql+pg8000://USER:PASSWORD@HOST/DBNAME` (a `postgresql://...?sslmode=require` URL from Neon is rewritten automatically); never commit `.env`.
- Use Neon's direct (non-pooled) connection string when running Alembic migrations.
- Set `pool_pre_ping=True` in SQLAlchemy, since idle serverless compute can suspend and drop connections.
- Run database tests against a separate Neon branch, never the development data. Engine tests need no database.

### 10.2 Phased Roadmap

| Phase | Deliverables | Exit criteria |
|---|---|---|
| 1. Data foundation | Neon setup, migrations, seed loader, unit validation, 10–15 commodities covering all four physical states, 25–40 structures | All rows sourced and manually reviewed; constraints and `pytest` seed tests pass |
| 2. Rule engine | Hydration, filters, OTR logic, MAP, scoring, alternatives | `pytest` unit, property and expert-reviewed golden cases pass; no veto bypass |
| 3. API | Endpoints, contracts, error states | Integration tests pass with no LLM configured |
| 4. RAG | Ingestion, tagging, retrieval, evaluation set | Retrieval recall@10 meets an agreed target |
| 5. LLM | Parser, explainer, verifier, fallbacks | No unverified numbers or citations on the test set |
| 6. Frontend | Wizard, dashboard, comparison | Vitest suite passes; manual preset-to-result check |
| 7. Hardening (post-v1) | Logging, rate limits, deployment, Playwright E2E, GitHub Actions CI/CD, expert review | E2E passes in CI; domain sign-off on sample recommendations |

### 10.3 Testing Priorities

- Boundary tests at RH 50 and 85 %, temperature limits and requirement limits.
- Invariants: a structure never matches a `physical_state` outside `compatible_states`; `vacuum` is never returned for crush-sensitive foods.
- Golden cases: liquid vs. dry-snack pouch, leafy produce vs. bottle, potato chips vs. vacuum.
- Invariants: vetoed structures never appear; MAP sums to 100; weights never change which candidates pass.
- Determinism: same input and versions give the same engine output.

### 10.4 Resolved v1 Decisions

| Topic | Decision |
|---|---|
| Data curation and sign-off | Seed from USDA FoodData Central, UC Davis Postharvest Produce Facts Sheets, Linde MAPAX, FAO manuals and manufacturer TDS PDFs. Manual review before any load into PostgreSQL. |
| Default jurisdiction | `FSSAI`; `FDA` available as a selectable filter. |
| Pack geometry and fill weight | Deferred to v2. v1 validates against class-level `req_otr_*` and `req_wvtr_max` limits. |
| Recommendation history | Deferred to v2. v1 is strictly limited to the three core domain tables. |
