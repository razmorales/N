import os,threading,tempfile,unittest,tkinter as tk
from pathlib import Path
from unittest.mock import patch
from n_core.ui import App

@unittest.skipUnless(os.environ.get('DISPLAY'),'Requiere pantalla de pruebas.')
class TestSelfReviewUI(unittest.TestCase):
 def test_button_starts_one_cycle_without_asking_for_a_bug_and_keeps_draft(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);app=App(root,demo=True)
   try:
    app.goal.insert('1.0','Mi borrador pendiente')
    with patch('n_core.ui.SelfReview') as engine_class,patch.object(app,'launch') as launch:
     engine=engine_class.return_value;engine.pending.return_value=None;engine.create.return_value={'id':'cycle'}
     app.improvement_panel();dialog=next(w for w in app.window.winfo_children() if isinstance(w,tk.Toplevel));button=next(w for w in dialog.winfo_children() if isinstance(w,tk.Button) and w.cget('text')=='Detectar y completar una mejora con respaldo');button.invoke()
     fn,kind=launch.call_args[0];self.assertEqual(kind,'self_review');engine.create.assert_not_called();token=threading.Event();fn(token);engine.create.assert_called_once_with(apply=True);engine.run.assert_called_once_with({'id':'cycle'},token)
     drafts=list((root/'planes').glob('*.md'));self.assertEqual(len(drafts),1);self.assertIn('Mi borrador pendiente',drafts[0].read_text());self.assertFalse(app.restart_required)
   finally:app.close()
 def test_applied_cycle_shows_restart_requirement_and_blocks_more_work(self):
  with tempfile.TemporaryDirectory() as tmp:
   app=App(Path(tmp),demo=True)
   try:
    app.events.put(('self_review',{'status':'Completado','application':{'backup':'/tmp/backup'}}));app.window.after_cancel(app.poll_id);app.poll()
    self.assertTrue(app.restart_required);self.assertIn('vuelve a abrir',app.status.get());self.assertIn('con respaldo',app.chat.get('1.0','end'))
    started=[];app.launch(lambda token:started.append(True),'test');self.assertEqual(started,[])
   finally:app.close()
