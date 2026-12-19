import os,time,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
from n_core.continuity import pending_wait,due,cancel_wait
from n_core.tools import Workspace
from n_core.router import DailyLimit
from n_core.agents import Coordinator
from n_core.store import Store

class TestContinuity(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.project=self.root/'project';self.project.mkdir();self.state=self.root/'N';self.state.mkdir();self.ws=Workspace(self.project,self.state);info=os.fstat(self.ws.fd)
  self.job={'id':'job','goal':'Crear módulo','workspace':str(self.ws.root),'workspace_identity':[info.st_dev,info.st_ino],'ai_mode':'online','workers':1,'autonomous':True,'status':'Esperando cuota','next_retry_at':time.time()+100,'summary':'','tasks':[{'id':'task','role':'Código','task':'Crear','status':'Esperando cuota','result':'','model':'','files':['m.py'],'checks':[['python3','-m','unittest','test_m']]}]}
 def tearDown(self):self.ws.close();self.tmp.cleanup()
 def test_wait_requires_due_time_same_mode_and_directory_identity(self):
  self.assertTrue(pending_wait(self.job));self.assertFalse(due(self.job,self.ws,'online'));self.assertTrue(due(self.job,self.ws,'online',now=self.job['next_retry_at']+1));self.assertFalse(due(self.job,self.ws,'local',now=self.job['next_retry_at']+1))
  self.job['workspace_identity']=[0,0];self.assertFalse(due(self.job,self.ws,'online',now=self.job['next_retry_at']+1))
 def test_cancellation_removes_deadline_and_preserves_task(self):
  self.assertTrue(cancel_wait(self.job));self.assertFalse(pending_wait(self.job));self.assertNotIn('next_retry_at',self.job);self.assertEqual(self.job['tasks'][0]['status'],'Pausada');self.assertEqual(self.job['tasks'][0]['files'],['m.py'])
 def test_known_daily_quota_defers_without_cancel_or_more_requests(self):
  calls=[];deadline=time.time()+3600
  class Router:
   def mode(self):return 'online'
   def complete(self,*a,**k):calls.append(1);raise DailyLimit('Cuota diaria',retry_at=deadline)
  self.job['status']='Preparado';self.job.pop('next_retry_at');cancel=threading.Event()
  result=Coordinator(Router(),Store(self.state),lambda *a:None).run(self.job,cancel,workspace=self.ws,approve=lambda *a:False)
  self.assertEqual(result['status'],'Esperando cuota');self.assertEqual(result['next_retry_at'],deadline);self.assertFalse(cancel.is_set());self.assertEqual(len(calls),1)
 def test_unknown_quota_and_non_autonomous_job_are_not_scheduled(self):
  class Router:
   def complete(self,*a,**k):raise DailyLimit('Sin fecha conocida')
  result=Coordinator(Router(),Store(self.state),lambda *a:None).run(self.job,threading.Event(),workspace=self.ws,approve=lambda *a:False)
  self.assertEqual(result['status'],'Pausado');self.assertNotIn('next_retry_at',result)
 def test_replaced_folder_is_not_automatically_authorized(self):
  self.project.rename(self.root/'old_project');self.project.mkdir()
  self.assertFalse(due(self.job,self.ws,'online',now=self.job['next_retry_at']+1))
