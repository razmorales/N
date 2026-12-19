import io,json,tempfile,time,unittest,urllib.error
from pathlib import Path
from n_core.providers import Connections,GROQ_MODELS
from n_core.router import DailyLimit,TemporaryUnavailable,CostViolation

class TestQuotaContinuity(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);(self.root/'config').mkdir()
  for name,value in [('groq_api_key','test'),('groq_free_enabled','free-no-billing'),('openrouter_api_key','test')]: (self.root/'config'/name).write_text(value)
 def tearDown(self):self.tmp.cleanup()
 def connection(self):
  r=Connections(self.root);r.openrouter.key=lambda:'test';return r
 def test_all_groq_quotas_switch_immediately_and_preserve_context(self):
  r=self.connection();sent=[];messages=[{'role':'user','content':'Encargo y pruebas pendientes'}]
  def groq(url,payload=None,key=None):
   if payload is None:return {'data':[{'id':n} for n in GROQ_MODELS]}
   sent.append(payload['model']);raise urllib.error.HTTPError(url,429,'quota',{'retry-after':'3600'},io.BytesIO(b'{}'))
  def remote(url,payload=None,key=None):
   if payload is None:return {'data':[{'id':'backup:free','pricing':{'prompt':'0','completion':'0'}}]}
   self.assertEqual(payload['messages'][-1],messages[-1]);self.assertEqual(payload['provider']['max_price'],{'prompt':0,'completion':0})
   return {'choices':[{'message':{'content':'continúa'},'finish_reason':'stop'}],'model':'backup:free','usage':{'cost':0}}
  r.groq.transport=groq;r.openrouter.transport=remote
  start=time.monotonic();self.assertEqual(r.complete(messages)[0],'continúa');self.assertLess(time.monotonic()-start,1);self.assertEqual(len(sent),3)
 def test_background_and_foreground_share_exhausted_routes_and_daily_limit(self):
  r=self.connection();child=r.background();r.groq.cooldown['x']=time.monotonic()+60
  self.assertEqual(child.groq.cooldown,r.groq.cooldown)
  child.openrouter.daily_reset=time.time()+3600;child.openrouter.daily_known=True
  self.assertEqual(r.openrouter.daily_reset,child.openrouter.daily_reset)
  with self.assertRaises(DailyLimit):r.openrouter.complete([])
 def test_routes_after_first_four_are_tried_without_paid_models(self):
  r=self.connection().openrouter;sent=[]
  def transport(url,payload=None,key=None):
   if payload is None:return {'data':[{'id':f'{i}:free','pricing':{'prompt':'0','completion':'0'}} for i in range(6)]}
   sent.append(payload['model'])
   if len(sent)<6:raise urllib.error.HTTPError(url,429,'quota',{},io.BytesIO(b'{}'))
   return {'choices':[{'message':{'content':'ok'}}],'model':'5:free'}
  r.transport=transport;self.assertEqual(r.complete([])[0],'ok');self.assertEqual(len(sent),6)
 def test_all_connections_exhausted_remain_free_and_cancellable(self):
  r=self.connection();r.groq.complete=lambda *a:(_ for _ in ()).throw(TemporaryUnavailable('Groq agotado',60))
  r.openrouter.complete=lambda *a:(_ for _ in ()).throw(DailyLimit('Cuenta agotada',time.time()+3600))
  with self.assertRaises(TemporaryUnavailable):r.complete([])
 def test_self_improvement_finishes_with_tests_and_backup_after_switch(self):
  import threading
  import test_self_review as fixture
  from n_core.self_review import SelfReview
  case=fixture.TestSelfReview();case.setUp()
  try:
   (case.root/'config/groq_api_key').write_text('test');(case.root/'config/groq_free_enabled').write_text('free-no-billing')
   r=Connections(case.root);r.openrouter.key=lambda:'test';routes=[]
   replies=iter([case.reads(),case.finding(),case.reads(),{'action':'edit_file','path':'n_core/context.py','old_text':'return x','new_text':'return max(0,x)','expected_sha256':'last_seen'}])
   def groq(url,payload=None,key=None):
    if payload is None:return {'data':[{'id':n} for n in GROQ_MODELS]}
    routes.append(payload['model']);raise urllib.error.HTTPError(url,429,'quota',{'retry-after':'3600'},io.BytesIO(b'{}'))
   def remote(url,payload=None,key=None):
    if payload is None:return {'data':[{'id':'backup:free','pricing':{'prompt':'0','completion':'0'}}]}
    result={'valid':True,'reason':'Fixture coherente'} if 'VALIDADOR DE REGRESIÓN' in payload['messages'][0]['content'] else next(replies)
    return {'choices':[{'message':{'content':json.dumps(result)},'finish_reason':'stop'}],'model':'backup:free','usage':{'cost':0}}
   r.groq.transport=groq;r.openrouter.transport=remote
   engine=SelfReview(case.root,r);result=engine.run(engine.create(),threading.Event())
   self.assertEqual(result['status'],'Completado');self.assertNotEqual(result['baseline']['exit_code'],0)
   self.assertIn('max(0,x)',(case.root/'n_core/context.py').read_text());self.assertTrue(Path(result['application']['backup']).is_dir());self.assertEqual(len(routes),3)
  finally:case.tearDown()
