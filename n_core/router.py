"""Modelos remotos con precio cero verificado; nunca usa Ollama ni rutas de pago."""
from decimal import Decimal, InvalidOperation
from datetime import datetime
from contextlib import contextmanager
import json, os, re, threading, time
from pathlib import Path
import urllib.request, urllib.error

class Unavailable(RuntimeError): pass
class TemporaryUnavailable(Unavailable):
    def __init__(self,message,retry_after=30):super().__init__(message);self.retry_after=max(1,min(float(retry_after),3600))
class Cancelled(RuntimeError): pass
class DailyLimit(Unavailable):
    def __init__(self,message,retry_at=None):super().__init__(message);self.retry_at=retry_at
class CostViolation(Unavailable): pass


def redact(text):
    text=re.sub(r'\b(?:sk-or-v1-|sk-|ghp_|gho_|gsk_|AIza)[A-Za-z0-9_-]{12,}','[credencial omitida]',str(text))
    return re.sub(r'(?i)\bBearer\s+[A-Za-z0-9._-]+','Bearer [omitido]',text)


def free_entry(entry):
    if not isinstance(entry,dict):return False
    name=entry.get('id','');prices=entry.get('pricing')
    if not isinstance(name,str) or not (name.endswith(':free') or name=='openrouter/free'):return False
    if not isinstance(prices,dict) or not {'prompt','completion'}<=prices.keys():return False
    try:
        return all(not isinstance(v,bool) and isinstance(v,(str,int,float)) and Decimal(str(v)).is_finite() and Decimal(str(v))==0 for v in prices.values())
    except (InvalidOperation,ValueError,TypeError):return False

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

