import tempfile,threading,unittest
from pathlib import Path
from n_core.local import LocalOllama
from n_core.providers import Connections
from n_core.router import Unavailable,Cancelled

class TestLocalMode(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);(self.root/'config').mkdir()
 def tearDown(self):self.tmp.cleanup()
 def transport(self,calls):
  def send(url,payload=None,key=None):
   calls.append((url,payload,key))
   if payload is None:return {'models':[{'name':'qwen3:8b','size':5200000000},{'name':'qwen3:1.7b','size':1400000000},{'name':'remote:cloud','size':100},{'name':'hidden','size':100,'remote_host':'https://cloud.example'}]}
   return {'message':{'content':'Listo'},'done':True,'done_reason':'stop'}
  return send
 def test_default_online_never_uses_local_inference(self):
  connection=Connections(self.root);calls=[];connection.ollama.complete=lambda *a,**k:calls.append('local');connection.openrouter.complete=lambda *a,**k:('ok','verified:free')
  self.assertEqual(connection.mode(),'online');self.assertEqual(connection.complete([]),('ok','verified:free'));self.assertEqual(calls,[])
 def test_local_never_falls_back_to_online_or_sends_keys(self):
  (self.root/'config/ai_mode').write_text('local');connection=Connections(self.root);sent=[];connection.ollama.transport=self.transport(sent)
  connection.groq.complete=lambda *a,**k:self.fail('No debe enviar a Groq');connection.openrouter.complete=lambda *a,**k:self.fail('No debe enviar a OpenRouter')
  text,model=connection.complete([{'role':'user','content':'Hola'}],max_tokens=40)
  self.assertEqual(text,'Listo');self.assertEqual(model,'Local · qwen3:1.7b')
  payload=sent[-1][1];self.assertEqual(payload['options']['num_gpu'],0);self.assertEqual(payload['options']['num_thread'],2);self.assertEqual(payload['keep_alive'],'30s');self.assertFalse(payload['truncate'])
  self.assertTrue(all(key is None for _,_,key in sent));self.assertTrue(all(url.startswith('http://127.0.0.1:11434/') for url,_,_ in sent))
 def test_catalog_excludes_cloud_and_orders_by_size(self):
  calls=[];router=LocalOllama(self.root,transport=self.transport(calls));self.assertEqual(router.models(),['qwen3:1.7b','qwen3:8b']);self.assertEqual(len(calls),1)
 def test_missing_selected_model_is_not_downloaded_or_replaced(self):
  (self.root/'config/ollama_model').write_text('not-installed');calls=[];router=LocalOllama(self.root,transport=self.transport(calls))
  with self.assertRaisesRegex(Unavailable,'no está instalado'):router.complete([])
  self.assertEqual(len(calls),1)
 def test_corrupt_mode_and_local_failure_do_not_send_to_online(self):
  connection=Connections(self.root);connection.openrouter.complete=lambda *a,**k:self.fail('No debe usar internet');(self.root/'config/ai_mode').write_text('invalid')
  with self.assertRaises(Unavailable):connection.complete([])
  (self.root/'config/ai_mode').write_text('local');connection.ollama.transport=lambda *a,**k:(_ for _ in ()).throw(OSError('offline'))
  with self.assertRaises(Unavailable):connection.complete([])
 def test_cancel_and_excessive_context_do_not_load_a_model(self):
  calls=[];router=LocalOllama(self.root,transport=self.transport(calls));cancel=threading.Event();cancel.set()
  with self.assertRaises(Cancelled):router.complete([],cancel)
  with self.assertRaisesRegex(Unavailable,'contexto local'):router.complete([{'role':'user','content':'x'*20000}])
  self.assertEqual(calls,[])
 def test_truncated_output_is_not_reported_as_complete(self):
  router=LocalOllama(self.root,transport=lambda url,payload=None: {'models':[{'name':'tiny','size':100}]} if payload is None else {'message':{'content':'incompleto'},'done':True,'done_reason':'length'})
  with self.assertRaisesRegex(Unavailable,'incompleta'):router.complete([])

 def test_native_local_functions_use_same_contract_and_keep_web_disabled(self):
  import json
  calls=[]
  def transport(url,payload=None,key=None):
   if payload is None:return {'models':[{'name':'tiny','size':100}]}
   calls.append(payload);return {'message':{'content':'','tool_calls':[{'function':{'name':'write_file','arguments':{'path':'hola.txt','content':'hola','expected_sha256':'missing'}}}]},'done':True,'done_reason':'stop','prompt_eval_count':1000}
  router=LocalOllama(self.root,transport=transport);text,model=router.complete([{'role':'system','content':'HERRAMIENTAS REALES'},{'role':'user','content':'Escribir hola.txt'}])
  self.assertEqual(json.loads(text)['action'],'write_file');self.assertIn('edit_file',{t['function']['name'] for t in calls[0]['tools']});self.assertNotIn('web_read',{t['function']['name'] for t in calls[0]['tools']});self.assertNotIn('format',calls[0]);self.assertEqual(calls[0]['options']['num_gpu'],0)

 def test_long_context_is_explicit_and_invalid_context_is_blocked(self):
  (self.root/'config/ollama_context').write_text('8192');sent=[];router=LocalOllama(self.root,transport=self.transport(sent));router.complete([{'role':'user','content':'Hola'}],max_tokens=16)
  self.assertEqual(sent[-1][1]['options']['num_ctx'],8192)
  (self.root/'config/ollama_context').write_text('999999')
  with self.assertRaises(Unavailable):router.complete([])
