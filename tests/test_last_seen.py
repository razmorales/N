import tempfile,threading,unittest
from pathlib import Path
from n_core.tools import Workspace,ToolError
from n_core.tool_agent import ToolAgent

class TestObservedVersionReference(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();root=Path(self.tmp.name);(root/'project').mkdir();(root/'state').mkdir();self.ws=Workspace(root/'project',root/'state');self.cancel=threading.Event();self.approvals=[]
  self.runner=ToolAgent(None,self.ws,lambda p,c:self.approvals.append(p) or True)
 def tearDown(self):self.ws.close();self.tmp.cleanup()
 def test_requires_a_real_observation_before_writing(self):
  (self.ws.root/'a.py').write_text('old')
  with self.assertRaisesRegex(ToolError,'Lee primero'):self.runner.execute({'action':'write_file','path':'a.py','content':'new','expected_sha256':'last_seen'},self.cancel)
  self.assertEqual(self.approvals,[])
 def test_last_seen_is_bound_to_the_exact_file(self):
  (self.ws.root/'a.py').write_text('old');(self.ws.root/'b.py').write_text('other');self.runner.execute({'action':'read_file','path':'a.py'},self.cancel)
  with self.assertRaises(ToolError):self.runner.execute({'action':'write_file','path':'b.py','content':'new','expected_sha256':'last_seen'},self.cancel)
  self.runner.execute({'action':'write_file','path':'a.py','content':'new','expected_sha256':'last_seen'},self.cancel)
  self.assertEqual((self.ws.root/'a.py').read_text(),'new');self.assertEqual(len(self.approvals),1)
 def test_external_change_still_blocks_the_write(self):
  (self.ws.root/'a.py').write_text('old');self.runner.execute({'action':'read_file','path':'a.py'},self.cancel);(self.ws.root/'a.py').write_text('external')
  with self.assertRaises(ToolError):self.runner.execute({'action':'write_file','path':'a.py','content':'new','expected_sha256':'last_seen'},self.cancel)
  self.assertEqual((self.ws.root/'a.py').read_text(),'external');self.assertEqual(self.approvals,[])
 def test_change_during_approval_is_still_blocked(self):
  (self.ws.root/'a.py').write_text('old');self.runner.execute({'action':'read_file','path':'a.py'},self.cancel)
  self.runner.approve=lambda *a:(self.ws.root/'a.py').write_text('external') or True
  with self.assertRaises(ToolError):self.runner.execute({'action':'write_file','path':'a.py','content':'new','expected_sha256':'last_seen'},self.cancel)
  self.assertEqual((self.ws.root/'a.py').read_text(),'external')

class TestPythonProposalSyntax(unittest.TestCase):
 def test_incomplete_python_does_not_replace_an_existing_file_or_ask_approval(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'project').mkdir();(root/'state').mkdir();ws=Workspace(root/'project',root/'state');approvals=[]
   runner=ToolAgent(None,ws,lambda *p:approvals.append(p) or True,requirements={'files':['a.py'],'checks':[]});cancel=threading.Event()
   try:
    (ws.root/'a.py').write_text('print("valid")\n');runner.execute({'action':'read_file','path':'a.py'},cancel)
    with self.assertRaisesRegex(ToolError,'No se escribió'):runner.execute({'action':'write_file','path':'a.py','content':'with (','expected_sha256':'last_seen'},cancel)
    self.assertEqual((ws.root/'a.py').read_text(),'print("valid")\n');self.assertEqual(approvals,[])
    runner.execute({'action':'write_file','path':'a.py','content':'print("new")\n','expected_sha256':'last_seen'},cancel)
    self.assertEqual(len(approvals),1)
   finally:ws.close()
