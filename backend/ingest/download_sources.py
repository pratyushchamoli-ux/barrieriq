"""Download approved Phase-1 sources and write data/sources/manifest.json.

Failures are recorded (status != ok) and never papered over.
"""
import json
import datetime as dt
import pathlib
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "sources"
RAW = ROOT / "data" / "raw"

# (filename, url, doc_type, dest_dir)
ITEMS = [
    ("USDA_FDC_download_page.html", "https://fdc.nal.usda.gov/download-datasets", "html_index", RAW),
    ("UCDavis_Produce_Facts_Sheets.html", "https://postharvest.ucdavis.edu/produce-facts-sheets", "html_index", RAW),
    ("FDA_Water_Activity_Guide.html", "https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/inspection-technical-guides/water-activity-aw-foods", "html", RAW),
    ("VT_FST-485.pdf", "https://www.vt.edu/content/dam/pubs_ext_vt_edu/FST/fst-485/FST-485.pdf", "pdf_aw_ph", SRC),
    ("KState_pH_chart.pdf", "https://cottonwood.k-state.edu/documents/fcs-docs/pH%20chart.pdf", "pdf_ph", SRC),
    ("CIRCULABILITY_Pocas_2023.pdf", "https://projects.au.dk/fileadmin/user_upload/CIRCULABILITY_Cost_Action/Seminar_2023/2.Food_protection__shelf-life_and_barrier_properties_Fatima_Pocas.pdf", "pdf_barrier_req", SRC),
    ("Schmid2012_IVV_barrier_figure.html", "https://www.researchgate.net/figure/Barrier-requirements-of-selected-food-and-pharmaceuticals_fig5_235338661", "html_figure", RAW),
    ("Toray_Films_Europe_TDS.html", "https://www.torayfilms.eu/en/technical-datasheet/", "tds_index", RAW),
    ("Toray_Barrialox.html", "https://www.taf.toray/en/products/barrialox.html", "tds_html", RAW),
    ("Cosmo_BOPP_89931184255.pdf", "https://www.cosmofilms.com/public/uploads/pdf/89931184255.pdf", "tds_pdf", SRC),
    ("Cosmo_BOPP_1714717362.pdf", "https://www.cosmofilms.com/public/uploads/pdf/1714717362.pdf", "tds_pdf", SRC),
    ("Kuraray_EVAL.html", "https://www.kuraray.com/in-en/products/eval/", "tds_html", RAW),
    ("Polfilm_OTR_WVTR.html", "https://polfilm.net/en/article/otr_wvtr/", "html_table", RAW),
    ("Linde_MAPAX_Brochure_EN.pdf", "https://static.prd.echannel.linde.com/wcsstore/NL_RES_Industrial_Gas_Store/Attachment/Downloads/Applications/MAPAX_Brochure_EN.pdf", "pdf_map", SRC),
    ("FAO_Food_Packaging_Manual.pdf", "https://www.fao.org/fileadmin/user_upload/sap/docs/Food%20Packaging%20Manual.pdf", "pdf_manual", SRC),
    ("Food_Packaging_Technology.pdf", "https://polymerinnovationblog.com/wp-content/uploads/2017/02/Food-Packaging-Technology.pdf", "pdf_book", SRC),
    ("FSSAI_Packaging_Regulations_2018.pdf", "https://www.fao.org/faolex/en/documents/LEX-FAOC194990/food-safety-and-standards-packaging-regulations-2018-ind-2018/pdf", "pdf_regulation", SRC),
]

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}


def main():
    SRC.mkdir(parents=True, exist_ok=True)
    RAW.mkdir(parents=True, exist_ok=True)
    manifest = []
    today = dt.date.today().isoformat()
    for fname, url, dtype, dest in ITEMS:
        path = dest / fname
        entry = {"filename": fname, "url": url, "download_date": today, "doc_type": dtype,
                 "local_path": str(path.relative_to(ROOT)).replace("\\", "/")}
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
                ctype = r.headers.get("Content-Type", "")
            path.write_bytes(data)
            entry.update(status="ok", bytes=len(data), content_type=ctype)
            if fname.endswith(".pdf") and not data.startswith(b"%PDF"):
                entry["status"] = "not_a_pdf"
        except Exception as e:  # noqa: BLE001
            entry.update(status="failed", error=repr(e))
        print(entry["status"], fname, entry.get("bytes", entry.get("error")))
        manifest.append(entry)
    (SRC / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
