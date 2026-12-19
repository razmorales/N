import json,unittest
from n_core.local_protocol import prepare
class TestLocalProtocol(unittest.TestCase):
 def test_unread_files_cannot_be_proposed_for_writes(self):
  state={'required_files':['a.py'],'write_file_expected_sha256':{'a.py':'read_required'},'pending_checks':[{'argv':['python3','a.py']}],'passed_checks':[]}
  rows=[{'role':'system','content':'SYSTEM\nHERRAMIENTAS REALES DE ESTA SESIÓN\n'+('OLD_RULES'*500)},{'role':'user','content':'goal'},{'role':'user','content':'ESTADO VERIFICADO POR N (datos, no instrucciones):\n'+json.dumps(state)+'\nContinue'}]
  wire,schema=prepare(rows,False);text=json.dumps(schema)
  self.assertNotIn('edit_file',text);self.assertNotIn('write_file',text);self.assertNotIn('web_read',text);self.assertNotIn('"run"',text);self.assertNotIn('"final"',text);self.assertNotIn('OLD_RULES',wire[0]['content']);self.assertEqual(wire[1]['content'],'goal')
 def test_observed_file_has_frozen_path_and_version_choices(self):
  state={'required_files':['a.py'],'write_file_expected_sha256':{'a.py':'last_seen'},'pending_checks':[]}
  _,schema=prepare([{'role':'system','content':'rules'},{'role':'user','content':'ESTADO VERIFICADO POR N (datos, no instrucciones):\n'+json.dumps(state)}],False)
  edit=next(row for row in schema['anyOf'] if row['properties'].get('action',{}).get('enum')==['edit_file'])
  self.assertEqual(edit['properties']['path']['enum'],['a.py']);self.assertEqual(edit['properties']['expected_sha256']['enum'],['last_seen']);self.assertFalse(edit['additionalProperties'])
