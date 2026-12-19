import tempfile,threading,unittest
from pathlib import Path
from n_core.tools import Workspace,ToolError
from n_core.tool_agent import ToolAgent,parse_reply

class TestSymbolRead(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();root=Path(self.tmp.name);self.project=root/'project';self.project.mkdir();state=root/'state';state.mkdir();self.ws=Workspace(self.project,state);self.cancel=threading.Event();self.runner=ToolAgent(None,self.ws,lambda *a:True,requirements={'files':['m.py']})
  (self.project/'m.py').write_text('PRIVATE_OTHER_FUNCTION=1\n\nclass C:\n @staticmethod\n def add(a,b):\n  return a-b\n\ndef other():return 42\n')
 def tearDown(self):self.ws.close();self.tmp.cleanup()
 def test_excerpt_preserves_hash_and_supports_versioned_edit(self):
  row=self.runner.execute({'action':'read_symbol','path':'m.py','symbol':'C.add'},self.cancel)
  self.assertIn('@staticmethod',row['content']);self.assertNotIn('PRIVATE_OTHER',row['content']);self.assertNotIn('def other',row['content']);self.assertEqual(row['sha256'],self.ws.read_file('m.py')['sha256'])
  self.runner.execute({'action':'edit_file','path':'m.py','old_text':'return a-b','new_text':'return a+b','expected_sha256':'last_seen'},self.cancel)
  self.assertIn('def other():return 42',self.ws.read_file('m.py')['content'])
 def test_bad_symbol_and_paths_cannot_grant_access(self):
  for symbol,path in [('C.missing','m.py'),('C.add','../private.py'),('__import__("os")','m.py')]:
   with self.subTest(symbol=symbol),self.assertRaises(ToolError):self.runner.execute({'action':'read_symbol','path':path,'symbol':symbol},self.cancel)
  with self.assertRaises(ToolError):parse_reply('{"action":"read_symbol","path":"m.py"}')
 def test_external_change_after_excerpt_is_not_overwritten(self):
  self.runner.execute({'action':'read_symbol','path':'m.py','symbol':'C.add'},self.cancel)
  (self.project/'m.py').write_text('external=1\n')
  with self.assertRaises(ToolError):self.runner.execute({'action':'edit_file','path':'m.py','old_text':'return a-b','new_text':'return a+b','expected_sha256':'last_seen'},self.cancel)
