import csv, pathlib, sys, zipfile
sys.stdout.reconfigure(encoding="utf-8")
ROOT = pathlib.Path(__file__).resolve().parents[2]
zp = ROOT / "data" / "sources" / "FoodData_Central_sr_legacy_food_csv_2018-04.zip"
dest = ROOT / "data" / "raw" / "usda_sr_legacy"
if not dest.exists():
    with zipfile.ZipFile(zp) as z:
        z.extractall(dest)
d = next(dest.glob("*"))
print("files:", sorted(p.name for p in d.iterdir()))

nut = {}
with open(d / "nutrient.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        nut[r["id"]] = (r["name"], r["unit_name"])
want = {k for k, (nm, _) in nut.items() if nm in ("Water", "Total lipid (fat)")}

foods = {}
with open(d / "food.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        desc = r["description"]
        dl = desc.lower()
        if (("potato chips" in dl and "plain" in dl)
                or ("snacks, potato chips, plain" in dl)
                or (dl.startswith("bread, white, commercially prepared"))
                or (dl.startswith("milk, dry, whole"))
                or (dl.startswith("milk, dry, nonfat, regular"))):
            foods[r["fdc_id"]] = desc

vals = {}
with open(d / "food_nutrient.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        if r["fdc_id"] in foods and r["nutrient_id"] in want:
            vals.setdefault(r["fdc_id"], {})[nut[r["nutrient_id"]][0]] = r["amount"]

for fid, desc in sorted(foods.items(), key=lambda x: x[1]):
    print(fid, "|", desc, "|", vals.get(fid))
