import tempfile,threading,unittest,json
from pathlib import Path
from n_core.tools import Workspace,ToolError
from n_core.tool_agent import ToolAgent,TaskBoundary,parse_reply
from n_core.groq_tools import reply

class TestExactEdit(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();root=Path(self.tmp.name);self.project=root/'project';self.project.mkdir();state=root/'state';state.mkdir();self.ws=Workspace(self.project,state);self.cancel=threading.Event();self.reviews=[]
  self.content='def add(a,b):\n return a-b\n\n# conservar este comentario\n';(self.project/'m.py').write_text(self.content)
  self.runner=ToolAgent(None,self.ws,lambda p,c:self.reviews.append(p) or True,requirements={'files':['m.py'],'checks':[]});self.runner.execute({'action':'read_file','path':'m.py'},self.cancel)
 def tearDown(self):self.ws.close();self.tmp.cleanup()
 def request(self,**kw):return {'action':'edit_file','path':'m.py','old_text':'return a-b','new_text':'return a+b','expected_sha256':'last_seen',**kw}
 def test_edit_preserves_rest_and_uses_full_diff_approval(self):
  result=self.runner.execute(self.request(),self.cancel);self.assertEqual(result['status'],'written');self.assertEqual((self.project/'m.py').read_text(),self.content.replace('return a-b','return a+b'));self.assertEqual(len(self.reviews),1);self.assertIn('- return a-b',self.reviews[0].details);self.assertEqual(self.reviews[0].path,'m.py')
 def test_ambiguous_or_missing_text_cannot_edit(self):
  for old in ['','a','missing']:
   with self.subTest(old=old),self.assertRaises(ToolError):self.runner.execute(self.request(old_text=old),self.cancel)
  self.assertEqual(self.reviews,[]);self.assertEqual((self.project/'m.py').read_text(),self.content)
 def test_stale_or_invalid_python_is_rejected_before_approval(self):
  with self.assertRaises(ToolError):self.runner.execute(self.request(new_text='return ('),self.cancel)
  (self.project/'m.py').write_text('# cambio externo\n')
  with self.assertRaises(ToolError):self.runner.execute(self.request(),self.cancel)
  self.assertEqual(self.reviews,[]);self.assertEqual((self.project/'m.py').read_text(),'# cambio externo\n')
 def test_change_during_review_is_not_overwritten(self):
  def approval(p,c):(self.project/'m.py').write_text('# nuevo externo\n');return True
  self.runner.approve=approval
  with self.assertRaisesRegex(ToolError,'durante'):self.runner.execute(self.request(),self.cancel)
  self.assertEqual((self.project/'m.py').read_text(),'# nuevo externo\n')
 def test_edit_cannot_cross_task_scope_and_native_contract_is_valid(self):
  with self.assertRaises(TaskBoundary):self.runner.execute(self.request(path='other.py'),self.cancel)
  call={'tool_calls':[{'function':{'name':'edit_file','arguments':json.dumps({k:v for k,v in self.request().items() if k!='action'})}}]}
  self.assertEqual(parse_reply(reply(call)),self.request())