class Router:
    def __init__(self, root, transport=None, emit=None):
        self.root=Path(root);self.emit=emit or (lambda text:None)
        self.opener=urllib.request.build_opener(NoRedirect())
        self.transport=transport or self._request
        self.lock=threading.Lock();self.slots=threading.BoundedSemaphore(2)
        self.catalog=[];self.checked=0;self.preferred=None;self.cooldown={};self.route_local=threading.local();self.quota_state={'reset':0,'known':False}
    @property
    def daily_reset(self):return self.quota_state['reset']
    @daily_reset.setter
    def daily_reset(self,value):self.quota_state['reset']=value
    @property
    def daily_known(self):return self.quota_state['known']
    @daily_known.setter
    def daily_known(self,value):self.quota_state['known']=value
    @contextmanager
    def observe_routes(self,callback):
        previous=getattr(self.route_local,'callback',None);self.route_local.callback=callback
        try:yield
        finally:self.route_local.callback=previous
    @contextmanager
    def observe_waits(self,callback):
        previous=getattr(self.route_local,'wait_callback',None);self.route_local.wait_callback=callback
        try:yield
        finally:self.route_local.wait_callback=previous
    def wait_notice(self,detail,state='Esperando cuota'):
        self.emit(detail)
        callback=getattr(self.route_local,'wait_callback',None)
        if callback:callback(state,detail)
    def route_notice(self,name):
        self.emit('Probando modelo gratuito: '+name)
        callback=getattr(self.route_local,'callback',None)
        if callback:callback(name)
    def reject_format(self,model):
        """Evitar volver a elegir inmediatamente una ruta que incumplió el protocolo."""
        route=getattr(self.route_local,'last_route',None)
        with self.lock:
            for name in (route,model,'openrouter/free'):
                if name in self.catalog:self.cooldown[name]=time.monotonic()+300
            if self.preferred in (route,model):self.preferred=None
    def quota_message(self):
        when=datetime.fromtimestamp(self.daily_reset).astimezone().strftime('%d/%m %H:%M %Z') if self.daily_reset else 'el próximo reinicio de cuota'
        return 'Se agotó la cuota diaria gratuita de la cuenta. Cambiar de modelo no evita este límite. Reanuda después de '+when+'. N no habilitará rutas de pago.'
    def account_limit(self,data):
        error=data.get('error',{}) if isinstance(data,dict) else {}
        metadata=error.get('metadata',{}) if isinstance(error,dict) else {}
        if not isinstance(metadata,dict):metadata={}
        message=str(error.get('message','')) if isinstance(error,dict) else ''
        if metadata.get('limit_source')!='openrouter_free_tier_daily' and 'free-models-per-day' not in message:return
        headers=metadata.get('headers',{})
        try:reset=float(headers.get('X-RateLimit-Reset',0))/1000
        except (ValueError,TypeError,AttributeError):reset=0
        with self.lock:
            self.daily_known=time.time()<reset<time.time()+172800;self.daily_reset=reset if self.daily_known else time.time()+60
        raise DailyLimit(self.quota_message(),self.daily_reset if self.daily_known else None)
    def key(self):
        value=os.environ.get('OPENROUTER_API_KEY','').strip()
        if value:return value
        for path in [self.root/'config/openrouter_api_key',Path.home()/'L/config/openrouter_api_key']:
            if path.is_file() and not path.is_symlink():
                value=path.read_text().strip()
                if value:return value
        raise Unavailable('Configura tu conexión a OpenRouter en Ajustes. No necesitas comprar créditos para solicitar modelos gratuitos.')
    def _request(self,url,payload=None,key=None):
        headers={'Accept':'application/json','User-Agent':'N-Agent/0.1','X-Title':'N · Agente gratuito'}
        if key:headers['Authorization']='Bearer '+key
        raw=None
        if payload is not None:raw=json.dumps(payload,ensure_ascii=False).encode();headers['Content-Type']='application/json'
        request=urllib.request.Request(url,data=raw,headers=headers)
        with self.opener.open(request,timeout=18) as response:
            data=response.read(8_000_001)
        if len(data)>8_000_000:raise Unavailable('El servicio devolvió una respuesta demasiado grande.')
        return json.loads(data)
    def models(self,refresh=False):
        with self.lock:
            if not refresh and self.catalog and time.monotonic()-self.checked<120:return list(self.catalog)
            # Un catálogo no verificable nunca permite utilizar una copia vencida.
            self.catalog=[];self.checked=0
            try:data=self.transport('https://openrouter.ai/api/v1/models')
            except Exception:raise Unavailable('No pude verificar qué modelos tienen precio cero. Revisa internet y vuelve a intentar.') from None
            rows=data.get('data',[]) if isinstance(data,dict) else []
            names=sorted({e['id'] for e in rows if free_entry(e)})
            if 'openrouter/free' in names:names.remove('openrouter/free');names.insert(0,'openrouter/free')
            self.catalog=names;self.checked=time.monotonic()
            if not names:raise Unavailable('No hay modelos con precio cero verificable. El trabajo queda en pausa.')
            return list(names)
    def complete(self,messages,cancel=None,max_tokens=1200):
        cancel=cancel or threading.Event()
        if cancel.is_set():raise Cancelled('Trabajo detenido.')
        if self.daily_reset>time.time():raise DailyLimit(self.quota_message(),self.daily_reset if self.daily_known else None)
        key=self.key();names=self.models()
        with self.lock:
            preferred=self.preferred
            candidates=[n for n in names if self.cooldown.get(n,0)<=time.monotonic()]
        if preferred in candidates:candidates.remove(preferred);candidates.insert(0,preferred)
        if not candidates:raise TemporaryUnavailable('Las rutas gratuitas están temporalmente limitadas.',min((self.cooldown.get(n,time.monotonic()+30) for n in names),default=time.monotonic()+30)-time.monotonic())
        clean=[{'role':m['role'],'content':redact(m['content'])} for m in messages if m['role'] in ('system','user','assistant')]
        if sum(len(m['content']) for m in clean)>45_000:raise Unavailable('El contexto es demasiado largo. Divide el objetivo en tareas más pequeñas.')
        while not self.slots.acquire(timeout=.1):
            if cancel.is_set():raise Cancelled('Trabajo detenido.')
        try:
            for name in candidates[:16]:
                if cancel.is_set():raise Cancelled('Trabajo detenido.')
                # Los precios se verifican antes de cada envío, también en los reintentos.
                if name not in self.models():continue
                payload={'model':name,'messages':clean,'stream':False,'max_tokens':max_tokens,
                         'provider':{'max_price':{'prompt':0,'completion':0},'allow_fallbacks':True,'sort':'latency'},
                         'reasoning':{'enabled':False}}
                self.route_local.last_route=name
                self.route_notice(name)
                try:
                    data=self.transport('https://openrouter.ai/api/v1/chat/completions',payload,key)
                    if cancel.is_set():raise Cancelled('Trabajo detenido.')
                    if 'error' in data:
                        self.account_limit(data)
                        code=int(data['error'].get('code',503));raise urllib.error.HTTPError('',code,'',None,None)
                    choice=data['choices'][0];text=choice['message'].get('content','')
                    if not isinstance(text,str) or not text.strip():raise ValueError('Respuesta vacía')
                    cost=data.get('usage',{}).get('cost')
                    if cost is not None and Decimal(str(cost))!=0:raise CostViolation('El servicio reportó un importe inesperado. Se detuvo el trabajo; revisa tu cuenta antes de continuar.')
                    if choice.get('finish_reason') not in (None,'stop'):
                        text+='\n\n[La respuesta quedó incompleta; revisa antes de usarla.]'
                    reported=data.get('model')
                    with self.lock:
                        self.preferred=reported if isinstance(reported,str) and reported in self.catalog and self.cooldown.get(reported,0)<=time.monotonic() else name
                    return redact(text),str(data.get('model',name))
                except urllib.error.HTTPError as error:
                    if error.code==429:
                        try:self.account_limit(json.loads(error.read(12000)))
                        except (ValueError,OSError):pass
                    if error.code in (401,402):raise Unavailable('La conexión o cuota de la cuenta no permite continuar. Revisa Ajustes; N no habilitará rutas de pago.') from None
                    self.wait_notice('La ruta '+name+' no está disponible; probando otro modelo de precio cero.','Cambiando modelo gratuito')
                    with self.lock:self.cooldown[name]=time.monotonic()+60
                except (OSError,ValueError,KeyError,IndexError,TypeError):
                    with self.lock:self.cooldown[name]=time.monotonic()+30
            raise TemporaryUnavailable('Se agotaron los intentos gratuitos disponibles.',min((self.cooldown.get(n,time.monotonic()+30) for n in names),default=time.monotonic()+30)-time.monotonic())
        finally:self.slots.release()
