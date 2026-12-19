import json,tempfile,threading,unittest
from pathlib import Path
from n_core.router import Router
from n_core.tools import Workspace,ToolError
from n_core.tool_agent import ToolAgent,parse_reply

class TestProtocolFallback(unittest.TestCase):
 def test_invalid_arguments_are_not_executed_and_switch_to_verified_free_model(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'project').mkdir();(root/'state').mkdir();workspace=Workspace(root/'project',root/'state');calls=[];approved=[]
   def transport(url,payload=None,key=None):
    if payload is None:return {'data':[{'id':n,'pricing':{'prompt':'0','completion':'0'}} for n in ('openrouter/free','bad:free','good:free')]}
    calls.append(payload['model'])
    if len(calls)==1:model='bad:free';reply={'action':'write_file','path':'ok.py','content':{'code':'bad'},'expected_sha256':'missing'}
    elif len(calls)==2:model='good:free';reply={'action':'write_file','path':'ok.py','content':'print("real")\n','expected_sha256':'missing'}
    else:model='good:free';reply={'final':'Archivo escrito'}
    return {'model':model,'choices':[{'message':{'content':json.dumps(reply)},'finish_reason':'stop'}],'usage':{'cost':0}}
   router=Router(root/'state',transport=transport);router.key=lambda:'test';events=[]
   try:
    result=ToolAgent(router,workspace,lambda p,c:approved.append(p) or True,progress=lambda *e:events.append(e)).run('Reglas','Crear ok.py',threading.Event())
    self.assertTrue(result[3]);self.assertEqual(calls,['openrouter/free','good:free','good:free'])
    self.assertEqual(len(approved),1);self.assertEqual((workspace.root/'ok.py').read_text(),'print("real")\n')
    self.assertTrue(any(e[0]=='Corrigiendo formato' for e in events))
   finally:workspace.close()
 def test_malformed_batch_is_validated_before_any_write(self):
  with self.assertRaises(ToolError):parse_reply(json.dumps({'actions':[{'action':'write_file','path':'one.py','content':'ok','expected_sha256':'missing'},{'action':'write_file','path':'two.py','content':['bad'],'expected_sha256':'missing'}]}))
