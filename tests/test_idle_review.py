import json,tempfile,threading,unittest
from pathlib import Path
from n_core.idle_review import IdleReview,IDLE_SECONDS,INTERVAL,RETRY_MINIMUM
from n_core.router import TemporaryUnavailable,DailyLimit,Cancelled

class TestIdleSchedule(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.now=100000.;self.clock=lambda:self.now;self.s=IdleReview(self.root,self.clock)
 def tearDown(self):self.tmp.cleanup()
 def test_requires_idle_free_online_and_ready(self):
  self.assertFalse(self.s.due(IDLE_SECONDS-1,True,'online'));self.assertFalse(self.s.due(IDLE_SECONDS,False,'online'));self.assertFalse(self.s.due(IDLE_SECONDS,True,'local'));self.assertTrue(self.s.due(IDLE_SECONDS,True,'online'))
  self.s.set_enabled(False);self.assertFalse(self.s.due(IDLE_SECONDS,True,'online'));self.assertFalse(self.s.claim())
 def test_day_reservation_survives_restart_and_crash(self):
  self.assertTrue(self.s.claim());self.assertFalse(self.s.claim());self.s.attach('a'*32)
  restored=IdleReview(self.root,self.clock);self.assertFalse(restored.due(IDLE_SECONDS,True,'online'));self.assertEqual(restored.state['cycle_id'],'a'*32)
  self.now+=INTERVAL;self.assertTrue(restored.due(IDLE_SECONDS,True,'online'));self.assertTrue(restored.claim());self.assertEqual(restored.state['attempts'],2)
 def test_success_clears_cycle_and_never_immediately_loops(self):
  self.s.claim();self.s.attach('a'*32);self.s.finish({'status':'Completado'})
  self.assertIsNone(self.s.state['cycle_id']);self.assertEqual(self.s.state['attempts'],0);self.assertEqual(self.s.state['next_at'],self.now+INTERVAL)
 def test_service_and_daily_limits_obey_known_time_and_minimum_wait(self):
  for failure,expected in [(TemporaryUnavailable('wait',5),self.now+RETRY_MINIMUM),(DailyLimit('daily',self.now+5000),self.now+5000),(Cancelled('stop'),self.now+RETRY_MINIMUM)]:
   self.s.state.update(next_at=0,running=False,attempts=0,cycle_id=None);self.s.claim();self.s.attach('b'*32);self.s.finish(error=failure);self.assertEqual(self.s.state['next_at'],expected);self.assertFalse(self.s.due(IDLE_SECONDS,True,'online'))
 def test_three_attempts_limit_and_manual_disable_survives_finish(self):
  self.s.state.update(next_at=0,cycle_id='a'*32,attempts=2);self.s.claim();self.s.set_enabled(False);self.s.finish(error=TemporaryUnavailable('wait',2));self.assertIsNone(self.s.state['cycle_id']);self.assertFalse(self.s.enabled);self.assertEqual(self.s.state['next_at'],self.now+INTERVAL)
 def test_corrupt_state_is_disabled_instead_of_repeated_calls(self):
  self.s.path.write_text('{"enabled":true,"next_at":"yesterday"}');restored=IdleReview(self.root,self.clock);self.assertFalse(restored.enabled);self.assertFalse(restored.claim())
 def test_desktop_is_private_and_consumed_only_once(self):
  self.s.save_desktop({'input':'borrador','goal':'objetivo'});restored=IdleReview(self.root,self.clock);self.assertEqual(restored.take_desktop()['input'],'borrador');self.assertIsNone(restored.take_desktop());self.assertEqual(self.s.path.stat().st_mode&0o777,0o600)
 def test_ready_update_cannot_start_a_new_discovery_cycle(self):
  self.s.claim();self.s.attach('c'*32);self.s.finish({'id':'c'*32,'phase':'apply','status':'Lista para aplicar'})
  self.now+=2*INTERVAL;self.assertEqual(self.s.state['ready_id'],'c'*32);self.assertFalse(self.s.due(IDLE_SECONDS,True,'online'));self.assertFalse(self.s.claim())
  self.s.finish({'id':'c'*32,'phase':'done','status':'Completado','application':{'backup':'saved'}});self.assertIsNone(self.s.state['ready_id']);self.assertIsNone(self.s.state['cycle_id'])
