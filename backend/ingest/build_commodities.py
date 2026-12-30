"""Build data/seed/commodities.csv (12 commodities across all 4 physical_state values).

Every numeric value traces to a downloaded source in data/sources/ or data/raw/:
- Moisture & fat: USDA Foundation Foods JSON (2026-10-29) or USDA SR Legacy CSV (2018-04).
- Water activity (aw): documented category midpoint from VT_FST-485.pdf Table 1,
  FDA_Water_Activity_Guide.html, and Food_Packaging_Technology.pdf p. 55 (with published range in `source`).
- Class-level barrier requirements (req_otr_min, req_otr_max, req_wvtr_max): from
  CIRCULABILITY_Pocas_2023.pdf Slides 13 & 21, Food_Packaging_Technology.pdf, FAO_Food_Packaging_Manual.pdf,
  and Linde_MAPAX_Brochure_EN.pdf (recording the 23°C/85% RH WVTR reference where applicable).
"""
from __future__ import annotations

import csv
import json
import pathlib

OUT = pathlib.Path(__file__).resolve().parents[2] / "data" / "seed" / "commodities.csv"
USDA_FF = (
    "data/sources/FoodData_Central_foundation_food_json_2026-10-29.zip "
    "(FoundationFoods JSON, fdcId {id}, nutrients 'Water' and 'Total lipid (fat)' per 100 g)"
)
USDA_SR = (
    "data/sources/FoodData_Central_sr_legacy_food_csv_2018-04.zip "
    "(SR Legacy CSV, fdc_id {id}, nutrients 'Water' and 'Total lipid (fat)' per 100 g)"
)
LINDE = "Linde_MAPAX_Brochure_EN.pdf"
FPT = "Food_Packaging_Technology.pdf"
KST = "KState_pH_chart.pdf, p. 2, 'Approx. pH' table"
CIRC_WVTR = "class-level requirement (23°C/85% RH reference from CIRCULABILITY_Pocas_2023.pdf)"
SENS_NOTE = "sensitivities+crush_sensitive: assigned (pending user review)"


def sens(o: str, m: str, l: str, c: bool) -> str:
    return json.dumps({"oxygen": o, "moisture": m, "light": l, "crush_sensitive": c})


def store(t: str, temp: float | None = None, rh: float | None = None, days: int | None = None) -> str:
    d: dict[str, object] = {"type": t}
    if temp is not None:
        d["temp_c"] = temp
    if rh is not None:
        d["rh_pct"] = rh
    if days is not None:
        d["shelf_life_days"] = days
    return json.dumps(d)


COLS = [
    "slug", "name", "category", "physical_state", "moisture_pct", "water_activity", "fat_pct",
    "ph_min", "ph_max", "respiration_rate", "respiration_ref_temp_c", "sensitivities",
    "default_storage", "spoilage_modes", "req_otr_min", "req_otr_max", "req_wvtr_max", "source",
]

