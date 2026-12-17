import os,json,tempfile,time,unittest
from pathlib import Path
from n_core.ui import App

class FakeRouter:
 def complete(self,messages,cancel=None,max_tokens=1200):
  if 'SOLO JSON' in messages[0]['content']:return json.dumps({'tasks':[{'role':'Analista','task':'Analiza'},{'role':'Revisor','task':'Revisa'}]}),'test:free'
  return 'Resultado útil','test:free'

@unittest.skipUnless(os.environ.get('DISPLAY'),'La prueba visual requiere una pantalla o xvfb-run.')
class TestUserFlow(unittest.TestCase):
 def test_review_execute_export_and_controls_remain_visible(self):
  with tempfile.TemporaryDirectory() as tmp:
   app=App(Path(tmp),demo=True)
   try:
    app.window.geometry('820x600+0+0');app.window.update()
    self.assertGreater(app.stop.winfo_height(),1)
    self.assertLessEqual(app.stop.winfo_rooty()+app.stop.winfo_height(),app.window.winfo_rooty()+600)
    fake=FakeRouter();app.router=fake;app.coordinator.router=fake
    app.goal.insert('1.0','Organizar un proyecto');app.prepare_team()
    def pump():
     end=time.monotonic()+3
     while app.busy and time.monotonic()<end:app.window.update();time.sleep(.01)
     self.assertFalse(app.busy)
    pump();self.assertEqual(len(app.job['tasks']),2);self.assertEqual(app.job['status'],'Preparado')
    app.run_team();pump();self.assertEqual(app.job['status'],'Completado')
    app.export();self.assertEqual(len(list((Path(tmp)/'planes').glob('*.md'))),1)
   finally:app.close()
