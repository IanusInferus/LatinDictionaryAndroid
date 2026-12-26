"""Extract only the six Latin morphology modules from the matching multistream dump."""
import bz2
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

NAMES = {'la-utilities','la-nominal','la-adj/data','la-noun/data','la-verb','la-verb/data'}

def extract(xml,index):
    remaining = {'Module:'+name for name in NAMES}
    dest = Path('build/modules')
    dest.mkdir(exist_ok=True, parents=True)
    with open(xml,'rb') as dump, bz2.open(index,'rb') as lines:
        for line in lines:
            if b':Module:la-' not in line:
                continue
            offset,_,name = line.rstrip().decode().split(':',2)
            if name not in remaining:
                continue
            dump.seek(int(offset))
            stream = bz2.BZ2Decompressor()
            data = bytearray()
            while not stream.eof:
                chunk = dump.read(65536)
                if not chunk:
                    raise ValueError('Truncated dump')
                data.extend(stream.decompress(chunk))
            for page in ET.fromstring(b'<root>'+data+b'</root>'):
                if page.findtext('title') == name:
                    path = dest / (name[7:].replace('/','_')+'.lua')
                    path.write_text(page.findtext('revision/text'),encoding='utf8')
                    remaining.remove(name)
                    break
            if not remaining:
                return
    raise ValueError(remaining)

if __name__ == '__main__':
    extract(*sys.argv[1:])
