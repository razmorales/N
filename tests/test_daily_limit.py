import io,json,threading,time,unittest,urllib.error
from n_core.router import Router,DailyLimit,Cancelled

class TestDailyLimit(unittest.TestCase):
 def test_account_limit_stops_without_trying_other_models_or_repeating_requests(self):
  calls=[];reset=time.time()+3600
  body={'error':{'code':429,'message':'free-models-per-day','metadata':{'limit_source':'openrouter_free_tier_daily','headers':{'X-RateLimit-Reset':str(int(reset*1000))}}}}
  def transport(url,payload=None,key=None):
   if payload is None:return {'data':[{'id':n,'pricing':{'prompt':'0','completion':'0'}} for n in ('openrouter/free','another:free')]}
   calls.append(payload);raise urllib.error.HTTPError(url,429,'quota',{},io.BytesIO(json.dumps(body).encode()))
  router=Router('/tmp/n-quota-test',transport=transport);router.key=lambda:'test'
  for _ in range(2):
   with self.assertRaisesRegex(DailyLimit,'Cambiar de modelo no evita'):router.complete([])
  self.assertEqual(len(calls),1);self.assertAlmostEqual(router.daily_reset,reset,places=2)
  cancel=threading.Event();cancel.set()
  with self.assertRaises(Cancelled):router.complete([],cancel)
 def test_error_returned_as_json_also_recognizes_daily_limit(self):
  def transport(url,payload=None,key=None):
   if payload is None:return {'data':[{'id':'one:free','pricing':{'prompt':'0','completion':'0'}}]}
   return {'error':{'code':429,'message':'free-models-per-day'}}
  router=Router('/tmp/n-quota-test',transport=transport);router.key=lambda:'test'
  with self.assertRaises(DailyLimit):router.complete([])
