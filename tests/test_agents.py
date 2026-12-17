import json,tempfile,threading,unittest
from pathlib import Path
from n_core.agents import Coordinator,report
from n_core.router import Unavailable
from n_core.store import Store

class FakeRouter:
 def __init__(self):self.calls=[];self.block=False
 def complete(self,messages,cancel=None,max_tokens=1200):
  self.calls.append(messages)
  if 'SOLO JSON' in messages[0]['content']:return json.dumps({'tasks':[{'role':'Analista','task':'Analiza requisitos'},{'role':'Revisor','task':'Identifica riesgos'}]}),'test:free'
  if self.block:raise Unavailable('Cuota agotada')
  return 'Resultado razonado','test:free'

class TestCoordination(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.store=Store(self.root);self.router=FakeRouter();self.events=[]
  self.c=Coordinator(self.router,self.store,lambda *e:self.events.append(e))
 def tearDown(self):self.tmp.cleanup()
 def test_prepare_is_reviewable_without_running_tasks(self):
  job=self.c.prepare('Preparar un proyecto',threading.Event())
  self.assertEqual(len(self.router.calls),1);self.assertEqual(len(job['tasks']),2)
  self.assertTrue(all(t['status']=='Lista' for t in job['tasks']));self.assertEqual(self.store.load(job['id'])['goal'],job['goal'])
 def test_run_separate_contexts_then_review(self):
  job=self.c.prepare('Proyecto A',threading.Event());out=self.c.run(job,threading.Event(),1)
  self.assertEqual(out['status'],'Completado');self.assertEqual(len(self.router.calls),4)
  self.assertIn('Analiza requisitos',self.router.calls[1][1]['content']);self.assertNotIn('Identifica riesgos',self.router.calls[1][1]['content'])
  self.assertIn('Revisión de N',report(out))
 def test_quota_pause_and_resume_preserve_completed_task(self):
  job=self.c.prepare('Objetivo',threading.Event());job['tasks'][0].update(status='Completada',result='Ya resuelto',model='test:free');self.router.block=True
  out=self.c.run(job,threading.Event(),1);self.assertEqual(out['status'],'Pausado');self.assertEqual(out['tasks'][0]['result'],'Ya resuelto')
  self.router.block=False;before=len(self.router.calls);out=self.c.run(out,threading.Event(),1)
  self.assertEqual(out['status'],'Completado');self.assertEqual(len(self.router.calls)-before,2)
 def test_cancelled_team_does_not_send_more_requests(self):
  job=self.c.prepare('Objetivo',threading.Event());cancel=threading.Event();cancel.set()
  self.c.run(job,cancel,2);self.assertEqual(len(self.router.calls),1)
 def test_invalid_plan_is_not_saved_or_executed(self):
  self.router.complete=lambda *args,**kwargs:('not json','test:free')
  with self.assertRaises(ValueError):self.c.prepare('Objetivo',threading.Event())
  self.assertEqual(self.store.recent(),[])
 def test_export_private_and_never_overwrites(self):
  a=self.store.export('texto');b=self.store.export('otro')
  self.assertNotEqual(a,b);self.assertEqual(a.stat().st_mode&0o777,0o600)
  self.assertEqual(a.read_text(),'texto')
 def test_export_refuses_symlink(self):
  (self.root/'planes').symlink_to(self.root/'data',target_is_directory=True)
  with self.assertRaises(ValueError):self.store.export('texto')
 def test_saved_state_redacts_credentials(self):
  job=self.c.prepare('Clave sk-or-v1-'+'x'*40,threading.Event())
  self.assertNotIn('x'*40,json.dumps(self.store.load(job['id'])))

class TestIndependentFailures(unittest.TestCase):
 def test_one_unavailable_agent_does_not_cancel_an_independent_agent(self):
  class Router:
   def complete(self,messages,*a,**kw):
    if 'Falla' in messages[0]['content']:raise Unavailable('Ruta temporalmente no disponible')
    return 'Encargo resuelto','test:free'
  with tempfile.TemporaryDirectory() as tmp:
   store=Store(Path(tmp));events=[];cancel=threading.Event()
   tasks=[{'id':str(i),'role':role,'task':'Analizar','status':'Lista','result':'','model':''} for i,role in enumerate(('Falla','Continúa'))]
   job={'id':'independent','goal':'Dos análisis independientes','tasks':tasks,'status':'Preparado','summary':''}
   out=Coordinator(Router(),store,lambda *e:events.append(e)).run(job,cancel,2)
   self.assertFalse(cancel.is_set());self.assertEqual(out['tasks'][0]['status'],'Pausada');self.assertEqual(out['tasks'][1]['status'],'Completada')
