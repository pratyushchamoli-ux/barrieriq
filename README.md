# BarrierIQ — Neuro-Symbolic Food Packaging Recommendation System

BarrierIQ is a full-stack engineering decision workbench for selecting food packaging structures, Modified Atmosphere Packaging (MAP) gas compositions, and regulatory/food-safety controls.

Pure generative LLMs are unsuitable as standalone decision-makers in food packaging engineering: they hallucinate Oxygen and Water Vapour Transmission Rates (OTR/WVTR), invent non-summing or unsafe MAP gas mixtures, conflate wet and dry barrier test conditions, and miss anaerobic pathogen hazards such as psychrotrophic *Clostridium botulinum*. BarrierIQ enforces a strict neuro-symbolic separation of concerns:

1. **Deterministic Rule Engine (`backend/app/engine/`)** — Executes 100% of hard-constraint filtering (`R01`–`R11`), humidity- and temperature-adjusted permeability math, MAP gas resolution, food-safety flag evaluation, and weighted multi-objective scoring with zero LLM or network dependencies.
2. **Local RAG Knowledge Base (`backend/app/rag/`)** — Retrieves page-numbered excerpts from food packaging handbooks, MAP tables, technical datasheets, and `FSSAI` / `FDA` regulations indexed locally in ChromaDB.
3. **Constrained LLM Layer (`backend/app/llm/`)** — Uses Gemini strictly to (a) parse free-text product descriptions into structured inputs without fabricating lab values, and (b) explain locked engine outputs behind a post-generation anti-hallucination verifier (`verify_explanation()`) with automatic fallback to a deterministic template.

---

## System Architecture

```mermaid
flowchart LR
    UI["React 18 + TypeScript UI (localhost:5173)"] -->|"REST JSON"| API["FastAPI Backend (/api/v1)"]
    API -->|"POST /parse"| PARSER["Gemini Input Parser + Lab-Field Sanitizer"]
    PARSER -->|"Requires User Confirmation"| UI
    API -->|"Load Catalog"| DB[("Neon PostgreSQL (SQLAlchemy 2.x + pg8000)")]
    DB --> ENGINE["Deterministic Rule Engine (R01-R11 + rules.yaml)"]
    API -->|"POST /recommendations"| ENGINE
    ENGINE -->|"Locked EngineResult"| RAG["ChromaDB Retriever (ONNX all-MiniLM-L6-v2)"]
    RAG -->|"Page-Numbered Citations"| EXPLAIN["Gemini Grounded Explainer"]
    ENGINE -->|"Locked EngineResult"| EXPLAIN
    EXPLAIN --> VERIFY{"Post-Generation Verifier"}
    VERIFY -->|"Valid IDs & Locked Values"| OUT["llm_grounded Response"]
    VERIFY -->|"Rejected / Timeout / Offline"| TPL["Deterministic template_fallback"]
```

---

## Key Engineering Features

### Deterministic Decision Engine
- **11-Stage Hard-Constraint Pipeline (`R01`–`R11`):** Enforces explicit `unsuitable` compatibility vetoes (`R01_VETO`), physical-state format gating (`R10_FORMAT`), storage/transit temperature bounds (`R02_TEMP`), regulatory compliance (`R03_REGULATORY`), fat/acid food-contact safety (`R04_FOOD_CONTACT`), OTR ceilings and breathable produce floors (`R05_OTR`), WVTR ceilings (`R06_WVTR`), light barrier (`R07_LIGHT`), sealability and high-stress puncture resistance (`R08_MECHANICAL`), produce respiration cutoffs (`R09_RESPIRATION`), and mode-level vacuum vetoes on crush-sensitive foods (`R11_CRUSH`).
- **Humidity- & Temperature-Aware Permeability:** Computes effective relative humidity from storage, transit, and food water activity ($a_w$); log-linearly interpolates `otr_dry` (23 °C / 50% RH) to `otr_wet` (23 °C / 85–90% RH) on humidity-sensitive structures; applies $Q_{10}$ heat scaling above 23 °C without granting artificial cold-storage credit on breathable produce floors.
- **Documented Structural & Safety Fallbacks:** Evaluates `R08_MECHANICAL` via a configurable rigid-format / tough-laminate thickness fallback when `puncture_strength_n` is unreported in public datasheets (emitting an explicit audit warning). Applies a conservative low-acid assumption ($\text{pH} > 4.6$, flagged `ph_unverified = true`) whenever $a_w > 0.85$ and commodity pH is `NULL`, ensuring `LOW_ACID_AMBIENT` and `ANAEROBIC_PATHOGEN_RISK` warnings are never silently skipped.
- **Bounded `below_target` Shelf-Life Handling:** Keeps documented MAP pairings eligible with `shelf_life.status = "below_target"`, an accelerated-validation warning, and a bounded shelf-life score penalty (`> unverified`) so unverified `inferred` structures never displace documented MAP pairings due to missing shelf-life data.
- **Byte-for-Byte Reproducibility & Auditability:** All thresholds and weights live in [`backend/app/engine/rules.yaml`](backend/app/engine/rules.yaml). Each response carries a deterministic 12-char SHA-256 `request_id`, engine/ruleset/data version stamps (`1.0.0` / `r1.0` / `d1.0`), component score breakdowns, and a complete `rejected` trace recording exact rule IDs and measured-vs-limit values.

