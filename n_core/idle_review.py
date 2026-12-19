"""Revisión de baja prioridad: un ciclo diario en reposo, sin temporizadores de red."""
import json,math,os,threading,time,uuid
from pathlib import Path
from n_core.router import DailyLimit,TemporaryUnavailable,Cancelled,redact
from n_core.tools import ToolError

IDLE_SECONDS=300
INTERVAL=86400
RETRY_MINIMUM=3600

def finite(value):return isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value)

class IdleReview:
 def __init__(self,root,clock=time.time):
  self.root=Path(root);self.clock=clock;self.lock=threading.RLock();folder=self.root/'data'
  if folder.is_symlink():raise ToolError('La carpeta privada de revisión no es válida.')
  folder.mkdir(mode=0o700,exist_ok=True);self.path=folder/'idle_review.json'
  if self.path.is_symlink():raise ToolError('El estado de revisión no es válido.')
  self.state={'enabled':True,'next_at':0,'cycle_id':None,'attempts':0,'running':False,'ready_id':None}
  if self.path.exists():
   try:
    if self.path.stat().st_size>1000000:raise ValueError('Estado demasiado grande')
    data=json.loads(self.path.read_text())
    if not isinstance(data,dict) or not isinstance(data.get('enabled'),bool) or not finite(data.get('next_at')) or not isinstance(data.get('attempts'),int) or not 0<=data['attempts']<=3:raise ValueError('Estado incorrecto')
    if data.get('ready_id') is not None and (not isinstance(data['ready_id'],str) or len(data['ready_id'])!=32 or any(c not in '0123456789abcdef' for c in data['ready_id'])):raise ValueError('Activación incorrecta')
    if data.get('cycle_id') is not None and (not isinstance(data['cycle_id'],str) or len(data['cycle_id'])!=32 or any(c not in '0123456789abcdef' for c in data['cycle_id'])):raise ValueError('Ciclo incorrecto')
    self.state=data;self.state['running']=False
   except (ValueError,OSError,TypeError):self.state.update(enabled=False,next_at=self.clock()+INTERVAL,last_status='Estado inválido; revisión automática pausada.')
 def save(self):
  with self.lock:
   if self.path.is_symlink():raise ToolError('El estado de revisión fue reemplazado por un enlace.')
   temp=self.path.with_name('idle_review_'+uuid.uuid4().hex+'.tmp')
   try:
    with temp.open('x',encoding='utf-8') as out:json.dump(self.state,out,ensure_ascii=False)
    temp.chmod(0o600);os.replace(temp,self.path)
   finally:
    if temp.exists():temp.unlink()
 @property
 def enabled(self):return self.state['enabled'] is True
 def set_enabled(self,value):
  with self.lock:self.state['enabled']=value is True;self.save()
 def due(self,idle_seconds,ready,mode):
  return self.enabled and not self.state.get('ready_id') and not self.state.get('running') and ready and mode=='online' and idle_seconds>=IDLE_SECONDS and self.clock()>=self.state['next_at']
 def claim(self):
  with self.lock:
   if not self.enabled or self.state.get('running') or self.state.get('ready_id') or self.clock()<self.state['next_at']:return False
   if self.state.get('cycle_id') and self.state.get('attempts',0)>=3:self.state.update(cycle_id=None,attempts=0)
   now=self.clock();self.state.update(running=True,last_started=now,next_at=now+INTERVAL,last_status='Revisando')
   self.state['attempts']=self.state.get('attempts',0)+1 if self.state.get('cycle_id') else 1;self.save();return True
 def attach(self,ident):
  with self.lock:self.state['cycle_id']=ident;self.save()
 def finish(self,review=None,error=None):
  with self.lock:
   now=self.clock();status=review.get('status') if review and error is None else 'Pausado';retry=None
   if review and status=='Esperando cuota':retry=review.get('job',{}).get('next_retry_at')
   if isinstance(error,DailyLimit):retry=error.retry_at
   elif isinstance(error,TemporaryUnavailable):retry=now+error.retry_after
   elif isinstance(error,Cancelled):retry=now+RETRY_MINIMUM
   self.state.update(running=False,last_finished=now,last_status=status,last_error=redact(str(error))[:500] if error else '')
   self.state['next_at']=now+INTERVAL
   if review and review.get('phase')=='apply' and not review.get('application'):self.state['ready_id']=review['id']
   elif status in ('Completado','Sin mejora'):self.state['ready_id']=None
   if status in ('Completado','Sin mejora') or error is not None and not isinstance(error,(DailyLimit,TemporaryUnavailable,Cancelled)):
    self.state.update(cycle_id=None,ready_id=None,attempts=0)
   elif finite(retry) and now<retry<=now+172800 and self.state['attempts']<3:self.state['next_at']=max(now+RETRY_MINIMUM,retry)
   elif self.state['attempts']>=3:self.state.update(cycle_id=None,attempts=0)
   self.save()
 def save_desktop(self,snapshot):
  with self.lock:self.state['desktop']=snapshot;self.save()
 def take_desktop(self):
  with self.lock:
   desktop=self.state.pop('desktop',None)
   if desktop is not None:self.save()
   return desktop if isinstance(desktop,dict) else None

 def execute(self,engine,cancel,defer_apply=False):
  review=None;error=None
  try:
   ident=self.state.get('cycle_id');review=engine.load(ident) if ident else engine.create(apply=True)
   self.attach(review['id']);review=engine.run(review,cancel,defer_apply=True) if defer_apply else engine.run(review,cancel)
  except Exception as failure:
   error=failure
   if self.state.get('cycle_id'):
    try:review=engine.load(self.state['cycle_id'])
    except Exception:pass
  finally:self.finish(review,error)
  return {'review':review,'error':redact(str(error)) if error else '', 'error_type':type(error).__name__ if error else ''}
