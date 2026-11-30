"""Public ORCID OAuth and independent DOI discovery. Secrets never persisted."""
import os, re
from urllib.parse import quote
from sdg_classifier import request_json, SDGError
from .publication_records import valid_doi
from .publication_metadata import fold

OWNER='0000-0002-0087-0933'
ALLOWED_CR={'journal-article','proceedings-article','book-chapter','book','monograph','journal-review'}
ALLOWED_OA={'article','review','book-chapter','book','proceedings-article'}

def orcid_id(v):
    s=str(v or '').strip().rstrip('/').rsplit('/',1)[-1].upper()
    if not re.fullmatch(r'\d{4}-\d{4}-\d{4}-\d{3}[\dX]',s): return ''
    n=0
    for c in s.replace('-','')[:-1]: n=(n+int(c))*2
    check=(12-n%11)%11
    return s if s[-1]==('X' if check==10 else str(check)) else ''

def name_key(s): return ''.join(c for c in fold(str(s or '')) if c.isalnum())
def owner_name(s): return name_key(s) in ('ekinhaneriskin','eriskinekinhan')

def owner_crossref(a):
    oid=orcid_id(a.get('ORCID') or a.get('orcid'))
    return oid==OWNER if oid else owner_name(' '.join(str(a.get(k) or '') for k in ('given','family'))) or owner_name(a.get('name'))

class OrcidClient:
    def __init__(self): self.headers={'Accept':'application/json'}; self.authenticated=False
    def authenticate(self):
        cid=os.getenv('ORCID_CLIENT_ID','').strip(); secret=os.getenv('ORCID_CLIENT_SECRET','').strip()
        if not cid and not secret: return False
        if not cid or not secret: raise SDGError('ORCID: incomplete client credentials')
        obj=request_json('POST','https://orcid.org/oauth/token',headers={'Accept':'application/json'},data={'client_id':cid,'client_secret':secret,'grant_type':'client_credentials','scope':'/read-public'})
        token=obj.get('access_token') if isinstance(obj,dict) else None
        if not isinstance(token,str) or not token: raise SDGError('ORCID: missing access token')
        self.headers['Authorization']='Bearer '+token; self.authenticated=True; return True
    def get(self,oid,path):
        oid=orcid_id(oid)
        if not oid: raise SDGError('ORCID: invalid identifier')
        return request_json('GET',f'https://pub.orcid.org/v3.0/{oid}/{path}',headers=self.headers)

def verified_crossref(d):
    """New unindexed candidates require publisher-registered DOI, type and authorship."""
    d=valid_doi(d)
    if not d: return None
    obj=request_json('GET','https://api.crossref.org/works/'+quote(d,safe='/'),headers={'User-Agent':'AcademicWebsiteUpdater/2.2 (mailto:ekinhaneriskin@sdu.edu.tr)'})
    m=obj.get('message') or {}
    if valid_doi(m.get('DOI'))!=d or m.get('type') not in ALLOWED_CR: return None
    aa=m.get('author') or []
    if not aa or not any(owner_crossref(a) for a in aa): return None
    names=[a.get('name') or ' '.join(str(a.get(k) or '').strip() for k in ('given','family')).strip() for a in aa]
    title=(m.get('title') or [''])[0]
    if not title or not all(names): return None
    dates=(m.get('published') or m.get('issued') or {}).get('date-parts') or [[]]
    year=str(dates[0][0]) if dates[0] else ''
    return {'doi':d,'title':title,'author':', '.join(names),'journal':(m.get('container-title') or [''])[0],'year':year}

def openalex_candidates(key):
    if not key: return []
    out=[]; cursor='*'; seen=set()
    for _ in range(50):
        obj=request_json('GET','https://api.openalex.org/works',params={'api_key':key,'filter':'authorships.author.orcid:'+OWNER,'select':'doi,type,authorships','per_page':100,'cursor':cursor})
        if not isinstance(obj,dict) or not isinstance(obj.get('results'),list): raise SDGError('OpenAlex discovery: invalid result page')
        for w in obj['results']:
            d=valid_doi(w.get('doi'))
            if d and d not in seen and w.get('type') in ALLOWED_OA:
                seen.add(d); out.append({'doi':d,'source':'OpenAlex'})
        nxt=(obj.get('meta') or {}).get('next_cursor')
        if not nxt or not obj['results']: return out
        if nxt==cursor: raise SDGError('OpenAlex discovery: repeated cursor')
        cursor=nxt
    raise SDGError('OpenAlex discovery: page limit reached')


def orcid_work_detail(client,put_code,d):
    obj=client.get(OWNER,'work/'+str(put_code))
    ids=(obj.get('external-ids') or {}).get('external-id') or []
    dois={valid_doi(x.get('external-id-value')) for x in ids if x.get('external-id-type')=='doi' and x.get('external-id-relationship') in (None,'self')}
    if dois!={d}: raise SDGError('ORCID detail DOI mismatch')
    out=[]
    for a in (obj.get('contributors') or {}).get('contributor') or []:
        name=(a.get('credit-name') or {}).get('value'); oid=orcid_id((a.get('contributor-orcid') or {}).get('path') or (a.get('contributor-orcid') or {}).get('uri'))
        if isinstance(name,str) and name.strip() and oid: out.append({'name':name,'orcid':oid})
    return out