ROWS = [
    dict(
        slug="potato-chips", name="Potato chips (crisps)", category="snack", physical_state="solid",
        moisture_pct=1.86, water_activity=0.30, fat_pct=33.98,
        sensitivities=sens("high", "high", "high", True), default_storage=store("ambient", 22.5),
        spoilage_modes="oxidative rancidity|loss of crispness",
        req_otr_min=None, req_otr_max=10.0, req_wvtr_max=3.0,
        source=(
            f"moisture/fat: {USDA_SR.format(id=169677)} 'Snacks, potato chips, plain, salted'; "
            f"aw 0.30: {FPT} p. 55 ('target aw levels for dried foods are around 0.3'; VT_FST-485.pdf p. 1-2 low-moisture "
            f"range 0.20-0.60, lipid oxidation <0.40); req_otr_max 10.0 & req_wvtr_max 3.0: CIRCULABILITY_Pocas_2023.pdf "
            f"Slide 13 'Nuts, snacks' box (OTR 0.15-10 cm3/m2.d.bar @ 50-75% RH; WVTR 0.09-3 g/m2.d, {CIRC_WVTR}); "
            f"{LINDE} p. 54-56; {SENS_NOTE}"
        ),
    ),
    dict(
        slug="baby-spinach", name="Fresh baby spinach", category="fresh_produce", physical_state="solid",
        moisture_pct=92.5, water_activity=0.99, fat_pct=0.619,
        ph_min=5.50, ph_max=6.80, respiration_rate=43, respiration_ref_temp_c=10,
        sensitivities=sens("medium", "high", "low", True), default_storage=store("chilled", 4.0),
        spoilage_modes="anaerobic deterioration in insufficiently permeable film|moisture loss in excessively permeable film",
        req_otr_min=1500.0, req_otr_max=10000.0, req_wvtr_max=25.0,
        source=(
            f"moisture/fat: {USDA_FF.format(id=1999632)} 'Spinach, baby'; aw 0.99: midpoint of VT_FST-485.pdf p. 1 "
            f"Table 1 'Fresh fruit and vegetables, milk: 0.98-1.00' ({FPT} p. 79 ERH 97-98%); pH: {KST} 'Spinach'; "
            f"respiration: {LINDE} p. 51 'Spinach (Prickly True)' in air at 10 C; req_otr_min 1500 & req_otr_max 10000: "
            f"CIRCULABILITY_Pocas_2023.pdf Slide 21 'Fruits, vegetable, salads' box (OTR 1500-10000 cc/m2.d @ 23 C/50% RH); "
            f"req_wvtr_max 25.0: anti-wilting moisture ceiling within Slide 21 box (0.5-5000 g/m2.d, {CIRC_WVTR}) & "
            f"{FPT} p. 79 low-WVTR produce MAP requirement; {SENS_NOTE}"
        ),
    ),
    dict(
        slug="whole-milk-uht", name="Whole milk (pasteurized/UHT)", category="dairy", physical_state="liquid",
        moisture_pct=88.1, water_activity=0.99, fat_pct=3.2,
        sensitivities=sens("medium", "low", "high", False), default_storage=store("ambient"),
        spoilage_modes="microbial growth|rancidity",
        req_otr_min=None, req_otr_max=6.0, req_wvtr_max=5.5,
        source=(
            f"moisture/fat: {USDA_FF.format(id=746782)} 'Milk, whole, 3.25% milkfat, with added vitamin D'; "
            f"aw 0.99: midpoint of VT_FST-485.pdf p. 1 Table 1 'Fresh fruit and vegetables, milk: 0.98-1.00'; "
            f"req_otr_max 6.0 & req_wvtr_max 5.5: CIRCULABILITY_Pocas_2023.pdf Slide 13 'UHT milk' box (OTR 0.3-6.0 "
            f"cm3/m2.d.bar @ 50-75% RH; WVTR 2.7-5.5 g/m2.d, {CIRC_WVTR}); {FPT} PDF pp. 63, 66; {LINDE} p. 44; {SENS_NOTE}"
        ),
    ),
    dict(
        slug="sliced-bread", name="Sliced bread", category="bakery", physical_state="solid",
        moisture_pct=36.42, water_activity=0.955, fat_pct=3.33,
        sensitivities=sens("medium", "high", "low", True), default_storage=store("ambient", 20.0),
        spoilage_modes="mould growth|staling",
        req_otr_min=None, req_otr_max=40.0, req_wvtr_max=10.0,
        source=(
            f"moisture/fat: {USDA_SR.format(id=174924)} 'Bread, white, commercially prepared (includes soft bread crumbs)'; "
            f"aw 0.955: midpoint of VT_FST-485.pdf p. 1 Table 1 'Processed cheeses, bread: 0.93-0.98'; req_otr_max 40.0 & "
            f"req_wvtr_max 10.0: CIRCULABILITY_Pocas_2023.pdf Slides 10 & 21 medium-barrier MAP region (OTR <=40 cc/m2.d @ "
            f"23 C/50% RH; WVTR <=10 g/m2.d, {CIRC_WVTR}) & {FPT} p. 224 Table 7.3 MAP long-life bread; "
            f"{LINDE} p. 59-62; {SENS_NOTE}"
        ),
    ),
    dict(
        slug="fresh-beef", name="Fresh chilled beef (round, raw)", category="meat", physical_state="solid",
        moisture_pct=70.9, water_activity=0.975, fat_pct=5.7,
        sensitivities=sens("high", "medium", "medium", False), default_storage=store("chilled", 2.5),
        spoilage_modes="bacterial growth (Pseudomonas)|myoglobin oxidation colour change",
        req_otr_min=None, req_otr_max=35.0, req_wvtr_max=20.0,
        source=(
            f"moisture/fat: {USDA_FF.format(id=2646173)} 'Beef, round, top round, boneless, choice, raw'; "
            f"aw 0.975: midpoint of FDA_Water_Activity_Guide.html ('Most foods have a water activity above 0.95', "
            f"published range 0.95-1.00) & {LINDE} p. 34 high-aw fresh meat; req_otr_max 35.0 & req_wvtr_max 20.0: "
            f"CIRCULABILITY_Pocas_2023.pdf Slide 21 MAP meat box (OTR 0.35-35 cc/m2.d @ 23 C/50% RH; WVTR ceiling 20 g/m2.d "
            f"within Slide 21 5-120 box, {CIRC_WVTR}, & {FPT} p. 79/223 evaporative-loss ceiling); {LINDE} p. 34-35; {SENS_NOTE}"
        ),
    ),
    dict(
        slug="orange-juice", name="Orange juice (not from concentrate, chilled)", category="beverage", physical_state="liquid",
        moisture_pct=88.5, water_activity=0.99, fat_pct=0.356, ph_min=3.30, ph_max=4.19,
        sensitivities=sens("medium", "low", "medium", False), default_storage=store("chilled", 2.0),
        spoilage_modes="vitamin C oxidation|microbial spoilage",
        req_otr_min=None, req_otr_max=65.0, req_wvtr_max=12.0,
        source=(
            f"moisture/fat: {USDA_FF.format(id=2003597)} 'Orange juice, no pulp, not fortified, not from concentrate, "
            f"refrigerated'; aw 0.99: midpoint of VT_FST-485.pdf p. 1 Table 1 'Fresh fruit and vegetables, milk: 0.98-1.00'; "
            f"pH: {KST} 'Orange juice, California 3.30-4.19' & 'Florida 3.30-4.15'; req_otr_max 65.0 & req_wvtr_max 12.0: "
            f"CIRCULABILITY_Pocas_2023.pdf Slide 13 'Fruit juices' box (OTR 0.6-65 cm3/m2.d.bar @ 50-75% RH; WVTR 0.45-12 "
            f"g/m2.d, {CIRC_WVTR}); FAO_Food_Packaging_Manual.pdf p. 38; {SENS_NOTE}"
        ),
    ),
    dict(
        slug="milk-powder", name="Milk powder (whole, dry)", category="dairy_powder", physical_state="powder",
        moisture_pct=2.47, water_activity=0.40, fat_pct=26.71,
        sensitivities=sens("high", "high", "high", False), default_storage=store("ambient", 22.5),
        spoilage_modes="oxidation/rancidity|clumping from moisture",
        req_otr_min=None, req_otr_max=1.0, req_wvtr_max=1.7,
        source=(
            f"moisture/fat: {USDA_SR.format(id=173454)} 'Milk, dry, whole, without added vitamin D'; aw 0.40: midpoint of "
            f"VT_FST-485.pdf p. 1 Table 1 'Powdered milk, spices: 0.20-0.60' (FDA_Water_Activity_Guide.html notes 0.70 at "
            f"8% moisture); req_otr_max 1.0 & req_wvtr_max 1.7: CIRCULABILITY_Pocas_2023.pdf Slide 13 'Other dried food' "
            f"box (OTR 0.06-1.0 cm3/m2.d.bar; WVTR 0.15-1.7 g/m2.d, {CIRC_WVTR}; Slide 21 'Powders' 0.01-0.5 OTR); "
            f"{LINDE} p. 54-55; {FPT} p. 338; {SENS_NOTE}"
        ),
    ),
    dict(
        slug="chicken-breast-raw", name="Raw chicken breast (light poultry)", category="meat", physical_state="solid",
        moisture_pct=74.8, water_activity=0.975, fat_pct=1.93,
        sensitivities=sens("medium", "medium", "low", False), default_storage=store("chilled", 2.5),
        spoilage_modes="Pseudomonas/Achromobacter growth|evaporation loss|package collapse with high CO2",
        req_otr_min=None, req_otr_max=35.0, req_wvtr_max=20.0,
        source=(
            f"moisture/fat: {USDA_FF.format(id=2646170)} 'Chicken, breast, boneless, skinless, raw'; aw 0.975: midpoint "
            f"of FDA_Water_Activity_Guide.html ('Most foods have a water activity above 0.95', range 0.95-1.00) & {LINDE} "
            f"p. 34/36; req_otr_max 35.0 & req_wvtr_max 20.0: CIRCULABILITY_Pocas_2023.pdf Slide 21 MAP meat box (OTR "
            f"0.35-35 cc/m2.d @ 23 C/50% RH; WVTR ceiling 20 g/m2.d within Slide 21 5-120 box, {CIRC_WVTR}, & {FPT} "
            f"p. 79/223); {LINDE} p. 35-36; {SENS_NOTE}"
        ),
    ),
    dict(
        slug="romaine-lettuce", name="Fresh romaine lettuce", category="fresh_produce", physical_state="solid",
        moisture_pct=94.3, water_activity=0.99, fat_pct=0.071,
        sensitivities=sens("medium", "high", "low", True), default_storage=store("chilled", 4.0),
        spoilage_modes="anaerobic deterioration in insufficiently permeable film|enzymatic browning",
        req_otr_min=1500.0, req_otr_max=10000.0, req_wvtr_max=25.0,
        source=(
            f"moisture/fat: {USDA_FF.format(id=2346389)} 'Lettuce, romaine, green, raw'; aw 0.99: midpoint of "
            f"VT_FST-485.pdf p. 1 Table 1 'Fresh fruit and vegetables, milk: 0.98-1.00' ({FPT} p. 79 ERH 97-98%); "
            f"req_otr_min 1500 & req_otr_max 10000: CIRCULABILITY_Pocas_2023.pdf Slide 21 'Fruits, vegetable, salads' "
            f"box (OTR 1500-10000 cc/m2.d @ 23 C/50% RH); req_wvtr_max 25.0: anti-wilting moisture ceiling within Slide "
            f"21 box (0.5-5000 g/m2.d, {CIRC_WVTR}) & {FPT} p. 79; {LINDE} p. 49-50; {SENS_NOTE}"
        ),
    ),
    dict(
        slug="almonds-raw", name="Almonds, whole raw", category="nuts", physical_state="solid",
        moisture_pct=4.26, water_activity=0.40, fat_pct=51.1,
        sensitivities=sens("high", "medium", "medium", False), default_storage=store("ambient", 22.5),
        spoilage_modes="oxidation/rancidity of unsaturated fats",
        req_otr_min=None, req_otr_max=5.0, req_wvtr_max=3.0,
        source=(
            f"moisture/fat: {USDA_FF.format(id=2346393)} 'Nuts, almonds, whole, raw'; aw 0.40: midpoint of "
            f"VT_FST-485.pdf p. 1 Table 1 low-moisture range 0.20-0.60 ({FPT} p. 55 dried foods ~0.3); req_otr_max 5.0: "
            f"CIRCULABILITY_Pocas_2023.pdf Slide 21 'Nuts' box (OTR 0.8-5.0 cc/m2.d @ 23 C/50% RH); req_wvtr_max 3.0: "
            f"Slide 13 'Nuts, snacks' box (WVTR 0.09-3.0 g/m2.d, {CIRC_WVTR}); {LINDE} p. 54-55; {SENS_NOTE}"
        ),
    ),
    dict(
        slug="cream-cheese", name="Cream cheese (full fat)", category="dairy", physical_state="semi_solid",
        moisture_pct=54.7, water_activity=0.955, fat_pct=33.5,
        sensitivities=sens("medium", "medium", "medium", False), default_storage=store("chilled", 5.0),
        spoilage_modes="fermentation|rancidity",
        req_otr_min=None, req_otr_max=550.0, req_wvtr_max=25.0,
        source=(
            f"moisture/fat: {USDA_FF.format(id=2346385)} 'Cream cheese, full fat, block'; aw 0.955: midpoint of "
            f"VT_FST-485.pdf p. 1 Table 1 'Processed cheeses, bread: 0.93-0.98' (FDA_Water_Activity_Guide.html 'Cheese "
            f"Spread: 0.95'); req_otr_max 550.0 & req_wvtr_max 25.0: CIRCULABILITY_Pocas_2023.pdf Slide 21 'Cheese' box "
            f"(OTR 0.25-550 cc/m2.d @ 23 C/50% RH; WVTR 1.5-25 g/m2.d, {CIRC_WVTR}); {LINDE} p. 44-46; {SENS_NOTE}"
        ),
    ),
    dict(
        slug="plain-yogurt", name="Plain whole-milk yogurt", category="dairy", physical_state="semi_solid",
        moisture_pct=85.3, water_activity=0.99, fat_pct=4.48,
        sensitivities=sens("medium", "low", "medium", False), default_storage=store("chilled", 4.0),
        spoilage_modes="microbial growth",
        req_otr_min=None, req_otr_max=5000.0, req_wvtr_max=25.0,
        source=(
            f"moisture/fat: {USDA_FF.format(id=2259793)} 'Yogurt, plain, whole milk'; aw 0.99: midpoint of "
            f"VT_FST-485.pdf p. 1 Table 1 'Fresh fruit and vegetables, milk: 0.98-1.00'; req_otr_max 5000.0: {FPT} p. 54 "
            f"(relaxed barrier for short-life chilled foods) & p. 193 (monolayer PP yoghurt pots, Table 7.2 Cast PP "
            f"<=4500); req_wvtr_max 25.0: CIRCULABILITY_Pocas_2023.pdf Slide 21 dairy/cheese ceiling (1.5-25 g/m2.d, "
            f"{CIRC_WVTR}); {SENS_NOTE}"
        ),
    ),
]

with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=COLS)
    w.writeheader()
    for r in ROWS:
        w.writerow({c: ("" if r.get(c) is None else r[c]) for c in COLS})
print("wrote", len(ROWS), "rows to", OUT)