### Grounded RAG & Anti-Hallucination Guardrails
- **1,249 Indexed Chunks Across 9 Reference PDFs:** Page-ordered extraction via PyMuPDF with section/clause-aware overlapping chunking, deterministic `chunk_id` hashes, boolean material/topic metadata tags, and strict jurisdiction filtering (`never` relaxed on regulatory queries).
- **Post-Generation Verifier (`verify_explanation`):** Validates that every ID in `cited_chunk_ids` exists in the request's retrieved `citations`, confirms the locked primary structure code is named without endorsing rejected-only structures, verifies stated $\text{O}_2 / \text{CO}_2 / \text{N}_2$ percentages match the resolved MAP tuple, blocks positive `vacuum` claims on `crush_sensitive` products, and requires non-empty `safety_notes` whenever `safety_flags` are active.
- **No-Invention Input Sanitizer (`_sanitize_lab_fields`):** Strips any lab metric (`req_otr_min`, `req_otr_max`, `req_wvtr_max`, `water_activity`, `ph_min`, `ph_max`, `moisture_pct`, `fat_pct`) from `POST /api/v1/parse` output unless explicitly written as a numeric value in the user's text.
- **Zero-Crash Resilience:** Missing `GEMINI_API_KEY`, upstream LLM timeouts/503s, or verifier rejections never trigger an HTTP `500` on `POST /api/v1/recommendations`; the endpoint returns HTTP `200` with `explanation_mode: "template_fallback"` and intact deterministic results.

### Curated Dataset & Regulatory Mapping
- **12 Seeded Food Commodities (`data/seed/commodities.csv`):** Spanning dry fried snacks, respiring fresh-cut produce, UHT/pasteurized dairy, fresh chilled meat, bakery, acidic beverages, nuts, and hygroscopic powders, traced to USDA FoodData Central, Virginia Tech `FST-485`, K-State pH charts, Linde MAPAX, and CIRCULABILITY (Poças 2023).
- **19 Commercial Packaging Structures (`data/seed/structures.csv`):** Covering all 5 `format_type` categories (`flexible_pouch`, `lidding_film`, `rigid_bottle`, `rigid_tray`, `aseptic_carton`), with 19/19 structures mapped at the polymer/material class level to **FSSAI Packaging Regulations, 2018** (Schedules I–III) and **FDA 21 CFR Parts 176–177**.
- **46 Compatibility & Veto Rows (`data/seed/compatibility.csv`):** 35 positive pairings (`optimal`, `acceptable`, `conditional`) with literature-grounded MAP gas compositions and 11 explicit `unsuitable` vetoes.

