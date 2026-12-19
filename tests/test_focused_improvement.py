import json,tempfile,threading,unittest
from pathlib import Path
from n_core.agents import Coordinator
from n_core.store import Store
class TestFocusedImprovement(unittest.TestCase):
 def prepare(self,tasks):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.messages=[]
  class Router:
   def complete(inner,messages,*a,**k):self.messages.extend(messages);return json.dumps({'tasks':tasks}),'test:free'
  return Coordinator(Router(),Store(Path(self.tmp.name)),lambda *a:None).prepare('Mejorar validación',threading.Event(),focused=True)
 def row(self):return {'role':'Mejora','task':'Corregir y comprobar','files':['n_core/web.py','tests/test_inputs.py'],'checks':[['python3','-m','unittest','test_inputs']]}
 def test_single_assignment_always_checks_full_suite(self):
  result=self.prepare([self.row()]);self.assertEqual(len(result['tasks']),1);self.assertIn(['python3','-m','unittest','discover','-s','tests'],result['tasks'][0]['checks']);self.assertIn('exactamente UN',self.messages[0]['content'])
 def test_rejects_large_or_parallel_self_changes(self):
  with self.assertRaisesRegex(ValueError,'un solo encargo'):self.prepare([self.row(),self.row()])
  row=self.row();row['files'].append('other.py')
  with self.assertRaises(ValueError):self.prepare([row])

 def test_required_checks_are_never_silently_discarded(self):
  row=self.row();row['checks']=[['python3','a.py'],['python3','b.py']]
  with self.assertRaisesRegex(ValueError,'no se descartarán'):self.prepare([row])
