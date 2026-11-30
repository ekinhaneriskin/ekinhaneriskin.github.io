import os, unittest
from unittest.mock import patch, Mock
from tools import researcher_sources as rs, collaborators as co
from tools.publication_metadata import VERSION
from datetime import date
import updater

A='0000-0002-1825-0097'; B='0000-0001-5109-3700'; OWNER=rs.OWNER

def cr(given,family,oid=''):
    return {'given':given,'family':family,'orcid':oid,'name':''}
def oa(name,aid,oid=''):
    return {'raw_author_name':name,'author':{'display_name':name,'id':'https://openalex.org/'+aid,'orcid':oid},'institutions':[{'display_name':'Example University','country_code':'TR'}]}
def paper(d,authors,authorships):
    return {'doi':d,'title':'Test','year':'2020','publication_metadata':{'crossref':{'doi':d,'version':VERSION,'authors':authors},'openalex':{'doi':d,'version':VERSION,'authorships':authorships}}}

class ResearchTests(unittest.TestCase):
    def test_oauth(self):
        with patch.dict(os.environ,{'ORCID_CLIENT_ID':'client','ORCID_CLIENT_SECRET':'secret'}),patch.object(rs,'request_json',return_value={'access_token':'private'}) as req:
            c=rs.OrcidClient(); self.assertTrue(c.authenticate()); self.assertEqual(req.call_args.kwargs['data']['scope'],'/read-public'); self.assertEqual(c.headers['Authorization'],'Bearer private')
    def test_doi_discovery_pagination(self):
        data=[{'results':[{'doi':'https://doi.org/10.1234/a','type':'article'}],'meta':{'next_cursor':'next'}},{'results':[{'doi':'10.1234/a','type':'article'},{'doi':'10.1234/b','type':'dataset'}],'meta':{'next_cursor':None}}]
        with patch.object(rs,'request_json',side_effect=data): self.assertEqual(rs.openalex_candidates('key'),[{'doi':'10.1234/a','source':'OpenAlex'}])
    def test_crossref_verifies_owner_and_type(self):
        m={'DOI':'10.1234/a','type':'journal-article','title':['Test'],'author':[{'given':'Ekinhan','family':'Erişkin','ORCID':OWNER}], 'published':{'date-parts':[[2020]]}}
        with patch.object(rs,'request_json',return_value={'message':m}): self.assertEqual(rs.verified_crossref('10.1234/a')['year'],'2020')
        m['type']='posted-content'
        with patch.object(rs,'request_json',return_value={'message':m}): self.assertIsNone(rs.verified_crossref('10.1234/a'))
        m['type']='journal-article'; m['author']=[{'given':'Other','family':'Person'}]
        with patch.object(rs,'request_json',return_value={'message':m}): self.assertIsNone(rs.verified_crossref('10.1234/a'))
    def test_discovery_keeps_old_and_only_adds_verified(self):
        rows=[{'doi':'10.1234/old','title':'Old','sdg':[9]}]; candidates=[{'doi':'10.1234/old'},{'doi':'10.1234/a'},{'doi':'10.1234/b'}]
        with patch.object(rs,'verified_crossref',side_effect=[{'doi':'10.1234/a','title':'New'},None]): self.assertEqual(updater.discover_verified(rows,candidates,'ORCID'),(1,1))
        self.assertEqual(rows[0]['sdg'],[9]); self.assertEqual(rows[1]['source'],'ORCID'); self.assertNotIn('wos_link',rows[1])
    def test_same_orcid_and_oa_merge_across_dois(self):
        x=paper('10.1234/a',[cr('Ekinhan','Eriskin',OWNER),cr('Alice','Example',A)],[oa('Alice Example','A123',A)])
        y=paper('10.1234/b',[cr('Alice','Example')],[oa('Alice Example','A123')])
        r=co.build_pool([x,y]); self.assertEqual(len(r['researchers']),1); self.assertEqual(next(iter(r['researchers'].values()))['joint_publications'],2); self.assertTrue(r['by_doi']['10.1234/a'][0]['owner'])
    def test_same_name_without_ids_not_merged(self):
        x=paper('10.1234/a',[cr('Alice','Example')],[]); y=paper('10.1234/b',[cr('Alice','Example')],[])
        r=co.build_pool([x,y]); self.assertEqual(r['researchers'],{}); self.assertEqual(len(r['unresolved']),2)
    def test_conflicting_orcids_not_merged(self):
        x=paper('10.1234/a',[cr('Alice','Example',A)],[oa('Alice Example','A123',A)]); y=paper('10.1234/b',[cr('Alice','Example',B)],[oa('Alice Example','A123',B)])
        self.assertEqual(len(co.build_pool([x,y])['researchers']),2)
    def test_orcid_profile_manual_link_preserved(self):
        x=paper('10.1234/a',[cr('Alice','Example',A)],[]); c=Mock(); c.get.return_value={'researcher-urls':{'researcher-url':[{'url-name':'Homepage','url':{'value':'https://example.edu/alice'}}]},'external-identifiers':{'external-identifier':[{'external-id-type':'Scopus Author ID','external-id-value':'123456789'}]}}
        overrides={'researchers':{'orcid:'+A:{'profiles':{'University':'https://example.edu/profile'}}}}; r=co.build_pool([x],overrides=overrides,client=c,today=date(2026,11,30)); profile=r['researchers']['orcid:'+A]; self.assertIn('Scopus',profile['profiles']); self.assertIn('University',profile['profiles']); self.assertEqual(profile['urls'][0]['label'],'Homepage')
        c.reset_mock(); co.build_pool([x],r,overrides,c,date(2026,12,1)); c.get.assert_not_called()
    def test_orcid_detail_identity(self):
        c=Mock(); c.get.return_value={'external-ids':{'external-id':[{'external-id-type':'doi','external-id-value':'10.1234/a','external-id-relationship':'self'}]},'contributors':{'contributor':[{'credit-name':{'value':'Alice Example'},'contributor-orcid':{'path':A}}]}}
        self.assertEqual(rs.orcid_work_detail(c,1,'10.1234/a')[0]['orcid'],A)
        with self.assertRaises(rs.SDGError): rs.orcid_work_detail(c,1,'10.1234/b')
    def test_prior_cache_keeps_last_public_profile(self):
        x=paper('10.1234/a',[cr('Alice','Example',A)],[]); c=Mock(); c.get.return_value={'researcher-urls':{'researcher-url':[{'url-name':'Website','url':{'value':'https://example.edu/a'}}]}}; r=co.build_pool([x],client=c,today=date(2026,1,1)); c.get.side_effect=rs.SDGError('timeout'); r2=co.build_pool([x],r,client=c,today=date(2026,3,1)); self.assertEqual(r2['researchers']['orcid:'+A]['urls'],r['researchers']['orcid:'+A]['urls'])