### Engineering Workspace UI
- **Dual-Tab Scientific Workbench:** Clean light-theme workspace with live component health indicator (`DB`, `RAG`, `LLM`), **Packaging Recommender** view, and filterable **Material & Commodity Catalog** browser.
- **Human-in-the-Loop Quick Fill:** Free-text parser with 3 demo prompts and a **Review Parsed Inputs** confirmation banner displaying `assumptions`, `missing_fields`, and `unmapped_notes` before running recommendations.
- **Technical Visualizations:** Proportional outer-to-inner cross-section layer stack (`Food Contact` inner layer labelled), Target vs. Achieved OTR/WVTR cards, proportional 100% $\text{O}_2 / \text{CO}_2 / \text{N}_2$ stacked MAP bar, sub-score bars, `LLM Grounded` / `Template Fallback` / `Explanation Off` badges, citation cards highlighting `cited_chunk_ids`, and a gate-filterable rejection audit table.

---

## Tech Stack

| Layer | Technology | Details in Repository |
|---|---|---|
| **Frontend** | React 18, TypeScript 5.7, Vite 5, Tailwind CSS 3 | `lucide-react` icons; `@rollup/wasm-node` override for Windows Application Control compatibility |
| **Backend API** | Python 3.14 (requires `>=3.11`), FastAPI (`>=0.115,<0.125`), Uvicorn | Pydantic v2 strict schemas (`extra="forbid"`), sync threadpool handlers, lifespan resource management |
| **Database** | Neon Serverless PostgreSQL, SQLAlchemy 2.x, Alembic, `pg8000` | Pure-Python TLS driver (`ssl.create_default_context()`), PostgreSQL `ENUM`s, `JSONB` & `CHECK` constraints, `GIN` indexes |
| **Vector Store & Embeddings** | ChromaDB (`1.5.x`), ONNX Runtime (`1.32.x`), PyMuPDF | Local persistent index (`data/chroma/`), built-in ONNX `all-MiniLM-L6-v2` (384-dim, zero PyTorch dependency) |
| **LLM Integration** | Official `google-genai` SDK (`>=3.0`) | `GeminiLLMClient` (`gemini-4-hydrogen` default), native `response_json_schema`, millisecond `HttpOptions` timeout + transient `503` retry |
| **Testing & Verification** | Pytest, Hypothesis (`<6.130`), HTTPX, Vitest, React Testing Library | 160 backend tests (schema, unit, property-based, golden, RAG, LLM, API) + 5 frontend JSDOM integration tests |

---

## Repository Structure

```text
.
├── architecture.md                     # Full system specification (DDL, rules R01-R11, RAG, LLM, API, UI)
├── .env.example                        # Backend environment template (Neon URLs, CORS, Chroma, Gemini)
├── .gitignore                          # Excludes .env, .venv/, data/chroma/, data/raw/, data/sources/*.pdf, dist/
├── backend/
│   ├── alembic.ini                     # Alembic configuration
│   ├── alembic/                        # Migration environment and 0001_initial_schema.py
│   ├── pyproject.toml                  # Python dependencies and pytest configuration
│   ├── app/
│   │   ├── main.py                     # FastAPI app factory, CORS, and lifespan management
│   │   ├── api/                        # v1 routes.py and Pydantic request/response schemas.py
│   │   ├── core/                       # Environment settings (config.py) and JSON error handlers (errors.py)
│   │   ├── db/                         # SQLAlchemy 2.x models.py, pg8000 session.py, repositories.py
│   │   ├── engine/                     # Pure deterministic engine + externalized rules.yaml
│   │   ├── rag/                        # PDF chunker/indexer (ingest.py), Chroma store.py, retriever.py
│   │   └── llm/                        # google-genai client.py, explainer.py, verifier.py, parser.py
│   ├── ingest/                         # Canonical unit normalizer (units.py), CSV validators, seed_db.py
│   └── tests/                          # test_seed, test_engine_rules/properties/golden, test_api, test_rag, test_llm
├── data/
│   ├── missing_values.md               # Transparent audit log of NULL fields and provenance caveats
│   ├── seed/                           # Curated commodities.csv, structures.csv, compatibility.csv, rubric.md
│   └── sources/                        # manifest.json + USDA FoodData Central archives (raw PDFs gitignored)
└── frontend/
    ├── .env.example                    # Frontend API base URL template (VITE_API_BASE_URL)
    ├── package.json                    # React 18, Vite 5, Tailwind CSS 3, Vitest, @rollup/wasm-node override
    ├── vite.config.ts                  # Dev server pinned to localhost:5173 + Vitest JSDOM config
    └── src/
        ├── api/client.ts               # Typed fetch wrapper for all /api/v1 endpoints
        ├── types/api.ts                # Verbatim TypeScript mirrors of backend Pydantic schemas
        ├── components/                 # Navbar.tsx, InputPanel.tsx, ResultsDashboard.tsx, CatalogBrowser.tsx
        └── __tests__/App.test.tsx      # Vitest + React Testing Library integration tests
```

