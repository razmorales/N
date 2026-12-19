import os,shutil,tempfile,threading,time,unittest
from pathlib import Path
from n_core.tools import Workspace,ToolError
from n_core.router import Cancelled

@unittest.skipUnless(shutil.which('bwrap') and shutil.which('prlimit'),'Requiere bubblewrap y prlimit de Ubuntu.')
class TestIsolatedExecution(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();root=Path(self.tmp.name);self.project=root/'project';self.project.mkdir();self.state=root/'state';self.state.mkdir()
  self.ws=Workspace(self.project,self.state);self.cancel=threading.Event();self.approve=lambda *a:True
 def tearDown(self):self.ws.close();self.tmp.cleanup()
 def run_code(self,code,**kw):return self.ws.run(['python3','-c',code],self.approve,self.cancel,**kw)
 def test_python_checks_run_against_changed_code(self):
  (self.project/'calculator.py').write_text('def add(a,b): return a+b\n')
  tests=self.project/'tests';tests.mkdir();(tests/'test_calc.py').write_text('import unittest\nfrom calculator import add\nclass TestCalc(unittest.TestCase):\n def test_add(self):self.assertEqual(add(2,3),5)\n')
  result=self.ws.run(['python3','-m','unittest','discover','-s','tests'],self.approve,self.cancel)
  self.assertEqual(result['exit_code'],0,result['output']);self.assertIn('OK',result['output'])
 def test_original_files_secrets_and_network_are_unavailable(self):
  outside=Path(self.tmp.name)/'secret.txt';outside.write_text('PRIVATE')
  (self.project/'.env').write_text('SECRET=value');(self.project/'original.txt').write_text('unchanged')
  code="""import os,socket
from pathlib import Path
assert not Path(OUTSIDE).exists()
assert not Path('.env').exists()
assert not os.environ.get('OPENROUTER_API_KEY')
Path('original.txt').write_text('temporary')
s=socket.socket();s.settimeout(.2)
try:s.connect(('1.1.1.1',443))
except OSError:print('NETWORK_BLOCKED')
else:raise AssertionError('network available')
print('ISOLATED_OK')
""".replace('OUTSIDE',repr(str(outside)))
  result=self.run_code(code)
  self.assertEqual(result['exit_code'],0,result['output']);self.assertIn('NETWORK_BLOCKED',result['output'])
  self.assertEqual((self.project/'original.txt').read_text(),'unchanged')
 def test_failure_is_reported_and_not_success(self):
  result=self.run_code('raise ValueError("failure")')
  self.assertNotEqual(result['exit_code'],0);self.assertIn('ValueError',result['output'])
 def test_timeout_and_output_are_bounded(self):
  result=self.run_code('import time;time.sleep(30)',timeout=.5);self.assertEqual(result['status'],'timeout')
  result=self.run_code('import sys;sys.stdout.write("x"*100000)');self.assertEqual(result['status'],'output_limit');self.assertLessEqual(len(result['output']),64000)
 def test_cancellation_kills_running_command(self):
  timer=threading.Timer(.4,self.cancel.set);timer.start();start=time.monotonic()
  try:
   with self.assertRaises(Cancelled):self.run_code('import time;time.sleep(30)')
   self.assertLess(time.monotonic()-start,3)
  finally:timer.cancel()
 def test_review_denial_never_starts_process(self):
  with self.assertRaises(ToolError):self.ws.run(['python3','-c','print("not executed")'],lambda *a:False,self.cancel)
  events=(self.ws.audit_dir/'actions.jsonl').read_text();self.assertNotIn('executed',events)


class TestReadOnlyReference(unittest.TestCase):
 def test_reference_is_read_only_inside_the_execution_copy(self):
  import tempfile,threading
  from pathlib import Path
  from n_core.tools import Workspace
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);project=root/'project';project.mkdir();state=root/'state';state.mkdir();(project/'reference').mkdir();(project/'reference/original.txt').write_text('original')
   code='from pathlib import Path\ntry:Path("reference/original.txt").write_text("changed")\nexcept OSError:print("READ_ONLY")\nelse:raise RuntimeError("reference was writable")\n'
   (project/'check.py').write_text(code);workspace=Workspace(project,state)
   try:
    result=workspace.run(['python3','check.py'],lambda *a:True,threading.Event(),readonly_paths=['reference']);self.assertEqual(result['exit_code'],0,result['output']);self.assertIn('READ_ONLY',result['output']);self.assertEqual((project/'reference/original.txt').read_text(),'original')
   finally:workspace.close()
