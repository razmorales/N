import json,os,shutil,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
from n_core.tools import Workspace,ToolError
from n_core.router import Cancelled
from n_core.tool_agent import ToolAgent

class TestFiles(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();root=Path(self.tmp.name)
  self.project=root/'project';self.project.mkdir();self.state=root/'n';self.state.mkdir()
  self.ws=Workspace(self.project,self.state);self.cancel=threading.Event();self.approve=lambda proposal,cancel:True
 def tearDown(self):self.ws.close();self.tmp.cleanup()
 def test_read_create_and_change_with_backup_and_audit(self):
  result=self.ws.write_file('src/hello.py','print("hola")\n','missing',self.approve,self.cancel)
  self.assertEqual(result['status'],'written');self.assertEqual((self.project/'src/hello.py').read_text(),'print("hola")\n')
  read=self.ws.read_file('src/hello.py')
  changed=self.ws.write_file('src/hello.py','print("nuevo")\n',read['sha256'],self.approve,self.cancel)
  self.assertEqual((self.ws.audit_dir/(changed['backup_id']+'.before')).read_text(),'print("hola")\n')
  events=[json.loads(l)['event'] for l in (self.ws.audit_dir/'actions.jsonl').read_text().splitlines()]
  self.assertIn('authorized',events);self.assertIn('written',events)
 def test_denial_does_not_create_file(self):
  with self.assertRaises(ToolError):self.ws.write_file('a.txt','hola','missing',lambda *a:False,self.cancel)
  self.assertFalse((self.project/'a.txt').exists())
 def test_version_conflict_during_approval_preserves_external_edit(self):
  (self.project/'a.py').write_text('old');sha=self.ws.read_file('a.py')['sha256']
  def approve(*a):(self.project/'a.py').write_text('changed elsewhere');return True
  with self.assertRaisesRegex(ToolError,'cambió'):self.ws.write_file('a.py','new',sha,approve,self.cancel)
  self.assertEqual((self.project/'a.py').read_text(),'changed elsewhere')
 def test_stale_hash_and_unread_existing_file_are_rejected(self):
  (self.project/'a.txt').write_text('existing')
  with self.assertRaises(ToolError):self.ws.write_file('a.txt','new','missing',self.approve,self.cancel)
 def test_private_paths_escape_symlinks_and_hardlinks_are_blocked(self):
  secret=Path(self.tmp.name)/'secret.txt';secret.write_text('private')
  (self.project/'link.txt').symlink_to(secret);os.link(secret,self.project/'hard.txt')
  for path in ['../secret.txt',str(secret),'.env','config/key.txt','data/state.json','x/../../secret','link.txt','hard.txt']:
   with self.assertRaises(ToolError,msg=path):self.ws.read_file(path)
  (self.project/'escape').symlink_to(secret.parent,target_is_directory=True)
  with self.assertRaises(ToolError):self.ws.write_file('escape/new.txt','x','missing',self.approve,self.cancel)
  self.assertFalse((secret.parent/'new.txt').exists())
 def test_parent_swap_during_approval_does_not_follow_symlink(self):
  (self.project/'sub').mkdir();(self.project/'sub/a.txt').write_text('old');sha=self.ws.read_file('sub/a.txt')['sha256']
  outside=Path(self.tmp.name)/'outside';outside.mkdir();(outside/'a.txt').write_text('safe')
  def approve(*args):
   (self.project/'sub').rename(self.project/'moved');(self.project/'sub').symlink_to(outside,target_is_directory=True);return True
  with self.assertRaises(ToolError):self.ws.write_file('sub/a.txt','new',sha,approve,self.cancel)
  self.assertEqual((outside/'a.txt').read_text(),'safe')
 def test_audit_failure_prevents_writing(self):
  with patch.object(self.ws,'audit',side_effect=ToolError('audit unavailable')):
   with self.assertRaises(ToolError):self.ws.write_file('a.txt','x','missing',self.approve,self.cancel)
  self.assertFalse((self.project/'a.txt').exists())
 def test_cancelled_approval_cannot_write(self):
  def approve(*a):self.cancel.set();return True
  with self.assertRaises(Cancelled):self.ws.write_file('a.txt','x','missing',approve,self.cancel)
  self.assertFalse((self.project/'a.txt').exists())
 def test_code_cannot_run_without_review_or_isolation(self):
  with self.assertRaises(ToolError):self.ws.run(['bash','-c','echo x'],self.approve,self.cancel)
  with patch('n_core.tools.shutil.which',return_value=None):
   with self.assertRaises(ToolError):self.ws.run(['python3','-c','print(1)'],self.approve,self.cancel)
 def test_agent_never_executes_prose_or_ignores_denial(self):
  replies=iter(['{"action":"write_file","path":"a.txt","content":"x","expected_sha256":"missing"}'])
  class Fake:
   def complete(self,*args,**kw):return next(replies),'test:free'
  output,_,receipts,done=ToolAgent(Fake(),self.ws,lambda *a:False).run('system','crea archivo',self.cancel)
  self.assertFalse(done);self.assertIn('rechazada',output);self.assertFalse((self.project/'a.txt').exists())
 def test_agent_runs_verified_actions_then_finishes(self):
  replies=iter([json.dumps({'action':'write_file','path':'a.py','content':'print(1)\n','expected_sha256':'missing'}),json.dumps({'final':'Archivo preparado'})])
  class Fake:
   def complete(self,*args,**kw):return next(replies),'test:free'
  out,_,receipts,done=ToolAgent(Fake(),self.ws,self.approve).run('system','crea archivo',self.cancel)
  self.assertTrue(done);self.assertIn('written',out);self.assertEqual(len(receipts),1)
 def test_malformed_reply_does_not_execute_and_is_bounded(self):
  class Fake:
   def complete(self,*args,**kw):return 'Ejecuté el comando y guardé todo.','test:free'
  _,_,receipts,done=ToolAgent(Fake(),self.ws,self.approve).run('system','tarea',self.cancel)
  self.assertFalse(done);self.assertEqual(receipts,[]);self.assertEqual(list(self.project.iterdir()),[])

class TestRecoveredActions(unittest.TestCase):
 def test_corrected_write_and_test_are_not_left_as_unresolved(self):
  actions=[{'action':'write_file','path':'a.py','result':{'error':'hash missing'}},
           {'action':'write_file','path':'a.py','result':{'status':'written'}},
           {'action':'run','path':None,'result':{'status':'completed','exit_code':1}},
           {'action':'run','path':None,'result':{'status':'completed','exit_code':0}}]
  self.assertTrue(ToolAgent.successful(actions))
  self.assertFalse(ToolAgent.successful(actions[:-1]))

class TestInterruptedReceipts(unittest.TestCase):
 def test_quota_after_write_keeps_verified_receipt(self):
  from n_core.router import Unavailable
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);project=root/'project';project.mkdir();state=root/'state';state.mkdir();ws=Workspace(project,state)
   class Fake:
    def __init__(self):self.calls=0
    def complete(self,*args,**kwargs):
     self.calls+=1
     if self.calls==1:return json.dumps({'action':'write_file','path':'a.py','content':'print(1)','expected_sha256':'missing'}),'test:free'
     raise Unavailable('quota')
   try:
    with self.assertRaises(Unavailable) as context:ToolAgent(Fake(),ws,lambda *a:True).run('system','task',threading.Event())
    self.assertEqual(len(context.exception.actions),1);self.assertIn('written',context.exception.verified_report)
    self.assertTrue((project/'a.py').exists())
   finally:ws.close()

class TestWorkspaceBoundary(unittest.TestCase):
 def test_installation_subfolders_and_private_roots_cannot_bypass_guard(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);state=root/'n';state.mkdir()
   for name in ('n_core','config','data','.ssh'):
    target=state/name;target.mkdir()
    with self.assertRaises(ToolError):Workspace(target,state)
   project=state/'proyectos'/'demo';project.mkdir(parents=True)
   ws=Workspace(project,state);ws.close()
