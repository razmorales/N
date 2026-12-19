import fcntl,importlib.util,os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
class TestReviewRestart(unittest.TestCase):
 def run_entry(self,closing):
  spec=importlib.util.spec_from_file_location('n_test_entry',Path(__file__).resolve().parents[1]/'main.py');entry=importlib.util.module_from_spec(spec);spec.loader.exec_module(entry)
  seen=[]
  class FakeApp:
   def __init__(self,root,demo=False):self.closed=False;self.relaunch=True;self.closing_requested=closing
   def run_forever(self):self.closed=True
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp)
   def execute(executable,argv):
    with (root/'data/instance.lock').open('r+') as lock:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    seen.append((executable,argv))
   with patch.object(entry,'__file__',str(root/'main.py')),patch.object(sys,'argv',['main.py']),patch('n_core.ui.App',FakeApp),patch.object(entry.signal,'signal'),patch.object(entry.os,'execv',side_effect=execute):self.assertEqual(entry.main(),0)
   if not closing:self.assertEqual(seen,[(sys.executable,[sys.executable,str(root/'main.py')])])
   else:self.assertEqual(seen,[])
 def test_lock_is_released_before_relaunch(self):self.run_entry(False)
 def test_user_close_has_priority_over_relaunch(self):self.run_entry(True)
