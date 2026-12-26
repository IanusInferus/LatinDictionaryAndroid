"""Extract only main-namespace Latin sections from a Wikimedia multistream dump."""
import bz2, json, mmap, multiprocessing, re, sys
from pathlib import Path
from xml.sax.saxutils import unescape

def init(path):
    global dump
    with open(path, 'rb') as f:
        dump = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)

def extract(bounds):
    data = bz2.decompress(dump[slice(*bounds)])
    rows = []
    for page in data.split(b'<page>')[1:]:
        if b'Latin' not in page or b'<ns>0</ns>' not in page:
            continue
        body = page.partition(b'<text ')[2].partition(b'>')[2].partition(b'</text>')[0]
        match = re.search(rb'(?m)^==[ \t]*Latin[ \t]*==[ \t]*(?:&lt;!--.*?--&gt;[ \t]*)?$', body)
        if match:
            section = re.split(rb'(?m)^==[^=\n]', body[match.end():], 1)[0]
            title = page.partition(b'<title>')[2].partition(b'</title>')[0]
            rows.append(json.dumps([unescape(title.decode()),unescape(section.decode()).strip()],ensure_ascii=False))
    return '\n'.join(rows)

if __name__ == '__main__':
    path = Path(sys.argv[1])
    out = Path('build/latin.jsonl')
    out.parent.mkdir(exist_ok=True)
    init(path)
    offsets = [m.start() for m in re.finditer(b'BZh[1-9]1AY&SY',dump)] + [len(dump)]
    assert offsets[0] == 0
    with multiprocessing.Pool(7,init,(path,)) as pool, out.open('w', encoding='utf8') as f:
        for i, rows in enumerate(pool.imap(extract,zip(offsets,offsets[1:]),chunksize=32)):
            if rows:
                print(rows,file=f)
            if i%5000 == 0:
                print(i,len(offsets)-1,flush=True)
