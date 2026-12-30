import fitz, pathlib, re, sys
root = pathlib.Path(r"c:\Capstone Project")
out = root / "data" / "raw" / "text"
out.mkdir(parents=True, exist_ok=True)
for p in (root / "data" / "sources").glob("*.pdf"):
    doc = fitz.open(p)
    with open(out / (p.stem + ".txt"), "w", encoding="utf-8") as f:
        for i, pg in enumerate(doc, 1):
            f.write(f"\n=====PAGE {i}=====\n")
            f.write(pg.get_text())
    print(p.name, len(doc))