> **Gitignored Artifacts:** `.env`, `.venv/`, `data/chroma/` (local ChromaDB vector store), `data/raw/`, `data/sources/*.pdf` and `*.html` (downloaded third-party reference manuals/regulations), `frontend/node_modules/`, and `frontend/dist/` are intentionally excluded from version control.

---

## API Endpoints

Base URL: `http://127.0.0.1:8000` (versioned prefix `/api/v1`). All error responses follow a uniform JSON envelope: `{"error": {"code": "...", "message": "...", "details": ...}}`.

| Method | Path | Purpose | Status Codes |
|---|---|---|---|
| `GET` | `/api/v1/health` | Readiness probe reporting PostgreSQL, ChromaDB chunk count, LLM provider status, and engine/ruleset versions | `200`, `503` |
| `GET` | `/api/v1/commodities` | List all 12 seeded food commodity presets (`id`, `slug`, `name`, `category`, `physical_state`) | `200`, `503` |
| `GET` | `/api/v1/commodities/{key}` | Fetch full physicochemical, barrier, storage, and provenance details by numeric `id` or `slug` | `200`, `404`, `503` |
| `GET` | `/api/v1/packaging-structures` | List packaging structures with optional `format_type` and `physical_state` query filters | `200`, `422`, `503` |
| `GET` | `/api/v1/packaging-structures/{code:path}` | Fetch full multi-layer specification, temperature window, barrier data, and provenance by `code` | `200`, `404`, `503` |
| `POST` | `/api/v1/parse` | Parse natural-language product notes into a confirmation-gated preset/custom payload (no invented lab values) | `200`, `404`, `422`, `503` |
| `POST` | `/api/v1/recommendations` | Execute deterministic rule engine, retrieve RAG citations, and generate verified grounded/template explanation | `200`, `404`, `422`, `503` |
| `GET` | `/docs` | Interactive OpenAPI / Swagger UI documentation (`/openapi.json` for raw schema) | `200` |

> **Note on Slash-Delimited Structure Codes:** Commercial laminate codes contain `/` (e.g., `BOPP/MetPET/LDPE` or `LDPE/BOARD/LDPE/AL/LDPE-CARTON`). FastAPI mounts the detail route with `{code:path}`, and the frontend encodes each path segment individually rather than `%2F`-encoding slashes.

---

## Local Setup & Running Locally

### 1. Prerequisites
- **Python 3.11+** (developed and verified on **Python 3.14.6**)
- **Node.js 20+** and **npm** (verified on Node `v26.13.0` / npm `12.2.2`)
- **Neon PostgreSQL** database (a primary `DATABASE_URL` branch; plus a separate `TEST_DATABASE_URL` branch if running DB-backed `pytest` suites)
- **Gemini API Key** *(optional)* — required only for live `POST /api/v1/parse` and `llm_grounded` explanations; when omitted, `POST /api/v1/recommendations` automatically runs in `template_fallback` mode.

### 2. Environment Configuration
Copy the root environment template to `.env` and populate `DATABASE_URL` (and optionally `TEST_DATABASE_URL` and `GEMINI_API_KEY`):

```powershell
Copy-Item .env.example .env
# Optional: override VITE_API_BASE_URL (defaults to http://127.0.0.1:8000)
Copy-Item frontend\.env.example frontend\.env
```

`postgresql://...?sslmode=require` connection strings from Neon are automatically normalized to `postgresql+pg8000://` with a system TLS context.

### 3. Backend Installation, Schema Migration & Seeding
Run Python tooling via `python -m ...` through the virtual environment interpreter (this avoids unsigned `.exe` script-shim blocks on Windows Smart App Control / Application Control systems):

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e "backend[dev]"

