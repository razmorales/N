import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from n_core.ui import App

@unittest.skipUnless(os.environ.get('DISPLAY'),'Requiere pantalla o xvfb-run.')
class TestIncrementalUpdates(unittest.TestCase):
 def test_coalesces_updates_and_preserves_selected_agent(self):
  with tempfile.TemporaryDirectory() as tmp:
   app=App(Path(tmp),demo=True)
   try:
    job={'id':'job','goal':'Objetivo','status':'Preparado','summary':'','tasks':[{'id':'a','role':'Uno','task':'Tarea','status':'Lista','result':'','model':''}]}
    app.job=job;app.store.save(job);app.refresh();app.table.selection_set('a')
    job['tasks'][0]['status']='Completada';app.store.save(job)
    app.events.put(('updated','job'));app.events.put(('updated','job'))
    app.window.after_cancel(app.poll_id)
    with patch.object(app.store,'load',wraps=app.store.load) as load:app.poll()
    self.assertEqual(load.call_count,1);self.assertEqual(app.table.selection(),('a',));self.assertEqual(app.table.set('a','status'),'Completada')
   finally:app.close()
 def test_live_detail_and_small_window_do_not_repeat_finished_team(self):
  from n_core.activity import Tracker
  import copy
  with tempfile.TemporaryDirectory() as tmp:
   app=App(Path(tmp),demo=True)
   try:
    app.window.geometry('820x600+0+0');app.tabs.select(1)
    job={'id':'job','goal':'Objetivo','status':'Trabajando','summary':'Informe','tasks':[{'id':'a','role':'Programador','task':'Crear archivo','status':'Lista','result':'','model':''}]}
    app.job=job;app.store.save(job);app.refresh();app.table.selection_set('a');app.goal_mode(False);app.window.update()
    tracker=Tracker(job,lambda kind,e:app.events.put((kind,e)))
    tracker.record('a','Esperando autorización','Escribir ejemplo.py','test:free')
    app.events.put(('updated','job'));app.window.after_cancel(app.poll_id);app.poll();app.window.update()
    self.assertEqual(app.table.set('a','status'),'Esperando autorización')
    self.assertIn('Escribir ejemplo.py',app.output.get('1.0','end'))
    self.assertGreater(app.output.winfo_height(),60)
    self.assertEqual(app.table.selection(),('a',))
    app.job['status']='Completado';app.job['tasks'][0]['status']='Completada';app.controls()
    app.events.put(('idle',None));app.window.after_cancel(app.poll_id);app.poll()
    self.assertIn('Equipo terminado',app.team_hint.get());self.assertEqual(app.run.cget('text'),'Equipo terminado')
    with patch.object(app,'launch') as launch:app.run_team();launch.assert_not_called()
   finally:app.close()
