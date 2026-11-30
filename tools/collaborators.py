"""DOI-specific author matching; do not merge unresolved names across publications."""
import json, os, re, tempfile
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
from .publication_records import valid_doi
from .publication_metadata import metadata
from .researcher_sources import OWNER, orcid_id, name_key, owner_name
from sdg_classifier import SDGError


def oa_id(v):
    s=str(v or '').rstrip('/').rsplit('/',1)[-1]
    return s if re.fullmatch(r'A[1-9]\d*',s) else ''

def safe_url(v):
    if not isinstance(v,str): return ''
    try:
        u=urlsplit(v)
        return v if u.scheme=='https' and u.hostname and not u.username and not u.password and not any(c.isspace() for c in v) else ''
    except ValueError: return ''

def cr_name(a): return a.get('name') or ' '.join(x for x in (a.get('given'),a.get('family')) if x)
def author_names(a):
    return {name_key(s) for s in (cr_name(a),' '.join(x for x in (a.get('family'),a.get('given')) if x)) if s}

def observations(p):
    m=metadata(p); cr=m['crossref'].get('authors') or []; oa=m['openalex'].get('authorships') or []
    candidates=[]
    for a in oa:
        if not isinstance(a,dict): continue
        au=a.get('author') or {}; name=a.get('raw_author_name') or au.get('display_name') or ''
        names={name_key(v) for v in (name,au.get('display_name')) if v}
        # A missing or ambiguous identity is not inferred from position alone.
        inst=[{'name':i.get('display_name'),'country':i.get('country_code')} for i in a.get('institutions') or [] if isinstance(i,dict) and i.get('display_name')]
        candidates.append({'name':name,'names':names,'owner_name':owner_name(au.get('display_name')),'orcid':orcid_id(au.get('orcid')),'openalex':oa_id(au.get('id')),'institutions':inst})
    out=[]
    if cr:
        for a in cr:
            name=cr_name(a); oid=orcid_id(a.get('orcid')); names=author_names(a)
            matches=[b for b in candidates if (oid and b['orcid']==oid) or (names & b['names'] and not (oid and b['orcid'] and oid!=b['orcid']))]
            # Crossref identity remains authoritative if OpenAlex name mapping is ambiguous.
            b=matches[0] if len(matches)==1 else {}
            out.append({'name':name,'orcid':oid or b.get('orcid',''),'openalex':b.get('openalex',''),'institutions':b.get('institutions',[]),'owner_name':b.get('owner_name',False)})
    elif candidates and len(oa)<100:
        out=[{k:v for k,v in b.items() if k!='names'} for b in candidates if b['name']]
    extra=p.get('orcid_work_metadata') or {}
    if extra.get('doi')==valid_doi(p.get('doi')):
        for a in out:
            matching={orcid_id(b.get('orcid')) for b in extra.get('contributors',[]) if name_key(b.get('name'))==name_key(a['name']) and orcid_id(b.get('orcid'))}
            if not a['orcid'] and len(matching)==1: a['orcid']=next(iter(matching))
    return out

def load_json(path,default):
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else default

def profile_info(obj):
    out={}; urls=[]
    name=obj.get('name') or {}; credit=(name.get('credit-name') or {}).get('value')
    given=(name.get('given-names') or {}).get('value'); family=(name.get('family-name') or {}).get('value')
    canonical=credit or ' '.join(x for x in (given,family) if x)
    if canonical: out['name']=canonical
    for item in (obj.get('researcher-urls') or {}).get('researcher-url') or []:
        url=safe_url((item.get('url') or {}).get('value')); label=str(item.get('url-name') or 'Researcher link')[:100]
        if url: urls.append({'label':label,'url':url})
    profiles={}
    for item in (obj.get('external-identifiers') or {}).get('external-identifier') or []:
        typ=str(item.get('external-id-type') or '').casefold(); value=str(item.get('external-id-value') or '').strip()
        if 'scopus' in typ and re.fullmatch(r'\d{5,20}',value): profiles['Scopus']='https://www.scopus.com/authid/detail.uri?authorId='+value
        elif ('researcherid' in typ.replace(' ','') or 'web of science' in typ) and re.fullmatch(r'[A-Za-z][A-Za-z0-9]*-\d+-\d{4}',value): profiles['WoS']='https://www.webofscience.com/wos/author/record/'+value
    out['profiles']=profiles; out['urls']=urls
    return out

