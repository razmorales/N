import json,os,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
from n_core.tools import Workspace,ToolError
from n_core.context import native_context,feedback
from n_core.providers import GroqFree,GROQ_MODELS

class TestVersionCache(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);(self.root/'project').mkdir();(self.root/'state').mkdir();self.ws=Workspace(self.root/'project',self.root/'state');self.path=self.ws.root/'a.py';self.path.write_text('old')
 def tearDown(self):self.ws.close();self.tmp.cleanup()
 def test_unchanged_files_are_not_read_again(self):
  original=os.read
  with patch('n_core.tools.os.read',wraps=original) as read:
   first=self.ws.versions(['a.py']);second=self.ws.versions(['a.py'])
  self.assertEqual(first,second);self.assertEqual(read.call_count,1)
 def test_edits_replacements_and_deletion_invalidate_digest(self):
  first=self.ws.versions(['a.py']);stamp=self.path.stat()
  self.path.write_text('new');os.utime(self.path,ns=(stamp.st_atime_ns,stamp.st_mtime_ns))
  self.assertNotEqual(first,self.ws.versions(['a.py']))
  replacement=self.ws.root/'b.py';replacement.write_text('replaced');replacement.replace(self.path)
  self.assertEqual(self.ws.versions(['a.py'])['a.py'],self.ws.read_file('a.py')['sha256'])
  self.path.unlink();self.assertEqual(self.ws.versions(['a.py']),{'a.py':'missing'})
 def test_cached_file_cannot_be_replaced_by_symlink_or_hardlink(self):
  self.ws.versions(['a.py']);self.path.unlink();outside=self.root/'outside.py';outside.write_text('private');self.path.symlink_to(outside)
  with self.assertRaises(ToolError):self.ws.versions(['a.py'])
  self.path.unlink();os.link(outside,self.path)
  with self.assertRaises(ToolError):self.ws.versions(['a.py'])
 def test_cache_is_bounded_and_cleared_when_closing(self):
  for i in range(30):
   name=f'{i}.py';(self.ws.root/name).write_text('x');self.ws.versions([name])
  self.assertLessEqual(len(self.ws.version_cache),16);self.ws.close();self.assertEqual(self.ws.version_cache,{})

class TestCompactNativeHistory(unittest.TestCase):
 def test_goal_latest_exchanges_hashes_and_errors_are_preserved(self):
  rows=[{'role':'system','content':'rules'},{'role':'user','content':'original goal'}]
  for i in range(7):
   rows += [{'role':'assistant','content':json.dumps({'action':'read_file','path':str(i)+'.py'})}, {'role':'user','content':feedback({'results':[{'action':'read_file','path':str(i)+'.py','result':{'sha256':str(i)*64,'content':'code\n'*2000,'error':'recoverable' if i==0 else ''}}]})}]
  rows.append({'role':'user','content':'ESTADO VERIFICADO POR N: pending'})
  compact=native_context(rows)
  self.assertEqual(compact[:2],rows[:2]);self.assertEqual(compact[-5:],rows[-5:])
  rendered=json.dumps(compact);self.assertIn('0'*64,rendered);self.assertIn('recoverable',rendered)
  self.assertLess(len(rendered),len(json.dumps(rows))/2)
 def test_failed_runs_are_not_hidden_by_another_successful_run(self):
  rows=[{'role':'system','content':'rules'},{'role':'user','content':'goal'}]
  for i in range(6):
   rows += [{'role':'assistant','content':'{"action":"run","argv":["python3","-m","unittest"]}'},{'role':'user','content':feedback({'results':[{'action':'run','result':{'exit_code':1 if i==0 else 0,'output':'first failure' if i==0 else 'OK'}}]})}]
  compact=json.dumps(native_context(rows));self.assertIn('first failure',compact)

class TestReuseWorkingRoute(unittest.TestCase):
 def test_native_calls_reuse_the_successful_fallback_for_this_kind(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'config').mkdir();(root/'config/groq_api_key').write_text('test');(root/'config/groq_free_enabled').write_text('free-no-billing');seen=[]
   def transport(url,payload=None,key=None):
    if payload is None:return {'data':[{'id':name} for name in GROQ_MODELS]}
    seen.append(payload['model'])
    return {'model':payload['model'],'choices':[{'message':{'content':'{"final":"ok"}'},'finish_reason':'stop'}]}
   router=GroqFree(root,transport=transport);router.preferred_by_kind['tools']='openai/gpt-oss-120b'
   for _ in range(2):router.complete([{'role':'system','content':'HERRAMIENTAS REALES'}])
   self.assertEqual(seen,['openai/gpt-oss-120b']*2)
