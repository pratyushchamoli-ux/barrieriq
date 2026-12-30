"""Build data/seed/compatibility.csv linking food_commodities and packaging_structures.

Covers all 12 commodities across optimal/acceptable pairings, MAP gas mixes (with published ranges
recorded in `literature_source`), and 11 explicit `unsuitable` vetoes (including high-barrier foil
on respiring baby spinach & lettuce, and vacuum on crush-sensitive potato chips & sliced bread).
"""
from __future__ import annotations

import csv
import pathlib

OUT = pathlib.Path(__file__).resolve().parents[2] / "data" / "seed" / "compatibility.csv"
LINDE = "Linde_MAPAX_Brochure_EN.pdf"
FPT = "Food_Packaging_Technology.pdf"
FAO = "FAO_Food_Packaging_Manual.pdf"

COLS = [
    "food_slug", "packaging_code", "storage_type", "suitability_rating", "atmosphere_mode",
    "o2_pct", "co2_pct", "n2_pct", "reference_temp_c", "expected_shelf_life_days",
    "known_failure_modes", "literature_source",
]


def row(food, pack, stype, rating, mode, o2=None, co2=None, n2=None, temp=None, days=None,
        failures="", src=""):
    return dict(
        food_slug=food, packaging_code=pack, storage_type=stype, suitability_rating=rating,
        atmosphere_mode=mode, o2_pct=o2, co2_pct=co2, n2_pct=n2, reference_temp_c=temp,
        expected_shelf_life_days=days, known_failure_modes=failures, literature_source=src,
    )


