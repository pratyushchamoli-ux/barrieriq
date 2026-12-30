import datetime as dt
import json
import pathlib

root = pathlib.Path(__file__).resolve().parents[2]
mp = root / "data/sources/manifest.json"
m = json.load(open(mp, encoding="utf-8"))
today = dt.date.today().isoformat()


def upd(fn, url, dtype, path, note=None):
    global m
    m = [x for x in m if x["filename"] != fn]
    p = root / path
    e = dict(
        filename=fn, url=url, download_date=today, doc_type=dtype, local_path=path,
        status="ok" if p.exists() else "failed", bytes=p.stat().st_size if p.exists() else 0,
    )
    if note:
        e["note"] = note
    m.append(e)


upd(
    "FSSAI_Packaging_Regulations_2018.pdf",
    "https://www.fao.org/faolex/en/documents/LEX-FAOC194990/food-safety-and-standards-packaging-regulations-2018-ind-2018/pdf",
    "pdf_regulation",
    "data/sources/FSSAI_Packaging_Regulations_2018.pdf",
    "saved manually in data/sources/ (Version-IV 09.09.2022, 15 pp., Schedules I-IV)",
)
upd(
    "FoodData_Central_sr_legacy_food_csv_2018-04.zip",
    "https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip",
    "usda_sr_legacy_csv_zip",
    "data/sources/FoodData_Central_sr_legacy_food_csv_2018-04.zip",
    "extracted to data/raw/usda_sr_legacy/ for potato-chips, sliced-bread, and milk-powder moisture/fat",
)
json.dump(m, open(mp, "w", encoding="utf-8"), indent=2)
print("manifest updated; ok count:", sum(x["status"] == "ok" for x in m), "/", len(m))
