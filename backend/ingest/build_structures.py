"""Build data/seed/structures.csv (19 commercial packaging structures across all 5 format_type values).

Strict provenance & no-invention policy:
- Every measured spec (layers[].thickness_um, total_thickness_um, otr_dry, otr_wet, wvtr) comes from
  a file in data/sources/ or data/raw/. puncture_strength_n is left NULL (not tabulated in sources).
- Wet-only datasheets (Toray Barrialox @ 23 C / 90% RH, JIS K7126-2) use `units.otr_dry_from_wet_fallback`
  and carry `"wet-only conservative fallback (23°C/90% RH)"` in `source`.
- WVTR measured at 38 C / 90% RH (ASTM F1249) or 40 C / 90% RH (JIS Z 0208 / K7129-2) is normalized via
  `units.normalize_wvtr` and records `units.wvtr_condition_note(...)` in `source`.
- Literature OTR/WVTR ranges without stated test conditions use the conservative upper bound (or midpoint
  for breathable produce films) and carry `"condition not stated; conservative bound from <source>"`.
- Polymer-derived & rubric fields follow `data/seed/rubric.md` and carry `"rubric-assigned (pending user review)"`.
"""
from __future__ import annotations

import csv
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from ingest.units import Measurement, normalize_otr_wet, normalize_wvtr, otr_dry_from_wet_fallback, wvtr_condition_note

OUT = pathlib.Path(__file__).resolve().parents[2] / "data" / "seed" / "structures.csv"
REG_TAG = (
    "compliance FSSAI|FDA: polymer-class regulatory mapping per FSSAI 2018 (FSSAI_Packaging_Regulations_2018.pdf "
    "Reg. 3(12) & Schedules I-III: IS 10146/2508/7328 PE, IS 10910 PP, IS 12252 PET, IS 12247 PA, IS 10151 PVC/PVdC "
    "copolymers, IS 15392/8970 Al foil, IS 1776 board) / 21 CFR 177 (FPT p. 214 & Toray_Barrialox_TDS.pdf); "
    "pending supplier CoC"
)
RUBRIC = f"{REG_TAG}; cost_tier/sustainability_score & polymer functional fields: rubric-assigned (pending user review, see data/seed/rubric.md)"
FPT = "Food_Packaging_Technology.pdf"
FAO = "FAO_Food_Packaging_Manual.pdf"
LINDE = "Linde_MAPAX_Brochure_EN.pdf"

COLS = [
    "code", "name", "format_type", "compatible_states", "layers", "total_thickness_um",
    "otr_dry", "otr_wet", "humidity_sensitive", "wvtr", "temp_min_c", "temp_max_c",
    "fat_acid_safe", "light_barrier", "sealability", "puncture_strength_n", "compliance",
    "atmosphere_modes", "cost_tier", "sustainability_score", "recyclability_note", "source",
]


def L(*specs: tuple[str, float, str]) -> str:
    return json.dumps([
        {"position": i, "material": mat, "thickness_um": thk, "function": fn}
        for i, (mat, thk, fn) in enumerate(specs, start=1)
    ])


# Normalize datasheet measurements through ingest.units
_bar_hgcr_otr, _wet_tag = otr_dry_from_wet_fallback(Measurement(1.0, "cc/m2/day", 23.0, 90.0))
_bar_hgcr_wvtr = normalize_wvtr(Measurement(1.0, "g/m2/day", 40.0, 90.0))
_jis_wvtr_tag = wvtr_condition_note(Measurement(1.0, "g/m2/day", 40.0, 90.0))

_bar_sbr2_otr, _ = otr_dry_from_wet_fallback(Measurement(0.1, "cc/m2/day", 23.0, 90.0))
_bar_sbr2_wvtr = normalize_wvtr(Measurement(0.2, "g/m2/day", 40.0, 90.0))

_bar_hgca_otr, _ = otr_dry_from_wet_fallback(Measurement(0.6, "cc/m2/day", 23.0, 90.0))
_bar_hgca_wvtr = normalize_wvtr(Measurement(1.0, "g/m2/day", 40.0, 90.0))