ROWS = [
    # --- 1. potato-chips (solid, crush_sensitive=true) ---
    row("potato-chips", "BOPP/MetPET/LDPE", "ambient", "optimal", "map_gas_flush",
        0, 0, 100, 22.5, 20, "",
        f"{LINDE} p. 55, Table 'Recommended gas mixtures for dry foods' row 'Crisps': 100% N2, 20 days at "
        f"published range 20-25 C (air: 5 days); {FPT} p. 194 & p. 224 Table 7.3 ('Snacks/crisps' metallised ***); "
        f"{FAO} p. 43 Table 6 notes 6-9 months for metallised snack laminates"),
    row("potato-chips", "BOPP-HST1-PL-35", "ambient", "acceptable", "ambient_air",
        None, None, None, None, 18, "shorter shelf life without N2 flush and metallised O2 barrier",
        f"Cosmo_BOPP_89931184255.pdf p. 1 ('Ideal for snack food'); {FAO} p. 43 Table 6 ('Fried snack foods' in PP: "
        f"published range 18-20 days, lower bound 18 days); {FPT} p. 224 Table 7.3 (OPP *)"),
    row("potato-chips", "BOPP/MetPET/LDPE", "ambient", "unsuitable", "vacuum",
        None, None, None, None, None,
        "product crushing without protective gas cushion",
        f"{LINDE} p. 56 ('The gas cushion forms a protective shield around sensitive products'); crush-sensitive veto"),
    row("potato-chips", "LDPE-MONO-30", "ambient", "unsuitable", "ambient_air",
        None, None, None, None, None,
        "moisture ingress loss of crispness|oxidative rancidity|oil permeation",
        f"{FPT} p. 224 (PDF p. 300) Table 7.3 ('Snacks/crisps (chips)' with LDPE = 0 'Not suitable'); {FAO} p. 53"),

    # --- 2. baby-spinach (solid, high respiration) ---
    row("baby-spinach", "OPP/LDPE-LID", "chilled", "optimal", "emap_breathable",
        5, 10, 85, 4.0, 5, "",
        f"{LINDE} p. 49 ('LDPE/OPP' for fresh produce EMA 3-10% O2, 3-10% CO2) & p. 50 Table 'Fresh cut salad mix': "
        f"published range 5% O2, 5-20% CO2, 75-90% N2; shelf-life 5-8 days (lower bound 5) at 3-5 C (midpoint 4 C)"),
    row("baby-spinach", "BOPP-OPP-25", "chilled", "acceptable", "emap_breathable",
        5, 10, 85, 4.0, 5, "",
        f"{LINDE} p. 49-50 (breathable OPP film; published range 5% O2, 5-20% CO2, 75-90% N2; 5-8 days at 3-5 C)"),
    row("baby-spinach", "PET/Al/CPP", "chilled", "unsuitable", "map_gas_flush",
        None, None, None, None, None,
        "anaerobic respiration (<1% O2) causing off-odours and spoilage|Clostridium botulinum risk in anoxic pack",
        f"{LINDE} p. 49 ('If the products are sealed in an insufficiently permeable film, undesirable anaerobic "
        f"conditions (<1% O2 and >2% CO2) will develop'); {FPT} p. 336-337"),
    row("baby-spinach", "BOPP/MetPET/LDPE", "chilled", "unsuitable", "vacuum",
        None, None, None, None, None,
        "anaerobic respiration in high-barrier metallised laminate|leaf crushing under vacuum",
        f"{LINDE} p. 49; {FPT} p. 336"),

    # --- 3. romaine-lettuce (solid, fresh produce) ---
    row("romaine-lettuce", "OPP/LDPE-LID", "chilled", "optimal", "map_gas_flush",
        5, 10, 85, 4.0, 5, "",
        f"{LINDE} p. 22, p. 49 ('LDPE/OPP'), & p. 50 Table 'Lettuce': published range 5% O2, 5-20% CO2, 75-90% N2; "
        f"shelf-life 5-8 days (lower bound 5) at 3-5 C (midpoint 4 C)"),
    row("romaine-lettuce", "BOPP-OPP-25", "chilled", "acceptable", "emap_breathable",
        5, 10, 85, 4.0, 5, "",
        f"{LINDE} p. 49-50 Table 'Lettuce': breathable OPP film, published range 5% O2, 5-20% CO2, 75-90% N2; "
        f"5-8 days at 3-5 C"),
    row("romaine-lettuce", "APET-TRAY-200", "chilled", "acceptable", "ambient_air",
        None, None, None, None, 4, "",
        f"{FAO} p. 43 Table 6 ('Fresh salads (untreated)' in Thermoplastic PET: published range 4-5 days, lower bound 4)"),
    row("romaine-lettuce", "PET/Al/CPP", "chilled", "unsuitable", "map_gas_flush",
        None, None, None, None, None,
        "anaerobic respiration (<1% O2) in zero-permeability foil pouch",
        f"{LINDE} p. 49; {FPT} p. 336"),

    # --- 4. whole-milk-uht (liquid) ---
    row("whole-milk-uht", "LDPE/BOARD/LDPE/AL/LDPE-CARTON", "ambient", "optimal", "aseptic",
        None, None, None, None, None, "",
        f"{FPT} p. 63, p. 66 (Tetra Brik Aseptic for UHT milk) & p. 266 (PDF p. 282: 'PE/paperboard/PE/aluminium foil/PE' "
        f"for aseptic ambient liquid milk); {FAO} p. 30"),
    row("whole-milk-uht", "HDPE-BOTTLE", "chilled", "acceptable", "ambient_air",
        None, None, None, 2.0, None, "short chilled pasteurised shelf life only; partial light transmission",
        f"{FPT} p. 187 & p. 191 (blow-moulded HDPE milk bottles) & p. 266 (chilled milk 0-4 C, midpoint 2 C)"),
    row("whole-milk-uht", "BOPP-HST1-PL-35", "ambient", "unsuitable", "ambient_air",
        None, None, None, None, None,
        "dry-snack pouch film unsuitable for liquid milk containment or aseptic filling",
        f"Cosmo_BOPP_89931184255.pdf p. 1 (snack/confectionery film); {FPT} p. 266"),

    # --- 5. orange-juice (liquid, acidic pH 3.30-4.19) ---
    row("orange-juice", "LDPE/BOARD/LDPE/AL/LDPE-CARTON", "chilled", "optimal", "aseptic",
        None, None, None, 2.0, None, "",
        f"{FPT} p. 266 (PDF p. 282: 'for fresh juices in chilled distribution [0-4 C], the barrier of the laminate is "
        f"extended by a thin layer of aluminium foil ... PE/paperboard/PE/aluminium foil/PE'); {FAO} p. 30"),
    row("orange-juice", "LDPE/BOARD/LDPE/AL/LDPE-CARTON", "ambient", "optimal", "aseptic",
        None, None, None, None, 360, "",
        f"{FPT} p. 66 & p. 266 (UHT/aseptic fruit juices in foil-laminated paperboard cartons); {FAO} p. 30 & p. 43 "
        f"Table 6 (fruit cordials in paper-LDPE-Al-saran carton: published range 12-15 months, lower bound 360 days)"),
    row("orange-juice", "PET-BOTTLE", "chilled", "acceptable", "ambient_air",
        None, None, None, None, 60, "oxygen ingress and light exposure oxidise vitamin C over extended storage",
        f"{FAO} p. 21, p. 34, p. 38 (vitamin C oxidation), & p. 43 Table 6 (PET bottle: published range 2-3 months, "
        f"lower bound 60 days); {FPT} p. 199"),
    row("orange-juice", "HDPE-BOTTLE", "chilled", "acceptable", "ambient_air",
        None, None, None, None, None, "higher oxygen permeability limits vitamin C retention",
        f"{FPT} p. 191 & p. 202 (blow-moulded HDPE bottles for juices)"),

    # --- 6. sliced-bread (solid, crush_sensitive=true) ---
    row("sliced-bread", "PVDC-BOPP/LDPE", "ambient", "optimal", "map_gas_flush",
        0, 50, 50, 20.0, 60, "starch retrogradation staling not prevented by MAP",
        f"{LINDE} p. 60 Table 'Recommended gas mixtures for bakery products' row 'Sliced bread': 50% CO2 + 50% N2, "
        f"2 months (60 days) at 20 C & p. 62 (staling); {FAO} p. 26 Table 2 ('PVdC-coated PP/PE: Bakery products'); "
        f"{FPT} p. 224 Table 7.3 ('Long life bread: Laminate (no Al) **(MAP)')"),
    row("sliced-bread", "LDPE-MONO-30", "ambient", "acceptable", "ambient_air",
        None, None, None, 20.0, 14, "aerobic mould growth limits ambient air shelf life",
        f"{FPT} p. 224 Table 7.3 ('Fresh bread' in LDPE = ***); {LINDE} p. 60 Table row 'Sliced bread' in Air: "
        f"2 weeks (14 days) at 20 C"),
    row("sliced-bread", "BOPP-OPP-25", "ambient", "acceptable", "ambient_air",
        None, None, None, 20.0, 14, "aerobic mould growth limits ambient air shelf life",
        f"{FPT} p. 224 Table 7.3 ('Fresh bread' in OPP = ***); {LINDE} p. 60 (Air: 2 weeks at 20 C)"),
    row("sliced-bread", "PVDC-BOPP/LDPE", "ambient", "unsuitable", "vacuum",
        None, None, None, None, None,
        "porous bread crumb crushed under vacuum",
        f"{LINDE} p. 61 ('Bread is a very porous product with a lot of air bubbles inside it'); crush-sensitive veto"),

    # --- 7. fresh-beef (solid, chilled raw red meat) ---
    row("fresh-beef", "PVDC-PET/LDPE-LID", "chilled", "optimal", "map_gas_flush",
        70, 30, 0, 2.5, 5, "",
        f"{LINDE} p. 35 Table 'Raw red meat': published range 60-80% O2 + 20-40% CO2 (midpoint 70% O2 + 30% CO2), "
        f"shelf-life 5-8 days (lower bound 5) at 2-3 C (midpoint 2.5 C); {FPT} p. 315 Table 10.3 & p. 332 "
        f"(published range 70-80% O2 + 20-30% CO2, 5-8 days)"),
    row("fresh-beef", "PP/PVDC/PP-TRAY", "chilled", "optimal", "map_gas_flush",
        70, 30, 0, 2.5, 5, "",
        f"{LINDE} p. 35 (published range 60-80% O2 + 20-40% CO2, 5-8 days at 2-3 C); {FAO} p. 29 Table 3"),
    row("fresh-beef", "OPA/PVDC/CPP", "chilled", "acceptable", "vacuum",
        None, None, None, None, None, "purple deoxymyoglobin colour in oxygen-free vacuum pack",
        f"{FPT} p. 225 Table 7.4 ('Oriented PA/PVdC/CPP: Vacuum packaging') & p. 310; {FAO} p. 27 (vacuum fresh meat)"),
    row("fresh-beef", "LDPE-MONO-30", "chilled", "unsuitable", "map_gas_flush",
        None, None, None, None, None,
        "high oxygen/CO2 permeability cannot retain modified atmosphere",
        f"{FPT} p. 312-313 ('PE are characterised as poor gas barriers... by itself, PE cannot be used as a "
        f"packaging material in MAP applications that require a high barrier to gases')"),

    # --- 8. chicken-breast-raw (solid, raw light poultry) ---
    row("chicken-breast-raw", "PVDC-PET/LDPE-LID", "chilled", "optimal", "map_gas_flush",
        0, 40, 60, 2.5, 16, "high CO2 (>35-40%) can cause pack collapse and drip if headspace ratio is low",
        f"{LINDE} p. 35 Table 'Raw light poultry': published range 40-100% CO2 + 0-60% N2 (endpoint 40% CO2 + 60% N2), "
        f"shelf-life 16-21 days (lower bound 16) at 2-3 C (midpoint 2.5 C); {FPT} p. 315 Table 10.3 & p. 332 "
        f"(published range 25-50% CO2 + 50-75% N2)"),
    row("chicken-breast-raw", "Barrialox-1011HGCA/LDPE-LID", "chilled", "optimal", "map_gas_flush",
        0, 40, 60, 2.5, 16, "",
        f"Toray_Barrialox.html line 38 & Toray_Barrialox_TDS.pdf p. 1; {LINDE} p. 35 (published range 40-100% CO2 + "
        f"0-60% N2, 16-21 days at 2-3 C)"),
    row("chicken-breast-raw", "LDPE-MONO-30", "chilled", "unsuitable", "map_gas_flush",
        None, None, None, None, None,
        "poor gas barrier allows rapid CO2 loss",
        f"{FPT} p. 312-313 (PE alone unsuitable for high-barrier MAP)"),

    # --- 9. milk-powder (powder) ---
    row("milk-powder", "MetPET/LDPE", "ambient", "optimal", "map_gas_flush",
        0, 0, 100, 22.5, 364, "occluded air desorption from spray-dried particles can raise headspace O2",
        f"{LINDE} p. 22 ('Metalised PET/PE: Dry products, coffee, milk powder') & p. 55 Table 'Milk powder': "
        f"100% N2, 52 weeks (364 days) at published range 20-25 C; {FAO} p. 27; {FPT} p. 338"),
    row("milk-powder", "BOPP/MetPET/LDPE", "ambient", "optimal", "map_gas_flush",
        0, 0, 100, 22.5, 364, "",
        f"{LINDE} p. 54-55 Table 'Milk powder' (100% N2, 52 weeks at 20-25 C, light & moisture barrier); {FAO} p. 27"),
    row("milk-powder", "PET/Al/CPP", "ambient", "optimal", "map_gas_flush",
        0, 0, 100, 22.5, 364, "",
        f"{LINDE} p. 54-55 Table 'Milk powder' (100% N2, 52 weeks at 20-25 C); {FPT} p. 225 Table 7.4"),
    row("milk-powder", "LDPE-MONO-30", "ambient", "unsuitable", "ambient_air",
        None, None, None, None, None,
        "oxygen ingress fat oxidation|moisture ingress powder clumping|no light barrier",
        f"{LINDE} p. 54-55 (requires <0.2% O2, moisture barrier against clumping, and light barrier); {FPT} p. 338"),

    # --- 10. almonds-raw (solid, high-fat nuts) ---
    row("almonds-raw", "PET/Al/CPP", "ambient", "optimal", "map_gas_flush",
        0, 0, 100, 22.5, 364, "",
        f"{FPT} p. 224 Table 7.3 ('Nuts: Laminate (+ Al) ***(MAP)'); {LINDE} p. 55 Table 'Nuts': 100% N2, "
        f"52 weeks (364 days) at published range 20-25 C"),
    row("almonds-raw", "BOPP/MetPET/LDPE", "ambient", "optimal", "map_gas_flush",
        0, 0, 100, 22.5, 364, "",
        f"{FPT} p. 224 Table 7.3 ('Nuts' metallised/laminate **(MAP)); {LINDE} p. 55 Table 'Nuts': 100% N2, "
        f"52 weeks (364 days) at 20-25 C"),
    row("almonds-raw", "Barrialox-1011HGCR/ONY/RCPP", "ambient", "acceptable", "map_gas_flush",
        0, 0, 100, 22.5, 364, "transparent film lacks light barrier against photo-oxidation",
        f"Toray_Barrialox.html line 41 ('Dried foods') & {LINDE} p. 54-55 Table 'Nuts' (100% N2, 52 weeks at 20-25 C)"),
    row("almonds-raw", "Barrialox-1011SBR2/ONY/RCPP", "ambient", "acceptable", "map_gas_flush",
        0, 0, 100, 22.5, 364, "transparent film lacks light barrier against photo-oxidation",
        f"Toray_Barrialox.html line 41 & Toray_Barrialox_TDS.pdf p. 1; {LINDE} p. 54-55 Table 'Nuts'"),
    row("almonds-raw", "BOPP-OPP-25", "ambient", "unsuitable", "ambient_air",
        None, None, None, None, None,
        "high oxygen permeability causing unsaturated lipid rancidity",
        f"{FPT} p. 224 Table 7.3 ('Nuts' with OPP = 0 'Not suitable'); {LINDE} p. 54"),

    # --- 11. cream-cheese (semi_solid, soft/cream dairy) ---
    row("cream-cheese", "PP/PVDC/PP-TRAY", "chilled", "optimal", "map_gas_flush",
        0, 30, 70, 5.0, 21, "excess CO2 (>40%) causes souring and pack collapse",
        f"{FAO} p. 29 Table 3 (barrier coextruded dairy/meal tray) & {LINDE} p. 45-46 Table 'Soft cheese': "
        f"published range 20-60% CO2 + 40-80% N2 (restricted to 20-40% CO2 -> 30% CO2 + 70% N2), 21 days at 4-6 C"),
    row("cream-cheese", "PP-TRAY-200", "chilled", "acceptable", "map_gas_flush",
        0, 30, 70, 5.0, 21, "excess CO2 (>40%) causes souring and pack collapse",
        f"{LINDE} p. 45 ('for soft cheeses, the CO2 level is usually restricted to 20-40%') & p. 46 Table 'Soft cheese': "
        f"published range 20-60% CO2 + 40-80% N2 (30% CO2 + 70% N2), 21 days at 4-6 C (midpoint 5 C); {FPT} p. 193"),
    row("cream-cheese", "Barrialox-1011HGCA/LDPE-LID", "chilled", "optimal", "map_gas_flush",
        0, 30, 70, 5.0, 21, "",
        f"Toray_Barrialox.html line 38 ('Cover film for cups'); {LINDE} p. 45-46 Table 'Soft cheese' "
        f"(published range 20-60% CO2 + 40-80% N2, restricted to 20-40% CO2; 21 days at 4-6 C)"),
    row("cream-cheese", "PET-BOTTLE", "chilled", "unsuitable", "ambient_air",
        None, None, None, None, None,
        "narrow-neck bottle format incompatible with semi-solid block/spreadable cream cheese",
        f"{FPT} p. 187-193 (bottles for liquids vs tubs/trays for dairy spreads/cheeses)"),

    # --- 12. plain-yogurt (semi_solid) ---
    row("plain-yogurt", "PP-TRAY-200", "chilled", "optimal", "ambient_air",
        None, None, None, None, None, "",
        f"{FPT} p. 188 & p. 193 ('Major food applications of PP are for injection-moulded pots and tubs for yoghurt')"),
    row("plain-yogurt", "Barrialox-1011HGCA/LDPE-LID", "chilled", "optimal", "ambient_air",
        None, None, None, None, None, "",
        f"Toray_Barrialox.html line 38 ('Cover film for cups') & Toray_Barrialox_TDS.pdf p. 1"),
    row("plain-yogurt", "APET-TRAY-200", "chilled", "acceptable", "ambient_air",
        None, None, None, None, None, "",
        f"{FPT} p. 179 & p. 188 (thermoformed pots for dairy products and yoghurts)"),
]

with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=COLS)
    w.writeheader()
    for r in ROWS:
        w.writerow({c: ("" if r.get(c) is None else r[c]) for c in COLS})
print("wrote", len(ROWS), "rows to", OUT)
