"""Conexión directa opcional a Groq Free y respaldo OpenRouter de precio cero."""
from contextlib import contextmanager
from pathlib import Path
import json,os,re,threading,time,urllib.error
from n_core import groq_tools
from n_core.local import LocalOllama
from n_core.web import Web
from n_core.router import Router,Unavailable,Cancelled,CostViolation,DailyLimit,TemporaryUnavailable,redact

class RequestTooLarge(Unavailable):pass

GROQ_MODELS=('openai/gpt-oss-120b','qwen/qwen3.8-27b','openai/gpt-oss-20b')

class GroqFree(Router):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs);self.plain_models=set();self.cooldown_kind={};self.preferred_by_kind={};self.wait_for_quota=True
    def enabled(self):
        flag=self.root/'config/groq_free_enabled'
        return flag.is_file() and not flag.is_symlink() and flag.read_text().strip()=='free-no-billing'
    def key(self):
        if not self.enabled():raise Unavailable('Groq está desactivado. Confirma que la cuenta está en Free, sin facturación, desde Ajustes.')
        path=self.root/'config/groq_api_key'
        value=path.read_text().strip() if path.is_file() and not path.is_symlink() else os.environ.get('GROQ_API_KEY','').strip()
        if not value:raise Unavailable('Falta la clave de Groq Free en Ajustes.')
        return value
    def models(self,refresh=False):
        self.key()
        with self.lock:
            if not refresh and self.catalog and time.monotonic()-self.checked<120:return list(self.catalog)
            self.catalog=[];self.checked=0
            try:data=self.transport('https://api.groq.com/openai/v1/models',key=self.key())
            except Exception:raise Unavailable('No pude verificar los modelos disponibles en Groq Free.') from None
            available={row.get('id') for row in data.get('data',[]) if isinstance(row,dict)}
            self.catalog=[name for name in GROQ_MODELS if name in available];self.checked=time.monotonic()
            if not self.catalog:raise Unavailable('Groq no ofrece los modelos abiertos permitidos para esta conexión. No se elegirá otro modelo automáticamente.')
            return list(self.catalog)
    def completion_request(self,payload,key):
        url='https://api.groq.com/openai/v1/chat/completions'
        try:return self.transport(url,payload,key)
        except urllib.error.HTTPError as error:
            if error.code==429:
                try:message=str(json.loads(error.read(12000)).get('error',{}).get('message',''))
                except (ValueError,AttributeError,TypeError):message=''
                if 'request too large' in message.lower():
                    limit=re.search(r'Limit[: ]+([\d,]+)',message,re.I);requested=re.search(r'Requested[: ]+([\d,]+)',message,re.I)
                    if limit and requested:
                        maximum=int(payload.get('max_completion_tokens',1200))-(int(requested[1].replace(',',''))-int(limit[1].replace(',','')))-128
                        minimum=512 if groq_tools.is_repair(payload.get('messages',[])) else 1024
                        if minimum<=maximum<int(payload.get('max_completion_tokens',1200)):
                            retry=dict(payload);retry['max_completion_tokens']=maximum
                            self.wait_notice('Groq indicó un límite de tamaño: N reduce solo el presupuesto de salida y conserva las instrucciones y datos.','Consultando modelo')
                            return self.transport(url,retry,key)
                    raise RequestTooLarge('El contexto no cabe en el límite gratuito de ese modelo; no se esperará una cuota que no resuelve el tamaño.') from None
                raise
            if error.code!=400 or 'response_format' not in payload:raise
            try:
                detail=json.loads(error.read(12000)).get('error',{});code=detail.get('code');message=redact(str(detail.get('message','')))[:250]
            except (ValueError,AttributeError):code=None;message=''
            if code not in ('json_validate_failed','tool_use_failed','output_parse_failed'):raise Unavailable('Groq rechazó los parámetros de la solicitud ('+str(code)+'): '+message) from None
            # El JSON mode es auxiliar: la validación local y las autorizaciones siguen siendo obligatorias.
            self.wait_notice('Groq rechazó su modo JSON; se reintentará una vez con validación local estricta de las acciones.','Corrigiendo formato')
            with self.lock:self.plain_models.add(payload['model'])
            retry=dict(payload);retry.pop('response_format')
            return self.transport(url,retry,key)
    def wait_capacity(self,cancel,deadline):
        with self.lock:
            if self.catalog and all(self.cooldown_kind.get(name)=='context' for name in self.catalog):raise Unavailable('El contexto supera el tamaño admitido por las rutas gratuitas de Groq. Se intentará el respaldo gratuito si está disponible.')
            until=min((self.cooldown.get(name,0) for name in self.catalog),default=0)
        delay=max(0,until-time.monotonic())
        if delay<=0:return
        if delay>deadline-time.monotonic():raise TemporaryUnavailable('La cuota gratuita de Groq requiere una pausa más larga; no se usarán modelos de pago.',delay)
        with self.lock:quota=any(self.cooldown_kind.get(name)=='quota' for name in self.catalog if self.cooldown.get(name,0)>time.monotonic())
        self.wait_notice('Groq espera '+str(max(1,int(delay)+1))+' s para '+('renovar su cuota gratuita' if quota else 'reintentar una respuesta del servicio')+'; puedes detener el trabajo.','Esperando cuota' if quota else 'Esperando servicio')
        if cancel.wait(delay):raise Cancelled('Trabajo detenido durante la espera de cuota.')
    def complete(self,messages,cancel=None,max_tokens=1200):
        cancel=cancel or threading.Event()
        if cancel.is_set():raise Cancelled('Trabajo detenido.')
        key=self.key();names=self.models()
        clean=[{'role':m['role'],'content':redact(m['content'])} for m in messages if m['role'] in ('system','user','assistant')]
        if sum(len(m['content']) for m in clean)>45000:raise Unavailable('El contexto es demasiado largo; divide el encargo.')
        native=any('HERRAMIENTAS REALES' in m['content'] for m in clean if m['role']=='system')
        repair=native and groq_tools.is_repair(clean)
        kind='repair' if repair else 'tools' if native else 'plan' if any('SOLO JSON' in m['content'] for m in clean if m['role']=='system') else 'chat'
        wire=groq_tools.messages(clean) if native else clean
        while not self.slots.acquire(timeout=.1):
            if cancel.is_set():raise Cancelled('Trabajo detenido.')
        try:
            deadline=time.monotonic()+(90 if self.wait_for_quota else 0)
            for retry_round in range(3 if self.wait_for_quota else 1):
                self.wait_capacity(cancel,deadline)
                with self.lock:
                    candidates=[name for name in names if self.cooldown.get(name,0)<=time.monotonic()]
                    preferred=self.preferred_by_kind.get(kind) or ('openai/gpt-oss-120b' if repair else 'qwen/qwen3.8-27b' if native else 'openai/gpt-oss-120b' if kind=='plan' else self.preferred)
                    if preferred in candidates:candidates.remove(preferred);candidates.insert(0,preferred)
                for name in candidates[:3]:
                    if cancel.is_set():raise Cancelled('Trabajo detenido.')
                    self.key() # La confirmación local se puede revocar entre solicitudes.
                    if name not in self.models():continue
                    self.route_local.last_route=name;self.route_notice('Groq · '+name)
                    payload={'model':name,'messages':wire,'max_completion_tokens':max_tokens,'reasoning_effort':'medium' if repair else 'low','include_reasoning':False,'stream':False,'tool_choice':'none','temperature':0.2}
                    if name.startswith('qwen/'):
                        payload['temperature']=0.7;payload['reasoning_effort']='medium' if repair else 'none';payload.pop('include_reasoning',None);payload['reasoning_format']='hidden'
                    if native:payload.update(tools=groq_tools.definitions(),tool_choice='required',parallel_tool_calls=False)
                    elif name not in self.plain_models and any('SOLO JSON' in m['content'] for m in clean if m['role']=='system'):
                        payload['response_format']={'type':'json_object'}
                    try:
                        data=self.completion_request(payload,key)
                        if cancel.is_set():raise Cancelled('Trabajo detenido.')
                        if 'error' in data:raise Unavailable('Groq no pudo completar la solicitud gratuita.')
                        cost=data.get('usage',{}).get('cost')
                        if cost is not None and float(cost)!=0:raise CostViolation('Groq reportó un importe inesperado. La conexión se detuvo; revisa que tu cuenta siga en Free.')
                        choice=data['choices'][0];text=groq_tools.reply(choice['message']) if native else choice['message'].get('content','')
                        if choice.get('finish_reason') not in (None,'stop','tool_calls'):raise ValueError('Respuesta incompleta')
                        if not isinstance(text,str) or not text.strip():raise ValueError('Respuesta vacía')
                        reported=data.get('model',name)
                        if reported not in GROQ_MODELS:raise Unavailable('Groq devolvió un modelo fuera de la lista permitida.')
                        with self.lock:self.preferred=reported;self.preferred_by_kind[kind]=reported
                        return redact(text),'Groq · '+reported
                    except RequestTooLarge:
                        with self.lock:self.cooldown[name]=time.monotonic()+60;self.cooldown_kind[name]='context'
                        continue
                    except urllib.error.HTTPError as error:
                        if error.code==400:
                            try:code=json.loads(error.read(12000)).get('error',{}).get('code')
                            except (ValueError,AttributeError):code=None
                            if code not in ('json_validate_failed','tool_use_failed','output_parse_failed'):raise Unavailable('Groq rechazó parámetros de la solicitud ('+str(code)+'). No es una cuota agotada.') from None
                            with self.lock:
                                self.plain_models.add(name);self.cooldown[name]=time.monotonic()+.5;self.cooldown_kind[name]='format'
                            continue
                        if error.code in (401,402,403):raise Unavailable('La conexión de Groq no permite continuar. Revisa su clave y que la cuenta siga en Free.') from None
                        try:retry=float(error.headers.get('retry-after','60'))
                        except (ValueError,AttributeError):retry=60
                        with self.lock:
                            self.cooldown[name]=time.monotonic()+max(1,min(retry,3600));self.cooldown_kind[name]='quota' if error.code==429 else 'service'
                    except (OSError,ValueError,KeyError,IndexError,TypeError) as error:
                        self.wait_notice('Groq: respuesta no utilizable ('+redact(str(error))[:150]+'). Se intentará otra ruta permitida.','Corrigiendo formato')
                        with self.lock:self.cooldown[name]=time.monotonic()+3;self.cooldown_kind[name]='format'
            raise TemporaryUnavailable('Los modelos gratuitos de Groq no están disponibles o alcanzaron sus límites.',min((self.cooldown.get(n,time.monotonic()+30) for n in names),default=time.monotonic()+30)-time.monotonic())
        finally:self.slots.release()
    def reject_format(self,model):super().reject_format(model.removeprefix('Groq · '))

