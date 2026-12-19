import os,tempfile,unittest,tkinter as tk
from pathlib import Path
from unittest.mock import patch
from n_core.ui import App
from n_core.guide import EXAMPLE

@unittest.skipUnless(os.environ.get('DISPLAY'),'Requiere pantalla de pruebas.')
class TestHelp(unittest.TestCase):
 def test_help_preserves_draft_and_opens_once_without_requests(self):
  with tempfile.TemporaryDirectory() as tmp:
   app=App(Path(tmp),demo=True)
   try:
    app.window.geometry('820x600');app.goal.insert('1.0','Mi borrador');app.window.update()
    with patch.object(app.router,'complete',side_effect=AssertionError('No debe consultar modelos')):
     self.assertTrue(app.help_button.winfo_ismapped());app.help_button.invoke();first=app.help_window;app.show_help();self.assertIs(app.help_window,first)
     self.assertEqual(app.goal.get('1.0','end').strip(),'Mi borrador');self.assertFalse(app.busy);self.assertTrue(app.window.bind('<F1>'))
     def button(parent,label):
      for child in parent.winfo_children():
       if isinstance(child,tk.Button) and child.cget('text')==label:return child
       found=button(child,label)
       if found:return found
     button(first,'Copiar ejemplo').invoke();self.assertEqual(first.clipboard_get(),EXAMPLE);self.assertEqual(app.goal.get('1.0','end').strip(),'Mi borrador')
     button(first,'Ir al equipo').invoke();self.assertIsNone(app.help_window);self.assertEqual(app.tabs.index(app.tabs.select()),1)
   finally:app.close()
 def test_settings_can_select_local_without_overwriting_online_credentials(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'config').mkdir();(root/'config/groq_api_key').write_text('preservar');app=App(root,demo=True)
   try:
    app.settings();dialog=next(x for x in app.window.winfo_children() if isinstance(x,tk.Toplevel));picker=next(x for x in dialog.winfo_children() if x.winfo_class()=='TCombobox')
    picker.set('Local (Ollama)');picker.event_generate('<<ComboboxSelected>>');app.window.update()
    save=next(x for x in dialog.winfo_children() if isinstance(x,tk.Button) and x.cget('text')=='Guardar y comprobar conexión')
    with patch.object(app,'launch') as launch:save.invoke();launch.assert_called_once()
    self.assertEqual(app.router.mode(),'local');self.assertEqual((root/'config/groq_api_key').read_text(),'preservar');self.assertIn('LOCAL',app.mode_label.get())
   finally:app.close()

 def test_help_improvement_button_stays_visible_in_small_dialog(self):
  with tempfile.TemporaryDirectory() as tmp:
   app=App(Path(tmp),demo=True)
   try:
    dialog=app.show_help();dialog.geometry('520x400');app.window.update()
    def find(parent):
     for child in parent.winfo_children():
      if isinstance(child,tk.Button) and child.cget('text')=='Mejorar N y ver aprendizaje':return child
      result=find(child)
      if result:return result
    button=find(dialog);self.assertTrue(button.winfo_ismapped());self.assertLessEqual(button.winfo_rooty()+button.winfo_height(),dialog.winfo_rooty()+dialog.winfo_height())
   finally:app.close()
 def test_repeated_roles_show_distinct_file_names(self):
  with tempfile.TemporaryDirectory() as tmp:
   app=App(Path(tmp),demo=True)
   try:
    app.job={'id':'job','goal':'Dos módulos','status':'Preparado','summary':'','tasks':[{'id':str(n),'role':'Desarrollador','task':'Crear módulo','status':'Lista','result':'','model':'','files':[name],'checks':[]} for n,name in enumerate(['pricing.py','stock.py'])]};app.refresh()
    self.assertIn('pricing.py',app.table.set('0','role'));self.assertIn('stock.py',app.table.set('1','role'));self.assertNotEqual(app.table.set('0','role'),app.table.set('1','role'))
   finally:app.close()

 def test_saved_wait_restores_without_network_and_can_be_cancelled(self):
  import time
  from n_core.tools import Workspace
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);state=root/'N';state.mkdir();project=root/'project';project.mkdir();ws=Workspace(project,state);info=os.fstat(ws.fd)
   job={'id':'waiting','goal':'Crear módulo','workspace':str(ws.root),'workspace_identity':[info.st_dev,info.st_ino],'ai_mode':'online','autonomous':True,'workers':1,'status':'Esperando cuota','next_retry_at':time.time()+1000,'summary':'','tasks':[{'id':'t','role':'Código','task':'Crear','status':'Esperando cuota','result':'','model':'','files':['m.py'],'checks':[['python3','-m','unittest','test_m']]}]}
   ws.close();app=App(state,demo=True)
   try:
    app.store.save(job)
    with patch.object(app.router,'complete',side_effect=AssertionError('No consultar antes de la fecha')):app.resume_saved_wait();app.maybe_continue()
    self.assertEqual(app.job['id'],'waiting');self.assertEqual(app.stop.cget('text'),'Cancelar espera');app.stop.invoke();self.assertEqual(app.job['status'],'Pausado');self.assertNotIn('next_retry_at',app.store.load('waiting'))
   finally:app.close()

 def test_long_errors_keep_stop_control_visible_and_details_in_chat(self):
  with tempfile.TemporaryDirectory() as tmp:
   app=App(Path(tmp),demo=True)
   try:
    app.window.geometry('820x600');app.events.put(('error','Fallo concreto\n'+'x'*4000));app.window.after_cancel(app.poll_id);app.poll();app.window.update()
    self.assertLess(len(app.status.get()),320);self.assertIn('x'*4000,app.chat.get('1.0','end'));self.assertLessEqual(app.stop.winfo_rooty()+app.stop.winfo_height(),app.window.winfo_rooty()+app.window.winfo_height())
   finally:app.close()
