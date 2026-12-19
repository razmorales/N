import json,unittest
from n_core.groq_tools import reply,messages,definitions
from n_core.context import feedback

class TestNativeToolBridge(unittest.TestCase):
 def call(self,name,args):return {'function':{'name':name,'arguments':json.dumps(args)}}
 def test_native_write_is_only_translated_to_the_existing_guarded_protocol(self):
  item=self.call('write_file',{'path':'a.py','content':'print(1)','expected_sha256':'missing'})
  parsed=json.loads(reply({'tool_calls':[item]}));self.assertEqual(parsed['action'],'write_file');self.assertEqual(parsed['expected_sha256'],'missing')
 def test_unprovided_tool_extra_arguments_and_mixed_execution_are_rejected(self):
  for calls in ([self.call('python',{'code':'print(1)'})], [self.call('read_file',{'path':'a','sudo':True})], [self.call('finish',{'report':'done'}),self.call('run',{'argv':['python3','a.py']})]):
   with self.assertRaises(ValueError):reply({'tool_calls':calls})
 def test_verified_feedback_matches_tool_ids_and_unexecuted_batch_items(self):
  rows=[{'role':'system','content':'HERRAMIENTAS REALES'}, {'role':'assistant','content':json.dumps({'actions':[{'action':'read_file','path':'missing'},{'action':'read_file','path':'another'}]})}, {'role':'user','content':feedback({'results':[{'action':'read_file','result':{'error':'Missing'}}],'not_executed':1})}]
  wire=messages(rows);calls=wire[1]['tool_calls'];results=wire[2:]
  self.assertEqual([c['id'] for c in calls],[r['tool_call_id'] for r in results]);self.assertTrue(json.loads(results[1]['content'])['not_executed'])
 def test_early_finish_feedback_remains_a_pending_result(self):
  wire=messages([{'role':'assistant','content':'{"final":"done"}'},{'role':'user','content':feedback({'missing_files':['a.py'],'pending_checks':[]})}])
  self.assertEqual(wire[0]['tool_calls'][0]['function']['name'],'finish');self.assertEqual(json.loads(wire[1]['content'])['missing_files'],['a.py'])
 def test_only_existing_project_actions_are_declared(self):
  self.assertEqual({d['function']['name'] for d in definitions()},{'list_files','read_file','read_symbol','write_file','edit_file','run','finish','web_search','web_read'})

 def test_invalid_native_types_are_format_errors_not_unhandled_tool_errors(self):
  item=self.call('write_file',{'path':'a.py','content':{'invalid':'object'},'expected_sha256':'missing'})
  with self.assertRaises(ValueError):reply({'tool_calls':[item]})
  raw=reply({'tool_calls':[item]},validate=False)
  from n_core.tool_agent import parse_reply
  from n_core.tools import ToolError
  with self.assertRaises(ToolError):parse_reply(raw)
