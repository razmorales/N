import json,tempfile,threading,unittest
from pathlib import Path
from n_core.tool_agent import ToolAgent
from n_core.tools import Workspace
class TestStalledEdits(unittest.TestCase):
 def test_repeated_nonmatching_edits_stop_without_touching_source(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);project=root/'project';project.mkdir();state=root/'N';state.mkdir();(project/'a.py').write_text('value=1\n');ws=Workspace(project,state);calls=[]
   class Router:
    def complete(self,*a,**k):
     calls.append(1)
     return json.dumps({'action':'read_file','path':'a.py'} if len(calls)==1 else {'action':'edit_file','path':'a.py','old_text':'imaginary source','new_text':'value=2','expected_sha256':'last_seen'}),'test:free'
   try:
    runner=ToolAgent(Router(),ws,lambda *a:self.fail('No debe proponer una escritura'),requirements={'files':['a.py'],'checks':[]})
    report,model,receipts,completed=runner.run('N','Corregir',threading.Event());self.assertFalse(completed);self.assertEqual(runner.stop_reason,'stalled');self.assertEqual(len(calls),4);self.assertEqual((project/'a.py').read_text(),'value=1\n')
   finally:ws.close()
