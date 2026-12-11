import json,tempfile,os,unittest
from pathlib import Path
from unittest.mock import patch
from workspaces import listing,open_work
class WorkspaceTests(unittest.TestCase):
 def test_listing_ignores_home_and_keeps_titles(self):
  with tempfile.TemporaryDirectory() as td,patch.dict(os.environ,{'CUTDESK_WORKSPACES':td}):
   folder=Path(td)/('a'*32);folder.mkdir();(folder/'work.json').write_text(json.dumps(dict(id='a'*32,name='演示')))
   (Path(td)/'首页').mkdir()
   self.assertEqual(listing(),[dict(id='a'*32,name='演示')])
 def test_unknown_or_traversal_cannot_open_another_directory(self):
  with tempfile.TemporaryDirectory() as td,patch.dict(os.environ,{'CUTDESK_WORKSPACES':td}):
   for ident in ['../original','b'*32]:
    with self.assertRaises(ValueError):open_work(Path('.'),ident)