cd backend
..\.venv\Scripts\python -m alembic upgrade head
..\.venv\Scripts\python -m ingest.seed_db
```

Expected seed loader output:
```text
{'food_commodities': 12, 'packaging_structures': 19, 'food_packaging_compatibility': 46}
```

### 4. Building the Local RAG Vector Index *(Optional)*
After placing the reference PDFs listed in [`data/sources/manifest.json`](data/sources/manifest.json) into `data/sources/`, build the persistent ChromaDB index (`data/chroma/`):

```powershell
cd backend
..\.venv\Scripts\python -m app.rag.ingest
```

*(On first run, Chroma caches the ~79 MB ONNX `all-MiniLM-L6-v2` model locally. If `data/chroma/` has not been built, the API still starts cleanly and degrades gracefully with `citations: []`.)*

### 5. Frontend Installation
```powershell
cd frontend
npm install
```
*(Note: `frontend/package.json` pins `"rollup": "npm:@rollup/wasm-node@^4.24.0"` under `overrides` so Vite and Vitest run without native `.node` DLL blocks under Windows Application Control.)*

### 6. Running BarrierIQ (Two Terminals)

**Terminal 1 — FastAPI Backend (`http://127.0.0.1:8000`, Swagger UI at `http://127.0.0.1:8000/docs`):**
```powershell
cd backend
..\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 2 — React + Vite Frontend (`http://localhost:5173`):**
```powershell
cd frontend
npm run dev
```

---

## Verification & Automated Tests

### Backend Test Suite (`160` tests)
Default `pytest` runs completely offline with respect to the LLM (`159 passed, 1 skipped` against `TEST_DATABASE_URL` and `data/chroma/`):

```powershell
cd backend
..\.venv\Scripts\python -m pytest -v
```

- `tests/test_seed.py` (**29 tests**): Canonical unit normalization, layer/MAP validators, PostgreSQL `CHECK` constraints, and idempotent seeding.
- `tests/test_engine_rules.py` (**51 tests**): Every gate `R01`–`R11`, wet-OTR interpolation, $Q_{10}$ temperature scaling, `R08` structural fallback, `R11` vacuum veto, `physical_state` override behavior, conservative `NULL`-pH flags, `below_target` shelf-life handling, and exact §8.3 weighted score math (`72.5`).
- `tests/test_engine_properties.py` (**5 Hypothesis tests**): Byte-for-byte determinism, score bounds (`[0, 100]`), zero hard-constraint violations in returned candidates, weight-invariance of survivor sets, and OTR/WVTR tightening monotonicity.
- `tests/test_engine_golden.py` (**17 tests**): Scientific regression checks on the seeded Neon/CSV dataset, including the 120-day `potato-chips` `N2`-flush regression test.
- `tests/test_api.py` (**36 tests**): Lifespan, CORS, `/health`, `/commodities`, `/packaging-structures`, `/recommendations`, `404`/`422`/`503` error envelopes, and Chroma-absent degradation.
- `tests/test_rag.py` (**9 tests**): Provenance metadata rejection checks, chunk overlap, corpus completeness, idempotent re-ingestion, and multi-aspect retrieval smoke tests.
- `tests/test_llm.py` (**13 tests**): Mocked grounded explanations, verifier rejection downgrades (fabricated `chunk_id`, contradicted structure/MAP mix, missing safety notes), timeout/503 resilience, `explain=false` bypass, parser lab-number sanitization, plus 1 opt-in live Gemini end-to-end test:

```powershell
cd backend
$env:RUN_LIVE_LLM_TESTS = "1"
..\.venv\Scripts\python -m pytest tests/test_llm.py -v -k "live_"
```

### Frontend Test Suite (`5` tests) & Production Build
```powershell
cd frontend
npm test
npm run build
```

---

## Flagship Demo Scenarios

