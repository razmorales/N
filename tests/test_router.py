import threading,unittest,urllib.error
from n_core.router import Router,free_entry,Unavailable,Cancelled

def entry(name='alpha:free',**extra):return dict(id=name,pricing={'prompt':'0','completion':'0',**extra})
def answer(text='hola'):return {'choices':[{'message':{'content':text},'finish_reason':'stop'}],'model':'alpha:free','usage':{'cost':0}}

class TestZeroPrice(unittest.TestCase):
 def test_rejects_paid_unknown_negative_and_new_charges(self):
  self.assertTrue(free_entry(entry()));self.assertTrue(free_entry(entry('openrouter/free')))
  for row in [entry('paid/model'),entry(request='0.01'),entry(completion='-1'),entry(prompt=None),entry(prompt=True),entry(prompt='NaN'),entry(prompt='Infinity'),{'id':'x:free','pricing':{}},entry(extra={'currency':'USD'})]:self.assertFalse(free_entry(row),row)
 def router(self,transport):
  r=Router('/tmp/n-test',transport=transport);r.key=lambda:'test-credential';return r
 def test_switches_after_quota_without_paid_fallback(self):
  requests=[]
  def transport(url,payload=None,key=None):
   if payload is None:return {'data':[entry('alpha:free'),entry('beta:free'),entry('paid')]}
   requests.append(payload)
   if payload['model']=='alpha:free':raise urllib.error.HTTPError(url,429,'quota',None,None)
   return answer()
  text,_=self.router(transport).complete([{'role':'user','content':'hola'}])
  self.assertEqual(text,'hola');self.assertEqual([p['model'] for p in requests],['alpha:free','beta:free'])
  for p in requests:self.assertEqual(p['provider']['max_price'],{'prompt':0,'completion':0});self.assertNotIn('plugins',p)
 def test_catalog_failure_blocks_chat_even_with_previous_catalog(self):
  sent=[]
  def transport(url,payload=None,key=None):sent.append(url);raise OSError('offline')
  r=self.router(transport);r.catalog=['alpha:free'];r.checked=-500
  with self.assertRaises(Unavailable):r.complete([{'role':'user','content':'hola'}])
  self.assertEqual(sent,['https://openrouter.ai/api/v1/models'])
 def test_cancellation_before_and_during_request(self):
  cancel=threading.Event();cancel.set();calls=[]
  r=self.router(lambda *args:calls.append(args))
  with self.assertRaises(Cancelled):r.complete([],cancel)
  self.assertEqual(calls,[]);cancel.clear()
  def transport(url,payload=None,key=None):
   if payload is None:return {'data':[entry()]}
   cancel.set();return answer()
  with self.assertRaises(Cancelled):self.router(transport).complete([],cancel)
 def test_account_error_stops_instead_of_buying_or_retrying(self):
  calls=[]
  def transport(url,payload=None,key=None):
   if payload is None:return {'data':[entry('alpha:free'),entry('beta:free')]}
   calls.append(payload);raise urllib.error.HTTPError(url,402,'no credits',None,None)
  with self.assertRaises(Unavailable):self.router(transport).complete([])
  self.assertEqual(len(calls),1)
 def test_attempt_budget_and_cooldown(self):
  sent=[]
  def transport(url,payload=None,key=None):
   if payload is None:return {'data':[entry(str(i)+':free') for i in range(8)]}
   sent.append(payload['model']);raise urllib.error.HTTPError(url,429,'quota',None,None)
  r=self.router(transport)
  for _ in range(2):
   with self.assertRaises(Unavailable):r.complete([])
  self.assertEqual(len(sent),8);self.assertEqual(len(set(sent)),8)
 def test_unexpected_cost_stops_and_credentials_are_redacted(self):
  seen=[]
  def transport(url,payload=None,key=None):
   if payload is None:return {'data':[entry()]}
   seen.append(payload);out=answer();out['usage']['cost']=.1;return out
  with self.assertRaises(Unavailable):self.router(transport).complete([{'role':'user','content':'clave sk-or-v1-'+'x'*40}])
  self.assertNotIn('x'*40,seen[0]['messages'][0]['content'])
 def test_bad_reply_can_switch_model(self):
  sent=[]
  def transport(url,payload=None,key=None):
   if payload is None:return {'data':[entry('alpha:free'),entry('beta:free')]}
   sent.append(payload['model']);return {} if len(sent)==1 else answer()
  self.assertEqual(self.router(transport).complete([])[0],'hola')
