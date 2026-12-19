"""Herramientas del proyecto seleccionado. Escrituras revisadas y ejecución aislada."""
from contextlib import contextmanager
from dataclasses import dataclass
import difflib,hashlib,json,os,selectors,shutil,signal,stat,subprocess,tempfile,threading,time,uuid
from pathlib import Path,PurePosixPath
from n_core.router import Cancelled,redact

MAX_FILE=128_000
BLOCKED={'config','data','backups','secrets','node_modules','venv','__pycache__',
         'openrouter_api_key','credentials','credentials.json','token','tokens','id_rsa','id_ed25519'}

class ToolError(RuntimeError):pass

@dataclass(frozen=True)
class Proposal:
    id:str
    kind:str
    title:str
    details:str
    agent_id:str=""
    agent_name:str="N"
    job_id:str=""
    project:str=""
    path:str=""
    argv:tuple=()

class Workspace:
    def __init__(self,root,state_root,low_priority=False):
        self.low_priority=low_priority is True
        path=Path(root).expanduser()
        if path.is_symlink():raise ToolError('Selecciona una carpeta real, no un enlace simbólico.')
        self.root=path.resolve(strict=True);self.state_root=Path(state_root).resolve()
        if not self.root.is_dir() or self.root in (Path('/'),Path.home(),self.state_root) or self.root in self.state_root.parents:
            raise ToolError('Elige una carpeta de proyecto concreta, distinta de la instalación de N.')
        if any(part.startswith('.') for part in self.root.parts) or self.root.name.lower() in BLOCKED:
            raise ToolError('No se puede elegir una carpeta oculta o privada como proyecto.')
        if self.state_root in self.root.parents and not self.root.is_relative_to(self.state_root/'proyectos'):
            raise ToolError('La instalación y los datos de N no se pueden elegir como proyecto. Usa una copia de código o una carpeta dentro de proyectos.')
        self.fd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        self.lock=threading.RLock();self.closed=False;self.version_cache={};self.references=()
        self.audit_dir=self.state_root/'data/tool_actions'
        if self.audit_dir.is_symlink():raise ToolError('La carpeta de auditoría no es válida.')
        self.audit_dir.mkdir(parents=True,exist_ok=True,mode=0o700);self.audit_dir.chmod(0o700)
    def close(self):
        with self.lock:
            if not self.closed:self.closed=True;os.close(self.fd);self.version_cache.clear()
    @staticmethod
    def parts(path):
        if not isinstance(path,str) or any(ord(c)<32 for c in path) or '\\' in path or len(path)>500:raise ToolError('Ruta no válida.')
        p=PurePosixPath(path)
        if p.is_absolute() or '..' in p.parts:raise ToolError('La ruta debe permanecer dentro del proyecto.')
        parts=tuple(x for x in p.parts if x!='.')
        for name in parts:
            if name.startswith('.') or name.lower() in BLOCKED or name.lower().endswith(('.pem','.key','.qvoice','.sqlite3','.db')):
                raise ToolError('Las carpetas privadas, credenciales y archivos ocultos no están disponibles para los agentes.')
        return parts
    @contextmanager
    def directory(self,parts,create=False):
        if self.closed:raise ToolError('El proyecto ya está cerrado.')
        fd=os.dup(self.fd)
        try:
            for part in parts:
                if create:
                    try:os.mkdir(part,mode=0o755,dir_fd=fd)
                    except FileExistsError:pass
                nxt=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
                os.close(fd);fd=nxt
            yield fd
        finally:os.close(fd)
    def list_files(self,path='.'):
        try:
            with self.lock,self.directory(self.parts(path)) as fd:
                result=[]
                for name in sorted(os.listdir(fd)):
                    try:
                        self.parts(name);info=os.stat(name,dir_fd=fd,follow_symlinks=False)
                        if stat.S_ISLNK(info.st_mode) or info.st_nlink>1 and stat.S_ISREG(info.st_mode):continue
                        if stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode):
                            result.append({'name':name,'directory':stat.S_ISDIR(info.st_mode),'bytes':info.st_size})
                    except (ToolError,OSError):continue
                    if len(result)>=150:break
                return {'entries':result,'limit':150}
        except OSError:raise ToolError('No pude listar esa carpeta; puede no existir o contener un enlace.') from None
    def _read(self,path,missing=False):
        parts=self.parts(path)
        if not parts:raise ToolError('Indica un archivo, no la carpeta del proyecto.')
        try:
            with self.directory(parts[:-1]) as fd:
                item=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
                try:
                    info=os.fstat(item)
                    if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1:raise ToolError('Solo se permiten archivos regulares sin enlaces.')
                    if info.st_size>MAX_FILE:raise ToolError('El archivo supera 128 KB; divide la tarea.')
                    raw=os.read(item,MAX_FILE+1)
                    if len(raw)>MAX_FILE:raise ToolError('El archivo supera el límite.')
                    text=raw.decode('utf-8')
                    if '\x00' in text:raise ToolError('No se permiten archivos binarios.')
                    return text,hashlib.sha256(raw).hexdigest(),stat.S_IMODE(info.st_mode)
                finally:os.close(item)
        except FileNotFoundError:
            if missing:return '', 'missing',0o644
            raise ToolError('No existe ese archivo.') from None
        except UnicodeError:raise ToolError('El archivo no es texto UTF-8.') from None
        except OSError:raise ToolError('No pude abrir el archivo; no se siguen enlaces ni rutas externas.') from None
    def read_file(self,path):
        with self.lock:text,digest,_=self._read(path)
        return {'path':path,'sha256':digest,'content':redact(text[:24_000]),'truncated':len(text)>24_000}
    def versions(self,paths):
        with self.lock:return {path:self._version(path) for path in paths}
    def _version(self,path):
        parts=self.parts(path)
        if not parts:raise ToolError('Falta el nombre de archivo.')
        try:
            with self.directory(parts[:-1]) as directory:
                fd=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory)
            try:
                info=os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1:raise ToolError('Solo se permiten archivos regulares sin enlaces.')
                if info.st_size>MAX_FILE:raise ToolError('El archivo supera 128 KB; divide la tarea.')
                stamp=lambda row:(row.st_dev,row.st_ino,row.st_size,row.st_mtime_ns,row.st_ctime_ns)
                signature=stamp(info);cached=self.version_cache.get(path)
                if cached and cached[0]==signature:return cached[1]
                raw=os.read(fd,MAX_FILE+1)
                if len(raw)>MAX_FILE or b'\x00' in raw:raise ToolError('No se permiten binarios ni archivos de más de 128 KB.')
                raw.decode('utf-8')
                if stamp(os.fstat(fd))!=signature:raise ToolError('El archivo cambió durante la comprobación. Vuelve a intentarlo.')
                digest=hashlib.sha256(raw).hexdigest();self.version_cache[path]=(signature,digest)
                while len(self.version_cache)>16:self.version_cache.pop(next(iter(self.version_cache)))
                return digest
            finally:os.close(fd)
        except FileNotFoundError:
            self.version_cache.pop(path,None);return 'missing'
        except UnicodeError:raise ToolError('El archivo no es texto UTF-8.') from None
        except OSError:raise ToolError('No pude comprobar el archivo; no se siguen enlaces ni rutas externas.') from None
    def audit(self,event,**fields):
        raw=(json.dumps({'time':time.time(),'event':event,**fields},ensure_ascii=False)+'\n').encode()
        with self.lock:
            fd=os.open(self.audit_dir/'actions.jsonl',os.O_WRONLY|os.O_APPEND|os.O_CREAT|os.O_NOFOLLOW,0o600)
            try:
                with os.fdopen(fd,'ab') as out:out.write(raw);out.flush();os.fsync(out.fileno())
            except Exception:raise ToolError('No se pudo registrar la acción; no se autoriza continuar.') from None
    def _approval(self,proposal,approve,cancel):
        if cancel.is_set():raise Cancelled('Trabajo detenido.')
        self.audit('requested',id=proposal.id,kind=proposal.kind,title=proposal.title)
        accepted=bool(approve and approve(proposal,cancel))
        if cancel.is_set():
            self.audit('cancelled',id=proposal.id);raise Cancelled('Trabajo detenido.')
        if not accepted:
            self.audit('denied',id=proposal.id);raise ToolError('El usuario no autorizó esta acción.')
        self.audit('authorized',id=proposal.id,kind=proposal.kind)
    def write_file(self,path,content,expected,approve,cancel):
        if not isinstance(content,str) or len(content.encode('utf-8'))>MAX_FILE or '\x00' in content:raise ToolError('El contenido debe ser texto UTF-8 de hasta 128 KB.')
        parts=self.parts(path)
        normalized='/'.join(parts)
        if any(normalized==reference or normalized.startswith(reference+'/') for reference in self.references):raise ToolError('Ese archivo es una referencia de solo lectura de este equipo.')
        with self.lock:
            old,digest,mode=self._read(path,missing=True)
        if expected!=digest:raise ToolError('Lee primero el archivo y usa su sha256 actual; para un archivo nuevo usa "missing".')
        diff=''.join(difflib.unified_diff(old.splitlines(True),content.splitlines(True),fromfile=path+' (actual)',tofile=path+' (propuesto)'))
        if old==content:return {'status':'unchanged','path':path}
        ident=uuid.uuid4().hex
        proposal=Proposal(ident,'write','Escribir '+path,'Proyecto: '+str(self.root)+'\n\n'+diff,project=str(self.root),path='/'.join(parts))
        self._approval(proposal,approve,cancel)
        with self.lock:
            current,now,_=self._read(path,missing=True)
            if now!=digest:raise ToolError('El archivo cambió durante la revisión. Vuelve a leerlo antes de proponer otro cambio.')
            if cancel.is_set():raise Cancelled('Trabajo detenido.')
            # La copia previa es privada; el modelo no puede acceder a la auditoría.
            backup=self.audit_dir/(ident+'.before')
            with backup.open('x',encoding='utf-8') as out:out.write(current)
            backup.chmod(0o600)
            temporary='.n-write-'+ident
            with self.directory(parts[:-1],create=True) as fd:
                tempfd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode,dir_fd=fd)
                try:
                    with os.fdopen(tempfd,'wb') as out:out.write(content.encode());out.flush();os.fsync(out.fileno())
                    # La ruta de destino se sustituye atómicamente, nunca se sigue un enlace.
                    os.rename(temporary,parts[-1],src_dir_fd=fd,dst_dir_fd=fd)
                finally:
                    try:os.unlink(temporary,dir_fd=fd)
                    except FileNotFoundError:pass
            after=hashlib.sha256(content.encode()).hexdigest()
            self.audit('written',id=ident,path=path,before=digest,after=after)
            return {'status':'written','path':path,'sha256':after,'backup_id':ident}
    def snapshot(self,target,cancel):
        total=0;count=0
        def copy_tree(parts,dest,depth):
            nonlocal total,count
            if depth>12:raise ToolError('El proyecto tiene demasiados niveles para esta comprobación.')
            with self.directory(parts) as fd:
                names=sorted(os.listdir(fd))
            for name in names:
                if cancel.is_set():raise Cancelled('Trabajo detenido.')
                child=parts+(name,)
                try:self.parts('/'.join(child))
                except ToolError:continue
                with self.directory(parts) as fd:info=os.stat(name,dir_fd=fd,follow_symlinks=False)
                if stat.S_ISLNK(info.st_mode):continue
                if stat.S_ISDIR(info.st_mode):
                    sub=dest/name;sub.mkdir();copy_tree(child,sub,depth+1)
                elif stat.S_ISREG(info.st_mode) and info.st_nlink==1:
                    # Solo archivos de texto aptos para las herramientas; excluir binarios grandes.
                    if info.st_size>MAX_FILE:continue
                    try:text,_,mode=self._read('/'.join(child))
                    except ToolError:continue
                    total+=len(text.encode());count+=1
                    if total>8_000_000 or count>500:raise ToolError('Selecciona un proyecto más pequeño: la copia admite 500 archivos y 8 MB de texto.')
                    (dest/name).write_text(text);(dest/name).chmod(mode & 0o777)
        with self.lock:copy_tree((),target,0)
    def run(self,argv,approve,cancel,timeout=25,watch_paths=(),readonly_paths=()):
        if not isinstance(argv,list) or not 1<=len(argv)<=24 or any(not isinstance(x,str) or len(x)>1000 or '\x00' in x for x in argv):raise ToolError('El comando debe ser una lista de argumentos válida.')
        for path in watch_paths:self.parts(path)
        protected=[]
        for path in tuple(readonly_paths)+tuple(self.references):
            parts=self.parts(path)
            if not parts:raise ToolError('La referencia de solo lectura debe tener una ruta concreta.')
            protected.append('/'.join(parts))
        allowed={'python3':'/usr/bin/python3'}
        if argv[0] not in allowed or not Path(allowed[argv[0]]).is_file():raise ToolError('Esta versión admite comandos de python3; no admite shell, instaladores ni sudo.')
        if not shutil.which('bwrap') or not shutil.which('prlimit'):raise ToolError('Falta el aislamiento de código de Ubuntu (bubblewrap y prlimit). No se ejecutará sin aislamiento.')
        ident=uuid.uuid4().hex
        # Preparar la copia ANTES de pedir aprobación: el comando aprobado usa esa copia exacta.
        with tempfile.TemporaryDirectory(prefix='n-check-') as tmp:
            snapshot=Path(tmp)/'project';snapshot.mkdir()
            self.snapshot(snapshot,cancel)
            if any(not (snapshot/path).exists() for path in protected):raise ToolError('Falta una referencia de solo lectura en la copia.')
            manifest=[]
            for file in sorted(snapshot.rglob('*')):
                if file.is_file():manifest.append(str(file.relative_to(snapshot))+': '+hashlib.sha256(file.read_bytes()).hexdigest())
            digest=hashlib.sha256('\n'.join(manifest).encode()).hexdigest()
            hashes=dict(line.rsplit(': ',1) for line in manifest)
            checked_files={path:hashes.get(path,'missing') for path in watch_paths}
            proposal=Proposal(ident,'run','Ejecutar comprobación',
                'Proyecto: '+str(self.root)+'\nComando (argumentos exactos):\n'+json.dumps(argv,ensure_ascii=False)+
                '\n\nSe ejecuta sobre una copia temporal del proyecto, sin red ni claves.\nLos archivos del proyecto original no se modifican.\nTiempo máximo: '+str(timeout)+' s.\nCopia: '+digest+'\n\nArchivos incluidos:\n'+'\n'.join(x.split(': ')[0] for x in manifest),project=str(self.root),argv=tuple(argv))
            self._approval(proposal,approve,cancel)
            command=['/usr/bin/prlimit','--as=805306368','--cpu=15','--fsize=5242880','--nofile=64','--',
                shutil.which('bwrap'),'--unshare-all','--new-session','--die-with-parent','--clearenv',
                '--ro-bind','/usr','/usr','--ro-bind','/bin','/bin','--ro-bind','/lib','/lib',
                '--proc','/proc','--dev','/dev','--tmpfs','/tmp','--bind',str(snapshot),'/work',
                '--setenv','HOME','/tmp','--setenv','PATH','/usr/bin:/bin','--chdir','/work']
            if Path('/lib64').exists():command+=['--ro-bind','/lib64','/lib64']
            for path in protected:command+=['--ro-bind',str(snapshot/path),'/work/'+path]
            actual=[allowed[argv[0]]]+(['-B','-s'] if argv[0]=='python3' else [])+argv[1:]
            command+=['--']+actual
            env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8'}
            if self.low_priority:
                nice=shutil.which('nice')
                if not nice:raise ToolError('Falta nice: no se ejecutará mantenimiento sin baja prioridad.')
                command=[nice,'-n','10']+command
            process=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                     env=env,start_new_session=True)
            os.set_blocking(process.stdout.fileno(),False)
            output=bytearray();reason='completed';started=time.monotonic()
            selector=selectors.DefaultSelector();selector.register(process.stdout,selectors.EVENT_READ)
            try:
                while True:
                    if cancel.is_set():reason='cancelled';break
                    if time.monotonic()-started>timeout:reason='timeout';break
                    for key,_ in selector.select(.1):
                        chunk=os.read(key.fileobj.fileno(),8192)
                        if chunk:output.extend(chunk)
                    if len(output)>64000:reason='output_limit';break
                    if process.poll() is not None:
                        while True:
                            try:chunk=os.read(process.stdout.fileno(),8192)
                            except BlockingIOError:break
                            if not chunk:break
                            output.extend(chunk)
                            if len(output)>64000:reason='output_limit';break
                        break
            finally:
                selector.close()
                # También recoger descendientes que sobrevivieran al proceso principal.
                try:os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                process.wait(timeout=3);process.stdout.close()
            result={'exit_code':process.returncode,'status':reason,'output':redact(output[:64000].decode(errors='replace')),'snapshot_sha256':digest,'checked_files':checked_files}
            self.audit('executed',id=ident,command=argv,status=reason,exit_code=process.returncode,snapshot=digest)
            if cancel.is_set():raise Cancelled('Comprobación detenida.')
            return result