_cosmo_pl35_wvtr = normalize_wvtr(Measurement(4.0, "g/m2/day", 38.0, 90.0))
_astm_wvtr_tag = wvtr_condition_note(Measurement(4.0, "g/m2/day", 38.0, 90.0))
_cosmo_csr20_wvtr = normalize_wvtr(Measurement(6.5, "g/m2/day", 38.0, 90.0))

ROWS = [
    # --- 1. flexible_pouch (10 rows) ---
    dict(
        code="LDPE-MONO-30",
        name="LDPE monolayer film pouch (30 µm)",
        format_type="flexible_pouch",
        compatible_states="solid|powder",
        layers=L(("LDPE", 30, "moisture_barrier_sealant_food_contact")),
        total_thickness_um=30,
        otr_dry=8500, otr_wet=None, humidity_sensitive="false", wvtr=20.0,
        temp_min_c=-40, temp_max_c=80, fat_acid_safe="false",
        light_barrier="none", sealability="excellent", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="ambient_air|emap_breathable",
        cost_tier=1, sustainability_score=80,
        recyclability_note="Mono-PE film (Code 4 LDPE); mechanically recyclable where PE film collection exists (FPT p. 235)",
        source=(
            f"thickness 30 um: {FPT} p. 190 (PDF p. 206); OTR 8500 cm3/m2/day: condition not stated; conservative bound from "
            f"{FPT} p. 223 (PDF p. 239) Table 7.2 LDPE 25 um (6500-8500); WVTR 20 g/m2/day: conservative upper bound from "
            f"{FPT} p. 223 Table 7.2 (10-20 at 38 C/90% RH); oil limitation: {FAO} p. 53; {RUBRIC}"
        ),
    ),
    dict(
        code="BOPP-OPP-25",
        name="Breathable BOPP/OPP monolayer flow-wrap pouch (25 µm)",
        format_type="flexible_pouch",
        compatible_states="solid",
        layers=L(("BOPP", 25, "moisture_barrier_breathable_food_contact")),
        total_thickness_um=25,
        otr_dry=2250, otr_wet=None, humidity_sensitive="false", wvtr=7.0,
        temp_min_c=-20, temp_max_c=90, fat_acid_safe="true",
        light_barrier="none", sealability="good", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="ambient_air|emap_breathable",
        cost_tier=1, sustainability_score=80,
        recyclability_note="Mono-PP film (Code 5 PP)",
        source=(
            f"thickness 25 um & WVTR 7.0 (upper bound of 5-7 at 38 C/90% RH): {FPT} p. 223 (PDF p. 239) Table 7.2 OPP; "
            f"OTR 2250 cm3/m2/day: condition not stated; midpoint of 2000-2500 for breathable produce/bakery film from "
            f"{FPT} p. 223 Table 7.2 & p. 224 Table 7.3; {LINDE} p. 49; {RUBRIC}"
        ),
    ),
    dict(
        code="BOPP-HST1-PL-35",
        name="Cosmo HST-1 (PL) pearlised heat-sealable BOPP snack pouch (35 µm)",
        format_type="flexible_pouch",
        compatible_states="solid|powder",
        layers=L(("Cavitated-BOPP", 35, "moisture_uv_barrier_sealant_food_contact")),
        total_thickness_um=35,
        otr_dry=2500, otr_wet=None, humidity_sensitive="false", wvtr=_cosmo_pl35_wvtr,
        temp_min_c=-20, temp_max_c=90, fat_acid_safe="true",
        light_barrier="partial", sealability="good", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="ambient_air|map_gas_flush",
        cost_tier=1, sustainability_score=80,
        recyclability_note="Mono-PP cavitated coextruded BOPP (Code 5 PP)",
        source=(
            f"thickness 35 um, WVTR 4.0 g/m2/day ({_astm_wvtr_tag}, ASTM F-1249), opacity 75-80%, seal initiation 105 C: "
            f"Cosmo_BOPP_89931184255.pdf p. 1 (HST-1 PL); OTR 2500: condition not stated; conservative bound from "
            f"{FPT} p. 223 Table 7.2 OPP 25 um (2000-2500); {RUBRIC}"
        ),
    ),
    dict(
        code="PVDC-BOPP/LDPE",
        name="PVdC-coated BOPP / LDPE bakery & cheese pouch",
        format_type="flexible_pouch",
        compatible_states="solid|powder|semi_solid",
        layers=L(
            ("BOPP", 20, "print_moisture"),
            ("PVdC", 2, "gas_odour_barrier"),
            ("LDPE", 25, "sealant_food_contact"),
        ),
        total_thickness_um=47,
        otr_dry=13.0, otr_wet=None, humidity_sensitive="false", wvtr=_cosmo_csr20_wvtr,
        temp_min_c=-40, temp_max_c=80, fat_acid_safe="true",
        light_barrier="none", sealability="excellent", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="ambient_air|map_gas_flush",
        cost_tier=3, sustainability_score=20,
        recyclability_note="Multi-polymer PP/PVdC/PE laminate; PVdC chlorine content prevents standard mechanical recycling (FPT p. 206)",
        source=(
            f"structure: {FAO} p. 26 Table 2 ('PVdC-coated PP/PE: Bakery products, cheese, dried fruit, frozen vegetables'); "
            f"layers: 20 um BOPP + WVTR <6.5 ({_astm_wvtr_tag}) from Cosmo_BOPP_1714717362.pdf p. 1, 2 um PVdC coating from "
            f"{FPT} p. 206 (PDF p. 222), 25 um LDPE from {FPT} p. 190 & p. 223 Table 7.2; OTR 13.0: condition not stated "
            f"(25 C, RH unstated); conservative bound from {FAO} p. 55 Appendix 5 PVdC-coated PP (6-13 ml/m2/24h); "
            f"PVdC moisture insensitivity: {FPT} p. 314; {RUBRIC}"
        ),
    ),
    dict(
        code="BOPP/MetPET/LDPE",
        name="BOPP / Metallised PET / LDPE high-barrier snack & dry-food pouch",
        format_type="flexible_pouch",
        compatible_states="solid|powder",
        layers=L(
            ("BOPP", 20, "print_moisture"),
            ("MetPET", 12, "gas_light_barrier"),
            ("LDPE", 30, "sealant_food_contact"),
        ),
        total_thickness_um=62,
        otr_dry=5.0, otr_wet=None, humidity_sensitive="false", wvtr=2.0,
        temp_min_c=-40, temp_max_c=80, fat_acid_safe="true",
        light_barrier="full", sealability="excellent", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="ambient_air|vacuum|map_gas_flush",
        cost_tier=3, sustainability_score=20,
        recyclability_note="Mixed PP/metallised-PET/PE laminate (Code 7); not mechanically recyclable as mono-resin",
        source=(
            f"structure & applications: {FPT} p. 194 (MetPET snack & dry food), {FAO} p. 27, {LINDE} p. 22; "
            f"layers: 20 um BOPP (Cosmo_BOPP_1714717362.pdf p. 1), 12 um MetPET ({FPT} p. 207 PDF p. 223), "
            f"30 um LDPE ({FPT} p. 190 PDF p. 206); OTR 5.0 & WVTR 2.0: condition not stated; conservative bound from "
            f"Polfilm_OTR_WVTR.html ('Multilayer: OTR ~0-5 cc/m2/day, WVTR ~0-2 g/m2/day'); {RUBRIC}"
        ),
    ),
    dict(
        code="MetPET/LDPE",
        name="Metallised PET / LDPE dry-powder & coffee barrier pouch",
        format_type="flexible_pouch",
        compatible_states="solid|powder|liquid",
        layers=L(
            ("MetPET", 12, "gas_light_barrier"),
            ("LDPE", 30, "sealant_food_contact"),
        ),
        total_thickness_um=42,
        otr_dry=5.0, otr_wet=None, humidity_sensitive="false", wvtr=2.0,
        temp_min_c=-40, temp_max_c=80, fat_acid_safe="true",
        light_barrier="full", sealability="excellent", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="ambient_air|vacuum|map_gas_flush",
        cost_tier=3, sustainability_score=20,
        recyclability_note="Metallised PET/PE laminate (Code 7)",
        source=(
            f"structure: {LINDE} p. 22 ('Metalised PET/PE: Dry products, coffee, milk powder') & {FAO} p. 27 "
            f"('Metallised-polyester-polyethylene: Coffee, milk powder, bag in the box'); layers: 12 um MetPET "
            f"({FPT} p. 207) + 30 um LDPE ({FPT} p. 190); OTR 5.0 & WVTR 2.0: condition not stated; conservative bound "
            f"from Polfilm_OTR_WVTR.html ('Multilayer: ~0-5 cc/m2/day, ~0-2 g/m2/day'); {RUBRIC}"
        ),
    ),
    dict(
        code="OPA/PVDC/CPP",
        name="Oriented PA / PVdC / CPP high-barrier vacuum & MAP pouch",
        format_type="flexible_pouch",
        compatible_states="solid|semi_solid",
        layers=L(
            ("OPA", 25, "puncture_abrasion_outer"),
            ("PVdC", 25, "gas_moisture_barrier"),
            ("CPP", 70, "sealant_food_contact"),
        ),
        total_thickness_um=120,
        otr_dry=4.0, otr_wet=None, humidity_sensitive="false", wvtr=1.0,
        temp_min_c=-20, temp_max_c=121, fat_acid_safe="true",
        light_barrier="none", sealability="good", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="ambient_air|vacuum|map_gas_flush",
        cost_tier=4, sustainability_score=20,
        recyclability_note="PA/PVdC/PP multilayer laminate (Code 7)",
        source=(
            f"structure: {FPT} p. 225 (PDF p. 241) Table 7.4 ('Oriented PA/PVdC/CPP: Vacuum packaging', Dai Nippon Printing) "
            f"& {FAO} p. 27; layers: 25 um PA ({FPT} p. 225: 15-25 um), 25 um PVdC ({FPT} p. 223 Table 7.2), "
            f"70 um CPP ({FPT} p. 225: 70-100 um); OTR 4.0 & WVTR 1.0 (38 C/90% RH): condition not stated for OTR; "
            f"conservative bound from {FPT} p. 223 Table 7.2 PVdC 25 um (OTR 2-4, WVTR 0.5-1.0); {RUBRIC}"
        ),
    ),
    dict(
        code="PET/Al/CPP",
        name="PET / Aluminium foil / CPP shelf-stable & retort barrier pouch",
        format_type="flexible_pouch",
        compatible_states="solid|liquid|semi_solid|powder",
        layers=L(
            ("PET", 12, "print_heat_resistant_outer"),
            ("Al", 9, "gas_moisture_light_barrier"),
            ("CPP", 70, "sealant_food_contact"),
        ),
        total_thickness_um=91,
        otr_dry=0.0, otr_wet=None, humidity_sensitive="false", wvtr=0.0,
        temp_min_c=-20, temp_max_c=121, fat_acid_safe="true",
        light_barrier="full", sealability="good", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="ambient_air|vacuum|map_gas_flush",
        cost_tier=5, sustainability_score=10,
        recyclability_note="Foil-bearing plastic laminate; not mechanically recyclable (FPT p. 235)",
        source=(
            f"structure & layer gauges: {FPT} p. 225 (PDF p. 241) Table 7.4 ('PET/Al/CPP') and text ('Typical thicknesses: "
            f"PET 12 um, Al foil 7-9 um, CPP 70-100 um') & {FAO} p. 27 ('PET-aluminium-PP: Soft retort pouches'); "
            f"OTR 0 & WVTR 0: condition not stated; conservative bound from {FPT} p. 223 Table 7.2 Aluminium (0, 0); {RUBRIC}"
        ),
    ),
    dict(
        code="Barrialox-1011HGCR/ONY/RCPP",
        name="Toray Barrialox 1011 HGCR/HGCX / ONY / RCPP transparent barrier pouch",
        format_type="flexible_pouch",
        compatible_states="solid|liquid|semi_solid|powder",
        layers=L(
            ("Barrialox-AlOx-PET", 12, "transparent_gas_moisture_barrier"),
            ("ONY", 15, "puncture_toughness_core"),
            ("RCPP", 60, "retort_sealant_food_contact"),
        ),
        total_thickness_um=87,
        otr_dry=_bar_hgcr_otr, otr_wet=normalize_otr_wet(Measurement(1.0, "cc/m2/day", 23.0, 90.0)),
        humidity_sensitive="true", wvtr=_bar_hgcr_wvtr,
        temp_min_c=-20, temp_max_c=121, fat_acid_safe="true",
        light_barrier="none", sealability="good", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="ambient_air|vacuum|map_gas_flush",
        cost_tier=5, sustainability_score=20,
        recyclability_note="Chlorine-free AlOx-PET/PA/PP laminate (Toray_Barrialox_TDS.pdf p. 1), multi-polymer Code 7",
        source=(
            f"composition (12-mic Barrialox // DL // 15-mic ONY // DL // 60-mic RCPP = 87 um), Initial O2TR 1.0 cc/m2/day "
            f"({_wet_tag}, JIS K7126-2) & WVTR 1.0 g/m2/day ({_jis_wvtr_tag}, JIS K7129-2): Toray_Barrialox.html "
            f"lines 241-271 & Toray_Barrialox_TDS.pdf p. 1 (FDA 21CFR 177.1630 compliant on HGCX, retort <=121 C); {RUBRIC}"
        ),
    ),
    dict(
        code="Barrialox-1011SBR2/ONY/RCPP",
        name="Toray Barrialox 1011 SBR2 / ONY / RCPP ultra-high-barrier retort pouch",
        format_type="flexible_pouch",
        compatible_states="solid|liquid|semi_solid|powder",
        layers=L(
            ("Barrialox-AlOx-PET", 12, "transparent_ultra_barrier"),
            ("ONY", 15, "puncture_toughness_core"),
            ("RCPP", 60, "retort_sealant_food_contact"),
        ),
        total_thickness_um=87,
        otr_dry=_bar_sbr2_otr, otr_wet=normalize_otr_wet(Measurement(0.1, "cc/m2/day", 23.0, 90.0)),
        humidity_sensitive="true", wvtr=_bar_sbr2_wvtr,
        temp_min_c=-20, temp_max_c=135, fat_acid_safe="true",
        light_barrier="none", sealability="good", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="ambient_air|vacuum|map_gas_flush",
        cost_tier=5, sustainability_score=20,
        recyclability_note="Chlorine-free AlOx-PET/PA/PP high-retort laminate (Code 7)",
        source=(
            f"composition (12-mic Barrialox 1011 SBR2 // DL // 15-mic ONY // DL // 60-mic RCPP = 87 um), Initial O2TR "
            f"0.1 cc/m2/day ({_wet_tag}, JIS K7126-2) & WVTR 0.2 g/m2/day ({_jis_wvtr_tag}, JIS K7129-2), retort up to "
            f"135 C, FDA 21CFR 177.1630 compliant: Toray_Barrialox.html lines 259-271 & Toray_Barrialox_TDS.pdf p. 1; {RUBRIC}"
        ),
    ),

    # --- 2. lidding_film (3 rows) ---
    dict(
        code="Barrialox-1011HGCA/LDPE-LID",
        name="Toray Barrialox 1011 HGCA (AlOx-PET) / LDPE transparent cup & tray lidding film",
        format_type="lidding_film",
        compatible_states="solid|semi_solid|liquid",
        layers=L(
            ("Barrialox-AlOx-PET", 12, "transparent_gas_moisture_barrier"),
            ("LDPE", 25, "sealant_food_contact"),
        ),
        total_thickness_um=37,
        otr_dry=_bar_hgca_otr, otr_wet=normalize_otr_wet(Measurement(0.6, "cc/m2/day", 23.0, 90.0)),
        humidity_sensitive="true", wvtr=_bar_hgca_wvtr,
        temp_min_c=-40, temp_max_c=80, fat_acid_safe="true",
        light_barrier="none", sealability="excellent", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="ambient_air|vacuum|map_gas_flush",
        cost_tier=3, sustainability_score=20,
        recyclability_note="AlOx-PET/PE lidding laminate (Code 7)",
        source=(
            f"application 'Cover film for cups': Toray_Barrialox.html line 38; 12 um Barrialox 1011 HGCA O2TR 0.6 cc/m2/day "
            f"({_wet_tag}, JIS K7126-2), WVTR 1.0 g/m2/day ({_jis_wvtr_tag}, JIS K7129-2), FDA 21CFR 177.1630 compliant: "
            f"Toray_Barrialox_TDS.pdf p. 1; 25 um LDPE lidding sealant: {FPT} p. 313 & p. 223 Table 7.2; {RUBRIC}"
        ),
    ),
    dict(
        code="PVDC-PET/LDPE-LID",
        name="PVdC-coated PET / LDPE MAP tray lidding film",
        format_type="lidding_film",
        compatible_states="solid|semi_solid",
        layers=L(
            ("PET", 12, "heat_resistant_outer"),
            ("PVdC", 2, "gas_barrier_coating"),
            ("LDPE", 25, "sealant_food_contact"),
        ),
        total_thickness_um=39,
        otr_dry=10.0, otr_wet=None, humidity_sensitive="false", wvtr=20.0,
        temp_min_c=-40, temp_max_c=80, fat_acid_safe="true",
        light_barrier="none", sealability="excellent", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="ambient_air|vacuum|map_gas_flush",
        cost_tier=3, sustainability_score=20,
        recyclability_note="PET/PVdC/PE lidding film (Code 7)",
        source=(
            f"structure: {FPT} p. 315 (PDF p. 331) Table 10.3 ('PVdC coated PET/PE: Lidding film'); layers & OTR 10.0: "
            f"condition not stated; conservative bound from {FPT} p. 206 (PDF p. 222: 12 um PET + 2 um PVdC high-barrier "
            f"coating = 10 ml/m2/24h) + 25 um LDPE ({FPT} p. 223 Table 7.2, WVTR 10-20 -> upper bound 20.0 at 38 C/90% RH); {RUBRIC}"
        ),
    ),
    dict(
        code="OPP/LDPE-LID",
        name="Breathable OPP / LDPE fresh-produce lidding & flow-pack film",
        format_type="lidding_film",
        compatible_states="solid",
        layers=L(
            ("OPP", 25, "moisture_barrier_breathable_outer"),
            ("LDPE", 25, "sealant_food_contact"),
        ),
        total_thickness_um=50,
        otr_dry=2250, otr_wet=None, humidity_sensitive="false", wvtr=7.0,
        temp_min_c=-20, temp_max_c=80, fat_acid_safe="true",
        light_barrier="none", sealability="excellent", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="ambient_air|emap_breathable|map_gas_flush",
        cost_tier=2, sustainability_score=40,
        recyclability_note="Two-polyolefin PP/PE film (compatible olefin group per FAO p. 28)",
        source=(
            f"structure: {LINDE} p. 49 ('LDPE/OPP' for fresh produce MAP); layers: 25 um OPP + 25 um LDPE from {FPT} "
            f"p. 223 Table 7.2; OTR 2250: condition not stated; midpoint of OPP 2000-2500 cm3/m2/24h for breathable "
            f"produce film ({FPT} p. 223 Table 7.2); WVTR 7.0: upper bound of OPP 5-7 at 38 C/90% RH; {RUBRIC}"
        ),
    ),

    # --- 3. rigid_tray (3 rows) ---
    dict(
        code="APET-TRAY-200",
        name="Pre-formed APET rigid tray / dairy pot (200 µm)",
        format_type="rigid_tray",
        compatible_states="solid|semi_solid",
        layers=L(("APET", 200, "structural_barrier_food_contact")),
        total_thickness_um=200,
        otr_dry=150, otr_wet=None, humidity_sensitive="false", wvtr=20.0,
        temp_min_c=-40, temp_max_c=65, fat_acid_safe="true",
        light_barrier="none", sealability="fair", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="ambient_air|map_gas_flush|emap_breathable",
        cost_tier=2, sustainability_score=80,
        recyclability_note="Mono-PET rigid tray (Code 1 PET)",
        source=(
            f"structure & thickness 200 um: {FPT} p. 179 (PDF p. 195: 'sheets in thicknesses up to 200 um ... pots, tubs "
            f"and trays'), p. 315 Table 10.3 ('PET: Pre-formed base tray'), & {FAO} p. 43 Table 6 ('Thermoplastic PET' "
            f"for salads); OTR 150 & WVTR 20 (38 C/90% RH): condition not stated for OTR; conservative bound from "
            f"{FPT} p. 223 Table 7.2 PET 25 um (OTR 100-150, WVTR 15-20; unrescaled per sec 4.5); {RUBRIC}"
        ),
    ),
    dict(
        code="PP-TRAY-200",
        name="Thermoformed / moulded PP rigid tub & MAP base tray (200 µm)",
        format_type="rigid_tray",
        compatible_states="solid|semi_solid|liquid",
        layers=L(("PP", 200, "structural_moisture_barrier_food_contact")),
        total_thickness_um=200,
        otr_dry=4500, otr_wet=None, humidity_sensitive="false", wvtr=12.0,
        temp_min_c=0, temp_max_c=100, fat_acid_safe="true",
        light_barrier="partial", sealability="good", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="ambient_air|map_gas_flush",
        cost_tier=1, sustainability_score=80,
        recyclability_note="Mono-PP tub/tray (Code 5 PP)",
        source=(
            f"structure & thickness 200 um: {FPT} p. 179 (PDF p. 195), p. 193 (yoghurt/dairy pots & thermoformed PP "
            f"trays), p. 315 Table 10.3 ('PP: Pre-formed base tray'); cold limit 0 C: {FPT} p. 192; OTR 4500 & WVTR 12 "
            f"(38 C/90% RH): condition not stated for OTR; conservative bound from {FPT} p. 223 Table 7.2 Cast PP 25 um "
            f"(OTR 3500-4500, WVTR 10-12; unrescaled per sec 4.5); {RUBRIC}"
        ),
    ),
    dict(
        code="PP/PVDC/PP-TRAY",
        name="Co-extruded PP / Saran (PVdC) / PP high-barrier MAP & retortable tray",
        format_type="rigid_tray",
        compatible_states="solid|semi_solid",
        layers=L(
            ("PP", 100, "structural_outer"),
            ("PVdC", 25, "gas_moisture_barrier"),
            ("PP", 100, "structural_sealant_food_contact"),
        ),
        total_thickness_um=225,
        otr_dry=4.0, otr_wet=None, humidity_sensitive="false", wvtr=1.0,
        temp_min_c=0, temp_max_c=121, fat_acid_safe="true",
        light_barrier="partial", sealability="good", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="ambient_air|vacuum|map_gas_flush",
        cost_tier=4, sustainability_score=20,
        recyclability_note="PP/PVdC/PP coextruded sheet (Code 7; PVdC prevents mono-PP recycling)",
        source=(
            f"structure: {FAO} p. 29 Table 3 ('Polypropylene-saran-Polypropylene: Retortable trays, Ready to heat "
            f"composite meals', flat sheet coextrusions 74-3000 um); layer gauges: 100 um PP ({FPT} p. 225: 70-100 um) + "
            f"25 um PVdC ({FPT} p. 223 Table 7.2) + 100 um PP = 225 um; OTR 4.0 & WVTR 1.0 (38 C/90% RH): condition not "
            f"stated for OTR; conservative bound from {FPT} p. 223 Table 7.2 PVdC 25 um (OTR 2-4, WVTR 0.5-1.0); {RUBRIC}"
        ),
    ),

    # --- 4. rigid_bottle (2 rows — liquid ONLY per §4.2 constraint) ---
    dict(
        code="PET-BOTTLE",
        name="Injection stretch blow-moulded PET beverage & oil bottle",
        format_type="rigid_bottle",
        compatible_states="liquid",
        layers=L(("PET", 25, "structural_barrier_food_contact")),
        total_thickness_um=25,
        otr_dry=150, otr_wet=None, humidity_sensitive="false", wvtr=20.0,
        temp_min_c=-20, temp_max_c=65, fat_acid_safe="true",
        light_barrier="none", sealability="good", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="ambient_air|map_gas_flush|aseptic",
        cost_tier=2, sustainability_score=80,
        recyclability_note="Mono-PET bottle (Code 1 PET); widely mechanically recycled (FPT p. 235)",
        source=(
            f"structure & applications: {FPT} p. 187, p. 195, p. 199 & {FAO} p. 21, p. 34, p. 43 Table 6 (juices, "
            f"cordials, water, edible oil); OTR 150, WVTR 20 (38 C/90% RH) & 25 um reference gauge: condition not stated "
            f"for OTR; conservative bound from {FPT} p. 223 Table 7.2 PET 25 um (OTR 100-150, WVTR 15-20; bottle wall "
            f"thickness not tabulated in FPT/FAO — pending TDS review); {RUBRIC}"
        ),
    ),
    dict(
        code="HDPE-BOTTLE",
        name="Extrusion blow-moulded HDPE milk & juice bottle",
        format_type="rigid_bottle",
        compatible_states="liquid",
        layers=L(("HDPE", 25, "structural_moisture_barrier_food_contact")),
        total_thickness_um=25,
        otr_dry=2000, otr_wet=None, humidity_sensitive="false", wvtr=10.0,
        temp_min_c=-40, temp_max_c=100, fat_acid_safe="true",
        light_barrier="partial", sealability="good", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="ambient_air",
        cost_tier=1, sustainability_score=80,
        recyclability_note="Mono-HDPE milk bottle (Code 2 HDPE); widely mechanically recycled (FPT p. 235)",
        source=(
            f"structure & applications: {FPT} p. 187, p. 191 (0.5-3 L blow-moulded milk bottles), p. 202 (juices) & "
            f"{FAO} p. 54; OTR 2000, WVTR 10 (38 C/90% RH) & 25 um reference gauge: condition not stated for OTR; "
            f"conservative bound from {FPT} p. 223 Table 7.2 HDPE 25 um (OTR 1600-2000, WVTR 7-10; bottle wall thickness "
            f"not tabulated in FPT/FAO — pending TDS review); {RUBRIC}"
        ),
    ),

    # --- 5. aseptic_carton (1 row) ---
    dict(
        code="LDPE/BOARD/LDPE/AL/LDPE-CARTON",
        name="Aseptic paperboard / aluminium foil / LDPE liquid carton (TBA type)",
        format_type="aseptic_carton",
        compatible_states="liquid",
        layers=L(
            ("LDPE", 20, "external_moisture_protection"),
            ("Paperboard", 200, "structural_stiffness_light_barrier"),
            ("LDPE", 20, "extrusion_tie_layer"),
            ("Al", 9, "gas_light_barrier"),
            ("LDPE", 25, "sealant_food_contact"),
        ),
        total_thickness_um=274,
        otr_dry=0.0, otr_wet=None, humidity_sensitive="false", wvtr=0.0,
        temp_min_c=0, temp_max_c=80, fat_acid_safe="true",
        light_barrier="full", sealability="excellent", puncture_strength_n=None,
        compliance="FSSAI|FDA", atmosphere_modes="aseptic|ambient_air",
        cost_tier=5, sustainability_score=10,
        recyclability_note="Paperboard/PE/Al composite carton; requires specialized hydrapulping separation",
        source=(
            f"structure: {FPT} p. 63, p. 66 (Tetra Brik Aseptic for UHT milk & fruit juices) & p. 266 (PDF p. 282: "
            f"'PE/paperboard/PE/aluminium foil/PE'); layer gauges: LDPE 20 um & 25 um ({FPT} p. 190 & p. 223 Table 7.2), "
            f"Al foil 9 um ({FPT} p. 225: 7-9 um), Paperboard 200 um ({FPT} p. 194 laminated composite 200 um / p. 242 "
            f"200 g/m2 ISO board threshold; board caliper in um pending TDS review); OTR 0 & WVTR 0: condition not "
            f"stated; conservative bound from {FPT} p. 223 Table 7.2 Aluminium (0, 0); {RUBRIC}"
        ),
    ),
]

with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=COLS)
    w.writeheader()
    for r in ROWS:
        w.writerow({c: ("" if r.get(c) is None else r[c]) for c in COLS})
print("wrote", len(ROWS), "rows to", OUT)
