import os,shutil,tempfile,threading,unittest
from pathlib import Path
from n_core.tools import Workspace
@unittest.skipUnless(shutil.which('nice') and shutil.which('bwrap'),'Requiere aislamiento de Ubuntu.')
class TestBackgroundPriority(unittest.TestCase):
 def test_child_process_runs_at_lower_priority_without_changing_parent(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);project=root/'project';project.mkdir();state=root/'N';state.mkdir();before=os.getpriority(os.PRIO_PROCESS,0);ws=Workspace(project,state,low_priority=True)
   try:
    result=ws.run(['python3','-c','import os;print(os.getpriority(os.PRIO_PROCESS,0))'],lambda *a:True,threading.Event());self.assertEqual(result['exit_code'],0,result['output']);self.assertGreaterEqual(int(result['output'].strip()),min(19,before+10));self.assertEqual(os.getpriority(os.PRIO_PROCESS,0),before)
   finally:ws.close()
