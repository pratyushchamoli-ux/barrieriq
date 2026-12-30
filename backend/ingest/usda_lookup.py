import json, pathlib, sys
p = next(pathlib.Path(r"c:\Capstone Project\data\raw\usda_foundation_json").glob("*.json"))
data = json.load(open(p, encoding="utf-8"))
items = data["FoundationFoods"]
pats = [a.lower() for a in sys.argv[1:]]
for it in items:
    d = it["description"]
    if any(x in d.lower() for x in pats):
        v = {}
        for n in it.get("foodNutrients", []):
            nm = n["nutrient"]["name"]
            if nm in ("Water", "Total lipid (fat)"):
                v[nm] = n.get("amount")
        print(it["fdcId"], "|", d, "|", v)
