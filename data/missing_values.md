# Missing Values & Manual Review Log (Phase 1 — Post-Patch)

All numeric values in `data/seed/*.csv` trace directly to files in `data/sources/` or `data/raw/`.
Following the pre-Phase-2 data patch:
- **All 12 commodities** now have populated `moisture_pct`, `fat_pct`, `water_activity`, `req_otr_max`, and `req_wvtr_max` (plus breathable `req_otr_min = 1500` on `baby-spinach` and `romaine-lettuce`).
- **All 19 packaging structures** now have `"FSSAI"` and `"FDA"` populated in `compliance` via `FSSAI_Packaging_Regulations_2018.pdf` (Reg. 3(12) & Schedules I–III) and FDA `21 CFR 176/177`.

Below are the remaining `NULL` fields and provenance caveats for review.

---

## 1. Remaining Blocked Downloads (Optional Enhancements)

| File | URL | Status | Remaining Impact |
|---|---|---|---|
| `UCDavis_Produce_Facts_Sheets.html` | `https://postharvest.ucdavis.edu/produce-facts-sheets` | HTTP 403 | `default_storage.rh_pct` & romaine cultivar-specific `respiration_rate` |
| 12 Toray Europe TDS PDFs (`Lumirror`, `Torayfan`, `Claryl`) | `https://www.torayfilms.eu/en/technical-datasheet/` (Salesforce proxy links) | HTTP 403 | Dry `23 °C / 50% RH` OTR and puncture force datasheets |

`FSSAI_Packaging_Regulations_2018.pdf` (15 pp., Version-IV 09.09.2022) and `FoodData_Central_sr_legacy_food_csv_2018-04.zip` are now saved in `data/sources/` and logged in `data/sources/manifest.json`.

---

## 2. `data/seed/commodities.csv` (12 rows) — Remaining `NULL` & Caveated Fields

1. **`ph_min` / `ph_max` (`NULL` on 10 of 12 rows):** Populated for `baby-spinach` (`5.50–6.80`) and `orange-juice` (`3.30–4.19`) from `KState_pH_chart.pdf` p. 2. Left `NULL` on the other 10 commodities because `KState_pH_chart.pdf` does not tabulate fluid milk, beef, poultry, bread, yogurt, cream cheese, milk powder, chips, almonds, or romaine lettuce. (Note for Phase 2 safety flags `ANAEROBIC_PATHOGEN_RISK` / `LOW_ACID_AMBIENT`: consider adding a literature pH source or conservative low-acid assumption when `pH` is `NULL`.)
2. **`respiration_rate` / `respiration_ref_temp_c` (`NULL` on `romaine-lettuce`):** Populated on `baby-spinach` (`43` mL CO2/(kg·h) at `10 °C`, `Linde_MAPAX_Brochure_EN.pdf` p. 51 `'Spinach (Prickly True)'`). Left `NULL` on `romaine-lettuce` because Linde p. 51 lists `'Lettuce (Kordaat)'` (`9`) and `'Lettuce (Kloek)'` (`17`) rather than romaine; `romaine-lettuce` still triggers breathable produce rules via `req_otr_min = 1500`.
3. **`req_wvtr_max` reference-condition tag:** `CIRCULABILITY_Pocas_2023.pdf` Slides 13 & 21 report food-group WVTR boxes at `23 °C / 85→0% RH`. Per approved Phase 1 patch instructions, those ceilings are stored in `req_wvtr_max` as conservative upper bounds and tagged `"class-level requirement (23°C/85% RH reference from CIRCULABILITY_Pocas_2023.pdf)"` in `source`.
4. **`water_activity` category midpoints:** Populated from `VT_FST-485.pdf` Table 1, `FDA_Water_Activity_Guide.html`, and `Food_Packaging_Technology.pdf` p. 55, with the full published range recorded in `source`.
5. **`sensitivities` & `crush_sensitive`:** Carry `"assigned (pending user review)"` in `source`.

---

## 3. `data/seed/structures.csv` (19 rows) — Remaining `NULL` & Caveated Fields

1. **`puncture_strength_n` (`NULL` on all 19 rows):** Not tabulated in Newtons under a declared test method in the downloaded sources (`architecture.md` §4.5). In Phase 2, `R08_MECHANICAL` will reject when `handling_stress = "high"` unless puncture strength values are supplied from film TDS or relaxed in `rules.yaml`.
2. **`otr_wet` (`NULL` on 16 non-humidity-sensitive rows):** Populated (`1.0`, `0.1`, `0.6` cc/m²/day @ `23 °C × 90% RH`, JIS K7126-2) on the 3 `humidity_sensitive = true` Toray Barrialox structures. EVOH structures remain deferred until a `23 °C / 85–90% RH` wet-OTR datasheet is added.
3. **Regulatory compliance (`FSSAI|FDA` on all 19 rows):** Mapped by polymer/material class under `FSSAI_Packaging_Regulations_2018.pdf` Reg. 3(12) & Schedules I–III (`IS 10146/2508/7328`, `IS 10910`, `IS 12252`, `IS 12247`, `IS 10151`, `IS 15392/8970`, `IS 1776`) and FDA `21 CFR 176/177`, tagged `"pending supplier CoC"` (Reg. 3(14) NABL certificate of conformity required before commercial food use).
4. **Nominal rigid wall / board gauges & rubric fields:** `PET-BOTTLE`, `HDPE-BOTTLE`, and `LDPE/BOARD/LDPE/AL/LDPE-CARTON` carry `"pending TDS review"` on wall/board caliper; `cost_tier`, `sustainability_score`, and polymer functional fields follow `data/seed/rubric.md` (`"rubric-assigned (pending user review)"`).

---

## 4. `data/seed/compatibility.csv` (46 rows, including 11 `unsuitable` vetoes)

- `expected_shelf_life_days` and `reference_temp_c` remain `NULL` on the 11 `unsuitable` veto rows and on 8 positive pairings where the cited literature confirms package suitability without a single day count.
