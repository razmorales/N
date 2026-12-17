import copy,tempfile,threading,unittest
from pathlib import Path
from n_core.activity import Tracker,apply_event,merge_job,recovered,LIMIT,summary
from n_core.router import Router

def job():
 return {'id':'job','status':'Trabajando','tasks':[{'id':i,'role':i,'task':'Encargo '+i,'status':'Lista','model':'','result':''} for i in ('a','b')]}

class TestActivity(unittest.TestCase):
 def test_independent_bounded_events_and_stale_snapshots(self):
  current=job();events=[];tracker=Tracker(current,lambda kind,e:events.append(e));stale=copy.deepcopy(current)
  for n in range(60):tracker.record('a','Leyendo archivos',str(n),'test:free')
  tracker.record('b','Esperando autorización','Escribir b.txt')
  for event in events:self.assertTrue(apply_event(current,event))
  self.assertFalse(apply_event(current,events[0]))
  merged=merge_job(current,stale)
  self.assertEqual(len(merged['tasks'][0]['activity']),LIMIT)
  self.assertEqual(merged['tasks'][1]['live']['detail'],'Escribir b.txt')
  self.assertEqual(summary(merged)[0],'0 de 2 terminados · 1 trabajando · 1 esperando tu autorización')
  tracker.persist(current,'a');self.assertEqual(current['tasks'][0]['live']['detail'],'59')
 def test_restored_session_is_not_reported_running(self):
  current=job();current['tasks'][0]['status']='Completada'
  restored=recovered(current)
  self.assertEqual(restored['status'],'Pausado');self.assertEqual(restored['tasks'][0]['status'],'Completada')
  self.assertEqual(restored['tasks'][1]['live']['state'],'Pausada')
 def test_route_observers_belong_to_their_threads(self):
  with tempfile.TemporaryDirectory() as tmp:
   router=Router(Path(tmp));barrier=threading.Barrier(2);seen={'a':[],'b':[]}
   def run(name):
    with router.observe_routes(seen[name].append):
     barrier.wait(timeout=3);router.route_notice(name+':free')
    router.route_notice('outside:free')
   threads=[threading.Thread(target=run,args=(n,)) for n in seen]
   for thread in threads:thread.start()
   for thread in threads:thread.join(timeout=5)
   self.assertEqual(seen,{'a':['a:free'],'b':['b:free']})
