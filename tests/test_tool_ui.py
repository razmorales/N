import json,os,tempfile,threading,time,unittest
from pathlib import Path
from n_core.ui import App
from n_core.tools import Workspace

@unittest.skipUnless(os.environ.get('DISPLAY'),'Requiere pantalla o xvfb-run.')
class TestToolReviewUI(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();root=Path(self.tmp.name);self.state=root/'n';self.state.mkdir();self.project=root/'project';self.project.mkdir()
  self.app=App(self.state,demo=True);self.app.workspace=Workspace(self.project,self.state)
  answers=iter([json.dumps({'action':'write_file','path':'hello.py','content':'print("hola")\n','expected_sha256':'missing'}),json.dumps({'final':'Archivo creado'})])
  class Fake:
   def complete(self,*args,**kwargs):return next(answers),'test:free'
  self.app.router=Fake()
 def tearDown(self):
  self.app.cancel.set();self.pump(lambda:not self.app.busy);self.app.close();self.tmp.cleanup()
 def pump(self,condition):
  end=time.monotonic()+3
  while time.monotonic()<end:
   self.app.window.update()
   if condition():return
   time.sleep(.01)
  self.assertTrue(condition(),'La interfaz no completó el recorrido')
 def start(self):
  self.app.input.insert(0,'Crea hello.py');self.app.send_chat();self.pump(lambda:self.app.approval_dialog is not None)
 def button(self,parent,text):
  for child in parent.winfo_children():
   if child.winfo_class()=='Button' and child.cget('text')==text:return child
   found=self.button(child,text)
   if found:return found
 def test_preview_precedes_write_and_approval_applies_exact_file(self):
  self.start();self.assertFalse((self.project/'hello.py').exists())
  dialog,request=self.app.approval_dialog;self.assertIn('+print("hola")',request['proposal'].details)
  self.button(dialog,'Autorizar esta acción').invoke();self.pump(lambda:not self.app.busy)
  self.assertEqual((self.project/'hello.py').read_text(),'print("hola")\n')
 def test_stop_dismisses_review_without_writing(self):
  self.start();self.app.stop_work();self.pump(lambda:not self.app.busy)
  self.assertFalse((self.project/'hello.py').exists());self.assertIsNone(self.app.approval_dialog)
 def test_rejected_write_is_not_applied(self):
  self.start();self.button(self.app.approval_dialog[0],'Rechazar').invoke();self.pump(lambda:not self.app.busy)
  self.assertFalse((self.project/'hello.py').exists())
