"""Espera local sin consultas ni bucles de red; conserva modo y carpeta autorizados."""
import math,os,time

def pending_wait(job):
 if not job or job.get('status')!='Esperando cuota' or job.get('autonomous') is not True:return False
 value=job.get('next_retry_at')
 return isinstance(value,(float,int)) and not isinstance(value,bool) and math.isfinite(value) and job.get('deferred_resumes',0)<3

def due(job,workspace,mode,now=None):
 if not pending_wait(job) or workspace is None or job.get('workspace')!=str(workspace.root) or job.get('ai_mode')!=mode:return False
 try:info=os.fstat(workspace.fd);named=os.stat(workspace.root,follow_symlinks=False)
 except OSError:return False
 if job.get('workspace_identity')!=[info.st_dev,info.st_ino] or [named.st_dev,named.st_ino]!=[info.st_dev,info.st_ino]:return False
 return (time.time() if now is None else now)>=job['next_retry_at']

def cancel_wait(job):
 if not pending_wait(job):return False
 job.pop('next_retry_at',None);job['status']='Pausado'
 for task in job['tasks']:
  task.pop('next_retry_at',None)
  if task['status']=='Esperando cuota':
   task['status']='Pausada'
   if task.get('live'):task['live'].update(state='Pausada',detail='Espera automática cancelada por el usuario.')
 return True
