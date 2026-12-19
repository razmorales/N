"""Mejoras en copia, pruebas aisladas y aplicación explícita con respaldo y versiones."""
import ast,difflib,hashlib,json,os,shutil,uuid
from pathlib import Path
from n_core.tools import Workspace,ToolError,MAX_FILE
from n_core.router import Cancelled

def digest(raw):return hashlib.sha256(raw).hexdigest()

class Improvement:
 def __init__(self,root,low_priority=False):self.root=Path(root).resolve();self.private=self.root/'data/self_improvement';self.low_priority=low_priority is True
 def files(self,root):
  root=Path(root);rows=[]
  for name in ('main.py','README.md','run_n.sh'):
   if (root/name).exists():rows.append(name)
  for directory in ('n_core','tests'):
   if (root/directory).is_symlink():raise ToolError('La copia contiene un enlace no permitido.')
   rows.extend(str(p.relative_to(root)) for p in sorted((root/directory).glob('*.py')))
  for path in rows:
   Workspace.parts(path);p=root/path
   if p.is_symlink() or not p.is_file() or p.stat().st_nlink!=1 or p.stat().st_size>MAX_FILE:raise ToolError('Archivo de código no válido: '+path)
  return rows
 def save(self,session):
  if self.private.is_symlink() or (self.root/'data').is_symlink():raise ToolError('La carpeta privada de mejoras no es válida.')
  self.private.mkdir(mode=0o700,parents=True,exist_ok=True)
  path=self.private/(session['id']+'.json');temporary=self.private/(session['id']+'.tmp')
  with temporary.open('w',encoding='utf-8') as file:json.dump(session,file,ensure_ascii=False,indent=2)
  temporary.chmod(0o600);os.replace(temporary,path)
 def create(self):
  names=self.files(self.root)
  if 'main.py' not in names or not any(name.startswith('n_core/') for name in names):raise ToolError('No encontré el código instalado de N para preparar su mejora.')
  projects=self.root/'proyectos'
  if projects.is_symlink():raise ToolError('La carpeta de proyectos no es válida.')
  projects.mkdir(exist_ok=True);ident=uuid.uuid4().hex;candidate=projects/('mejora_N_'+ident[:10]);candidate.mkdir()
  baseline={}
  for name in names:
   raw=(self.root/name).read_bytes();baseline[name]=digest(raw);target=candidate/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
  session={'id':ident,'workspace':str(candidate),'baseline':baseline,'verified':{},'checks':[],'applied':False};self.save(session);return session
 def load(self,ident):
  if len(ident)!=32 or any(c not in '0123456789abcdef' for c in ident):raise ToolError('Mejora no válida.')
  path=self.private/(ident+'.json')
  if path.is_symlink():raise ToolError('Registro de mejora no válido.')
  session=json.loads(path.read_text());candidate=Path(session['workspace'])
  if candidate.parent!=self.root/'proyectos' or candidate.is_symlink() or not candidate.name.startswith('mejora_N_'):raise ToolError('La copia no pertenece a esta instalación de N.')
  return session
 def find(self,workspace):
  if workspace is None or not self.private.is_dir():return None
  for path in sorted(self.private.glob('*.json'),reverse=True):
   session=self.load(path.stem)
   if session['workspace']==str(workspace):return session
  return None
 def baseline_current(self,session):
  self.files(self.root)
  for name,sha in session['baseline'].items():
   path=self.root/name
   if path.is_symlink() or not path.is_file() or digest(path.read_bytes())!=sha:raise ToolError('La instalación de N cambió desde que se creó la copia. Prepara una copia nueva antes de aplicar.')
 def changes(self,session):
  candidate=Path(session['workspace']);names=self.files(candidate)
  if not set(session['baseline'])<=set(names):raise ToolError('No se permite eliminar archivos de N mediante la mejora.')
  changed={};diff=[]
  for name in names:
   raw=(candidate/name).read_bytes()
   if name.endswith('.py'):
    try:ast.parse(raw.decode('utf-8'),filename=name)
    except (SyntaxError,UnicodeError):raise ToolError('Python no válido en '+name) from None
   if digest(raw)!=session['baseline'].get(name):
    changed[name]=raw
    old=(self.root/name).read_text() if name in session['baseline'] else ''
    diff.extend(difflib.unified_diff(old.splitlines(True),raw.decode().splitlines(True),fromfile=name+' (instalado)',tofile=name+' (mejora)'))
  if len(changed)>12 or sum(map(len,changed.values()))>512000:raise ToolError('La mejora es demasiado grande; divide los cambios para revisarlos.')
  return changed,''.join(diff)
 def verify(self,ident,cancel):
  session=self.load(ident);self.baseline_current(session);changed,patch=self.changes(session)
  if not changed:raise ToolError('La copia todavía no tiene cambios que verificar.')
  candidate=Path(session['workspace']);source=Workspace(candidate,self.root)
  verification=self.root/'proyectos'/('verificacion_N_'+uuid.uuid4().hex[:10]);verification.mkdir()
  try:
   source.snapshot(verification,cancel)
   # Pruebas instaladas originales: los agentes no pueden editarlas desde su copia.
   reference=verification/'reference_tests';reference.mkdir()
   for name in session['baseline']:
    if name.startswith('tests/') and name.endswith('.py'):(reference/Path(name).name).write_bytes((self.root/name).read_bytes())
   test_workspace=Workspace(verification,self.root,low_priority=self.low_priority)
   try:
    watch=self.files(candidate);before=source.versions(watch);checks=[]
    for directory in ('reference_tests','tests'):
     if cancel.is_set():raise Cancelled('Verificación detenida.')
     result=test_workspace.run(['python3','-m','unittest','discover','-s',directory],lambda p,c:not c.is_set(),cancel,watch_paths=watch,readonly_paths=['reference_tests'] if directory=='reference_tests' else [])
     checks.append(result)
     if result['status']!='completed' or result['exit_code']!=0:
      session.update(verified={},checks=checks);self.save(session);raise ToolError('La mejora no pasó las pruebas de '+directory+':\n'+result['output'][-5000:])
    if source.versions(watch)!=before or any(check['checked_files']!=before for check in checks):raise ToolError('La copia cambió durante las pruebas. Vuelve a verificarla.')
    final_changed,final_patch=self.changes(session)
    if any(digest(raw)!=before.get(name) for name,raw in final_changed.items()):raise ToolError('La copia cambió al preparar la revisión.')
    session.update(verified=before,checks=checks);self.save(session);return {'id':ident,'diff':final_patch,'changed':list(final_changed),'checks':checks}
   finally:test_workspace.close()
  finally:source.close()
 def apply(self,ident,cancel):
  session=self.load(ident);self.baseline_current(session);changed,patch=self.changes(session)
  if session.get('applied') or not changed or not session.get('verified') or len(session.get('checks',[]))!=2:raise ToolError('Primero verifica una mejora pendiente.')
  candidate=Workspace(session['workspace'],self.root)
  try:
   current=candidate.versions(self.files(Path(session['workspace'])))
   if current!=session['verified'] or any(digest(raw)!=current.get(name) for name,raw in changed.items()):raise ToolError('La copia cambió después de verificarse; no se aplicó.')
   if any(row.get('status')!='completed' or row.get('exit_code')!=0 or row.get('checked_files')!=current for row in session['checks']):raise ToolError('Falta una verificación vigente de la mejora.')
   if cancel.is_set():raise Cancelled('Aplicación detenida.')
   if (self.root/'backups').is_symlink():raise ToolError('La carpeta de respaldos no es válida.')
   backup=self.root/'backups'/('mejora_N_'+ident+'_'+uuid.uuid4().hex[:6]);backup.mkdir(parents=True,exist_ok=False)
   # Respaldar todos los destinos antes de aplicar alguno.
   for name in changed:
    target=self.root/name
    if name not in session['baseline'] and target.exists():raise ToolError('Un archivo nuevo ya existe en la instalación; vuelve a preparar la copia.')
    if target.exists():previous=backup/name;previous.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(target,previous)
   self.baseline_current(session);applied=[]
   try:
    for name,raw in changed.items():
     if cancel.is_set():raise Cancelled('Aplicación detenida.')
     target=self.root/name;target.parent.mkdir(parents=True,exist_ok=True);temporary=target.with_name('.n-improve-'+ident)
     if target.is_symlink():raise ToolError('El destino cambió a un enlace.')
     expected=session['baseline'].get(name)
     if (digest(target.read_bytes()) if target.exists() else None)!=expected:raise ToolError('El destino cambió durante la aplicación.')
     mode=target.stat().st_mode & 0o777 if target.exists() else 0o644
     try:
      with temporary.open('xb') as file:file.write(raw)
      temporary.chmod(mode);os.replace(temporary,target);applied.append(name)
     finally:
      if temporary.exists():temporary.unlink()
   except Exception:
    for name in reversed(applied):
     target=self.root/name
     if target.is_file() and digest(target.read_bytes())==digest(changed[name]):
      if name in session['baseline']:shutil.copy2(backup/name,target)
      else:target.unlink()
    raise
   session.update(applied=True,backup=str(backup));self.save(session);return {'backup':str(backup),'changed':list(changed),'restart_required':True}
  finally:candidate.close()
