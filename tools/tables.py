"""Convert raw Wiktionary slots into small, phone-width tables."""
import html, json, re, sqlite3, shutil
from pathlib import Path

CASES = dict(nom='Nominative',gen='Genitive',dat='Dative',acc='Accusative',
             abl='Ablative',voc='Vocative',loc='Locative')
TENSES = dict(pres='Present',impf='Imperfect',futr='Future',perf='Perfect',
              plup='Pluperfect',futp='Future perfect',sigf='Sigmatic future',
              siga='Sigmatic aorist',perp='Perfect potential',sigm='Sigmatic')
EMPTY = '—'
CONJUGATIONS = {'1st':'First','2nd':'Second','3rd':'Third','4th':'Fourth',
                '3rd-io':'Third (-iō variant)','3rd/4th':'Third (-iō variant) / fourth',
                'irreg':'Irregular'}
DECLENSIONS = {'1':'first','2':'second','3':'third','4':'fourth','5':'fifth',
               '1&2':'first and second','irreg':'irregular'}
QUALIFIERS = {'suppl':'suppletive','highlydef':'highly defective','3only':'third-person only',
              'impers':'impersonal','depon':'deponent','semidepon':'semi-deponent',
              'optsemidepon':'optionally semi-deponent','imponly':'imperative only'}

def caption(kind,classes,flags):
    if kind=='conj':
        name=CONJUGATIONS[classes]+' conjugation'
        return ', '.join([name]+[QUALIFIERS[f] for f in flags.split(',') if f])
    # Ignore invariant components of multiword expressions.
    if not classes:
        return 'Declension (attested forms)'
    codes=[c for c in classes.split(',') if c not in ('','0','sgpl','indecl')]
    if not codes:
        return 'Indeclinable forms'
    name=' / '.join(DECLENSIONS[c] for c in codes).capitalize()+' declension'
    if flags=='irreg' and 'irreg' not in codes:
        name+=', irregular'
    return name

def clean(value):
    value = re.sub(r'<!--.*?(?:-->|$)', '',value)
    value = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]+)\]\]',r'\1',html.unescape(value))
    return re.sub(r'<[^>]+>|\x27{2,}', '',value).strip()

def tables(kind,forms):
    sections=[]
    def cell(slot):
        words=[clean(v) for v in forms.get(slot,[])]
        return '\n'.join(dict.fromkeys(w for w in words if w not in ('','-','–',EMPTY))) or EMPTY
    def add(label,blocks):
        blocks=[b for b in blocks if len(b)>1]
        if blocks:
            sections.append([label,blocks])
    def block(title,columns,rows):
        return [[title,*columns]]+[row for row in rows if any(v!=EMPTY for v in row[1:])]
    numbers=['Singular','Plural']
    if kind!='conj':
        genders={'':'Cases'}
        if kind=='adecl':
            genders={g:label for g,label in [('_m','Masculine'),('_f','Feminine'),('_n','Neuter')]
                     if any(s.endswith(g) for s in forms)}
            if '_m' in genders and '_f' not in genders:
                genders['_m']='Masculine & feminine' if '_n' in genders else 'Common forms'
        for suffix,label in genders.items():
            add(label,[block('Case',numbers,([case,cell(k+'_sg'+suffix),cell(k+'_pl'+suffix)]
                                             for k,case in CASES.items()))])
    else:
        for mood,name in [('indc','Indicative'),('subj','Subjunctive'),('impr','Imperative')]:
            for voice,vname in [('actv','active'),('pasv','passive')]:
                blocks=[]
                for tense,tname in TENSES.items():
                    suffix='_'+tense+'_'+voice+'_'+mood
                    rows=[[person,cell(str(i)+'s'+suffix),cell(str(i)+'p'+suffix)]
                          for i,person in enumerate(['1st','2nd','3rd'],1)]
                    blocks.append(block(tname,numbers,rows))
                add(name+' · '+vname,blocks)
        blocks=[]
        for form,label in [('inf','Infinitive'),('ptc','Participle')]:
            blocks.append(block(label,['Active','Passive'],([name,cell(t+'_actv_'+form),
                         cell(t+'_pasv_'+form)] for t,name in TENSES.items())))
        blocks.append(block('Case',['Gerund','Supine'],([name,cell(k+'_ger'),cell(k+'_sup')]
                                                       for k,name in CASES.items())))
        add('Non-finite forms',blocks)
    return sections

def build():
    path=Path('build/paradigms.db')
    db=sqlite3.connect(path)
    db.executescript('DROP TABLE IF EXISTS paradigms; CREATE TABLE paradigms(title TEXT,idx INTEGER,kind TEXT,caption TEXT,data TEXT);')
    with open('build/forms.jsonl',encoding='utf8') as f:
        for line in f:
            title,idx,kind,forms,classes,flags=json.loads(line)
            sections=tables(kind,forms)
            if sections:
                db.execute('INSERT INTO paradigms VALUES (?,?,?,?,?)',(title,idx,kind,caption(kind,classes,flags),json.dumps(sections,ensure_ascii=False,separators=(',',':'))))
    db.execute('CREATE INDEX by_title ON paradigms(title)')
    db.commit()
    print(db.execute('SELECT kind,count(*) FROM paradigms GROUP BY kind').fetchall())
    db.close()
    shutil.copyfile(path,'app/src/main/assets/paradigms.db')

if __name__=='__main__':
    build()
