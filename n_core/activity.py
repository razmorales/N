"""Actividad observable, acotada y por encargo. No contiene razonamiento privado."""
from datetime import datetime
import copy,threading,time
from n_core.router import redact

LIMIT=40
WAITING={'En espera','Lista'}
ACTIVE={'Corrigiendo formato','Corrigiendo','Cambiando modelo','Trabajando','Consultando modelo','Leyendo archivos','Preparando cambio','Escribiendo archivo','Ejecutando prueba'}
ATTENTION={'Revisar','Pausada','Rechazada','Esperando autorización'}

def apply_event(job,event):
    if not job or event.get('job_id')!=job['id']:return False
    task=next((t for t in job['tasks'] if t['id']==event.get('task_id')),None)
    if task is None:return False
    seq=event.get('seq');
    if seq is None or seq<=task.get('live',{}).get('seq',0):return False
    item={k:event[k] for k in ('seq','time','state','detail','model')}
    task['live']=dict(item);task.setdefault('activity',[]).append(item);task['activity']=task['activity'][-LIMIT:]
    return True

def merge_job(previous,incoming):
    """Una lectura atrasada del disco no pisa actividad más reciente de otro agente."""
    if previous and previous['id']==incoming['id']:
        old={t['id']:t for t in previous['tasks']}
        for task in incoming['tasks']:
            prior=old.get(task['id'],{})
            if prior.get('live',{}).get('seq',0)>task.get('live',{}).get('seq',0):
                task['live']=copy.deepcopy(prior['live']);task['activity']=copy.deepcopy(prior.get('activity',[]))
    return incoming

def visible(task):
    live=task.get('live',{})
    state=live.get('state') or task.get('status','')
    default='Listo para empezar.' if state=='Lista' else 'Selecciona el subagente para consultar su resultado.'
    return state,live.get('detail',default),live.get('model') or task.get('model','')

def summary(job):
    if not job:return '1. Describe el objetivo · 2. Revisa el equipo · 3. Ejecútalo',0,1
    states=[visible(t)[0] for t in job['tasks']];total=len(states);done=states.count('Completada')
    labels=[f'{done} de {total} terminados']
    for count,label in [(sum(s in ACTIVE for s in states),'trabajando'),(states.count('Esperando autorización'),'esperando tu autorización'),
                        (states.count('Esperando cuota'),'esperando cuota gratuita'),(sum(s in WAITING for s in states),'por empezar'),(sum(s in ('Revisar','Pausada','Rechazada') for s in states),'para revisar')]:
        if count:labels.append(f'{count} {label}')
    return ' · '.join(labels),done,max(total,1)

def recovered(job):
    if job.get('status')=='Trabajando':
        job['status']='Pausado';seq=max([t.get('live',{}).get('seq',0) for t in job['tasks']]+[job.get('activity_seq',0)])
        for task in job['tasks']:
            if task.get('status')=='Completada':continue
            seq+=1;task['status']='Pausada'
            apply_event(job,{'job_id':job['id'],'task_id':task['id'],'seq':seq,'time':time.time(),'state':'Pausada',
                            'detail':'La sesión anterior se interrumpió. No hay un agente ejecutándose; puedes reanudar.', 'model':task.get('model','')})
        job['activity_seq']=seq
    return job

class Tracker:
    def __init__(self,job,emit):
        self.job_id=job['id'];self.emit=emit;self.lock=threading.Lock()
        self.seq=max([job.get('activity_seq',0)]+[t.get('live',{}).get('seq',0) for t in job['tasks']])
        self.states={t['id']:{'live':copy.deepcopy(t.get('live',{})),'activity':copy.deepcopy(t.get('activity',[])[-LIMIT:])} for t in job['tasks']}
    def record(self,task_id,state,detail,model=None):
        with self.lock:
            self.seq+=1;previous=self.states[task_id]['live']
            item={'seq':self.seq,'time':time.time(),'state':state,'detail':redact(str(detail))[:350],
                  'model':str(model)[:180] if model else previous.get('model','')}
            slot=self.states[task_id];slot['live']=item;slot['activity'].append(item);slot['activity']=slot['activity'][-LIMIT:]
            event={'job_id':self.job_id,'task_id':task_id,**item}
        self.emit('activity',event)
    def snapshot(self,task_id):
        with self.lock:return copy.deepcopy(self.states[task_id])
    def persist(self,job,task_id):
        snapshot=self.snapshot(task_id);task=next(t for t in job['tasks'] if t['id']==task_id);task.update(snapshot)
        with self.lock:job['activity_seq']=self.seq

def detail_text(task,mode='activity'):
    state,detail,model=visible(task)
    lines=[task['role'],'Estado: '+state,'Ahora: '+detail,'Modelo / ruta: '+(model or 'Todavía no solicitado'),'','ENCARGO',task['task'],'']
    if mode=='result':lines+=['RESULTADO',task.get('result') or 'Todavía no hay resultado. Puedes seguir su actividad mientras trabaja.']
    else:
        lines=['AHORA · '+state,detail,'','ACTIVIDAD RECIENTE · lo más reciente primero']
        for item in reversed(task.get('activity',[])):
            stamp=datetime.fromtimestamp(item['time']).strftime('%H:%M:%S')
            lines.append(stamp+' · '+item['state']+' · '+item['detail'])
        if not task.get('activity'):lines.append('El encargo aún no ha empezado.')
        lines+=['','ENCARGO',task['task']]
        if task.get('files'):lines+=['','ARCHIVOS REQUERIDOS',*task['files']]
        if task.get('checks'):lines+=['','COMPROBACIONES REQUERIDAS',*(' '.join(argv) for argv in task['checks'])]
    return '\n'.join(lines)
