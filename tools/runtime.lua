-- Minimal Scribunto interfaces used by the bare form generators.
local source, normalize, char, decode = ...
local function copy(t)
    if type(t) ~= "table" then return t end
    local c = {}
    for k,v in pairs(t) do c[k]=copy(v) end
    return c
end
local function equal(a,b)
    if a==b then return true end
    if type(a)~="table" or type(b)~="table" then return false end
    for k,v in pairs(a) do if not equal(v,b[k]) then return false end end
    for k in pairs(b) do if a[k]==nil then return false end end
    return true
end
local function contains(t,x)
    for _,v in ipairs(t) do if equal(v,x) then return true end end
    return false
end
local function insert(t,x,opt)
    if contains(t,x) then return false end
    table.insert(t,opt and opt.pos or #t+1,x)
    return true
end
local function split(s,sep,plain)
    local parts,start={},1
    while true do
        local i,j,cap = s:find(sep,start,plain)
        if not i then break end
        assert(j>=i)
        parts[#parts+1] = s:sub(start,i-1)
        if cap then parts[#parts+1]=cap end
        start=j+1
    end
    parts[#parts+1]=s:sub(start)
    return parts
end
local function flatten(t)
    local out={}
    for _,v in ipairs(t) do
        if type(v)=="table" then
            for _,item in ipairs(flatten(v)) do out[#out+1]=item end
        else out[#out+1]=v end
    end
    return out
end
local function noop() end
local function identity(x) return x end
local function escape(x) return (x:gsub("(%W)","%%%1")) end
local function params(args,spec)
    local out={}
    for k,v in pairs(args) do
        if v~="" then out[k]=v end
    end
    for k,v in pairs(spec) do
        if type(v)=="table" and v.default and not out[k] then out[k]=v.default end
    end
    return out
end
local function unlink(s) return (s:gsub("%[%[[^%]]-|([^%]]-)%]%]","%1"):gsub("%[%[(.-)%]%]","%1")) end
local cache={
    ["table"]={deepCopy=copy,deepEquals=equal,contains=contains,insertIfNot=insert,flatten=flatten,
        length=function(t) local n=0 for _ in pairs(t) do n=n+1 end return n end,
        listToSet=function(t) local out={} for _,v in ipairs(t) do out[v]=true end return out end,
        serialCommaJoin=function(t) return table.concat(t,", ") end},
    ["table/deepCopy"]=copy,["table/insertIfNot"]=insert,["table/empty"]=function(t) return next(t)==nil end,
    ["string utilities"]={split=split,gsub=string.gsub,decode_entities=decode,pattern_escape=escape,
        trim=function(s) return s:match("^%s*(.-)%s*$") end,lcfirst=identity,ucfirst=identity},
    ["string/char"]=char, ["debug/track"]=noop,debug={track=noop},
    ["en-utilities"]={pluralize=identity,singularize=identity,add_indefinite_article=identity},
    ["la-headword"]={verb_title=noop}, ["headword/data"]={page={namespace=0},pagename=""},
    parameters={process=params},utilities={},languages={getByCode=function() return {} end},
    links={remove_links=unlink,full_link=function(t) return t.term end},
    scripts={getByCode=noop},collation={sort=table.sort}
}
local env={string=string,table=table,math=math,ipairs=ipairs,pairs=pairs,select=select,
    next=next,tonumber=tonumber,tostring=tostring,type=type,error=error,assert=assert,
    unpack=table.unpack,setmetatable=setmetatable,getmetatable=getmetatable,rawget=rawget,pcall=pcall}
local function requireModule(name)
    local id=name:sub(8)
    if not cache[id] then
        cache[id]=assert(load(assert(source[id],name),id,"t",env))()
    end
    return cache[id]
end
env.require=requireModule
cache.load={load_data=requireModule}
env.mw={clone=copy,dumpObject=tostring,loadData=requireModule,text={split=split},
    title={getCurrentTitle=function() return {nsText=""} end},
    getCurrentFrame=function() return {preprocess=function(_,s) return s end} end,
    ustring={match=string.match,gsub=string.gsub,sub=string.sub,lower=string.lower,char=char,
        toNFC=function(s) return normalize("NFC",s) end,toNFD=function(s) return normalize("NFD",s) end}}
local nom=requireModule("Module:la-nominal")
local verb=requireModule("Module:la-verb")
return function(kind,args)
    local data,info
    if kind=="conj" then
        data,info=verb.make_data(args,false)
        local flags={}
        for _,flag in ipairs({"suppl","highlydef","3only","impers","depon","semidepon","optsemidepon","imponly"}) do
            if info.subtypes[flag] then flags[#flags+1]=flag end
        end
        return data.forms,info.conj,table.concat(flags,",")
    elseif kind=="ndecl" then data=nom.do_generate_noun_forms(args,"nouns","bare")
    else data=nom.do_generate_adj_forms(args,"adjectives","bare") end
    -- Compound words and alternants can contain nested lists of properties.
    local classes,irregular={},false
    local function collect(props)
        if props.decl then
            local decl=props.headword_decl or props.decl
            insert(classes,decl:match("^[^+-]*"))
            if props.decl:match("^irreg") then irregular=true end
        else
            for _,part in ipairs(props) do collect(part) end
        end
    end
    collect(data.propses)
    return data.forms,table.concat(classes,","),irregular and "irreg" or ""
end
