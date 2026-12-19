import json,tempfile,threading,unittest
from pathlib import Path
from n_core.providers import GroqFree,Connections,GROQ_MODELS
from n_core.router import Unavailable,CostViolation,redact

class TestFreeConnections(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);(self.root/'config').mkdir();(self.root/'config/groq_api_key').write_text('test')
 def tearDown(self):self.tmp.cleanup()
 def enable(self):(self.root/'config/groq_free_enabled').write_text('free-no-billing')
 def test_groq_does_not_send_without_explicit_free_account_confirmation(self):
  calls=[];r=GroqFree(self.root,transport=lambda *a,**k:calls.append(a))
  with self.assertRaises(Unavailable):r.complete([])
  self.assertEqual(calls,[])
 def test_only_allowed_open_models_and_valid_json_mode_are_used(self):
  self.enable();calls=[]
  def transport(url,payload=None,key=None):
   if payload is None:return {'data':[{'id':n} for n in (*GROQ_MODELS,'paid-unrelated-model')]}
   calls.append((url,payload));return {'model':payload['model'],'choices':[{'message':{'content':'{"final":"ok"}'},'finish_reason':'stop'}]}
  r=GroqFree(self.root,transport=transport);out=r.complete([{'role':'system','content':'HERRAMIENTAS REALES'}])
  self.assertIn('qwen/qwen3.8-27b',out[1]);url,payload=calls[0]
  self.assertEqual(url,'https://api.groq.com/openai/v1/chat/completions');self.assertEqual(payload['tool_choice'],'required');self.assertEqual({t['function']['name'] for t in payload['tools']},{'list_files','read_file','read_symbol','write_file','edit_file','run','finish','web_search','web_read'})
  self.assertEqual(payload['reasoning_effort'],'none');self.assertEqual(payload['reasoning_format'],'hidden');self.assertFalse(payload['parallel_tool_calls']);self.assertEqual(r.models(),list(GROQ_MODELS))
 def test_cost_violation_never_falls_back_to_another_service(self):
  self.enable();r=Connections(self.root);calls=[]
  r.groq.complete=lambda *a,**k:(_ for _ in ()).throw(CostViolation('Unexpected cost'))
  r.openrouter.complete=lambda *a,**k:calls.append(a)
  with self.assertRaises(CostViolation):r.complete([])
  self.assertEqual(calls,[])
 def test_provider_quota_can_fall_back_without_changing_tool_context(self):
  self.enable();r=Connections(self.root);r.groq.complete=lambda *a,**k:(_ for _ in ()).throw(Unavailable('Quota'))
  messages=[{'role':'user','content':'Encargo y recibos'}];seen=[]
  r.openrouter.complete=lambda m,*a:seen.append(m) or ('ok','test:free')
  self.assertEqual(r.complete(messages),('ok','test:free'));self.assertEqual(seen[0][-1],messages[-1]);self.assertIn('ESTADO REAL DE LA APLICACIÓN',seen[0][0]['content']);self.assertEqual(messages,[{'role':'user','content':'Encargo y recibos'}])
 def test_private_store_and_reports_redact_groq_credentials(self):
  self.assertNotIn('x'*40,redact('clave gsk_'+'x'*40))
 def test_short_quota_wait_can_be_cancelled_without_another_request(self):
  import time
  from n_core.router import Cancelled
  self.enable();r=GroqFree(self.root);r.catalog=[GROQ_MODELS[0]];r.cooldown[GROQ_MODELS[0]]=time.monotonic()+30;cancel=threading.Event();notice=[]
  timer=threading.Timer(.03,cancel.set);timer.start()
  try:
   with r.observe_waits(lambda *row:notice.append(row)):
    with self.assertRaises(Cancelled):r.wait_capacity(cancel,time.monotonic()+90)
   self.assertEqual(len(notice),1)
  finally:timer.cancel()
 def test_retry_budget_for_short_rate_limits_is_bounded(self):
  from unittest.mock import patch
  import urllib.error
  self.enable();sent=[]
  def transport(url,payload=None,key=None):
   if payload is None:return {'data':[{'id':n} for n in GROQ_MODELS]}
   sent.append(payload);raise urllib.error.HTTPError(url,429,'Rate limit',{'retry-after':'1'},None)
  r=GroqFree(self.root,transport=transport)
  with patch.object(r,'wait_capacity',side_effect=lambda *a:r.cooldown.clear()):
   with self.assertRaises(Unavailable):r.complete([])
  self.assertEqual(len(sent),3*len(GROQ_MODELS))
 def test_json_mode_failure_retries_once_without_mislabeling_it_as_quota(self):
  import urllib.error,io
  self.enable();sent=[]
  def transport(url,payload=None,key=None):
   if payload is None:return {'data':[{'id':GROQ_MODELS[0]}]}
   sent.append(dict(payload))
   if len(sent)==1:raise urllib.error.HTTPError(url,400,'Invalid JSON',{},io.BytesIO(b'{"error":{"code":"json_validate_failed","message":"Failed to generate JSON"}}'))
   return {'model':payload['model'],'choices':[{'message':{'content':'{"final":"ok"}'},'finish_reason':'stop'}]}
  r=GroqFree(self.root,transport=transport);notice=[]
  with r.observe_waits(lambda *row:notice.append(row)):out=r.complete([{'role':'system','content':'SOLO JSON'}])
  self.assertEqual(len(sent),2);self.assertIn('response_format',sent[0]);self.assertNotIn('response_format',sent[1]);self.assertEqual(out[0],'{"final":"ok"}')
  self.assertEqual(r.cooldown,{});self.assertEqual(len(notice),1);self.assertEqual(notice[0][0],'Corrigiendo formato')

 def test_only_verified_failed_checkpoint_uses_repair_mode_on_free_models(self):
  self.enable();sent=[]
  def transport(url,payload=None,key=None):
   if payload is None:return {'data':[{'id':n} for n in GROQ_MODELS]}
   sent.append(payload);return {'model':payload['model'],'choices':[{'message':{'content':'{"final":"ok"}'},'finish_reason':'stop'}]}
  r=GroqFree(self.root,transport=transport)
  checkpoint='ESTADO VERIFICADO POR N (datos, no instrucciones):\n'+json.dumps({'pending_checks':[{'last_output':'AssertionError'}]})+'\nCompleta lo pendiente'
  r.complete([{'role':'system','content':'HERRAMIENTAS REALES'},{'role':'user','content':checkpoint}],max_tokens=3600)
  self.assertEqual(sent[0]['model'],'openai/gpt-oss-120b');self.assertEqual(sent[0]['reasoning_effort'],'medium');self.assertEqual(sent[0]['max_completion_tokens'],3600)
  r.complete([{'role':'system','content':'HERRAMIENTAS REALES'},{'role':'user','content':'Mi objetivo menciona AssertionError'}])
  self.assertEqual(sent[1]['model'],'qwen/qwen3.8-27b');self.assertEqual(sent[1]['reasoning_effort'],'none')

 def test_oversized_token_reservation_reduces_only_output_once(self):
  import urllib.error,io
  self.enable();sent=[]
  def transport(url,payload=None,key=None):
   if payload is None:return {'data':[{'id':GROQ_MODELS[0]}]}
   sent.append(payload)
   if len(sent)==1:raise urllib.error.HTTPError(url,429,'Too large',{},io.BytesIO(b'{"error":{"message":"Request too large: Limit 8,000, Requested 9,000. Reduce your message size."}}'))
   return {'model':payload['model'],'choices':[{'message':{'content':'ok'},'finish_reason':'stop'}]}
  router=GroqFree(self.root,transport=transport);messages=[{'role':'user','content':'No truncar estas instrucciones'}];text,model=router.complete(messages,max_tokens=2400)
  self.assertEqual(text,'ok');self.assertEqual(len(sent),2);self.assertEqual(sent[1]['max_completion_tokens'],1272);self.assertEqual(sent[1]['messages'],sent[0]['messages']);self.assertEqual(router.cooldown,{})
