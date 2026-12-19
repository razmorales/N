import tempfile,threading,unittest
from pathlib import Path
from n_core.tools import Workspace,ToolError
from n_core.tool_agent import ToolAgent
class TestObservedSources(unittest.TestCase):
 def test_current_source_survives_context_and_external_change_requires_new_read(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);project=root/'project';project.mkdir();state=root/'N';state.mkdir();(project/'a.py').write_text('def f():return 1\n');ws=Workspace(project,state);runner=ToolAgent(None,ws,lambda *a:True,requirements={'files':['a.py']});cancel=threading.Event()
   try:
    request={'action':'read_symbol','path':'./a.py','symbol':'f'};row=runner.execute(request,cancel);runner._receipts=[{'action':'read_symbol','path':'./a.py','result':row}]
    self.assertEqual(runner.observed_sources(runner._receipts)[0]['content'],'def f():return 1\n')
    with self.assertRaisesRegex(ToolError,'observed_sources'):runner.execute(request,cancel)
    (project/'a.py').write_text('def f():return 2\n');self.assertEqual(runner.observed_sources(runner._receipts),[]);self.assertIn('return 2',runner.execute(request,cancel)['content'])
   finally:ws.close()
