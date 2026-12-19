"""Ollama local opcional: sin claves, descargas, GPU ni respaldo remoto implícito."""
import json,re,threading,time,urllib.request
from n_core.router import Router,NoRedirect,Unavailable,Cancelled,redact
from n_core import groq_tools
from n_core.web import Web

class LocalOllama(Router):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        self.slots=threading.BoundedSemaphore(1)
    def _request(self,url,payload=None,key=None):
        if url not in ('http://127.0.0.1:11434/api/tags','http://127.0.0.1:11434/api/chat'):raise Unavailable('Solo se permite Ollama en esta computadora.')
        raw=json.dumps(payload,ensure_ascii=False).encode() if payload is not None else None
        request=urllib.request.Request(url,data=raw,headers={'Content-Type':'application/json'})
        with self.opener.open(request,timeout=90 if payload else 3) as response:data=response.read(2_000_001)
        if len(data)>2_000_000:raise Unavailable('Ollama devolvió demasiados datos.')
        return json.loads(data)
    def selected(self):
        path=self.root/'config/ollama_model'
        if path.is_symlink():raise Unavailable('La configuración del modelo local no es válida.')
        return path.read_text().strip() if path.is_file() else ''
    def context_size(self):
        path=self.root/'config/ollama_context'
        if path.is_symlink():raise Unavailable('La configuración de capacidad local no es válida.')
        value=path.read_text().strip() if path.is_file() else '4096'
        if value not in ('4096','8192'):raise Unavailable('Elige capacidad Ligera o Tareas largas en Ajustes.')
        return int(value)
    def models(self,refresh=False):
        with self.lock:
            if not refresh and self.catalog and time.monotonic()-self.checked<30:return list(self.catalog)
            self.catalog=[];self.checked=0
            try:data=self.transport('http://127.0.0.1:11434/api/tags')
            except Exception:raise Unavailable('No pude conectar con Ollama local. Inicia Ollama o elige IA en línea en Ajustes; N no lo iniciará ni descargará modelos.') from None
            rows=data.get('models',[]) if isinstance(data,dict) else []
            usable=[]
            for row in rows:
                if not isinstance(row,dict):continue
                name=row.get('name');size=row.get('size')
                if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}',name):continue
                if 'cloud' in name.lower() or row.get('remote_host') or row.get('remote_model'):continue
                if isinstance(size,bool) or not isinstance(size,(int,float)) or size<=0:continue
                usable.append((size,name))
            self.catalog=list(dict.fromkeys(name for _,name in sorted(usable)));self.checked=time.monotonic()
            if not self.catalog:raise Unavailable('No hay modelos locales instalados disponibles. N no descargará ninguno ni usará modelos cloud en modo local.')
            return list(self.catalog)
    def complete(self,messages,cancel=None,max_tokens=1200):
        cancel=cancel or threading.Event()
        if cancel.is_set():raise Cancelled('Trabajo detenido.')
        clean=[{'role':m['role'],'content':redact(m['content'])} for m in messages if m['role'] in ('system','user','assistant')]
        native=any('HERRAMIENTAS REALES' in m['content'] for m in clean if m['role']=='system')
        wire=groq_tools.messages(clean) if native else clean
        if native:
            names_by_id={};converted=[]
            for message in wire:
                row=dict(message)
                if row.get('tool_calls'):
                    calls=[]
                    for call in row['tool_calls']:
                        fn=call['function'];names_by_id[call['id']]=fn['name'];calls.append({'function':{'name':fn['name'],'arguments':json.loads(fn['arguments'])}})
                    row['tool_calls']=calls;row['content']=row.get('content') or ''
                if row['role']=='tool':row['tool_name']=names_by_id.get(row.pop('tool_call_id',''),'')
                converted.append(row)
            wire=converted
        web_allowed=Web(self.root,mode=lambda:'local').enabled()
        tools=[tool for tool in groq_tools.definitions() if web_allowed or tool['function']['name'] not in ('web_search','web_read')] if native else []
        # Presupuesto conservador de contexto, incluidas las funciones; no truncar instrucciones.
        size=len(json.dumps(wire,ensure_ascii=False).encode())+(len(json.dumps(tools,ensure_ascii=False).encode()) if tools else 0)
        context=self.context_size();available=context-512-(size+2)//3;output=min(max(1,int(max_tokens)),1600,available)
        if available<256:
            raise Unavailable('El encargo supera el contexto local ligero. Divide el objetivo o elige IA en línea en Ajustes; no se envió a internet.')
        while not self.slots.acquire(timeout=.1):
            if cancel.is_set():raise Cancelled('Trabajo detenido.')
        try:
            names=self.models();selected=self.selected();name=selected or names[0]
            if name not in names:raise Unavailable('El modelo elegido no está instalado localmente. Revisa Ajustes; no se descargará ni se usará internet.')
            if cancel.is_set():raise Cancelled('Trabajo detenido.')
            self.route_local.last_route=name;self.emit('IA local · '+name)
            callback=getattr(self.route_local,'callback',None)
            if callback:callback('Local · '+name)
            payload={'model':name,'messages':wire,'stream':False,'think':False,'truncate':False,'keep_alive':'30s','options':{'num_ctx':context,'num_predict':output,'num_thread':2,'num_gpu':0,'temperature':0.2}}
            if native:payload['tools']=tools
            elif any('SOLO JSON' in m['content'] for m in clean if m['role']=='system'):payload['format']='json'
            try:data=self.transport('http://127.0.0.1:11434/api/chat',payload)
            except Exception:raise Unavailable('Ollama no pudo responder. Revisa el modelo local o cambia a IA en línea; N no cambiará de modo por su cuenta.') from None
            if cancel.is_set():raise Cancelled('Trabajo detenido.')
            if isinstance(data,dict) and isinstance(data.get('prompt_eval_count'),int) and data['prompt_eval_count']>context-output-128:
                raise Unavailable('El contexto local está demasiado cerca del límite. Reduce la solicitud; no se ejecutó ninguna orden del modelo.')
            message=data.get('message',{}) if isinstance(data,dict) else {}
            try:
                if native and message.get('tool_calls'):
                    calls=[]
                    for call in message['tool_calls']:
                        fn=call.get('function',{});args=fn.get('arguments',{})
                        if fn.get('name') not in {tool['function']['name'] for tool in tools}:raise ValueError('Función local no permitida')
                        calls.append({'function':{'name':fn['name'],'arguments':json.dumps(args) if isinstance(args,dict) else args}})
                    text=groq_tools.reply({'tool_calls':calls},validate=False)
                else:text=message.get('content')
            except (ValueError,TypeError,KeyError) as error:
                text=json.dumps({'action':'invalid_native_request','reason':str(error)[:300]},ensure_ascii=False)
            if not isinstance(text,str) or not text.strip() or not data.get('done') or data.get('done_reason') not in (None,'stop'):
                raise Unavailable('El modelo local devolvió una respuesta incompleta. Reduce el encargo o elige IA en línea.')
            return redact(text),'Local · '+name
        finally:self.slots.release()
