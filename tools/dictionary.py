"""Render Latin senses into an indexed, compressed Android asset (Python 3.10+)."""
import collections, html, json, re, shutil, sqlite3, unicodedata
from pathlib import Path

TAGS = dict(item.split(':') for item in """
1:first-person 2:second-person 3:third-person s:singular p:plural pl:plural
actv:active act:active pasv:passive pass:passive indc:indicative ind:indicative
subj:subjunctive sub:subjunctive impr:imperative imp:imperative inf:infinitive
pres:present impf:imperfect imperf:imperfect perf:perfect futr:future fut:future
plup:pluperfect pluperf:pluperfect futp:future-perfect f:feminine m:masculine n:neuter
nom:nominative acc:accusative gen:genitive dat:dative abl:ablative voc:vocative
loc:locative sup:supine ger:gerund part:participle sigm:sigmatic aor:aorist
""".split())
POS = set('verb|participle|adjective|noun|proper noun|adverb|suffix|numeral|pronoun|determiner|phrase|conjunction|interjection|prefix|preposition|letter|proverb|symbol|postposition|prepositional phrase|diacritical mark|particle|contraction|article|punctuation mark|interfix|idiom|infix|abbreviation|initialism|root|circumfix|combining form|adverbial phrase'.split('|'))
UNKNOWN = collections.Counter()

def key(word):
    return re.sub('[\u0300-\u036f]', '', unicodedata.normalize('NFD', word.lower())).replace('æ','ae').replace('œ','oe')

def grammar(tags):
    return ' '.join('; ' if x == ';' else '/'.join(TAGS.get(y,y) for y in x.split('//'))
                    for x in tags if x).replace(' ; ', '; ').replace('  ', ' ')

def render(line):
    links = []
    def template(match):
        name,*args = (s.strip() for s in match[1].split('|'))
        name = name.replace('_',' ').lower()
        a = [s for s in args if '=' not in s]
        if name in ('rfdef','senseid','sid','cln','topics','c','rfv-sense','defdate','cite-book','tlb') or name.startswith('r:'):
            return ''
        if name in ('w','wikipedia','taxfmt','taxlink','vern','lang'):
            return (a[-1] if name in ('w','wikipedia','lang') else a[0]) if a else ''
        if name in ('gl','gloss','q','qualifier','sense','lb','label','+obj'):
            if name in ('lb','label','+obj'):
                a = a[1:]
            value = 'with ' + grammar(a) if name == '+obj' else ', '.join(a)
            return '(' + value + ')' if value else ''
        if name in ('l','m','link','mention','tcl'):
            return (a[2] if len(a)>2 and a[2] else a[1]) if len(a)>1 else ''
        if a and a[0]=='la':
            a.pop(0)
        if name in ('inflection of','infl of') and a:
            links.append(a[0])
            return (grammar(a[2:]) or 'inflection') + ' of ' + a[0]
        name = {'alt form':'alternative form of','altform':'alternative form of','alt sp':'alternative spelling of','alt of':'alternative form of','alt case':'alternative case form of','abbr of':'abbreviation of','syn of':'synonym of','dim of':'diminutive of'}.get(name,name)
        if name.endswith(' of') and a:
            target = a[1] if name=='form of' and len(a)>1 else a[0]
            links.append(target)
            return (a[0]+' of' if name=='form of' else name) + ' ' + target
        if name in ('given name','surname','place','la-praenomen'):
            return ', '.join([name.removeprefix('la-')] + [x for x in a if x])
        if name not in ('ng','n-g','non-gloss','ngd','i','lg'):
            UNKNOWN[name] += 1
        return ' '.join(a)

    line = html.unescape(line)
    line = re.sub(r'<!--.*?(?:-->|$)|<ref\b[^>]*?/>|<ref\b.*?(?:</ref>|$)', '',line)
    line = re.sub(r'\[\[([^\]]+)\]\]',lambda m:m[1].split('|')[-1].split('#')[0],line)
    while '{{' in line:
        line,n = re.subn(r'\{\{([^{}]*)\}\}',template,line)
        if not n:
            line = line.partition('{{')[0]
            break
    line = re.sub(r'<[^>]*>|\x27{2,}', '',line)
    line = ' '.join(line.split()).strip()
    return [line, *dict.fromkeys(links)] if re.search(r'\w',re.sub(r'\([^()]*\)','',line)) else None

def entries(title,body):
    groups = []
    for block in re.split(r'(?m)(?=^===)', body):
        heading,_,text = block.partition('\n')
        pos = heading.strip('= ')
        if pos.lower() not in POS:
            continue
        senses = []
        for line in re.findall(r'(?m)^#+[ \t]*([^#*:;\s].*)',text):
            sense = render(line)
            if sense and sense not in senses:
                senses.append(sense)
        if not senses:
            continue
        head = title
        match = re.search(r'(?m)^\{\{(head|la-[^|}]+)\|([^}\n]+)',text)
        if match:
            parts = match[2].split('|')
            candidate = next((x[5:] for x in parts if x.startswith('head=')),None)
            if not candidate and match[1]!='head':
                candidate = parts[1] if match[1]=='la-verb' and len(parts)>1 else parts[0]
            if candidate:
                candidate = re.split('[</]',candidate)[0].strip('[] ')
                if key(candidate)==key(title):
                    head=candidate
        groups.append([pos,head,senses])
    return groups

def build():
    db = Path('build/latin.db')
    with sqlite3.connect(db) as con:
        con.executescript('PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF; PRAGMA cache_size=-200000; DROP TABLE IF EXISTS words; CREATE TABLE words(k TEXT, title TEXT, data TEXT, PRIMARY KEY(k,title)) WITHOUT ROWID;')
        with open('build/latin.jsonl',encoding='utf8') as f:
            for count,line in enumerate(f,1):
                title,body=json.loads(line)
                data=entries(title,body)
                if data:
                    con.execute('INSERT INTO words VALUES(?,?,?)',(key(title),title,json.dumps(data,ensure_ascii=False,separators=(',',':'))))
        con.commit()
        con.execute('VACUUM')
        print(count,'Latin sections,',con.execute('SELECT count(*) FROM words').fetchone()[0],'titles with senses')
    con.close()
    dest = Path('app/src/main/assets/latin.db')
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(db,dest)
    print('Fallback templates:',UNKNOWN.most_common(20))

if __name__=='__main__':
    build()
