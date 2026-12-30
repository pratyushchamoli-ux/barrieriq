# Rubric & Literature Derivation Rules for Packaging Structure Fields

Applies to `data/seed/structures.csv`. Measured specifications (`total_thickness_um`, `layers[].thickness_um`,
`otr_dry`, `otr_wet`, `wvtr`, `puncture_strength_n`) are never derived from this rubric — they come strictly
from downloaded sources in `data/sources/` and `data/raw/`.

Every row using this rubric carries `"rubric-assigned (pending user review)"` in `source`, alongside the
exact measured-spec citations and fallback/condition tags.

---

## 1. `cost_tier` (1 = lowest cost … 5 = highest cost), by material & conversion complexity
Grounded in relative material costs in `FAO_Food_Packaging_Manual.pdf`, p. 42, Table 5
(`PE 1.35 < PP 2.60 < PP/PE laminate 4.48 < BOPP-met laminate 6.87`) and conversion complexity in
`Food_Packaging_Technology.pdf` Ch. 7–8:

| Tier | Construction |
|---|---|
| 1 | Single polyolefin monolayer film, bottle, or thermoformed tub/tray (`LDPE`, `HDPE`, `BOPP`, `PP`) |
| 2 | Single `PET` bottle/tray, or 2-layer polyolefin laminate (`OPP/LDPE`) |
| 3 | 2- or 3-layer laminate with metallised or coated barrier layer (`MetPET/LDPE`, `BOPP/MetPET/LDPE`, `PVdC-BOPP/LDPE`, `PVdC-PET/LDPE`, `AlOx-PET/LDPE`) |
| 4 | Multilayer barrier coextrusion / laminate with `PA` or `PVdC` core (`OPA/PVdC/CPP`, `PP/PVdC/PP` tray) |
| 5 | Aluminium-foil laminate, retort-grade `AlOx-PET/ONY/RCPP` pouch, or multilayer `aseptic_carton` |

---

## 2. `sustainability_score` (0–100), by mechanical recyclability (`Food_Packaging_Technology.pdf` pp. 235–237)
`Food_Packaging_Technology.pdf` p. 235 notes that mono-material `PET` bottles (Code 1), `HDPE` milk bottles
(Code 2), and `PE`/`PP` mono-structures can be mechanically segregated and reground, whereas mixed multi-polymer,
metallised, PVdC-containing, and foil/paperboard composites cannot be mechanically recycled as pure resin:

| Score | Grade (§5.5) | Construction |
|---|---|---|
| 80 | A | Mono-material polyolefin (`LDPE`, `HDPE`, `BOPP`, `PP`) or mono-`PET` (`PET` bottle, `APET` tray), no incompatible barrier layer |
| 60 | B | Mono-material with thin inorganic vapour-deposited coating only |
| 40 | C | Two-polyolefin laminate (`OPP/LDPE` — compatible olefin family per `FAO` p. 28) |
| 20 | E | Multi-polymer laminate with `MetPET`, `AlOx-PET/PA/PP`, or `PVdC` coating/layer (`Food_Packaging_Technology.pdf` p. 206 notes chlorine/incineration concern for PVdC) |
| 10 | E | Aluminium-foil laminate (`PET/Al/CPP`) or `LDPE/Paperboard/LDPE/Al/LDPE` composite carton |

---

## 3. Polymer-Derived Functional Fields (from `Food_Packaging_Technology.pdf` & `FAO_Food_Packaging_Manual.pdf`)

1. **`temp_min_c` / `temp_max_c` (°C):**
   - `LDPE`-sealed structures & `HDPE` film: `-40 °C` (`Food_Packaging_Technology.pdf` p. 175 deep-freeze) to `80 °C` (below `LDPE` `100–120 °C` melting range, p. 313); `HDPE` rigid bottle: `-40 °C` to `100 °C` (p. 191 boil-in-bag / `FAO` p. 54 hot-fill).
   - `BOPP` / `OPP` films: `-20 °C` (p. 175 & p. 192: OPP suitable for frozen storage) to `90 °C` (below `Cosmo_BOPP_89931184255.pdf` `105 °C` seal initiation & `FAO` p. 55 `90–130 °C` seal range).
   - Non-oriented `PP` / `CPP` / `RCPP` trays & retort pouches: `0 °C` for monolayer/coextruded `PP` trays (p. 192: cast PP becomes brittle below `0 °C`); `-20 °C` when laminated with `PET`/`OPA` (p. 192); upper limit `100 °C` for non-retort microwaveable `PP` (p. 175, p. 314), `121 °C` for standard retort pouches/trays (p. 175, p. 224, `Toray_Barrialox_TDS.pdf` p. 1), and `135 °C` for high-temp retort `Barrialox 1011 SBR2` (`Toray_Barrialox.html` table & `Food_Packaging_Technology.pdf` p. 230).
   - `APET` tray & `PET` bottle: `-40 °C` (`APET` tray, p. 194) / `-20 °C` (`PET` bottle) to `65 °C` (below `FAO` p. 53 `70 °C` `PET` softening threshold).
   - `LDPE/Paperboard/LDPE/Al/LDPE` liquid carton: `0 °C` to `80 °C` (chilled & hot-fill/aseptic ambient liquid distribution, p. 266).

2. **`sealability` (`poor` | `fair` | `good` | `excellent`):**
   - Derived from `Food_Packaging_Technology.pdf` p. 223 Table 7.1 (`LDPE = 1 Excellent`, `OPP coated = 1 Excellent`, `Cast PP = 2 Very Good`, `OPP = 2 Very Good`, `PET = 4 Poor`):
     - `LDPE` inner sealant or `PVdC`-coated `OPP` -> `excellent`
     - `CPP`/`RCPP`, coextruded heat-seal `BOPP`, or screw-cap `rigid_bottle` (p. 221) -> `good`
     - `APET` tray requiring lidding film (p. 194, Table 7.1) -> `fair`

3. **`light_barrier` (`none` | `partial` | `full`):**
   - `full`: contains `Al` foil, `MetPET`, or `Paperboard + Al` (`FAO` p. 20, p. 22 Table 1, p. 50; `Food_Packaging_Technology.pdf` p. 183).
   - `partial`: cavitated pearlised `BOPP` (`Cosmo_BOPP_89931184255.pdf`: opacity 70–80%, UV barrier) or translucent `HDPE`/`PP` rigid wall (`FAO` p. 55: HDPE light transmission 84%; `Food_Packaging_Technology.pdf` p. 183).
   - `none`: transparent clear structures (`LDPE`, clear `BOPP`, `Barrialox` with 89% total transmittance on `Toray_Barrialox_TDS.pdf` p. 1, `PVdC-PET/LDPE`, `OPA/PVdC/CPP`, `APET`, clear `PET` bottle).

4. **`fat_acid_safe` (`true` | `false`):**
   - `false`: plain `LDPE` monolayer (`FAO` p. 53: *"Low density polyethylene ... is unsuitable for oils"*; `Food_Packaging_Technology.pdf` p. 190).
   - `true`: `PP`/`BOPP`/`CPP`/`RCPP` (p. 192, p. 225), `PET`/`APET` (p. 195), `HDPE` (`FAO` p. 54), `PVdC` (p. 200, `FAO` p. 54), `PA` (p. 198), and multilayer barrier laminates/cartons documented for fatty snacks, meats, dairy, edible oils, and acidic fruit juices (p. 175, p. 194, p. 266).
