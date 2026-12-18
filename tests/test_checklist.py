import json,tempfile,threading,unittest
from pathlib import Path
from n_core.tools import Workspace,ToolError
from n_core.tool_agent import ToolAgent
from n_core.checklist import requirements,pending,complete
from n_core.agents import Coordinator
from n_core.store import Store

class TestVerifiedCompletion(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);(self.root/'project').mkdir();(self.root/'state').mkdir()
  self.ws=Workspace(self.root/'project',self.root/'state');self.cancel=threading.Event();self.approved=[]
  self.approve=lambda p,c:self.approved.append(p) or True
  self.req={'files':['modulo.py','test_modulo.py'],'checks':[['python3','-m','unittest','test_modulo']]}
 def tearDown(self):self.ws.close();self.tmp.cleanup()
 def router(self,answers):
  class Fake:
   def __init__(self):self.answers=iter(answers);self.calls=[]
   def complete(self,messages,*a,**kw):self.calls.append(messages);return json.dumps(next(self.answers)),'test:free'
  return Fake()
 def writes(self):return {'actions':[{'action':'write_file','path':'modulo.py','content':'def suma(a,b): return a+b\n','expected_sha256':'missing'}, {'action':'write_file','path':'test_modulo.py','content':'import unittest\nfrom modulo import suma\nclass TestSuma(unittest.TestCase):\n def test_suma(self):self.assertEqual(suma(2,3),5)\n','expected_sha256':'missing'}]}
 def test_cannot_finish_before_all_files_and_required_command_pass(self):
  fake=self.router([{'final':'Ya terminé'},self.writes(),{'final':'Ya terminé'},{'action':'run','argv':self.req['checks'][0]},{'final':'Terminado con pruebas'}])
  result=ToolAgent(fake,self.ws,self.approve,requirements=self.req).run('Reglas','Crear y comprobar',self.cancel)
  self.assertTrue(result[3]);self.assertEqual(len(fake.calls),4);self.assertEqual(len(self.approved),3)
  self.assertEqual(result[2][-1]['result']['exit_code'],0)
  self.assertIn('pending_checks',fake.calls[2][-1]['content'])
 def test_run_is_not_started_while_deliverables_are_missing(self):
  runner=ToolAgent(self.router([]),self.ws,self.approve,requirements=self.req)
  with self.assertRaisesRegex(ToolError,'entregables'):runner.execute({'action':'run','argv':self.req['checks'][0]},self.cancel)
  self.assertEqual(self.approved,[])
 def test_successful_run_must_match_current_file_versions(self):
  ToolAgent(self.router([self.writes(),{'action':'run','argv':self.req['checks'][0]},{'final':'Terminado'}]),self.ws,self.approve,requirements=self.req).run('Reglas','Encargo',self.cancel)
  check=self.ws.run(self.req['checks'][0],self.approve,self.cancel,watch_paths=self.req['files'])
  receipts=[{'action':'run','argv':self.req['checks'][0],'result':check}]
  self.assertTrue(complete(pending(self.req,self.ws,receipts)))
  (self.ws.root/'ajeno.txt').write_text('otro agente');self.assertTrue(complete(pending(self.req,self.ws,receipts)))
  (self.ws.root/'modulo.py').write_text('def suma(a,b): return a-b\n')
  state=pending(self.req,self.ws,receipts);self.assertFalse(complete(state));self.assertIn('últimas ediciones',state['pending_checks'][0]['pending'])
 def test_other_successful_command_cannot_hide_required_failure(self):
  actions=[{'action':'run','argv':['python3','-m','unittest','uno'],'result':{'status':'completed','exit_code':1}}, {'action':'run','argv':['python3','-c','print(1)'],'result':{'status':'completed','exit_code':0}}]
  self.assertFalse(ToolAgent.successful(actions))
 def test_resume_keeps_receipts_without_duplicate_writes_or_approvals(self):
  first=ToolAgent(self.router([self.writes(),{'final':'Pendiente'}]*6),self.ws,self.approve,requirements=self.req)
  # Guardado real tras las escrituras, antes de la comprobación.
  receipts=[]
  for request in self.writes()['actions']:
   result=first.execute(request,self.cancel);receipts.append({'action':'write_file','path':request['path'],'result':result})
  self.approved.clear();fake=self.router([{'action':'run','argv':self.req['checks'][0]},{'final':'Reanudado'}])
  store=Store(self.root/'state');job={'id':'job','goal':'Crear y probar','status':'Pausado','summary':'','tasks':[{'id':'task','role':'Programador','task':'Completar módulo y unittest','result':'Escrituras confirmadas; falta ejecutar pruebas.','status':'Revisar','model':'test:free','actions':receipts,**self.req}]}
  store.save(job);out=Coordinator(fake,store,lambda *e:None)
  # El tercer llamado es la revisión final del coordinador.
  fake.answers=iter([{'action':'run','argv':self.req['checks'][0]},{'final':'Reanudado'},'Informe'])
  result=out.run(job,self.cancel,workspace=self.ws,approve=self.approve)
  self.assertEqual(result['status'],'Completado');self.assertEqual(len(result['tasks'][0]['actions']),3)
  self.assertEqual([p.kind for p in self.approved],['run'])
  self.assertIn('Escrituras confirmadas',fake.calls[0][1]['content'])
 def test_incomplete_finals_are_bounded_without_execution(self):
  fake=self.router([{'final':'Terminado'}]*12)
  result=ToolAgent(fake,self.ws,self.approve,requirements=self.req).run('Reglas','Encargo',self.cancel)
  self.assertFalse(result[3]);self.assertEqual(len(fake.calls),12);self.assertEqual(self.approved,[])
 def test_checklist_is_not_permission_for_paths_or_commands(self):
  for row in ({'files':['../secret']},{'files':['.env']},{'checks':[['bash','-c','whoami']]}):
   with self.assertRaises(ValueError):requirements(row)

 def test_task_cannot_write_files_belonging_to_another_agent(self):
  runner=ToolAgent(self.router([]),self.ws,self.approve,requirements=self.req)
  with self.assertRaisesRegex(ToolError,'otro encargo'):runner.execute({'action':'write_file','path':'otro.py','content':'x','expected_sha256':'missing'},self.cancel)
  self.assertEqual(self.approved,[]);self.assertFalse((self.ws.root/'otro.py').exists())

 def test_required_check_on_last_turn_finishes_without_extra_model_call(self):
  initial=[]
  for request in self.writes()['actions']:
   result=self.ws.write_file(request['path'],request['content'],'missing',self.approve,self.cancel)
   initial.append({'action':'write_file','path':request['path'],'result':result})
  fake=self.router([{'action':'list_files','path':'.'}]*11+[{'action':'run','argv':self.req['checks'][0]}])
  result=ToolAgent(fake,self.ws,self.approve,requirements=self.req,previous_actions=initial).run('Reglas','Encargo',self.cancel)
  self.assertTrue(result[3]);self.assertEqual(len(fake.calls),12)

 def test_verified_current_outputs_finish_despite_an_earlier_unapplied_write_error(self):
  invalid={'action':'write_file','path':'modulo.py','content':'def suma(a,b): return a-b','expected_sha256':'missing'}
  fake=self.router([self.writes(),invalid,{'action':'run','argv':self.req['checks'][0]}])
  result=ToolAgent(fake,self.ws,self.approve,requirements=self.req).run('Reglas','Encargo',self.cancel)
  self.assertTrue(result[3]);self.assertEqual(len(fake.calls),3)
  self.assertTrue(any('error' in item['result'] for item in result[2]));self.assertEqual(result[2][-1]['result']['exit_code'],0)
  self.assertEqual((self.ws.root/'modulo.py').read_text(),'def suma(a,b): return a+b\n')
 def test_resume_checkpoint_contains_the_actual_last_failure(self):
  from n_core.checklist import pending
  for request in self.writes()['actions']:self.ws.write_file(request['path'],request['content'],'missing',self.approve,self.cancel)
  actions=[{'action':'run','argv':self.req['checks'][0],'result':{'status':'completed','exit_code':1,'output':'Traceback\n'+'x'*3000+'\nSyntaxError: unterminated string literal'}}]
  state=pending(self.req,self.ws,actions);failure=state['pending_checks'][0]
  self.assertEqual(failure['exit_code'],1);self.assertIn('SyntaxError',failure['last_output']);self.assertLessEqual(len(failure['last_output']),1200)