class Connections:
    def __init__(self,root,emit=None,budget=None,low_priority=False):
        from n_core.request_budget import RequestBudget
        self.budget=budget or RequestBudget();self.low_priority=low_priority is True
        self.root=Path(root);self.web=Web(self.root,mode=self.mode);self.ollama=LocalOllama(root,emit=emit);self.openrouter=Router(root,emit=emit);self.groq=GroqFree(root,emit=emit);self.local=threading.local();self.emit=emit or (lambda text:None);self.groq.wait_for_quota=False
    def mode(self):
        path=self.root/'config/ai_mode'
        if path.is_symlink():raise Unavailable('La configuración del modo de IA no es válida.')
        mode=path.read_text().strip() if path.is_file() else 'online'
        if mode not in ('online','local'):raise Unavailable('Elige IA local o en línea en Ajustes.')
        return mode
    @contextmanager
    def observe_routes(self,callback):
        with self.openrouter.observe_routes(callback),self.groq.observe_routes(callback),self.ollama.observe_routes(callback):yield
    @contextmanager
    def observe_waits(self,callback):
        with self.openrouter.observe_waits(callback),self.groq.observe_waits(callback),self.ollama.observe_waits(callback):yield
    def reject_format(self,model):
        provider=getattr(self.local,'provider',None)
        if provider:provider.reject_format(model)
    def models(self,refresh=False):
        if self.mode()=='local':return self.ollama.models(refresh)
        names=[];errors=[]
        for provider in ([self.groq] if self.groq.enabled() else [])+[self.openrouter]:
            try:names.extend(provider.models(refresh))
            except Unavailable as error:errors.append(str(error))
        if not names:raise Unavailable(' · '.join(errors))
        return names
    def background(self,emit=None):
        child=Connections(self.root,emit=emit,budget=self.budget,low_priority=True)
        for parent,other in ((self.groq,child.groq),(self.openrouter,child.openrouter)):
            other.cooldown=parent.cooldown;other.lock=parent.lock;other.quota_state=parent.quota_state
        child.groq.cooldown_kind=self.groq.cooldown_kind
        return child
    def complete(self,messages,cancel=None,max_tokens=1200):
        cancel=cancel or threading.Event()
        with self.budget.slot(self.low_priority,cancel):
            if self.low_priority and self.mode()!='online':raise Unavailable('La revisión de fondo solo usa IA gratuita en línea; se conserva el modo elegido.')
            return self._complete(messages,cancel,max_tokens)
    def _complete(self,messages,cancel=None,max_tokens=1200):
        mode=self.mode();web=self.web.enabled()
        status='ESTADO REAL DE LA APLICACIÓN: IA '+('local en Ollama' if mode=='local' else 'en línea, con rutas gratuitas configuradas')+'; consultas web '+('habilitadas' if web else 'desactivadas')+'. No afirmes haber buscado o actuado sin recibos. El modelo exacto se muestra en el estado de N al responder.'
        rows=[dict(row) for row in messages]
        first=next((row for row in rows if row.get('role')=='system'),None)
        if first is not None:first['content']=status+'\n'+first['content']
        else:rows.insert(0,{'role':'system','content':status})
        if mode=='local':
            self.local.provider=self.ollama
            return self.ollama.complete(rows,cancel,max_tokens)
        errors=[];temporary=[];daily=[]
        for provider in ([self.groq] if self.groq.enabled() else [])+[self.openrouter]:
            self.local.provider=provider
            try:return provider.complete(rows,cancel,max_tokens)
            except CostViolation:raise
            except Unavailable as error:
                errors.append(str(error));self.emit(str(error))
                provider.wait_notice('Esta conexión no puede continuar; N probará la siguiente conexión gratuita configurada, conservando el trabajo.','Cambiando modelo gratuito')
                if isinstance(error,TemporaryUnavailable):temporary.append(error.retry_after)
                elif isinstance(error,DailyLimit):daily.append(error)
        if temporary:raise TemporaryUnavailable(' · '.join(errors),min(temporary))
        if daily:raise DailyLimit(' · '.join(errors),min((item.retry_at for item in daily if item.retry_at),default=None))
        raise Unavailable(' · '.join(errors))
