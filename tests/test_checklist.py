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
  self.assertTrue(result[3]);self.assertEqual(len(fake.calls),2);self.assertEqual(len(self.approved),3)
  self.assertEqual(result[2][-1]['result']['exit_code'],0)
  self.assertEqual(result[2][-1]['argv'],self.req['checks'][0])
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
  self.assertEqual(fake.calls,[]);self.assertEqual(result['review_model'],'Verificación local de N')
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

 def test_pending_check_runs_without_any_model_query(self):
  initial=[]
  for request in self.writes()['actions']:
   result=self.ws.write_file(request['path'],request['content'],'missing',self.approve,self.cancel)
   initial.append({'action':'write_file','path':request['path'],'result':result})
  fake=self.router([])
  result=ToolAgent(fake,self.ws,self.approve,requirements=self.req,previous_actions=initial).run('Reglas','Encargo',self.cancel)
  self.assertTrue(result[3]);self.assertEqual(fake.calls,[])

 def test_verified_outputs_finish_despite_an_earlier_unapplied_write_error(self):
  initial=[{'action':'write_file','path':'modulo.py','result':{'error':'stale','executed':False}}]
  fake=self.router([self.writes()])
  result=ToolAgent(fake,self.ws,self.approve,requirements=self.req,previous_actions=initial).run('Reglas','Encargo',self.cancel)
  self.assertTrue(result[3]);self.assertEqual(len(fake.calls),1)
  self.assertTrue(any('error' in item['result'] for item in result[2]));self.assertEqual(result[2][-1]['result']['exit_code'],0)
  self.assertEqual((self.ws.root/'modulo.py').read_text(),'def suma(a,b): return a+b\n')
 def test_resume_checkpoint_contains_the_actual_last_failure(self):
  from n_core.checklist import pending
  for request in self.writes()['actions']:self.ws.write_file(request['path'],request['content'],'missing',self.approve,self.cancel)
  actions=[{'action':'run','argv':self.req['checks'][0],'result':{'status':'completed','exit_code':1,'output':'Traceback\n'+'x'*3000+'\nSyntaxError: unterminated string literal'}}]
  state=pending(self.req,self.ws,actions);failure=state['pending_checks'][0]
  self.assertEqual(failure['exit_code'],1);self.assertIn('SyntaxError',failure['last_output']);self.assertLessEqual(len(failure['last_output']),1200)

 def test_failure_is_repaired_in_same_run_without_repeating_unchanged_check(self):
  bad=self.writes();bad['actions'][0]['content']='def suma(a,b): return a-b\n'
  fake=self.router([bad,{'action':'read_file','path':'modulo.py'}, {'action':'run','argv':self.req['checks'][0]}, {'action':'write_file','path':'modulo.py','content':'def suma(a,b): return a+b\n','expected_sha256':'last_seen'}])
  result=ToolAgent(fake,self.ws,self.approve,requirements=self.req).run('Reglas','Crear y probar',self.cancel)
  self.assertTrue(result[3]);runs=[item for item in result[2] if item['action']=='run' and 'error' not in item['result']]
  self.assertEqual([item['result']['exit_code'] for item in runs],[1,0])
  self.assertEqual(len([p for p in self.approved if p.kind=='run']),2)
  self.assertTrue(any('ya se intentó' in item['result'].get('error','') for item in result[2]))
  self.assertEqual(len(fake.calls),4)
 def test_locally_proposed_check_stops_on_denial(self):
  fake=self.router([self.writes()]);approved=[]
  def approval(p,c):approved.append(p.kind);return p.kind!='run'
  result=ToolAgent(fake,self.ws,approval,requirements=self.req).run('Reglas','Crear y probar',self.cancel)
  self.assertFalse(result[3]);self.assertEqual(approved,['write','write','run']);self.assertEqual(len(fake.calls),1)
  self.assertIn('rechazada',result[0]);self.assertNotIn('exit_code',result[2][-1]['result'])
 def test_local_report_revalidates_changed_completed_files(self):
  fake=self.router([self.writes()]);result=ToolAgent(fake,self.ws,self.approve,requirements=self.req).run('Reglas','Crear',self.cancel)
  (self.ws.root/'modulo.py').write_text('def suma(a,b):return a-b\n')
  self.assertFalse(complete(pending(self.req,self.ws,result[2])))

 def test_changed_completed_task_is_rechecked_without_model_or_rewrite(self):
  fake=self.router([self.writes()]);store=Store(self.root/'state');coordinator=Coordinator(fake,store,lambda *e:None)
  task={'id':'task','role':'Programador','task':'Crear y comprobar','result':'','status':'Lista','model':'',**self.req}
  job={'id':'job','goal':'Crear','status':'Preparado','summary':'','tasks':[task]}
  first=coordinator.run(job,self.cancel,workspace=self.ws,approve=self.approve)
  self.assertEqual(first['status'],'Completado');before=len(fake.calls)
  (self.ws.root/'modulo.py').write_text('def suma(a,b): return a+b # cambio externo\n')
  second=coordinator.run(first,self.cancel,workspace=self.ws,approve=self.approve)
  self.assertEqual(second['status'],'Completado');self.assertEqual(len(fake.calls),before)
  self.assertEqual(len([a for a in second['tasks'][0]['actions'] if a['action']=='run']),2)
 def test_rejected_duplicate_preserves_real_failure_in_checkpoint(self):
  for request in self.writes()['actions']:self.ws.write_file(request['path'],request['content'],'missing',self.approve,self.cancel)
  actual={'action':'run','argv':self.req['checks'][0],'result':{'status':'completed','exit_code':1,'output':'AssertionError: causa real'}}
  blocked={'action':'run','argv':self.req['checks'][0],'result':{'error':'repetido','executed':False}}
  state=pending(self.req,self.ws,[actual,blocked]);self.assertIn('causa real',state['pending_checks'][0]['last_output'])

 def test_diagnostic_sources_are_real_owned_versions_and_allow_direct_repair(self):
  for request in self.writes()['actions']:self.ws.write_file(request['path'],request['content'],'missing',self.approve,self.cancel)
  (self.ws.root/'ajeno.py').write_text('NO COPIAR')
  runner=ToolAgent(self.router([]),self.ws,self.approve,requirements=self.req)
  result={'status':'completed','exit_code':1,'output':'File "/work/test_modulo.py", line 4\nFile "/work/ajeno.py", line 1\nFile "/work/../secreto.py", line 1'}
  runner.failure_sources(result,self.cancel)
  self.assertEqual([x['path'] for x in result['diagnostic_sources']],['test_modulo.py'])
  self.assertEqual(result['diagnostic_sources'][0]['content'],(self.ws.root/'test_modulo.py').read_text())
  (self.ws.root/'test_modulo.py').write_text('# cambio externo\n')
  with self.assertRaises(ToolError):runner.execute({'action':'write_file','path':'test_modulo.py','content':'x=1\n','expected_sha256':'last_seen'},self.cancel)
 def test_checkpoint_lists_only_current_successful_checks(self):
  for request in self.writes()['actions']:self.ws.write_file(request['path'],request['content'],'missing',self.approve,self.cancel)
  checked=self.ws.run(self.req['checks'][0],self.approve,self.cancel,watch_paths=self.req['files'])
  actions=[{'action':'run','argv':self.req['checks'][0],'result':checked}]
  self.assertEqual(pending(self.req,self.ws,actions)['passed_checks'],self.req['checks'])
  (self.ws.root/'modulo.py').write_text('def suma(a,b): return 0\n')
  self.assertEqual(pending(self.req,self.ws,actions)['passed_checks'],[])

 def test_repair_source_survives_later_checks_but_not_external_edits(self):
  for request in self.writes()['actions']:self.ws.write_file(request['path'],request['content'],'missing',self.approve,self.cancel)
  runner=ToolAgent(self.router([]),self.ws,self.approve,requirements=self.req)
  failure={'status':'completed','exit_code':1,'output':'File "/work/test_modulo.py", line 4'}
  runner.failure_sources(failure,self.cancel)
  actions=[{'action':'run','result':failure},{'action':'run','result':{'status':'completed','exit_code':0}}]
  sources=runner.repair_sources(actions);self.assertEqual(sources[0]['content'],(self.ws.root/'test_modulo.py').read_text())
  (self.ws.root/'test_modulo.py').write_text('# externo\n');self.assertEqual(runner.repair_sources(actions),[])

 def test_failed_test_source_remains_complete_after_another_check_passes(self):
  req={**self.req,'checks':[['python3','-m','unittest','test_modulo'],['python3','-m','unittest','test_modulo.Good']]}
  good='import unittest\nfrom modulo import suma\nclass Good(unittest.TestCase):\n def test_good(self):self.assertEqual(suma(2,3),5)\n'
  bad=good+'class Bad(unittest.TestCase):\n def test_bad(self):self.assertEqual(suma(2,3),4)\n'
  initial=self.writes();initial['actions'][1]['content']=bad
  fake=self.router([initial,{'action':'write_file','path':'test_modulo.py','content':bad.replace('suma(2,3),4','suma(2,3),5'),'expected_sha256':'last_seen'}])
  result=ToolAgent(fake,self.ws,self.approve,requirements=req).run('Reglas','Crear y comprobar sin debilitar casos',self.cancel)
  self.assertTrue(result[3]);self.assertEqual(len(fake.calls),2)
  checkpoint=fake.calls[1][-1]['content'];self.assertIn('repair_sources',checkpoint);self.assertIn('passed_checks',checkpoint);self.assertIn('def test_bad',checkpoint)
  self.assertEqual([a['result']['exit_code'] for a in result[2] if a['action']=='run'],[1,0,0,0])

 def test_reference_is_scoped_to_own_class_without_executing_it(self):
  ref='import unittest\nD=2\nclass Own(unittest.TestCase):\n def test_ok(self):self.assertEqual(D,2)\nclass Other(unittest.TestCase):\n def test_other(self):raise RuntimeError("NO INCLUIR")\n'
  (self.ws.root/'acceptance.py').write_text(ref)
  req={**self.req,'checks':[['python3','-m','unittest','acceptance.Own']]}
  runner=ToolAgent(self.router([]),self.ws,self.approve,requirements=req);runner._receipts=[]
  sources=runner.reference_context(self.cancel);self.assertEqual(len(sources),1);self.assertIn('class Own',sources[0]['content']);self.assertIn('D=2',sources[0]['content']);self.assertNotIn('Other',sources[0]['content']);self.assertEqual(self.approved,[])
  self.assertTrue(runner._receipts[0]['result']['reference_excerpt'])
 def test_private_reference_and_own_deliverable_are_not_preloaded(self):
  (self.ws.root/'test_modulo.py').write_text('class Own: pass\n')
  for argv in [['python3','-m','unittest','test_modulo.Own'],['python3','-m','unittest','config.Own']]:
   runner=ToolAgent(self.router([]),self.ws,self.approve,requirements={**self.req,'checks':[argv]});runner._receipts=[];self.assertEqual(runner.reference_context(self.cancel),[])

 def test_checks_only_task_cannot_write_its_reference(self):
  (self.ws.root/'acceptance.py').write_text('class Own: pass\n')
  runner=ToolAgent(self.router([]),self.ws,self.approve,requirements={'files':[],'checks':[['python3','-m','unittest','acceptance.Own']]});runner._receipts=[];runner.reference_context(self.cancel)
  from n_core.tool_agent import TaskBoundary
  with self.assertRaises(TaskBoundary):runner.execute({'action':'write_file','path':'acceptance.py','content':'x=1','expected_sha256':'last_seen'},self.cancel)
  self.assertEqual((self.ws.root/'acceptance.py').read_text(),'class Own: pass\n');self.assertEqual(self.approved,[])

 def test_passing_existing_files_do_not_complete_a_maintenance_task_without_model(self):
  for request in self.writes()['actions']:self.ws.write_file(request['path'],request['content'],'missing',self.approve,self.cancel)
  fake=self.router([{'action':'read_file','path':'modulo.py'},{'action':'edit_file','path':'modulo.py','old_text':'return a+b','new_text':'return a+b # mejora documentada','expected_sha256':'last_seen'}])
  result=ToolAgent(fake,self.ws,self.approve,requirements=self.req).run('Reglas','Documentar esta función sin cambiar el resultado',self.cancel)
  self.assertTrue(result[3]);self.assertEqual(len(fake.calls),2);self.assertIn('mejora documentada',(self.ws.root/'modulo.py').read_text())
 def test_explicit_baseline_check_does_not_end_task_before_editing(self):
  for request in self.writes()['actions']:self.ws.write_file(request['path'],request['content'],'missing',self.approve,self.cancel)
  fake=self.router([{'action':'run','argv':self.req['checks'][0]},{'action':'read_file','path':'modulo.py'},{'action':'edit_file','path':'modulo.py','old_text':'return a+b','new_text':'return a+b # mejora','expected_sha256':'last_seen'}])
  result=ToolAgent(fake,self.ws,self.approve,requirements=self.req).run('Reglas','Primero comprueba y luego documenta',self.cancel)
  self.assertTrue(result[3]);self.assertEqual(len(fake.calls),3);self.assertEqual(len([a for a in result[2] if a['action']=='run']),2)