def build_pool(records,previous=None,overrides=None,client=None,today=None):
    previous=previous or {}; overrides=overrides or {}; today=today or date.today()
    old=previous.get('researchers') or {}; old_by_id={}
    for key,r in old.items():
        for token in r.get('identifiers',[]): old_by_id[token]=key
    rows={}; oa_orcids=defaultdict(set); oid_oas=defaultdict(set)
    for p in records:
        d=valid_doi(p.get('doi'))
        if not d: continue
        obs=observations(p)
        if not obs: continue
        # Do not publish a byline from a truncated or incomplete provider response.
        for a in obs:
            if a['orcid'] and a['openalex']:
                oa_orcids[a['openalex']].add(a['orcid']); oid_oas[a['orcid']].add(a['openalex'])
        rows[d]=(p,obs)
    pool={}; by_doi={}; unresolved=[]
    for d,(p,obs) in rows.items():
        byline=[]; seen=set()
        for idx,a in enumerate(obs):
            name=a['name']; oid=a['orcid']; aid=a['openalex']; owner=oid==OWNER or (not oid and (owner_name(name) or a.get('owner_name')))
            if owner:
                byline.append({'name':name,'owner':True}); continue
            if aid and len(oa_orcids[aid])>1: aid='' # conflicting ORCIDs, no automatic linkage
            if not oid and aid and len(oa_orcids[aid])==1: oid=next(iter(oa_orcids[aid]))
            ids=[x for x in (('orcid:'+oid if oid else ''),('openalex:'+aid if aid else '')) if x]
            # Manual matches are explicit DOI + zero-based byline index, never global name guesses.
            manual=((overrides.get('matches') or {}).get(d) or {}).get(str(idx))
            if isinstance(manual,str) and re.fullmatch(r'(?:orcid:[0-9X-]+|openalex:A\d+|manual:[A-Za-z0-9_-]+)',manual): ids=[manual]
            if not ids:
                unresolved.append({'doi':d,'name':name,'position':idx}); byline.append({'name':name}); continue
            key=ids[0]
            # ORCID is the stable preferred identity. Existing OpenAlex-only keys survive later enrichment.
            prior={old_by_id[i] for i in ids if i in old_by_id}
            if len(prior)==1:
                oldkey=next(iter(prior)); old_oids={i for i in old[oldkey].get('identifiers',[]) if i.startswith('orcid:')}
                new_oids={i for i in ids if i.startswith('orcid:')}
                if not (old_oids and new_oids and old_oids!=new_oids): key=oldkey
            # Never allow two different ORCIDs into a single canonical record.
            if key in pool:
                old_oids={i for i in pool[key]['identifiers'] if i.startswith('orcid:')}
                new_oids={i for i in ids if i.startswith('orcid:')}
                if old_oids and new_oids and old_oids!=new_oids: key=ids[0]
            if key in seen:
                unresolved.append({'doi':d,'name':name,'position':idx,'reason':'duplicate identity within byline'}); byline.append({'name':name}); continue
            seen.add(key)
            # Merge aliases only by IDs, preserving source author spelling in the byline.
            r=pool.setdefault(key,{'name':name,'aliases':[],'identifiers':[],'institutions':[],'dois':[],'years':[]})
            r['aliases']=sorted(set(r['aliases']+[name])); r['identifiers']=sorted(set(r['identifiers']+ids)); r['dois'].append(d)
            for inst in a['institutions']:
                if inst not in r['institutions']: r['institutions'].append(inst)
            if str(p.get('year','')).isdigit(): r['years'].append(int(p['year']))
            byline.append({'name':name,'id':key})
        by_doi[d]=byline
    # Resolve OpenAlex-only entries to the same ORCID key even if the ORCID was first seen later.
    # Above uses corpus-wide OA -> ORCID map, so this normally needs no second pass.
    counts={'profiles_refreshed':0,'profile_errors':0}
    for key,r in pool.items():
        oids={i.split(':',1)[1] for i in r['identifiers'] if i.startswith('orcid:')}; aids={i.split(':',1)[1] for i in r['identifiers'] if i.startswith('openalex:')}
        profiles={}
        if len(oids)==1: profiles['ORCID']='https://orcid.org/'+next(iter(oids))
        if len(aids)==1: profiles['OpenAlex']='https://openalex.org/'+next(iter(aids))
        prior=old.get(key) or {}; info=prior.get('orcid_public') or {}; stamp=info.get('checked_on')
        try: fresh=0<=(today-date.fromisoformat(stamp)).days<30
        except (TypeError,ValueError): fresh=False
        if len(oids)==1 and client and (not fresh or info.get('orcid')!=next(iter(oids))):
            try:
                oid=next(iter(oids)); info={**profile_info(client.get(oid,'person')),'orcid':oid,'checked_on':today.isoformat()}; counts['profiles_refreshed']+=1
            except (SDGError,ValueError,TypeError,AttributeError,KeyError): counts['profile_errors']+=1
        if len(oids)==1 and info.get('orcid')==next(iter(oids)):
            r['orcid_public']=info; profiles.update(info.get('profiles') or {}); r['name']=info.get('name') or r['name']; r['urls']=info.get('urls') or []
        manual={}
        for i in [*r['identifiers'],key]: manual.update((overrides.get('researchers') or {}).get(i) or {})
        if isinstance(manual.get('name'),str) and manual['name'].strip(): r['name']=manual['name'].strip()
        for label,url in (manual.get('profiles') or {}).items():
            if safe_url(url): profiles[str(label)]=url
            elif url is None: profiles.pop(str(label),None)
        r['profiles']={k:v for k,v in profiles.items() if safe_url(v)}
        r['dois']=sorted(set(r['dois'])); r['joint_publications']=len(r['dois']); years=r.pop('years'); r['first_year']=min(years) if years else None; r['last_year']=max(years) if years else None
    # Keep previous bylines on transient metadata failures for still-existing DOIs.
    valid={valid_doi(p.get('doi')) for p in records}
    for d,line in (previous.get('by_doi') or {}).items():
        if d not in valid or d in by_doi: continue
        by_doi[d]=line
        for a in line:
            k=a.get('id')
            if k and k in old:
                if k not in pool:
                    pool[k]={**old[k],'dois':[]}
                if d not in pool[k]['dois']: pool[k]['dois'].append(d)
                pool[k]['joint_publications']=len(pool[k]['dois'])
    return {'version':1,'updated_on':today.isoformat(),'researchers':pool,'by_doi':by_doi,'unresolved':unresolved,'diagnostics':counts}

def refresh(records,root,client):
    path=root/'collaborators.json'; prev=load_json(path,{})
    overrides=load_json(root/'collaborator_overrides.json',{})
    data=build_pool(records,prev,overrides,client)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=root,delete=False) as f:
        json.dump(data,f,ensure_ascii=False,indent=2); f.write('\n'); tmp=f.name
    os.replace(tmp,path)
    msg=f"{len(data['researchers'])} identified collaborators; {len(data['unresolved'])} unresolved authorships; {data['diagnostics']}"
    print('Collaborators: '+msg)
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as f: f.write('\n## Research collaborators\n\n'+msg+'\n')
    return data
