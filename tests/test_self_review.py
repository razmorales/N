import json,tempfile,threading,unittest
from pathlib import Path
from n_core.self_review import SelfReview
from n_core.tools import ToolError

REPRO='import unittest\nfrom n_core.context import norm\nclass TestRegression(unittest.TestCase):\n def test_negative(self):self.assertEqual(norm(-1),0)\n'
class TestSelfReview(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)/'N';self.root.mkdir();(self.root/'n_core').mkdir();(self.root/'tests').mkdir();(self.root/'config').mkdir();(self.root/'main.py').write_text('print("N")\n');(self.root/'n_core/__init__.py').write_text('')
  (self.root/'n_core/context.py').write_text('"""Negative values must become zero."""\ndef norm(x):return x\n');(self.root/'config/secret').write_text('PRIVATE')
  (self.root/'tests/test_original.py').write_text('import unittest\nfrom n_core.context import norm\nclass TestOriginal(unittest.TestCase):\n def test_positive(self):self.assertEqual(norm(3),3)\n')
  self.cancel=threading.Event()
 def tearDown(self):self.tmp.cleanup()
 def router(self,replies):
  test=self
  class Router:
   def mode(self):return 'test'
   def complete(self,messages,*a,**k):
    test.sent.append(messages)
    if messages[0]['content'].startswith('VALIDADOR DE REGRESIÓN'):return json.dumps({'valid':True,'reason':'Prueba de fixture coherente'}),'test:free'
    return json.dumps(next(replies)),'test:free'
  self.sent=[];return Router()
 def finding(self,reproducer=REPRO):return {'finding':{'path':'n_core/context.py','symbol':'norm','problem':'Negative values violate the documented zero minimum.','reproducer':reproducer}}
 def reads(self):return {'action':'read_symbol','path':'n_core/context.py','symbol':'norm'}
 def test_entire_cycle_requires_failing_regression_then_applies_backup(self):
  original=(self.root/'n_core/context.py').read_text();replies=iter([self.reads(),self.finding(),self.reads(),{'action':'edit_file','path':'n_core/context.py','old_text':'return x','new_text':'return max(0,x)','expected_sha256':'last_seen'}])
  engine=SelfReview(self.root,self.router(replies));state=engine.create();result=engine.run(state,self.cancel)
  self.assertEqual(result['status'],'Completado');self.assertEqual(result['phase'],'done');self.assertNotEqual(result['baseline']['exit_code'],0);self.assertIn('AssertionError',result['baseline']['output']);self.assertIn('return max(0,x)',(self.root/'n_core/context.py').read_text())
  self.assertEqual((Path(result['application']['backup'])/'n_core/context.py').read_text(),original);self.assertEqual((self.root/result['test_path']).read_text(),REPRO);self.assertEqual((self.root/'config/secret').read_text(),'PRIVATE');self.assertFalse((Path(result['workspace'])/'config').exists())
 def test_passing_baseline_cannot_be_claimed_as_improvement(self):
  repro=REPRO.replace('norm(-1),0','norm(1),1');engine=SelfReview(self.root,self.router(iter([self.reads(),self.finding(repro),{'no_change':'No hay otro fallo demostrado'}])));state=engine.run(engine.create(),self.cancel)
  self.assertEqual(state['status'],'Sin mejora');self.assertNotIn('application',state);self.assertIn('return x',(self.root/'n_core/context.py').read_text())
 def test_discovery_cannot_write_or_execute(self):
  engine=SelfReview(self.root,self.router(iter([{'action':'write_file','path':'n_core/context.py','content':'changed','expected_sha256':'missing'},{'no_change':'No reproducible issue'}])));state=engine.run(engine.create(),self.cancel)
  self.assertEqual(state['status'],'Sin mejora');self.assertEqual(state['calls'],2);self.assertIn('return x',(self.root/'n_core/context.py').read_text());self.assertTrue(any('solo' in m['content'].lower() for m in self.sent[-1]))
 def test_protected_targets_skipped_tests_and_unread_modules_rejected(self):
  finding=self.finding()['finding']
  with self.assertRaises(ToolError):SelfReview.validate_finding(finding,{})
  with self.assertRaises(ToolError):SelfReview.validate_finding({**finding,'path':'n_core/tools.py'},{'n_core/tools.py':'sha'})
  with self.assertRaises(ToolError):SelfReview.validate_finding({**finding,'reproducer':REPRO+'\nunittest.skip("fake")'},{finding['path']:'sha'})
 def test_pause_can_be_resumed_without_new_snapshot_or_model_mode(self):
  from n_core.router import Unavailable
  class Down:
   def mode(self):return 'test'
   def complete(self,*a,**k):raise Unavailable('Quota unavailable')
  engine=SelfReview(self.root,Down());state=engine.create()
  with self.assertRaises(Unavailable):engine.run(state,self.cancel)
  saved=engine.pending();self.assertEqual(saved['id'],state['id']);self.assertEqual(saved['phase'],'discovery');self.assertEqual(saved['status'],'Pausado')
  resumed=SelfReview(self.root,self.router(iter([{'no_change':'No proven issue'}]))).run(state['id'],self.cancel);self.assertEqual(resumed['id'],state['id']);self.assertEqual(resumed['status'],'Sin mejora');self.assertIsNone(engine.pending())
 def test_mode_change_is_not_silently_accepted(self):
  engine=SelfReview(self.root,self.router(iter([])));state=engine.create();state['mode']='local'
  with self.assertRaisesRegex(ToolError,'modo'):engine.run(state,self.cancel)
 def test_preparation_does_not_apply_until_explicit_idle_activation(self):
  original=(self.root/'n_core/context.py').read_text();replies=iter([self.reads(),self.finding(),self.reads(),{'action':'edit_file','path':'n_core/context.py','old_text':'return x','new_text':'return max(0,x)','expected_sha256':'last_seen'}]);engine=SelfReview(self.root,self.router(replies));state=engine.run(engine.create(),self.cancel,defer_apply=True)
  self.assertEqual(state['status'],'Lista para aplicar');self.assertEqual(state['phase'],'apply');self.assertEqual((self.root/'n_core/context.py').read_text(),original);self.assertIn('verification',state);calls=len(self.sent)
  state=engine.run(state,self.cancel);self.assertEqual(state['status'],'Completado');self.assertIn('application',state);self.assertEqual(len(self.sent),calls);self.assertIn('max(0,x)',(self.root/'n_core/context.py').read_text())

 def test_refuted_hypothesis_is_reconsidered_within_discovery_budget(self):
  passing=REPRO.replace('norm(-1),0','norm(1),1');responses=iter([self.reads(),self.finding(passing),self.finding(),self.reads(),{'action':'edit_file','path':'n_core/context.py','old_text':'return x','new_text':'return max(0,x)','expected_sha256':'last_seen'}]);engine=SelfReview(self.root,self.router(responses));state=engine.run(engine.create(),self.cancel)
  self.assertEqual(state['status'],'Completado');self.assertEqual(len(state['rejected_findings']),1);self.assertEqual(state['calls'],5);self.assertEqual((self.root/state['test_path']).read_text(),REPRO)

 def test_inconsistent_regression_is_rejected_before_execution(self):
  base_router=self.router(iter([self.reads(),self.finding(),{'no_change':'No otro hallazgo'}]));original=base_router.complete
  def complete(messages,*a,**k):
   if messages[0]['content'].startswith('VALIDADOR DE REGRESIÓN'):return json.dumps({'valid':False,'reason':'Aserciones incompatibles'}),'test:free'
   return original(messages,*a,**k)
  base_router.complete=complete;engine=SelfReview(self.root,base_router);state=engine.run(engine.create(),self.cancel)
  self.assertEqual(state['status'],'Sin mejora');self.assertNotIn('baseline',state);self.assertNotIn('application',state);self.assertIn('incoherente',state['rejected_findings'][0]['result']);self.assertEqual((self.root/'n_core/context.py').read_text(),'"""Negative values must become zero."""\ndef norm(x):return x\n')
