import re, urllib.request, html, pathlib, json, datetime as dt
root = pathlib.Path(r'c:\Capstone Project')
h = open(root / 'data/raw/Toray_Films_Europe_TDS.html', encoding='utf-8', errors='ignore').read()
links = sorted(set(re.findall(r'''href=["'](/wp-content/Toray-Salesforce[^"']+)["']''', h)))
man = json.load(open(root / 'data/sources/manifest.json'))
for l in links:
    l = html.unescape(l)
    name = re.search(r'name=([^&]+)', l).group(1).replace('+', '_').replace('.', '_')
    fn = f'Toray_TDS_{name}.pdf'
    url = 'https://www.torayfilms.eu' + l
    e = {"filename": fn, "url": url, "download_date": dt.date.today().isoformat(), "doc_type": "tds_pdf",
         "local_path": f'data/sources/{fn}'}
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        d = urllib.request.urlopen(req, timeout=60).read()
        (root / 'data/sources' / fn).write_bytes(d)
        e.update(status='ok' if d.startswith(b'%PDF') else 'not_a_pdf', bytes=len(d))
    except Exception as ex:
        e.update(status='failed', error=repr(ex))
    print(e['status'], fn, e.get('bytes', e.get('error')))
    man = [m for m in man if m['filename'] != fn] + [e]
json.dump(man, open(root / 'data/sources/manifest.json', 'w'), indent=2)
