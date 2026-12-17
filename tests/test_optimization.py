import json,tempfile,threading,unittest
from pathlib import Path
from n_core.context import compact_messages,feedback,FEEDBACK
from n_core.tool_agent import ToolAgent,parse_reply
from n_core.tools import Workspace,ToolError
from n_core.router import Router

class TestBatchAndContext(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();root=Path(self.tmp.name);project=root/'project';project.mkdir();state=root/'n';state.mkdir()
  self.ws=Workspace(project,state);self.cancel=threading.Event()
 def tearDown(self):self.ws.close();self.tmp.cleanup()
 def runner(self,replies,approve):
  class Fake:
   def __init__(self):self.replies=iter(replies);self.calls=0;self.messages=[]
   def complete(self,messages,*args,**kwargs):self.calls+=1;self.messages.append(json.loads(json.dumps(messages)));return json.dumps(next(self.replies)),'test:free'
  fake=Fake();return ToolAgent(fake,self.ws,approve),fake
 def writes(self):return [{'action':'write_file','path':path,'content':'texto','expected_sha256':'missing'} for path in ('a.txt','b.txt')]
 def test_two_writes_need_two_separate_approvals_but_one_model_turn(self):
  approved=[];runner,fake=self.runner([{'actions':self.writes()},{'final':'Listo'}],lambda p,c:approved.append(p.title) or True)
  _,_,actions,done=runner.run('system','escribe',self.cancel)
  self.assertTrue(done);self.assertEqual(fake.calls,2);self.assertEqual(len(approved),2);self.assertEqual(len(actions),2)
  self.assertTrue((self.ws.root/'b.txt').exists())
 def test_second_denial_preserves_first_receipt_without_second_write(self):
  approved=[]
  def approve(p,c):approved.append(p.title);return len(approved)==1
  runner,_=self.runner([{'actions':self.writes()}],approve)
  _,_,actions,done=runner.run('system','task',self.cancel)
  self.assertFalse(done);self.assertTrue((self.ws.root/'a.txt').exists());self.assertFalse((self.ws.root/'b.txt').exists());self.assertEqual(len(actions),2)
 def test_cancel_between_actions_preserves_applied_receipt(self):
  runner,_=self.runner([{'actions':self.writes()}],lambda *args:True)
  original=runner.execute
  def execute(request,cancel):
   result=original(request,cancel);self.cancel.set();return result
  runner.execute=execute
  from n_core.router import Cancelled
  with self.assertRaises(Cancelled) as context:runner.run('system','task',self.cancel)
  self.assertEqual(len(context.exception.actions),1);self.assertFalse((self.ws.root/'b.txt').exists())
 def test_invalid_batch_is_rejected_whole_before_any_execution(self):
  for request in [ {'actions':[{'action':'run','argv':['python3']}]}, {'actions':[{'actions':self.writes()}]}, {'actions':self.writes(),'final':'done'}, {'actions':self.writes()*3} ]:
   with self.assertRaises(ToolError):parse_reply(json.dumps(request))
  self.assertEqual(list(self.ws.root.iterdir()),[])
 def test_error_stops_remaining_batch_and_reports_it(self):
  runner,fake=self.runner([{'actions':[{'action':'read_file','path':'missing.txt'},self.writes()[0]]},{'final':'No pude seguir'}],lambda *args:True)
  runner.run('system','task',self.cancel)
  self.assertFalse((self.ws.root/'a.txt').exists());self.assertIn('"not_executed": 1',fake.messages[-1][-1]['content'])
 def test_action_budget_is_not_expanded_by_batching(self):
  runner,_=self.runner([{'actions':self.writes()},{'actions':[{'action':'list_files','path':'.'}]*4},{'actions':[{'action':'list_files','path':'.'}]*4},{'actions':[{'action':'list_files','path':'.'}]*2},{'final':'fin'}],lambda *args:True)
  _,_,actions,_=runner.run('system','task',self.cancel)
  self.assertEqual(len(actions),8)
 def test_compaction_keeps_goal_latest_exchange_and_receipts(self):
  code='x'*15000
  original=[{'role':'system','content':'rules'},{'role':'user','content':'original goal'},
   {'role':'assistant','content':json.dumps({'actions':[{'action':'write_file','path':'a.py','content':code}]})},
   {'role':'user','content':feedback({'status':'written','sha256':'abc'})},
   {'role':'assistant','content':'{"action":"run"}'},{'role':'user','content':feedback({'exit_code':0,'status':'completed','output':'OK'})}]
  compact=compact_messages(original)
  self.assertEqual(compact[:2],original[:2]);self.assertEqual(compact[-2:],original[-2:])
  self.assertLess(sum(len(m['content']) for m in compact),sum(len(m['content']) for m in original)/5)
  self.assertIn('abc',compact[3]['content']);self.assertIn(code,original[2]['content'])
 def test_feedback_stays_valid_json_when_large_and_keeps_error_tail(self):
  text='begin\n'+'x'*40000+'\nIMPORTANT FAILURE'
  message=feedback({'results':[{'result':{'exit_code':1,'output':text,'snapshot_sha256':'abc'}}]})
  parsed=json.loads(message[len(FEEDBACK):]);row=parsed['results'][0]['result']
  self.assertEqual(row['exit_code'],1);self.assertIn('IMPORTANT FAILURE',row['output']);self.assertEqual(row['snapshot_sha256'],'abc')

class TestFastFreeRoute(unittest.TestCase):
 def test_reuses_reported_model_only_if_catalog_verifies_zero(self):
  calls=[]
  def transport(url,payload=None,key=None):
   if payload is None:return {'data':[{'id':n,'pricing':{'prompt':'0','completion':'0'}} for n in ('openrouter/free','specific:free')]}
   calls.append(payload)
   return {'model':'specific:free','choices':[{'message':{'content':'ok'},'finish_reason':'stop'}],'usage':{'cost':0}}
  router=Router('/tmp/n-test',transport=transport);router.key=lambda:'test'
  router.complete([]);router.complete([])
  self.assertEqual([p['model'] for p in calls],['openrouter/free','specific:free'])
  for p in calls:self.assertEqual(p['provider']['max_price'],{'prompt':0,'completion':0});self.assertEqual(p['provider']['sort'],'latency')
 def test_unverified_reported_model_cannot_become_next_route(self):
  calls=[]
  def transport(url,payload=None,key=None):
   if payload is None:return {'data':[{'id':'openrouter/free','pricing':{'prompt':'0','completion':'0'}}]}
   calls.append(payload['model']);return {'model':'paid/model','choices':[{'message':{'content':'ok'}}]}
  router=Router('/tmp/n-test',transport=transport);router.key=lambda:'test'
  router.complete([]);router.complete([]);self.assertEqual(calls,['openrouter/free','openrouter/free'])
