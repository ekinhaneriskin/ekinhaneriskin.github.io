import json, unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from tools import build

DOI='10.1234/demo'
PAPER={'doi':DOI,'title':'Display test','year':'2020','journal':'Example','author':'Alice Example, Ekinhan Eriskin, Bob Example, Unknown Person'}
NAMES=[('Alice','Example'),('Ekinhan','Eriskin'),('Bob','Example'),('Unknown','Person')]
AUTHORS=[{'given':g,'family':f,'name':'','orcid':''} for g,f in NAMES]
PAPER['publication_metadata']={'crossref':{'doi':DOI,'version':1,'authors':AUTHORS}}
POOL={'by_doi':{DOI:[{'name':'Alice Example','id':'alice'},{'name':'Ekinhan Eriskin','owner':True},{'name':'Bob Example','id':'bob'},{'name':'Unknown Person'}]},'researchers':{'alice':{'profiles':{'ORCID':'https://orcid.org/0000-0002-1825-0097','University':'https://example.edu/alice','Bad':'javascript:alert(1)'},'urls':[{'label':'Duplicate','url':'https://example.edu/alice'}]},'bob':{'profiles':{'OpenAlex':'https://openalex.org/A123'}}}}

class CollaboratorDisplayTests(unittest.TestCase):
    def test_links_unique_and_safe(self):
        self.assertEqual([x['label'] for x in build.profile_links(POOL['researchers']['alice'])],['University','ORCID'])
    def test_multiple_single_missing_and_owner(self):
        s=build.linked_authors(PAPER,build.metadata(PAPER),POOL)
        self.assertEqual(s.count('class="coauthor-link"'),2)
        self.assertEqual(s.count('data-profiles='),1)
        self.assertIn('<strong>Ekinhan Eriskin</strong>',s)
        self.assertTrue(s.endswith(', Unknown Person'))
        self.assertIn('href="https://openalex.org/A123" target="_blank"',s)
        self.assertNotIn('javascript:',s)
    def test_stale_byline_does_not_link(self):
        pool=json.loads(json.dumps(POOL)); pool['by_doi'][DOI][0]['name']='Different Person'
        self.assertNotIn('coauthor-link',build.linked_authors(PAPER,build.metadata(PAPER),pool))
    def test_page_has_no_collaborator_section(self):
        with TemporaryDirectory() as d:
            root=Path(d); (root/'tools').mkdir(); (root/'tools/index.template.html').write_text((build.ROOT/'tools/index.template.html').read_text()); (root/'publications.json').write_text(json.dumps([PAPER])); (root/'editorial.json').write_text(json.dumps({'papers':{}})); (root/'collaborators.json').write_text(json.dumps(POOL))
            with patch.object(build,'ROOT',root): build.build()
            s=(root/'index.html').read_text()
            self.assertNotIn('id="collaborators"',s); self.assertNotIn('href="#collaborators"',s); self.assertIn('id="author-profile-dialog"',s)
            self.assertIn('data-profiles=',s); self.assertNotIn('@@COLLABORATORS@@',s)
            self.assertEqual(json.loads((root/'collaborators.json').read_text()),POOL)
