import tempfile,threading,unittest
from pathlib import Path
from n_core.agents import Coordinator
from n_core.store import Store
from n_core.tools import Workspace,ToolError

class TestFinalChecks(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.project=self.root/'project';self.project.mkdir();self.state=self.root/'N';self.state.mkdir();self.ws=Workspace(self.project,self.state)
  (self.project/'module.py').write_text('VALUE=3\n');(self.project/'reference.py').write_text('EXPECTED=3\n')
  self.job={'id':'final','goal':'Comprobar integración','autonomous':True,'status':'Preparado','summary':'','tasks':[{'id':'one','role':'Módulo','task':'Crear módulo','files':['module.py'],'checks':[['python3','-c','import module; assert module.VALUE==3']],'status':'Completada','result':'','model':'verified','actions':[]}],'readonly_references':['reference.py'],'final_checks':[['python3','-c','import module,reference; assert module.VALUE==reference.EXPECTED']]}
  class NoModel:
   def complete(self,*a,**k):raise AssertionError('No debe consultar modelos para comprobar recibos.')
  self.coordinator=Coordinator(NoModel(),Store(self.state),lambda *a:None);self.cancel=threading.Event()
  argv=self.job['tasks'][0]['checks'][0];receipt=self.ws.run(argv,lambda *a:True,self.cancel,watch_paths=['module.py']);self.job['tasks'][0]['actions']=[{'action':'run','argv':argv,'result':receipt}]
 def tearDown(self):self.ws.close();self.tmp.cleanup()
 def test_global_check_runs_once_on_exact_current_files(self):
  result=self.coordinator.run(self.job,self.cancel,workspace=self.ws)
  self.assertEqual(result['status'],'Completado');self.assertEqual(len(result['final_actions']),1)
  self.assertEqual(result['final_actions'][0]['result']['exit_code'],0)
  self.coordinator.run(result,self.cancel,workspace=self.ws);self.assertEqual(len(result['final_actions']),1)
 def test_failed_global_check_prevents_completion(self):
  (self.project/'reference.py').write_text('EXPECTED=99\n')
  result=self.coordinator.run(self.job,self.cancel,workspace=self.ws)
  self.assertEqual(result['status'],'Pausado');self.assertNotEqual(result['final_actions'][0]['result']['exit_code'],0)
  self.assertEqual(Store(self.state).lesson_summary()['verified_jobs'],0)
 def test_reference_cannot_be_edited_by_tool_or_command(self):
  self.ws.references=('reference.py',)
  with self.assertRaises(ToolError):self.ws.write_file('reference.py','EXPECTED=99\n','last_seen',lambda *a:True,self.cancel)
  result=self.ws.run(['python3','-c',"open('reference.py','w').write('EXPECTED=99')"],lambda *a:True,self.cancel)
  self.assertNotEqual(result['exit_code'],0);self.assertEqual((self.project/'reference.py').read_text(),'EXPECTED=3\n')
 def test_changed_reference_blocks_resumption_before_execution(self):
  self.coordinator.run(self.job,self.cancel,workspace=self.ws)
  (self.project/'reference.py').write_text('EXPECTED=99\n')
  with self.assertRaisesRegex(ValueError,'referencia inmutable cambió'):self.coordinator.run(self.job,self.cancel,workspace=self.ws)
