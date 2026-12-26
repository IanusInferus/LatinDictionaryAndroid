"""Associate table templates with the same sense groups as dictionary.py."""
import collections, json, re
from pathlib import Path
from dictionary import POS, entries
from morphology import Morphology, LuaError

def templates(title,body):
    index=-1
    active=None
    for block in re.split(r'(?m)(?=^===)',body):
        heading,_,text=block.partition('\n')
        pos=heading.strip('= ').lower()
        if pos in POS:
            active=None
            if entries(title,block):
                index+=1
                active=index
        elif pos.startswith('etymology'):
            active=None
        if active is not None:
            for kind,params in re.findall(r'{{la-(ndecl|adecl|conj)\|((?:[^{}]|{{[^{}]*}})+)}}',text):
                # Inline citations and links inside notes don't affect the forms.
                if '{{' in params:
                    params=re.sub(r'\|footnote=(?:[^|{}]|{{[^{}]*}})*','',params)
                    if '{{' in params:
                        continue
                yield active,kind,params

def generate():
    m=Morphology()
    stats=collections.Counter()
    with open('build/latin.jsonl',encoding='utf8') as f, open('build/forms.jsonl','w',encoding='utf8') as out, open('build/failures.jsonl','w',encoding='utf8') as errors:
        for line in f:
            if not any(x in line for x in ('la-conj|','la-ndecl|','la-adecl|')): continue
            title,body=json.loads(line)
            for idx,kind,params in templates(title,body):
                try:
                    forms,classes,flags=m.forms(kind,params)
                    print(json.dumps([title,idx,kind,forms,classes,flags],ensure_ascii=False),file=out)
                    stats[kind]+=1
                except (LuaError,ValueError,TypeError,AttributeError) as e:
                    print(json.dumps([title,idx,kind,params,str(e).splitlines()[0]],ensure_ascii=False),file=errors)
                    stats['errors']+=1
    print(stats)

if __name__=='__main__':
    generate()
