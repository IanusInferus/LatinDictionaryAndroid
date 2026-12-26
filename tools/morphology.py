import html, re, unicodedata
from pathlib import Path
from lupa.lua54 import LuaRuntime, LuaError
from modules import NAMES

class Morphology:
    def __init__(self):
        self.lua = LuaRuntime(encoding="latin-1",register_eval=False,register_builtins=False,
                              attribute_filter=self.deny_attributes,max_memory=64000000)
        # Lua patterns operate on bytes. Map non-ASCII characters to single bytes
        # so that vowel classes and substring operations also work with macrons.
        modules={n:Path('build/modules',n.replace('/','_')+'.lua').read_text(encoding='utf8') for n in NAMES}
        chars=sorted(set(''.join(modules.values())+'??????????????\u0304\u0306\u0301')-set(map(chr,range(128))))
        self.codes={c:chr(128+i) for i,c in enumerate(chars)}
        self.reverse={v:k for k,v in self.codes.items()}
        self.fixed=len(chars)
        sources=self.lua.table_from({k:self.encode(s) for k,s in modules.items()})
        self.generate=self.lua.execute(Path(__file__).with_name('runtime.lua').read_text(),sources,
            lambda form,s:self.encode(unicodedata.normalize(form,self.decode(s))),
            lambda n:self.encode(chr(n)),lambda s:self.encode(html.unescape(self.decode(s))))
        self.fixed=len(self.codes)

    @staticmethod
    def deny_attributes(*args):
        raise AttributeError()

    def encode(self,s):
        for c in set(s):
            if ord(c)>127 and c not in self.codes:
                if len(self.codes)>=128:
                    raise ValueError('character limit')
                self.codes[c]=chr(128+len(self.codes))
                self.reverse[self.codes[c]]=c
        return ''.join(self.codes.get(c,c) for c in s)

    def decode(self,s):
        return ''.join(self.reverse.get(c,c) for c in s)

    def forms(self,kind,params):
        while len(self.codes)>self.fixed:
            c,v=self.codes.popitem()
            del self.reverse[v]
        args=self.lua.table()
        idx=1
        params=re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]+)\]\]',r'\1',params)
        for item in self.encode(params).split('|'):
            if '=' in item:
                k,v=item.split('=',1)
                args[int(k) if k.isdigit() else k.strip()]=v.strip()
            else:
                args[idx]=item.strip()
                idx+=1
        forms,classes,flags=self.generate(kind,args)
        out={}
        for slot,value in forms.items():
            if slot.startswith('linked_'): continue
            values=[value] if isinstance(value,str) else list(value.values())
            if values:
                out[slot]=[self.decode(v) for v in values]
        return out,classes,flags
