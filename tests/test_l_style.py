import os,tempfile,unittest
from pathlib import Path
from n_core.ui import App,BG,ACCENT

@unittest.skipUnless(os.environ.get('DISPLAY'),'Requiere pantalla de pruebas.')
class TestLightweightLStyle(unittest.TestCase):
 def test_core_is_static_and_keeps_one_set_of_canvas_items(self):
  with tempfile.TemporaryDirectory() as tmp:
   app=App(Path(tmp),demo=True)
   try:
    app.window.geometry('1280x850');app.window.update()
    self.assertTrue(app.core_frame.winfo_ismapped());self.assertEqual(BG,'#030a10');self.assertEqual(ACCENT,'#55f2ff')
    items=app.core.find_all();timers=app.window.tk.call('after','info')
    for _ in range(10):app.controls();app.draw_core()
    self.assertEqual(app.core.find_all(),items);self.assertEqual(app.window.tk.call('after','info'),timers)
    self.assertLess(len(items),80)
   finally:app.close()
 def test_small_window_keeps_task_controls_and_hides_decorative_core(self):
  with tempfile.TemporaryDirectory() as tmp:
   app=App(Path(tmp),demo=True)
   try:
    app.window.geometry('820x600');app.tabs.select(1);app.window.update()
    self.assertFalse(app.core_frame.winfo_ismapped());self.assertTrue(app.prepare.winfo_ismapped());self.assertTrue(app.stop.winfo_ismapped())
    self.assertLessEqual(app.stop.winfo_rooty()+app.stop.winfo_height(),app.window.winfo_rooty()+600)
   finally:app.close()