| Scenario / Preset | Primary Structure (`format_type`) | Resolved Atmosphere / MAP | Triggered Safety Flags, Warnings, or Key Vetoes |
|---|---|---|---|
| **`potato-chips`** *(120-day target)* | `BOPP/MetPET/LDPE` (`flexible_pouch`) | `map_gas_flush` (`0% O2 / 0% CO2 / 100% N2`) | `vacuum` mode vetoed by `R11_CRUSH`; `LDPE-MONO-30` rejected by `R01_VETO`; `shelf_life.status = "below_target"` warning (20d Linde benchmark < 120d) requiring accelerated validation |
| **`baby-spinach`** *(chilled respiring)* | `BOPP-OPP-25` (`flexible_pouch`, followed by `OPP/LDPE-LID`) | `emap_breathable` (`5% O2 / 10% CO2 / 85% N2` equilibrium target) | Passes breathable floor (`req_otr_min = 1500`); foil/metallised laminates rejected by `R01_VETO` / `R05_OTR`; emits `breathability_unverified` cold-permeation warning |
| **`whole-milk-uht`** *(ambient liquid)* | `LDPE/BOARD/LDPE/AL/LDPE-CARTON` (`aseptic_carton`) | `aseptic` (no synthetic gas mix) | Fires `LOW_ACID_AMBIENT` (`ph_unverified = true`, $a_w > 0.85$); dry pouches rejected by `R10_FORMAT` / `R01_VETO` |
| **`fresh-beef`** *(chilled red meat)* | `PP/PVDC/PP-TRAY` (`rigid_tray`, followed by `PVDC-PET/LDPE-LID`) | `map_gas_flush` (`70% O2 / 30% CO2 / 0% N2`) | High-$\text{O}_2$ oxymyoglobin MAP avoids false anaerobic flag at 5d; requesting >10d chilled `vacuum` triggers `ANAEROBIC_PATHOGEN_RISK` |
| **`milk-powder`** *(hygroscopic powder)* | `PET/Al/CPP` (`flexible_pouch`, sole survivor) | `map_gas_flush` (`0% O2 / 0% CO2 / 100% N2`) | Ultra-tight `req_otr_max = 1.0`, `req_wvtr_max = 1.7`, and `high` light sensitivity eliminate all 18 non-foil structures via `R10_FORMAT`, `R05_OTR`, `R07_LIGHT`, and `R01_VETO` |

---

## Known v1 Limitations & Engineering Tradeoffs

All unpopulated datasheet fields are left explicitly `NULL` in `data/seed/*.csv` rather than estimated or interpolated, and are audited in [`data/missing_values.md`](data/missing_values.md):

- **Puncture Force Datasheets (`puncture_strength_n` is `NULL` across all 19 structures):** Public reference handbooks and downloaded film datasheets do not report puncture resistance in canonical Newtons (`N`) under a uniform test method. Under `handling_stress = "high"`, `R08_MECHANICAL` evaluates structures via the documented rigid-format / `>= 60 µm` / tough-laminate (`PA`, `PET`, `MetPET`, `AlOx-PET`, `Al`) fallback in `rules.yaml` and emits an explicit warning.
- **Unverified Commodity pH (`ph_min` / `ph_max` is `NULL` on 10 of 12 commodities):** Only `baby-spinach` (`5.50–6.80`) and `orange-juice` (`3.30–4.19`) appear directly in the ingested K-State pH chart. For any commodity with `NULL` pH and $a_w > 0.85$, the safety evaluator conservatively assumes $\text{pH} > 4.6$ and tags the resulting safety flag with `ph_unverified = true`.
- **Polymer-Class Regulatory Mapping (`FSSAI` / `FDA`):** Regulatory tags reflect base-polymer eligibility under FSSAI Packaging Regulations, 2018 (Schedules I–III) and FDA `21 CFR 176/177`. Commercial food deployment still requires converter-specific migration testing and an NABL-accredited Certificate of Conformity (FSSAI Reg. 3(14)).
- **Vector-Outlined Datasheet Skip (`Cosmo_BOPP_89931184255.pdf`):** Exported as CorelDRAW vector curves with zero selectable text glyphs; `python -m app.rag.ingest` skips it without OCR fabrication and logs it under `skipped_sources` while indexing `Cosmo_BOPP_1714717362.pdf` and the remaining 8 text-bearing PDFs (`1,249` total chunks).
