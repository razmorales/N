import threading,time,unittest,tempfile
from pathlib import Path
from n_core.request_budget import RequestBudget
from n_core.router import Cancelled,Unavailable
from n_core.providers import Connections
class TestRequestBudget(unittest.TestCase):
 def test_foreground_waiter_precedes_next_background_and_total_is_two(self):
  budget=RequestBudget();cancel=threading.Event();entered={n:threading.Event() for n in ('bg1','fg1','fg2','bg2')};release={n:threading.Event() for n in entered};order=[]
  def worker(name):
   with budget.slot(name.startswith('bg'),cancel):order.append(name);entered[name].set();release[name].wait(3)
  threads=[]
  try:
   for name in ('bg1','fg1'):
    t=threading.Thread(target=worker,args=(name,));threads.append(t);t.start();self.assertTrue(entered[name].wait(1))
   for name in ('fg2','bg2'):
    t=threading.Thread(target=worker,args=(name,));threads.append(t);t.start()
   until=time.monotonic()+1
   while budget.waiting<1 and time.monotonic()<until:time.sleep(.01)
   self.assertEqual(budget.waiting,1);release['bg1'].set();self.assertTrue(entered['fg2'].wait(1));self.assertFalse(entered['bg2'].is_set());release['fg1'].set();self.assertTrue(entered['bg2'].wait(1));self.assertLess(order.index('fg2'),order.index('bg2'));self.assertEqual(budget.peak,2)
  finally:
   for event in release.values():event.set()
   for t in threads:t.join(2)
  self.assertEqual(budget.active,0);self.assertEqual(budget.background,0)
 def test_cancelled_wait_does_not_leak_capacity(self):
  b=RequestBudget();cancel=threading.Event();errors=[]
  def blocked():
   try:
    with b.slot(True,cancel):self.fail('No debe adquirir')
   except Cancelled:errors.append('cancelled')
  with b.slot(False,threading.Event()),b.slot(False,threading.Event()):
   t=threading.Thread(target=blocked);t.start();cancel.set();t.join(1);self.assertFalse(t.is_alive());self.assertEqual(errors,['cancelled']);self.assertEqual(b.active,2)
  self.assertEqual(b.active,0)
 def test_background_connections_share_capacity_and_never_load_local(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'config').mkdir();router=Connections(root);bg=router.background();self.assertIs(bg.budget,router.budget);self.assertTrue(bg.low_priority);self.assertFalse(router.low_priority)
   (root/'config/ai_mode').write_text('local');bg.ollama.complete=lambda *a,**k:self.fail('No cargar Ollama')
   with self.assertRaises(Unavailable):bg.complete([])
   self.assertEqual(router.budget.active,0)
