import json,tempfile,threading,unittest
from pathlib import Path
from n_core.tools import Workspace,Proposal
from n_core.agents import Coordinator
from n_core.store import Store

class TestAutonomy(unittest.TestCase):
 def test_only_declared_files_and_checks_are_automatically_authorized(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);project=root/'project';project.mkdir();state=root/'state';state.mkdir();workspace=Workspace(project,state)
   try:
    answers=iter([{'actions':[{'action':'write_file','path':'m.py','content':'def total():return 2\n','expected_sha256':'missing'},{'action':'write_file','path':'test_m.py','content':'import unittest\nfrom m import total\nclass Check(unittest.TestCase):\n def test_total(self):self.assertEqual(total(),2)\n','expected_sha256':'missing'}]}])
    class Router:
     def complete(self,*a,**kw):return json.dumps(next(answers)),'test:free'
    task={'id':'task','role':'Código','task':'Crear y comprobar','status':'Lista','result':'','model':'','files':['m.py','test_m.py'],'checks':[['python3','-m','unittest','test_m']]}
    job={'id':'job','goal':'Crear módulo','tasks':[task],'status':'Preparado','summary':'','autonomous':True}
    events=[];result=Coordinator(Router(),Store(state),lambda *event:events.append(event)).run(job,threading.Event(),workspace=workspace,approve=lambda *a:self.fail('No debe pedir revisión manual para este equipo'))
    self.assertEqual(result['status'],'Completado');self.assertTrue(any(e[0]=='activity' and e[1]['state']=='Autorización del equipo' for e in events));self.assertTrue((project/'m.py').is_file())
   finally:workspace.close()
 def test_false_or_text_flag_keeps_individual_reviews(self):
  for flag in [False,'true']:
   with self.subTest(flag=flag),tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp);project=root/'project';project.mkdir();state=root/'state';state.mkdir();workspace=Workspace(project,state)
    try:
     class Router:
      def complete(self,*a,**k):return json.dumps({'action':'write_file','path':'m.py','content':'x=1','expected_sha256':'missing'}),'test:free'
     job={'id':'job','goal':'Crear','status':'Preparado','summary':'','autonomous':flag,'tasks':[{'id':'a','role':'Código','task':'Crear','status':'Lista','result':'','model':'','files':['m.py'],'checks':[]}]}
     reviews=[];result=Coordinator(Router(),Store(state),lambda *a:None).run(job,threading.Event(),workspace=workspace,approve=lambda p,c:reviews.append(p) or False)
     self.assertEqual(len(reviews),1);self.assertEqual(result['status'],'Pausado');self.assertFalse((project/'m.py').exists());self.assertNotIn('repair_passes',result['tasks'][0])
    finally:workspace.close()

 def test_temporary_service_pause_continues_once_with_saved_receipts(self):
  from unittest.mock import patch
  from n_core.router import TemporaryUnavailable
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);project=root/'project';project.mkdir();state=root/'state';state.mkdir();workspace=Workspace(project,state);cancel=threading.Event()
   try:
    replies=iter([{'action':'write_file','path':'m.py','content':'def total():return 2\n','expected_sha256':'missing'},TemporaryUnavailable('Espera',1),{'action':'write_file','path':'test_m.py','content':'import unittest\nfrom m import total\nclass Check(unittest.TestCase):\n def test_total(self):self.assertEqual(total(),2)\n','expected_sha256':'missing'}])
    class Router:
     def complete(self,*a,**kw):
      value=next(replies)
      if isinstance(value,Exception):raise value
      return json.dumps(value),'test:free'
    task={'id':'task','role':'Código','task':'Crear','status':'Lista','result':'','model':'','files':['m.py','test_m.py'],'checks':[['python3','-m','unittest','test_m']]}
    job={'id':'job','goal':'Crear','tasks':[task],'status':'Preparado','summary':'','autonomous':True}
    with patch.object(cancel,'wait',return_value=False) as wait:result=Coordinator(Router(),Store(state),lambda *e:None).run(job,cancel,workspace=workspace,approve=lambda *a:False)
    self.assertEqual(result['status'],'Completado');self.assertEqual(result['tasks'][0]['service_retries'],1);self.assertEqual(len(result['tasks'][0]['actions']),3);wait.assert_called_once_with(2)
   finally:workspace.close()
 def test_short_repair_has_its_own_bounded_budget_and_no_manual_resume(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);project=root/'project';project.mkdir();state=root/'state';state.mkdir();workspace=Workspace(project,state)
   try:
    replies=iter([{'actions':[{'action':'write_file','path':'m.py','content':'def total():return 1\n','expected_sha256':'missing'},{'action':'write_file','path':'test_m.py','content':'import unittest\nfrom m import total\nclass Check(unittest.TestCase):\n def test_total(self):self.assertEqual(total(),2)\n','expected_sha256':'missing'}]}]+[{'action':'list_files','path':'.'}]*11+[{'action':'write_file','path':'m.py','content':'def total():return 2\n','expected_sha256':'last_seen'}])
    class Router:
     def complete(self,*a,**kw):return json.dumps(next(replies)),'test:free'
    task={'id':'task','role':'Código','task':'Crear','status':'Lista','result':'','model':'','files':['m.py','test_m.py'],'checks':[['python3','-m','unittest','test_m']]};job={'id':'job','goal':'Crear','tasks':[task],'status':'Preparado','summary':'','autonomous':True}
    result=Coordinator(Router(),Store(state),lambda *e:None).run(job,threading.Event(),workspace=workspace,approve=lambda *a:False)
    self.assertEqual(result['status'],'Completado');self.assertEqual(result['tasks'][0]['repair_passes'],1)
   finally:workspace.close()

 def test_file_tasks_require_a_project_and_distinct_ownership(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);store=Store(root)
   class Router:
    def complete(self,*a,**kw):raise AssertionError('No consultar antes de validar proyecto y alcance')
   task={'id':'a','role':'Código','task':'Crear','status':'Lista','result':'','model':'','files':['m.py'],'checks':[]};job={'id':'j','goal':'Crear','status':'Preparado','summary':'','tasks':[task]}
   with self.assertRaisesRegex(ValueError,'Elige un proyecto'):Coordinator(Router(),store,lambda *a:None).run(job,threading.Event())
   project=root/'project';project.mkdir();state=root/'state';state.mkdir();workspace=Workspace(project,state)
   try:
    job['tasks'].append({**task,'id':'b'})
    with self.assertRaisesRegex(ValueError,'comparten archivos'):Coordinator(Router(),store,lambda *a:None).run(job,threading.Event(),workspace=workspace)
   finally:workspace.close()
