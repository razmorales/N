import json,tempfile,threading,unittest
from pathlib import Path
from n_core.agents import Coordinator
from n_core.store import Store
from n_core.tools import Workspace

class TestTeamTools(unittest.TestCase):
 def test_two_subagents_make_real_files_with_individual_approvals(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);project=root/'project';project.mkdir();state=root/'state';state.mkdir();workspace=Workspace(project,state);approved=[]
   class Fake:
    def __init__(self):self.counts={};self.lock=threading.Lock()
    def complete(self,messages,*args,**kwargs):
     system=messages[0]['content']
     if 'SOLO JSON' in system:return json.dumps({'tasks':[{'role':'Primero','task':'Crea first.txt'},{'role':'Segundo','task':'Crea second.txt'}]}),'test:free'
     if 'HERRAMIENTAS REALES' in system:
      name='first.txt' if 'Primero' in system else 'second.txt'
      with self.lock:count=self.counts.get(name,0);self.counts[name]=count+1
      if count==0:return json.dumps({'action':'write_file','path':name,'content':'creado','expected_sha256':'missing'}),'test:free'
      return json.dumps({'final':'Archivo creado con recibo'}),'test:free'
     return 'Resumen basado en recibos','test:free'
   def approve(proposal,cancel):approved.append(proposal);return True
   try:
    c=Coordinator(Fake(),Store(state),lambda *args:None);job=c.prepare('Crea dos archivos independientes',threading.Event())
    result=c.run(job,threading.Event(),2,workspace=workspace,approve=approve)
    self.assertEqual(result['status'],'Completado');self.assertEqual(sorted(p.title for p in approved),['Escribir first.txt','Escribir second.txt'])
    self.assertEqual({p.agent_id for p in approved},{t['id'] for t in job['tasks']})
    self.assertEqual({p.agent_name for p in approved},{'Primero','Segundo'})
    for task in result['tasks']:
     self.assertTrue(any(e['state']=='Esperando autorización' for e in task['activity']))
     self.assertEqual(task['live']['state'],'Completada')
     self.assertEqual(task['live']['model'],'test:free')
     other='second.txt' if task['role']=='Primero' else 'first.txt'
     self.assertFalse(any(other in e['detail'] for e in task['activity']))
    self.assertEqual((project/'first.txt').read_text(),'creado');self.assertTrue(all(t.get('actions') for t in result['tasks']))
   finally:workspace.close()
