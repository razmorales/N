import json,os,tempfile,threading,time,unittest
from pathlib import Path
from unittest.mock import patch
from n_core.ui import App
from n_core.idle_review import IDLE_SECONDS
from n_core.router import Cancelled

@unittest.skipUnless(os.environ.get('DISPLAY'),'Requiere pantalla de pruebas.')
class TestConcurrentReview(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.app=App(Path(self.tmp.name),demo=True);self.release=threading.Event();self.entered=threading.Event()
 def tearDown(self):
  self.release.set();self.app.cancel.set();self.app.background_cancel.set()
  if self.app.background_thread:self.app.background_thread.join(2)
  for t in self.app.worker_threads:t.join(2)
  self.app.busy=False;self.app.close();self.tmp.cleanup()
 def pump(self,predicate,seconds=2):
  until=time.monotonic()+seconds
  while not predicate() and time.monotonic()<until:self.app.window.update();time.sleep(.01)
  self.assertTrue(predicate())
 def test_chat_completes_while_review_is_still_running_and_stop_is_independent(self):
  entered=self.entered;release=self.release
  class SlowReview:
   def __init__(self,*a,**k):pass
   def create(self,**k):return {'id':'d'*32,'status':'Revisando'}
   def load(self,ident):return {'id':ident,'status':'Pausado'}
   def run(self,state,cancel,**kwargs):
    entered.set()
    while not release.wait(.01):
     if cancel.is_set():raise Cancelled('pausado')
    return {**state,'status':'Sin mejora','phase':'done'}
  app=self.app
  with patch('n_core.ui.SelfReview',SlowReview),patch.object(app.router,'complete',return_value=(json.dumps({'final':'Hola, conversación disponible'}),'test:free')):
   app.start_background_worker();self.assertTrue(entered.wait(1));self.assertFalse(app.busy);self.assertEqual(str(app.send.cget('state')),'normal')
   app.input.insert(0,'Hola');app.note_activity();self.assertFalse(app.background_cancel.is_set());app.send_chat();self.pump(lambda:not app.busy)
   self.assertIn('conversación disponible',app.chat.get('1.0','end'));self.assertTrue(app.background_review);self.assertFalse(release.is_set());self.assertFalse(app.cancel.is_set())
   app.stop_background_review();self.assertTrue(app.background_cancel.is_set());self.assertFalse(app.cancel.is_set());self.pump(lambda:not app.background_review)
 def test_installation_and_restart_wait_for_idle_without_disabling_chat(self):
  app=self.app;app.demo=False;app.review_schedule.state.update(ready_id='e'*32,cycle_id='e'*32,next_at=time.time()+86400);app.input.insert(0,'borrador')
  with patch.object(app,'start_background_worker') as start:
   app.last_activity=time.monotonic()-IDLE_SECONDS-1;app.tick_background_review();start.assert_not_called();app.input.delete(0,'end');app.busy=True;app.tick_background_review();start.assert_not_called();app.busy=False;app.last_activity=time.monotonic();app.tick_background_review();start.assert_not_called();app.last_activity-=IDLE_SECONDS+1;app.tick_background_review();start.assert_called_once_with(activate=True)
  app.last_activity=time.monotonic();app.input.insert(0,'sigo escribiendo');app.events.put(('background_review',{'review':{'status':'Completado','application':{'backup':'saved'}}}));app.window.after_cancel(app.poll_id);app.poll();self.assertTrue(app.background_restart);self.assertFalse(app.restart_required);self.assertEqual(str(app.send.cget('state')),'normal')
 def test_full_review_defers_apply_and_activation_while_chatting(self):
  app=self.app;root=app.project;(root/'n_core').mkdir();(root/'tests').mkdir();(root/'main.py').write_text('print("N")\n');(root/'n_core/__init__.py').write_text('')
  original='"""Negative values become zero."""\ndef norm(x):return x\n';(root/'n_core/context.py').write_text(original)
  (root/'tests/test_original.py').write_text('import unittest\nfrom n_core.context import norm\nclass Original(unittest.TestCase):\n def test_positive(self):self.assertEqual(norm(3),3)\n')
  repro='import unittest\nfrom n_core.context import norm\nclass Regression(unittest.TestCase):\n def test_negative(self):self.assertEqual(norm(-1),0)\n'
  entered=self.entered;release=self.release;responses=iter([{'action':'read_symbol','path':'n_core/context.py','symbol':'norm'},{'finding':{'path':'n_core/context.py','symbol':'norm','problem':'Negative values violate the zero minimum.','reproducer':repro}},{'action':'read_symbol','path':'n_core/context.py','symbol':'norm'},{'action':'edit_file','path':'n_core/context.py','old_text':'return x','new_text':'return max(0,x)','expected_sha256':'last_seen'}])
  class Background:
   def mode(self):return 'online'
   def complete(self,messages,*a,**k):
    if not entered.is_set():entered.set();release.wait(3)
    if messages[0]['content'].startswith('VALIDADOR DE REGRESIÓN'):return json.dumps({'valid':True,'reason':'Coherente con la especificación del fixture'}),'test:free'
    return json.dumps(next(responses)),'test:free'
  class Foreground:
   def mode(self):return 'online'
   def background(self,**k):return Background()
   def complete(self,*a,**k):return 'Conversación completada en paralelo','test:free'
  app.router=Foreground();app.demo=False;app.last_activity=time.monotonic()-IDLE_SECONDS-1
  app.window.after_cancel(app.poll_id);app.poll();self.assertTrue(entered.wait(1));self.assertFalse(app.busy)
  app.input.insert(0,'hola');app.send_chat();self.pump(lambda:not app.busy);self.assertIn('en paralelo',app.chat.get('1.0','end'));self.assertTrue(app.background_review);release.set()
  self.pump(lambda:bool(app.review_schedule.state.get('ready_id')) and not app.background_review,seconds=8)
  self.assertEqual((root/'n_core/context.py').read_text(),original);self.assertFalse(app.restart_required);self.assertEqual(str(app.send.cget('state')),'normal')
  app.input.insert(0,'todavía escribo');app.last_activity=time.monotonic()-IDLE_SECONDS-1;app.tick_background_review();self.assertFalse(app.installing_review);self.assertEqual((root/'n_core/context.py').read_text(),original)
  app.input.delete(0,'end');app.last_activity=time.monotonic()-IDLE_SECONDS-1;self.pump(lambda:app.closed,seconds=8)
  self.assertTrue(app.relaunch);self.assertIn('max(0,x)',(root/'n_core/context.py').read_text());self.assertTrue(list((root/'backups').glob('mejora_N_*')))
  self.app=App(root,demo=True);self.assertIn('en paralelo',self.app.chat.get('1.0','end'));self.assertFalse(self.app.restart_required);self.assertIsNone(self.app.review_schedule.state.get('ready_id'))
