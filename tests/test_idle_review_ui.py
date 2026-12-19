import os,tempfile,threading,time,unittest,tkinter as tk
from pathlib import Path
from unittest.mock import patch
from n_core.ui import App
from n_core.idle_review import IDLE_SECONDS,INTERVAL

@unittest.skipUnless(os.environ.get('DISPLAY'),'Requiere pantalla de pruebas.')
class TestIdleReviewUI(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.app=App(Path(self.tmp.name),demo=True);self.app.last_activity=time.monotonic()-IDLE_SECONDS-1
 def tearDown(self):self.app.close();self.tmp.cleanup()
 def test_real_poll_starts_without_button_only_when_idle(self):
  app=self.app;app.demo=False
  with patch.object(app,'start_background_worker') as start:
   app.window.after_cancel(app.poll_id);app.poll();start.assert_called_once_with();self.assertFalse(app.busy)
 def test_draft_dialog_job_and_local_prevent_background_network(self):
  app=self.app;app.demo=False
  with patch.object(app,'launch') as launch:
   app.input.insert(0,'sin enviar');app.tick_background_review();app.input.delete(0,'end')
   app.goal.insert('1.0','sin guardar');app.tick_background_review();app.goal.delete('1.0','end')
   dialog=tk.Toplevel(app.window);app.tick_background_review();dialog.destroy()
   app.job={'status':'Esperando cuota'};app.tick_background_review();app.job=None
   with patch.object(app.router,'mode',return_value='local'):app.tick_background_review()
   launch.assert_not_called()
 def test_activity_keeps_preparation_and_foreground_available(self):
  app=self.app;app.background_review=True;app.input.insert(0,'hola');app.note_activity();self.assertFalse(app.cancel.is_set());self.assertFalse(app.background_cancel.is_set());self.assertEqual(app.input.get(),'hola');self.assertTrue(app.review_schedule.enabled)
 def test_background_result_does_not_replace_user_team(self):
  app=self.app;old={'id':'old','goal':'mío','status':'Completado','tasks':[],'summary':''};app.job=old;app.background_review=True
  app.events.put(('background_progress',('auto_job',{'id':'background','tasks':[]})));app.events.put(('background_review',{'review':{'status':'Sin mejora'}}));app.window.after_cancel(app.poll_id);app.poll();self.assertIs(app.job,old)
 def test_relaunch_restores_text_history_and_selected_tab(self):
  app=self.app;app.input.insert(0,'mensaje pendiente');app.goal.insert('1.0','mi plan');app.history=[{'role':'user','content':'historia'}];app.tabs.select(1);app.write('Tú','texto');app.save_desktop();app.close()
  self.app=App(Path(self.tmp.name),demo=True);self.assertEqual(self.app.input.get(),'mensaje pendiente');self.assertEqual(self.app.goal.get('1.0','end').strip(),'mi plan');self.assertEqual(self.app.history[0]['content'],'historia');self.assertEqual(self.app.tabs.index(self.app.tabs.select()),1);self.assertIn('texto',self.app.chat.get('1.0','end'))

 def test_waiting_for_tomorrow_does_not_even_read_connection_mode(self):
  app=self.app;app.demo=False;app.review_schedule.state['next_at']=time.time()+INTERVAL
  with patch.object(app.router,'mode',side_effect=AssertionError('No revisar conexión antes del plazo')),patch.object(app,'launch') as launch:
   app.tick_background_review();launch.assert_not_called()

 def test_starting_work_inside_poll_keeps_only_one_poll_timer(self):
  app=self.app
  with patch.object(app,'tick_background_review',side_effect=lambda:app.schedule_poll(20)):
   app.window.after_cancel(app.poll_id);app.poll()
  timers=app.window.tk.call('after','info');polls=[identifier for identifier in timers if 'poll' in str(app.window.tk.call('after','info',identifier)[0])]
  self.assertEqual(len(polls),1)
