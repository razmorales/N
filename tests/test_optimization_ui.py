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
